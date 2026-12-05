# tax-bill-clock

**Every tax bill has a clock. tax-bill-clock checks the public dates behind Cook County's property tax bills line by line and names the two dates behind each stretch from assessment notice to mailing.**

Independent open-source project. Not affiliated with or endorsed by Cook County
or any of its offices, including the Assessor, the Board of Review, the Clerk and
the Treasurer.

`alpha` · Apache 2.0 · Python 3.11–3.13 ·
[Timeline](https://philipp-gandolfi.github.io/tax-bill-clock/) ·
[Annual reports](reports/) · [Case study](case-study/)

## Try it in five minutes

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/philipp-gandolfi/tax-bill-clock?quickstart=1)

**No install:** open a codespace, wait until the terminal is ready (about two minutes), then run `tax-bill-clock check`. A codespace runs on the free monthly hours of your own GitHub account.

With Python 3.11–3.13, from the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
tax-bill-clock check
tax-bill-clock measure --year 2025
python scripts/build_reports.py --check
```

The [timeline](https://philipp-gandolfi.github.io/tax-bill-clock/) runs in any
browser without a Python installation, and so does a local copy of
`docs/index.html`. Use an [annual report](reports/) to see the sources and exact dates
for each township.

## What the numbers measure

| Stretch | Start → end |
|---|---|
| `appeal_window` | `notice_date` → `last_file_date` |
| `assessor_close` | `last_file_date` → `aroll_certified` |
| `publication` | `aroll_certified` → `aroll_published` |
| `bor_window` | `bor_open` → `bor_close` |
| `bor_decision` | `bor_close` → `bor_final` |
| `township_total` | `notice_date` → `bor_final` |
| `county_tail` | Latest verified `bor_final` → `second_installment_mailed` |

In the December 4, 2026 snapshot, the tax year 2025 county tail spans 88 calendar
days from the latest recorded Board transmittal on June 5, 2026 to the mailing on
September 1, 2026. Both endpoints record observed events. [TAX-018]

The county tail runs through more than one office: the State's final
equalization factor, the Clerk's rates and the Treasurer's printing and mailing.
The reports measure it as one span. [TAX-004] [TAX-021]

## The data contract

The assessment year joins the same-numbered tax year. The installment dates
normally fall in the following calendar year. In the CSVs, every date keeps the
year printed by its source. [TAX-004]

| File | One row per | What it carries |
|---|---|---|
| [Township calendar](data/township-calendar.csv) | Assessment year and township | Geographic reassessment region, notice, appeal deadlines, Assessor roll dates, Board transmittal, basis and source IDs |
| [Countywide dates](data/countywide.csv) | Tax year | Clerk rate report release, first due date, second mailing and second due date |
| [Source register](data/sources.csv) | Source | Publisher, official URL, archive when used, access date, edition and notes |

The [contract](contract/tax-bill-clock.contract.yaml) defines every field.
The [JSON Schema](contract/tax-bill-clock.schema.json) checks one row at a time,
with dates represented as strings. The Python checker reads comma-separated CSV
strictly and uses physical line numbers. Blank dates remain unmeasured. Named
source observations can preserve another date for a milestone alongside the main
CSV without repeating a township row.

| Rule | Severity | What `check` reports |
|---|---|---|
| `TB-001` | error | A required value is missing or a value cannot be read |
| `TB-002` | error | Dates run backward within a required sequence |
| `TB-003` | error | A record key appears more than once |
| `TB-004` | error | A source ID is unknown or its source row has an error |
| `TB-005` | warning | Board of Review appeals open before Assessor certification |
| `TB-006` | warning | A date is marked REVISED or supported only by an archive |
| `TB-007` | info | A date falls outside the year before through the year after |

The Assessor sequence runs from notice through filing, certification and
publication. The Board sequence runs from opening through closing and
transmittal. `TB-005` reports overlap between the two sequences for review.
`TB-007` treats December dates in one year and January dates in the next as
ordinary parts of a calendar.

In the December 4, 2026 snapshot, the 329 rows with both dates showed no Board
opening before Assessor certification. In tax year 2024, for example, Lake's
Board window opened after certification and before newspaper publication.
[TAX-020]

## Commands

| Command | Result |
|---|---|
| `tax-bill-clock check` | Line-numbered errors, warnings and notices from all three CSVs |
| `tax-bill-clock measure --year 2025` | Annual Markdown with both endpoints, basis, coverage, median, minimum and maximum |
| `tax-bill-clock contract` | CSV headers and validation rules |
| `python scripts/build_reports.py` | Rebuild all annual reports and the static timeline |

Use `--data-dir PATH` with `check` or `measure` to point at another directory
with the same three files. Exit status is 0 for a run without errors, 1 for
validation errors and 2 for an unreadable CSV or invalid command. A missing
endpoint leaves that stretch open. Measurement excludes rows with errors. The
county tail requires a verified mailing and a dated transmittal for all 38
townships. When Board coverage is incomplete, reports label the most recent
transmittal as the latest observed.

## Honest limits

The first six township date fields use the calendar basis unless the source
documents actual events. A verified Board transmittal is actual. Payment
deadlines are scheduled milestones, and printed mailing and online posting are
different events. The reports measure elapsed time across named dates. The
[cited case study](case-study/) explains what the records can establish.

A source correction is welcome through the [date correction form](https://github.com/philipp-gandolfi/tax-bill-clock/issues/new?template=data-correction.yml).
See [CONTRIBUTING](CONTRIBUTING.md) for the source information to include.

## License and citation

Project code and compiled data are under Apache 2.0. See [LICENSE](LICENSE),
[NOTICE](NOTICE) and [CITATION.cff](CITATION.cff). Cite the original publishers for
their underlying records. The [claims ledger](case-study/claims-ledger.md) links
public factual statements to their evidence.
