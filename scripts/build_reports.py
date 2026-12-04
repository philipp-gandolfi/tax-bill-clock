"""Generate the checked-in Markdown reports and the offline timeline from the CSVs."""

from __future__ import annotations

import argparse
import sys
from html import escape
from pathlib import Path

from tax_bill_clock.check import Dataset, load
from tax_bill_clock.contract import COUNTY_DATES, TOWNSHIP_DATES, YEARS
from tax_bill_clock.measure import Year, county_basis, measure_year
from tax_bill_clock.report import check_text, display, latest_text, reports_index, year_markdown

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/philipp-gandolfi/tax-bill-clock"
LABELS = {
    "notice_date": "Assessor notice",
    "last_file_date": "Assessor appeal deadline",
    "aroll_certified": "Assessor roll certified",
    "aroll_published": "Assessor roll in print",
    "bor_open": "Board appeals open",
    "bor_close": "Board appeals close",
    "bor_final": "Board transmittal",
    "clerk_rates_released": "Clerk rate report",
    "first_installment_due": "First installment due",
    "second_installment_mailed": "Second installment mailed",
    "second_installment_due": "Second installment due",
}

PAGE = """<!DOCTYPE html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Cook County's property tax calendar, measured in days.">
<meta name="color-scheme" content="light">
<title>Tax bill clock | Cook County property tax timeline</title>
<style>
:root { color-scheme: light; --ink: #163235; --muted: #4a6060; --paper: #f6f4ed;
  --white: #fffefa; --line: #c9d4cc; --teal: #14584e; --pale: #e8f1ea; }
* { box-sizing: border-box; }
html { background: var(--paper); color: var(--ink); }
body { margin: 0; font: 1rem/1.55 system-ui, sans-serif; }
a { color: var(--teal); text-underline-offset: .18em; }
a:focus-visible, summary:focus-visible, .scroll:focus-visible {
  outline: 3px solid #a1491e; outline-offset: 4px; }
.wrap { width: min(73rem, 100% - 2rem); margin: auto; }
header { padding: 3.6rem 0 2.1rem; border-bottom: 1px solid var(--line);
  background: var(--pale); }
h1, h2, p { margin: 0; }
h1 { max-width: 14ch; font: 650 clamp(2.8rem, 6vw, 5rem)/.98 Georgia, serif;
  letter-spacing: -.06em; }
h2 { font: 600 clamp(1.8rem, 4vw, 2.55rem)/1.1 Georgia, serif; letter-spacing: -.04em; }
header p { max-width: 48rem; margin-top: 1.2rem; color: var(--muted); }
.eyebrow { display: block; margin-bottom: .8rem; font-weight: 650; color: var(--teal); }
nav { display: flex; flex-wrap: wrap; gap: .5rem; margin-top: 1.35rem; }
nav a { display: inline-block; padding: .35rem .68rem; font-weight: 650;
  text-decoration: none; border: 1px solid #a7bcae; border-radius: .25rem; }
nav a:hover { background: var(--white); text-decoration: underline; }
main { padding: 1.75rem 0; }
.year { background: var(--white); border: 1px solid var(--line); border-radius: .55rem;
  margin: 0 0 1.35rem; padding: clamp(1rem, 3vw, 1.85rem); scroll-margin: 1rem; }
.year-head { display: flex; flex-wrap: wrap; gap: .5rem 1.5rem; justify-content: space-between;
  align-items: baseline; }
.coverage, .note { color: var(--muted); margin-top: .55rem; }
.county { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(14rem, 100%), 1fr));
  gap: .6rem; margin: 1.1rem 0 .8rem; }
.milestone { background: var(--pale); border-left: .18rem solid #7aa698; padding: .65rem .8rem; }
.milestone dt, .milestone small { color: var(--muted); }
.milestone dd { margin: 0; font-weight: 650; font-variant-numeric: tabular-nums; }
.scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: .93rem; }
caption { text-align: left; font-weight: 650; margin: .55rem 0; }
th, td { padding: .55rem .65rem; border-bottom: 1px solid var(--line); text-align: left;
  vertical-align: top; }
thead th { background: #eef2ec; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.date { white-space: nowrap; font-variant-numeric: tabular-nums; }
details { margin-top: .8rem; }
summary { color: var(--teal); font-weight: 650; cursor: pointer; width: fit-content; }
footer { border-top: 1px solid var(--line); color: var(--muted); padding: 1.35rem 0 2.2rem; }
footer p + p { margin-top: .5rem; }
</style>
</head>
<body>
<header id="top">
  <div class="wrap">
    <span class="eyebrow">Cook County, Illinois</span>
    <h1>Every tax bill has a clock</h1>
    <p>Follow the public dates from township notices to the second property tax
       bill. The timeline uses calendar days. Basis labels identify scheduled dates
       and documented events, and a dash marks a date or measure still open.
       The county tail, from the last Board transmittal to the mailing, runs through
       the State's final equalization factor, the Clerk's rates and the Treasurer's
       printing and mailing.</p>
    <nav aria-label="Tax years">{years}</nav>
  </div>
</header>
<main class="wrap" aria-label="Annual timelines">
{sections}
</main>
<footer>
  <div class="wrap">
    <p>Independent open-source project. Not affiliated with or endorsed by Cook County or
      any of its offices, including the Assessor, the Board of Review, the Clerk and the Treasurer.
    </p>
    <p><a href="{repo}">Repository</a> ·
      <a href="{repo}/tree/main/case-study">Case study</a> ·
      <a href="{repo}/issues/new?template=data-correction.yml">Suggest a correction</a> ·
      <a href="#top">Back to years</a></p>
  </div>
</footer>
</body>
</html>
"""


