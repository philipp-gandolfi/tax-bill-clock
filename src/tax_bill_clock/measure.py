"""Measure differences between named calendar dates, keeping each endpoint's basis."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import median

from tax_bill_clock.check import Dataset
from tax_bill_clock.contract import Row

COUNTY_TOWNSHIPS = 38


@dataclass(frozen=True)
class Stretch:
    name: str
    start: str
    end: str

    @property
    def label(self) -> str:
        return f"{self.start} → {self.end}"


TOWNSHIP_STRETCHES = (
    Stretch("appeal_window", "notice_date", "last_file_date"),
    Stretch("assessor_close", "last_file_date", "aroll_certified"),
    Stretch("publication", "aroll_certified", "aroll_published"),
    Stretch("bor_window", "bor_open", "bor_close"),
    Stretch("bor_decision", "bor_close", "bor_final"),
    Stretch("township_total", "notice_date", "bor_final"),
)
COUNTY_TAIL = Stretch("county_tail", "latest bor_final", "second_installment_mailed")


@dataclass(frozen=True)
class Span:
    stretch: Stretch
    township: str
    line: int | None
    start: date | None
    end: date | None
    start_basis: str
    end_basis: str
    sources: tuple[str, ...]
    reason: str = ""

    @property
    def basis(self) -> str:
        return f"{self.start_basis} → {self.end_basis}"

    @property
    def days(self) -> int | None:
        if self.reason or self.start is None or self.end is None:
            return None
        return (self.end - self.start).days


@dataclass(frozen=True)
class Summary:
    stretch: Stretch
    basis: str
    samples: int
    missing: int
    midpoint: float | None
    minimum: int | None
    maximum: int | None


@dataclass(frozen=True)
class Year:
    year: int
    rows: tuple[Row, ...]
    county: Row | None
    spans: tuple[Span, ...]
    latest_date: date | None
    latest_townships: tuple[str, ...]
    final_count: int

    @property
    def reports(self) -> tuple[Summary, ...]:
        result = []
        for stretch in (*TOWNSHIP_STRETCHES, COUNTY_TAIL):
            spans = [span for span in self.spans if span.stretch == stretch]
            measured = [span for span in spans if span.days is not None]
            incomplete = len(spans) - len(measured)
            for basis in sorted({span.basis for span in measured}) or ["—"]:
                values = [
                    value
                    for span in measured
                    if span.basis == basis and (value := span.days) is not None
                ]
                result.append(
                    Summary(
                        stretch,
                        basis,
                        len(values),
                        incomplete,
                        median(values) if values else None,
                        min(values, default=None),
                        max(values, default=None),
                    )
                )
        return tuple(result)


def county_basis(field: str) -> str:
    return "scheduled" if field.endswith("_due") else "actual"


def township_span(
    row: Row,
    stretch: Stretch,
    errors: tuple[str, ...],
    confirmed: set[tuple[str, str, date]],
) -> Span:
    start, end = (None, None) if errors else (row.date(stretch.start), row.date(stretch.end))
    reason = f"excluded by {', '.join(errors)}" if errors else ""
    if not errors:
        missing = [
            field for field, value in ((stretch.start, start), (stretch.end, end)) if value is None
        ]
        if missing:
            reason = f"no verified date for {', '.join(missing)}"

    def basis(field: str, value: date | None) -> str:
        explicitly_dated = value is not None and (row["township"], field, value) in confirmed
        return "actual" if field == "bor_final" or explicitly_dated else row["basis"]

    return Span(
        stretch,
        row["township"],
        row.line,
        start,
        end,
        basis(stretch.start, start),
        basis(stretch.end, end),
        row.sources,
        reason,
    )


def measure_year(dataset: Dataset, year: int) -> Year:
    rows = tuple(
        sorted(
            (row for row in dataset.townships if row.year == year),
            key=lambda row: row["township"],
        )
    )
    error_codes: dict[tuple[str, int], set[str]] = {}
    for item in dataset.findings:
        if item.severity == "error":
            error_codes.setdefault(item.row.location, set()).add(item.code)
    confirmed = {
        (item.township, item.field, item.date)
        for item in dataset.observations
        if item.year == year and item.basis == "actual" and item.township
    }
    spans = [
        township_span(row, stretch, tuple(sorted(error_codes.get(row.location, ()))), confirmed)
        for row in rows
        for stretch in TOWNSHIP_STRETCHES
    ]
    finals = [
        (value, row)
        for row in rows
        if row.location not in error_codes and (value := row.date("bor_final")) is not None
    ]
    latest = max((value for value, _ in finals), default=None)
    latest_rows = [row for value, row in finals if value == latest]
    latest_names = tuple(row["township"] for row in latest_rows)

    county = next(
        (row for row in dataset.county if row.year == year and row.location not in error_codes),
        None,
    )
    mailed = county.date("second_installment_mailed") if county else None
    reasons = []
    if len(finals) != COUNTY_TOWNSHIPS:
        reasons.append(f"{len(finals)} of {COUNTY_TOWNSHIPS} Board transmittal dates verified")
    if mailed is None:
        reasons.append("no verified second_installment_mailed")
    if latest is not None and mailed is not None and mailed < latest:
        reasons.append("mailing date precedes the latest observed Board transmittal")
    sources = tuple(
        dict.fromkeys(
            [source for row in latest_rows for source in row.sources]
            + (list(county.sources) if county else [])
        )
    )
    spans.append(
        Span(
            COUNTY_TAIL,
            "Countywide",
            county.line if county else None,
            latest,
            mailed,
            "actual",
            "actual",
            sources,
            "; ".join(reasons),
        )
    )
    return Year(year, rows, county, tuple(spans), latest, latest_names, len(finals))
