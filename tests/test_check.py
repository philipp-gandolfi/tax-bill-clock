from datetime import date
from pathlib import Path

import pytest

from tax_bill_clock.check import check_tables
from tax_bill_clock.contract import COUNTY_FILE, HEADERS, SOURCES_FILE, TOWNSHIP_FILE, Row


def make_row(filename: str, line: int, **values: str) -> Row:
    return Row(
        filename, line, dict.fromkeys(HEADERS[filename], "") | values, len(HEADERS[filename])
    )


def source(**changes: str) -> Row:
    values = {
        "source_id": "AS-CAL",
        "publisher": "Cook County Assessor",
        "title": "Calendar",
        "url": "https://www.cookcountyassessoril.gov/assessment-calendar-and-deadlines",
        "accessed": "2026-12-04",
    }
    return make_row(SOURCES_FILE, 2, **(values | changes))


def township(line: int = 2, **changes: str) -> Row:
    values = {
        "assessment_year": "2024",
        "township": "Hyde Park",
        "basis": "scheduled",
        "source_ids": "AS-CAL",
    }
    return make_row(TOWNSHIP_FILE, line, **(values | changes))


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"assessment_year": " ’24"}, "TB-001"),
        ({"township": ""}, "TB-001"),
        ({"source_ids": ""}, "TB-001"),
        ({"notice_date": "2024-04-31"}, "TB-001"),
        ({"bor_close": "2025-01-04", "bor_final": "2025-01-01"}, "TB-002"),
        ({"notice_date": "2024-03-02", "aroll_published": "2024-03-01"}, "TB-002"),
        ({"source_ids": "UNKNOWN"}, "TB-004"),
        ({"bor_open": "2024-06-02", "aroll_certified": "2024-06-03"}, "TB-005"),
        ({"notice_date": "2024-02-29", "revised_fields": "notice_date"}, "TB-006"),
        ({"aroll_certified": "2026-01-01"}, "TB-007"),
    ],
)
def test_row_rules(changes, expected):
    result = check_tables((source(),), (township(**changes),), ())
    assert [item.code for item in result.findings] == [expected]


def test_both_duplicates_are_flagged_with_physical_lines():
    result = check_tables((source(),), (township(12), township(22, township="hyde park")), ())
    assert [(item.row.line, item.code) for item in result.findings] == [
        (12, "TB-003"),
        (22, "TB-003"),
    ]


def test_unofficial_source_invalidates_its_citing_row():
    invalid = source(url="https://cookcountyassessoril.gov.example.org/record")
    result = check_tables((invalid,), (township(),), ())
    assert result.error_rows == {(SOURCES_FILE, 2), (TOWNSHIP_FILE, 2)}


def test_archive_and_optional_observation_are_preserved():
    archived = source(
        archived_url="https://web.archive.org/web/20260101/https://www.cookcountyassessoril.gov/",
        notes='Alternate date.\nObservations: [{"year": 2024, "township": "Hyde Park", '
        '"field": "notice_date", "date": "2024-04-04", "basis": "actual"}]',
    )
    result = check_tables((archived,), (township(),), ())
    assert [item.code for item in result.findings] == ["TB-006"]
    assert result.observations[0].date == date(2024, 4, 4)
    assert result.observations[0].basis == "actual"


def test_county_only_observation_without_extra_column():
    alternate = source(
        notes='Publication.\nObservations: [{"year": 2024, "township": "", '
        '"field": "first_installment_mailed", "date": "2025-02-01", "basis": "actual"}]',
    )
    county = make_row(COUNTY_FILE, 2, tax_year="2024", source_ids="AS-CAL")
    dataset = check_tables((alternate,), (), (county,))
    assert not dataset.findings
    assert dataset.observations[0].field == "first_installment_mailed"


def test_observation_must_be_cited_by_the_matching_row():
    raw = source(
        notes='Alternate date.\nObservations: [{"year": 2018, "township": "Lyons", '
        '"field": "notice_date", "date": "2018-04-04", "basis": "actual"}]',
    )
    result = check_tables((raw,), (township(),), ())
    assert {item.code for item in result.findings} == {"TB-001", "TB-004"}


def test_strict_reader_tracks_physical_line_after_multiline_row(tmp_path: Path):
    from tax_bill_clock.contract import UnreadableFile, read_table

    path = tmp_path / SOURCES_FILE
    header = ",".join(HEADERS[SOURCES_FILE])
    path.write_text(header + '\nEX,Cook,Calendar,https://example.org,,2026-12-04,,"a\nb"\n"BROKEN')
    with pytest.raises(UnreadableFile, match=r"sources.csv:4:"):
        read_table(path, SOURCES_FILE)