def year_html(dataset: Dataset, result: Year) -> str:
    year = result.year
    name = f"Tax year {year}"
    milestones = []
    for field in COUNTY_DATES:
        when = result.county.date(field) if result.county else None
        basis = county_basis(field) if when else "Unverified"
        milestones.append(
            f'<div class="milestone"><dt>{LABELS[field]}</dt><dd>{display(when)}</dd>'
            f"<small>{basis}</small></div>"
        )
    summary_rows = []
    for item in result.reports:
        start = LABELS.get(item.stretch.start, "Latest Board transmittal")
        end = LABELS[item.stretch.end]
        stats = "".join(
            f'<td class="num">{display(value)}</td>'
            for value in (item.samples, item.missing, item.midpoint, item.minimum, item.maximum)
        )
        summary_rows.append(
            f"<tr><th scope='row'>{start} → {end}</th><td>{item.basis}</td>{stats}</tr>"
        )
    data_rows = []
    errors = dataset.error_rows
    for row in result.rows:
        if row.location in errors:
            label_count = len(TOWNSHIP_DATES) + 1
            data_cells = (
                f'<td colspan="{label_count}">Excluded by CSV checks. See annual report.</td>'
            )
        else:
            data_cells = "".join(
                f'<td class="date">{display(row.date(field))}</td>' for field in TOWNSHIP_DATES
            )
            data_cells += f"<td>{escape(row['basis'])}</td>"
        data_rows.append(f"<tr><th scope='row'>{escape(row['township'])}</th>{data_cells}</tr>")
    labels = "".join(f"<th scope='col'>{LABELS[field]}</th>" for field in TOWNSHIP_DATES)
    must = result.spans[-1]
    if must.days is None:
        tail = f"County tail open · {escape(must.reason)}."
    else:
        tail = (
            f"County tail · {must.start} to {must.end} · {must.days} calendar days ({must.basis})."
        )
    coverage = f"{len(result.rows)} townships · {result.final_count} verified Board transmittals"
    return f"""<section class="year" id="year-{year}" aria-labelledby="title-{year}">
  <div class="year-head">
    <h2 id="title-{year}">{name}</h2>
    <a href="{REPO}/blob/main/reports/{year}.md">Source notes and annual report</a>
  </div>
  <p class="coverage">{coverage}.</p>
  <dl class="county">{"".join(milestones)}</dl>
  <p class="note">{escape(latest_text(result))} {tail}</p>
  <div class="scroll" role="region" aria-label="Calendar days for {name}" tabindex="0">
  <table>
    <caption>Calendar days by stretch</caption>
    <thead><tr><th scope="col">From → to</th><th scope="col">Basis</th>
    <th scope="col" class="num">Measured</th><th scope="col" class="num">Missing</th>
    <th scope="col" class="num">Median</th><th scope="col" class="num">Min</th>
    <th scope="col" class="num">Max</th></tr></thead>
    <tbody>{"".join(summary_rows)}</tbody>
  </table>
  </div>
  <details>
    <summary>Township dates</summary>
    <p class="note">The calendar basis is the default for the first six dates.
       The Board transmittal column lists documented events. The annual report gives
       field-level evidence where available.</p>
    <div class="scroll" role="region" aria-label="Township dates for {name}" tabindex="0">
    <table><caption>Township timeline</caption>
    <thead><tr><th scope="col">Township</th>{labels}<th scope="col">Calendar basis</th></tr></thead>
    <tbody>{"".join(data_rows)}</tbody></table>
    </div>
  </details>
</section>"""


def build(dataset: Dataset) -> dict[Path, str]:
    results = tuple(measure_year(dataset, year) for year in YEARS)
    files = {
        ROOT / "reports" / f"{result.year}.md": year_markdown(dataset, result) for result in results
    }
    files[ROOT / "reports" / "README.md"] = reports_index(results)
    years = "".join(f'<a href="#year-{n}">{n}</a>' for n in reversed(YEARS))
    sections = "\n".join(year_html(dataset, result) for result in reversed(results))
    files[ROOT / "docs" / "index.html"] = (
        PAGE.replace("{years}", years).replace("{sections}", sections).replace("{repo}", REPO)
    )
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check whether output is up to date")
    args = parser.parse_args()
    dataset = load(ROOT / "data")
    if dataset.error_rows:
        print(check_text(dataset), file=sys.stderr, end="")
        return 1
    stale = False
    for path, expected in build(dataset).items():
        if args.check:
            if not path.is_file() or path.read_bytes() != expected.encode():
                print(f"Update {path.relative_to(ROOT)}")
                stale = True
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(expected, encoding="utf-8", newline="\n")
    return int(stale)


if __name__ == "__main__":
    raise SystemExit(main())
