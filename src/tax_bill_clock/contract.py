"""The public CSV fields and the shared rules for parsing their values."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

YEARS = range(2018, 2027)
TRIADS = ("Chicago", "North", "South and West")
BASES = ("scheduled", "actual")
TOWNSHIP_DATES = (
    "notice_date",
    "last_file_date",
    "aroll_certified",
    "aroll_published",
    "bor_open",
    "bor_close",
    "bor_final",
)
COUNTY_DATES = (
    "clerk_rates_released",
    "first_installment_due",
    "second_installment_mailed",
    "second_installment_due",
)
COUNTY_OBSERVATION_FIELDS = (*COUNTY_DATES, "first_installment_mailed")
TOWNSHIP_FILE = "township-calendar.csv"
COUNTY_FILE = "countywide.csv"
SOURCES_FILE = "sources.csv"
HEADERS = {
    TOWNSHIP_FILE: (
        "assessment_year",
        "triad",
        "township",
        *TOWNSHIP_DATES,
        "basis",
        "revised_fields",
        "source_ids",
    ),
    COUNTY_FILE: ("tax_year", *COUNTY_DATES, "source_ids"),
    SOURCES_FILE: (
        "source_id",
        "publisher",
        "title",
        "url",
        "archived_url",
        "accessed",
        "page_last_updated",
        "notes",
    ),
}
OFFICIAL_DOMAINS = (
    "cookcountyassessoril.gov",
    "cookcountyassessor.com",
    "cookcountyboardofreview.com",
    "cookcountyclerkil.gov",
    "cookcountytreasurer.com",
    "cookcountyil.gov",
)
DATE_PATTERN = r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
ID_PATTERN = r"[A-Z0-9]+(?:-[A-Z0-9]+)*"
OBSERVATION_MARKER = "\nObservations: "
FIELDS_IN_ORDER = (
    ("notice_date", "last_file_date", "aroll_certified", "aroll_published"),
    ("bor_open", "bor_close", "bor_final"),
    ("notice_date", "bor_final"),
)


@dataclass(frozen=True)
class Row:
    file: str
    line: int
    values: dict[str, str]
    columns: int

    def __getitem__(self, field: str) -> str:
        return self.values[field]

    @property
    def location(self) -> tuple[str, int]:
        return self.file, self.line

    @property
    def year(self) -> int | None:
        raw = self.values.get("assessment_year", self.values.get("tax_year", ""))
        if re.fullmatch(r"[0-9]{4}", raw) and int(raw) in YEARS:
            return int(raw)
        return None

    def date(self, field: str) -> date | None:
        value = self[field]
        return parse_date(value) if value else None

    @property
    def sources(self) -> tuple[str, ...]:
        return tuple(self["source_ids"].split(";")) if self["source_ids"] else ()


class UnreadableFile(ValueError):
    """The file cannot be interpreted as this CSV table."""


def parse_date(value: str) -> date:
    if not re.fullmatch(DATE_PATTERN, value):
        raise ValueError("expected a date in YYYY-MM-DD form")
    return date.fromisoformat(value)


def read_table(path: Path, filename: str) -> tuple[Row, ...]:
    header = HEADERS[filename]
    start = 1
    rows: list[Row] = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if tuple(next(reader, [])) != header:
                raise UnreadableFile(f"{path}:1: expected header {','.join(header)}")
            while True:
                start = reader.line_num + 1
                values = next(reader, None)
                if values is None:
                    break
                by_field = dict(zip(header, values, strict=False))
                rows.append(Row(filename, start, dict.fromkeys(header, "") | by_field, len(values)))
    except (OSError, UnicodeError, csv.Error) as error:
        raise UnreadableFile(f"{path}:{start}: {error}") from error
    return tuple(rows)
