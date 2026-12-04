import csv
import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker

from tax_bill_clock.check import RULES, load
from tax_bill_clock.contract import HEADERS

ROOT = Path(__file__).resolve().parents[1]


def test_rule_titles_and_fields_agree():
    contract = yaml.safe_load(
        (ROOT / "contract" / "tax-bill-clock.contract.yaml").read_text(encoding="utf-8")
    )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert {name: tuple(table["fields"]) for name, table in contract["tables"].items()} == HEADERS
    assert contract["rules"] == {
        key: {"severity": rule.severity, "title": rule.title} for key, rule in RULES.items()
    }
    for key, rule in RULES.items():
        assert f"| `{key}` | {rule.severity} | {rule.title} |" in readme


def test_published_rows_match_schema_and_checker():
    raw = (ROOT / "contract" / "tax-bill-clock.schema.json").read_text(encoding="utf-8")
    schema = json.loads(raw)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for filename, header in HEADERS.items():
        with (ROOT / "data" / filename).open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            assert tuple(reader.fieldnames) == header
            for row in reader:
                assert validator.is_valid(row), (filename, reader.line_num, row)
    assert not load(ROOT / "data").error_rows


def test_schema_rejects_impossible_date():
    path = ROOT / "contract" / "tax-bill-clock.schema.json"
    validator = Draft202012Validator(json.loads(path.read_text()), format_checker=FormatChecker())
    row = dict(
        tax_year="2024",
        clerk_rates_released="",
        first_installment_due="2025-02-29",
        second_installment_mailed="",
        second_installment_due="",
        source_ids="TEST",
    )
    assert not validator.is_valid(row)
