"""Row checks keep the CSV filename and the physical line of every finding."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from tax_bill_clock.contract import (
    BASES,
    COUNTY_DATES,
    COUNTY_FILE,
    COUNTY_OBSERVATION_FIELDS,
    FIELDS_IN_ORDER,
    HEADERS,
    ID_PATTERN,
    OBSERVATION_MARKER,
    OFFICIAL_DOMAINS,
    SOURCES_FILE,
    TOWNSHIP_DATES,
    TOWNSHIP_FILE,
    TRIADS,
    YEARS,
    Row,
    parse_date,
    read_table,
)


@dataclass(frozen=True)
class Rule:
    severity: str
    title: str


RULES = {
    "TB-001": Rule("error", "A required value is missing or a value cannot be read"),
    "TB-002": Rule("error", "Dates run backward within a required sequence"),
    "TB-003": Rule("error", "A record key appears more than once"),
    "TB-004": Rule("error", "A source ID is unknown or its source row has an error"),
    "TB-005": Rule("warning", "Board of Review appeals open before Assessor certification"),
    "TB-006": Rule("warning", "A date is marked REVISED or supported only by an archive"),
    "TB-007": Rule("info", "A date falls outside the year before through the year after"),
}


@dataclass(frozen=True)
class Finding:
    row: Row
    code: str
    field: str
    message: str

    @property
    def severity(self) -> str:
        return RULES[self.code].severity


@dataclass(frozen=True)
class Observation:
    year: int
    township: str
    field: str
    date: date
    basis: str
    source_id: str


@dataclass(frozen=True)
class Dataset:
    sources: tuple[Row, ...]
    townships: tuple[Row, ...]
    county: tuple[Row, ...]
    observations: tuple[Observation, ...]
    findings: tuple[Finding, ...]

    @property
    def error_rows(self) -> set[tuple[str, int]]:
        return {item.row.location for item in self.findings if item.severity == "error"}


def load(data_dir: Path) -> Dataset:
    return check_tables(
        read_table(data_dir / SOURCES_FILE, SOURCES_FILE),
        read_table(data_dir / TOWNSHIP_FILE, TOWNSHIP_FILE),
        read_table(data_dir / COUNTY_FILE, COUNTY_FILE),
    )


def duplicates(rows: tuple[Row, ...], fields: tuple[str, ...]) -> list[Finding]:
    def key(row: Row) -> tuple[str, ...]:
        return tuple(" ".join(row[field].split()).casefold() for field in fields)

    counts = Counter(map(key, rows))
    return [
        Finding(row, "TB-003", ", ".join(fields), "duplicate key in this file")
        for row in rows
        if all(key(row)) and counts[key(row)] > 1
    ]


def official_url(raw: str, domains: tuple[str, ...]) -> bool:
    try:
        value = urlsplit(raw)
        host = value.hostname or ""
        return (
            value.scheme == "https"
            and not (value.username or value.password or value.port or re.search(r"\s", raw))
            and any(host == domain or host.endswith("." + domain) for domain in domains)
        )
    except ValueError:
        return False


def check_dates(row: Row, fields: tuple[str, ...], findings: list[Finding]) -> dict[str, date]:
    dates = {}
    for field in fields:
        try:
            value = row.date(field)
        except ValueError:
            findings.append(Finding(row, "TB-001", field, "expected a valid ISO calendar date"))
            continue
        if value is not None:
            dates[field] = value
            if row.year is not None and abs(value.year - row.year) > 1:
                findings.append(Finding(row, "TB-007", field, value.isoformat()))
    return dates


def read_observations(row: Row) -> list[Observation]:
    if OBSERVATION_MARKER not in row["notes"]:
        return []
    values = json.loads(row["notes"].partition(OBSERVATION_MARKER)[2])
    if not isinstance(values, list) or not values:
        raise ValueError("observations must be a nonempty JSON array")
    result = []
    for item in values:
        if not isinstance(item, dict) or item.keys() != {
            "year",
            "township",
            "field",
            "date",
            "basis",
        }:
            raise ValueError("each observation needs year, township, field, date and basis")
        year, name, field, raw_date, basis = (
            item["year"],
            item["township"],
            item["field"],
            item["date"],
            item["basis"],
        )
        if (
            type(year) is not int
            or year not in YEARS
            or not isinstance(name, str)
            or name != name.strip()
            or field not in (TOWNSHIP_DATES if name else COUNTY_OBSERVATION_FIELDS)
            or not isinstance(raw_date, str)
            or basis not in BASES
        ):
            raise ValueError("invalid observation value")
        result.append(Observation(year, name, field, parse_date(raw_date), basis, row["source_id"]))
    if len(result) != len(set(result)):
        raise ValueError("duplicate observation")
    return result


def check_source(row: Row, findings: list[Finding]) -> list[Observation]:
    for field in ("source_id", "publisher", "title", "url", "accessed"):
        if not row[field].strip():
            findings.append(Finding(row, "TB-001", field, "required value"))
    if row["source_id"] and not re.fullmatch(ID_PATTERN, row["source_id"]):
        findings.append(Finding(row, "TB-001", "source_id", "invalid source ID"))
    if row["url"] and not official_url(row["url"], OFFICIAL_DOMAINS):
        findings.append(Finding(row, "TB-001", "url", "expected an official HTTPS URL"))
    if row["archived_url"] and not official_url(row["archived_url"], ("web.archive.org",)):
        findings.append(Finding(row, "TB-001", "archived_url", "expected a Wayback HTTPS URL"))
    check_dates(row, ("accessed", "page_last_updated"), findings)
    try:
        return read_observations(row)
    except ValueError as error:
        findings.append(Finding(row, "TB-001", "notes", str(error)))
        return []


def check_record(row: Row, known: dict[str, Row], findings: list[Finding]) -> None:
    township = row.file == TOWNSHIP_FILE
    year_field = "assessment_year" if township else "tax_year"
    date_fields = TOWNSHIP_DATES if township else COUNTY_DATES
    if row.year is None:
        findings.append(Finding(row, "TB-001", year_field, "expected a year from 2018 to 2026"))
    if (
        not row.sources
        or any(not re.fullmatch(ID_PATTERN, item) for item in row.sources)
        or len(set(row.sources)) != len(row.sources)
    ):
        findings.append(Finding(row, "TB-001", "source_ids", "expected distinct source IDs"))
    else:
        for item in row.sources:
            if item not in known:
                findings.append(Finding(row, "TB-004", "source_ids", item))
        archived = [item for item in row.sources if item in known and known[item]["archived_url"]]
        if archived:
            findings.append(Finding(row, "TB-006", "source_ids", "archive: " + ", ".join(archived)))
    dates = check_dates(row, date_fields, findings)
    sequences: tuple[tuple[str, ...], ...]
    if township:
        if not row["township"].strip() or row["township"] != " ".join(row["township"].split()):
            findings.append(Finding(row, "TB-001", "township", "expected a township name"))
        if row["triad"] not in ("", *TRIADS):
            findings.append(Finding(row, "TB-001", "triad", "unknown geographic triad"))
        if row["basis"] not in BASES:
            findings.append(Finding(row, "TB-001", "basis", "expected scheduled or actual"))
        if row["revised_fields"]:
            fields = row["revised_fields"].split(";")
            if any(field not in dates for field in fields) or len(set(fields)) != len(fields):
                findings.append(
                    Finding(row, "TB-001", "revised_fields", "invalid dated field list")
                )
            else:
                findings.append(Finding(row, "TB-006", "revised_fields", row["revised_fields"]))
        if (
            "bor_open" in dates
            and "aroll_certified" in dates
            and dates["bor_open"] < dates["aroll_certified"]
        ):
            findings.append(Finding(row, "TB-005", "bor_open", "before aroll_certified"))
        sequences = FIELDS_IN_ORDER
    else:
        sequences = (
            ("first_installment_due", "second_installment_due"),
            ("second_installment_mailed", "second_installment_due"),
        )
    for sequence in sequences:
        present = [field for field in sequence if field in dates]
        for earlier, later in zip(present, present[1:], strict=False):
            if dates[earlier] > dates[later]:
                findings.append(
                    Finding(
                        row,
                        "TB-002",
                        later,
                        f"{dates[later]} precedes {earlier} ({dates[earlier]})",
                    )
                )


def check_tables(
    sources: tuple[Row, ...], townships: tuple[Row, ...], county: tuple[Row, ...]
) -> Dataset:
    findings = [
        Finding(row, "TB-001", "columns", f"expected {len(HEADERS[row.file])}, got {row.columns}")
        for row in (*sources, *townships, *county)
        if row.columns != len(HEADERS[row.file])
    ]
    findings.extend(duplicates(sources, ("source_id",)))
    findings.extend(duplicates(townships, ("assessment_year", "township")))
    findings.extend(duplicates(county, ("tax_year",)))
    keys = {
        (row.year, row["township"] if row.file == TOWNSHIP_FILE else "", item)
        for row in (*townships, *county)
        for item in row.sources
    }
    by_source = {row["source_id"]: check_source(row, findings) for row in sources}
    for row in sources:
        for item in by_source[row["source_id"]]:
            if (item.year, item.township, item.source_id) not in keys:
                findings.append(Finding(row, "TB-001", "notes", "observation has no citing row"))
            if abs(item.date.year - item.year) > 1:
                findings.append(Finding(row, "TB-007", item.field, item.date.isoformat()))
    invalid = {finding.row.location for finding in findings if finding.severity == "error"}
    known = {row["source_id"]: row for row in sources if row.location not in invalid}
    for row in (*townships, *county):
        check_record(row, known, findings)
    observed = tuple(item for source in known for item in by_source[source])
    order = {file: index for index, file in enumerate(HEADERS)}
    findings.sort(key=lambda item: (order[item.row.file], item.row.line, item.code))
    return Dataset(sources, townships, county, observed, tuple(findings))
