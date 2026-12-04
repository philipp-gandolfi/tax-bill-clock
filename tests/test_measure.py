from datetime import date, timedelta
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from tax_bill_clock.check import check_tables, load
from tax_bill_clock.contract import COUNTY_FILE, YEARS
from tax_bill_clock.measure import (
    COUNTY_TAIL,
    COUNTY_TOWNSHIPS,
    TOWNSHIP_STRETCHES,
    Span,
    measure_year,
)
from tax_bill_clock.report import year_markdown
from test_check import make_row, source, township

ROOT = Path(__file__).resolve().parents[1]


@given(
    st.dates(min_value=date(2000, 1, 1), max_value=date(2060, 1, 1)),
    st.integers(min_value=0, max_value=366),
)
def test_span_counts_calendar_days(start, days):
    span = Span(
        TOWNSHIP_STRETCHES[0],
        "Test",
        2,
        start,
        start + timedelta(days=days),
        "scheduled",
        "scheduled",
        ("AS-CAL",),
    )
    assert span.days == days
    assert span.basis == "scheduled → scheduled"


def test_unmeasured_rows_name_their_missing_endpoint():
    dataset = check_tables((source(),), (township(notice_date="2024-02-01"),), ())
    result = measure_year(dataset, 2024)
    assert result.spans[0].days is None
    assert result.spans[0].reason == "no verified date for last_file_date"
    assert result.reports[0].missing == 1
    assert "no verified date for last_file_date" in year_markdown(dataset, result)


def test_confirmed_calendar_date_changes_only_that_endpoints_basis():
    registered = source(
        notes='Evidence.\nObservations: [{"year": 2024, "township": "Hyde Park", '
        '"field": "aroll_certified", "date": "2024-04-04", "basis": "actual"}]'
    )
    row = township(last_file_date="2024-04-01", aroll_certified="2024-04-04")
    entry = measure_year(check_tables((registered,), (row,), ()), 2024).reports[1]
    assert (entry.basis, entry.midpoint) == ("scheduled → actual", 3)


def test_county_tail_requires_full_coverage_and_retains_ties():
    county = make_row(
        COUNTY_FILE,
        2,
        tax_year="2024",
        second_installment_mailed="2025-10-01",
        source_ids="AS-CAL",
    )
    townships = tuple(
        township(line + 2, township=f"Township {line}", bor_final="2025-05-01")
        for line in range(COUNTY_TOWNSHIPS)
    )
    partial = check_tables((source(),), townships[:-1], (county,))
    result = measure_year(partial, 2024)
    assert result.spans[-1].days is None
    assert len(result.latest_townships) == COUNTY_TOWNSHIPS - 1
    complete = check_tables((source(),), townships, (county,))
    result = measure_year(complete, 2024)
    assert result.spans[-1].stretch == COUNTY_TAIL
    assert result.spans[-1].days == 153
    assert result.reports[-1].samples == 1


def test_counts_and_reports_cover_each_year():
    dataset = load(ROOT / "data")
    for year in YEARS:
        annual = measure_year(dataset, year)
        assert len(annual.rows) == COUNTY_TOWNSHIPS
        assert annual.county is not None
        assert (ROOT / "reports" / f"{year}.md").read_text(encoding="utf-8") == year_markdown(
            dataset,
            annual,
        )
