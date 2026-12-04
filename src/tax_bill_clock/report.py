"""Text and Markdown output for the checker and calendar-year reports."""

from __future__ import annotations

from collections import Counter
from datetime import date

from tax_bill_clock.check import Dataset
from tax_bill_clock.contract import COUNTY_DATES, OBSERVATION_MARKER
from tax_bill_clock.measure import COUNTY_TOWNSHIPS, Year, county_basis

DASH = "—"


def display(value: date | int | float | None) -> str:
    if value is None:
        return DASH
    return f"{value:g}" if isinstance(value, float) else str(value)


def cell(value: str) -> str:
    return value.replace("|", r"\|").replace("\n", " ")


def check_text(dataset: Dataset) -> str:
    counts = Counter(item.severity for item in dataset.findings)
    verdict = "FAIL" if counts["error"] else "PASS"
    lines = [
        f"tax-bill-clock check: {len(dataset.townships)} township rows, "
        f"{len(dataset.county)} countywide rows, {len(dataset.sources)} sources",
        f"{verdict}: {counts['error']} errors, {counts['warning']} warnings, "
        f"{counts['info']} notices.",
    ]
    lines.extend(
        f"  {item.row.file}:{item.row.line}  {item.code} {item.severity}  "
        f"{item.field}: {item.message}"
        for item in dataset.findings
    )
    return "\n".join(lines) + "\n"


def latest_text(result: Year) -> str:
    if result.latest_date is None:
        return "No Board transmittal date verified."
    labels = ", ".join(result.latest_townships)
    status = (
        "Latest Board transmittal"
        if result.final_count == COUNTY_TOWNSHIPS
        else "Latest observed Board transmittal"
    )
    return f"{status} · {result.latest_date} · {labels}."


def year_markdown(dataset: Dataset, result: Year) -> str:
    lines = [
        f"# Tax year {result.year}",
        "",
        f"{len(result.rows)} township rows · "
        f"{result.final_count} verified Board transmittal dates.",
        "",
        latest_text(result),
        "",
        "Calendar days are end date minus start date. Missing counts cover all bases together.",
        "",
        "| Stretch | Start → end | Basis | Measured | Missing or excluded | Median | Min | Max |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for entry in result.reports:
        lines.append(
            f"| `{entry.stretch.name}` | {entry.stretch.label} | {entry.basis} | "
            f"{entry.samples} | {entry.missing} | {display(entry.midpoint)} | "
            f"{display(entry.minimum)} | {display(entry.maximum)} |"
        )
    lines += [
        "",
        "## Countywide dates",
        "",
        "| Milestone | Date | Basis |",
        "|---|---|---|",
    ]
    for field in COUNTY_DATES:
        value = result.county.date(field) if result.county else None
        basis = county_basis(field) if value else "unverified"
        lines.append(f"| `{field}` | {display(value)} | {basis} |")
    observations = [item for item in dataset.observations if item.year == result.year]
    if not any(item.field == "first_installment_mailed" for item in observations):
        lines += ["", "The source register has no exact first-installment mailing day."]
    if result.county:
        lines += ["", f"Source IDs: {', '.join(result.county.sources)}."]
    lines += [
        "",
        "## Township and county stretches",
        "",
        "| Township (CSV line) | Stretch | Start date | End date | Basis | Days | "
        "Sources or gaps |",
        "|---|---|---|---|---|---:|---|",
    ]
    for span in result.spans:
        where = f"{span.township} ({span.line})" if span.line else span.township
        notes = cell(", ".join(span.sources))
        if span.reason:
            notes = f"{cell(span.reason)}. {notes}".rstrip()
        lines.append(
            f"| {cell(where)} | `{span.stretch.name}` · {span.stretch.label} | "
            f"{display(span.start)} | {display(span.end)} | {span.basis} | "
            f"{display(span.days)} | {notes} |"
        )
    if observations:
        lines += [
            "",
            "## Parallel source observations",
            "",
            "The main tables use the dates in the calendar and countywide CSVs.",
            "",
            "| Township | Milestone | Date | Basis | Source |",
            "|---|---|---|---|---|",
        ]
        for item in sorted(observations, key=lambda item: (item.township, item.field, item.date)):
            lines.append(
                f"| {cell(item.township or 'Countywide')} | `{item.field}` | "
                f"{item.date} | {item.basis} | {item.source_id} |"
            )
    year_findings = [item for item in dataset.findings if item.row.year == result.year]
    if year_findings:
        lines += ["", "## Checks", ""]
        lines.extend(
            f"- `{item.row.file}:{item.row.line}` · `{item.code}` {item.severity} · "
            f"`{item.field}` · {cell(item.message)}"
            for item in year_findings
        )
    used = {source for span in result.spans for source in span.sources}
    if result.county:
        used.update(result.county.sources)
    lines += ["", "## Source register", ""]
    for row in dataset.sources:
        if row["source_id"] in used:
            url = row["archived_url"] or row["url"]
            lines.append(f"- `{row['source_id']}` · {row['publisher']} · [{row['title']}]({url})")
            notes = row["notes"].partition(OBSERVATION_MARKER)[0].strip()
            if notes:
                lines.append(f"  {notes}")
    return "\n".join(lines) + "\n"


def reports_index(results: tuple[Year, ...]) -> str:
    lines = [
        "# Annual reports",
        "",
        "Select a tax year for every stretch, endpoint, basis, coverage count and source.",
        "",
        "| Tax year | Township rows | Dated Board transmittals |",
        "|---|---:|---:|",
    ]
    lines.extend(
        f"| [{item.year}]({item.year}.md) | {len(item.rows)} | {item.final_count} |"
        for item in results
    )
    return "\n".join(lines) + "\n"
