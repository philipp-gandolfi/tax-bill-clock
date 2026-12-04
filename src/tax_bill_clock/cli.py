"""Console entry point for checking data and viewing annual measurements."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from tax_bill_clock.check import RULES, load
from tax_bill_clock.contract import HEADERS, YEARS, UnreadableFile
from tax_bill_clock.measure import measure_year
from tax_bill_clock.report import check_text, year_markdown


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tax-bill-clock", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="validate the three CSV files")
    measure = commands.add_parser("measure", help="print an annual Markdown report")
    commands.add_parser("contract", help="show the CSV headers and rule titles")
    for command in (check, measure):
        command.add_argument(
            "--data-dir", type=Path, default=Path("data"), help="directory of CSVs"
        )
    measure.add_argument("--year", type=int, required=True, metavar="2018–2026")
    args = parser.parse_args(argv)

    if args.command == "contract":
        for name, header in HEADERS.items():
            print(f"{name}\n  {','.join(header)}")
        for code, rule in RULES.items():
            print(f"{code} {rule.severity} · {rule.title}")
        return 0
    if args.command == "measure" and args.year not in YEARS:
        parser.error("--year must be between 2018 and 2026")
    try:
        dataset = load(args.data_dir)
    except UnreadableFile as error:
        print(error, file=sys.stderr)
        return 2
    if args.command == "check":
        print(check_text(dataset), end="")
    else:
        print(year_markdown(dataset, measure_year(dataset, args.year)), end="")
    return int(bool(dataset.error_rows))
