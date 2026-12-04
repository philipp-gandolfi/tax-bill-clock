from pathlib import Path

from tax_bill_clock.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_check_and_measure_entry_points(capsys):
    data_dir = str(ROOT / "data")
    assert main(["check", "--data-dir", data_dir]) == 0
    assert "PASS:" in capsys.readouterr().out
    assert main(["measure", "--data-dir", data_dir, "--year", "2025"]) == 0
    assert "second_installment_mailed" in capsys.readouterr().out


def test_unreadable_file_returns_two(tmp_path, capsys):
    assert main(["check", "--data-dir", str(tmp_path)]) == 2
    assert "sources.csv:1" in capsys.readouterr().err


def test_readable_file_with_bad_row_returns_one(tmp_path, capsys):
    for file in (ROOT / "data").glob("*.csv"):
        (tmp_path / file.name).write_bytes(file.read_bytes())
    with (tmp_path / "township-calendar.csv").open("a", encoding="utf-8") as stream:
        stream.write("2024,Chicago,Sample Township\n")
    assert main(["check", "--data-dir", str(tmp_path)]) == 1
    assert "TB-001 error" in capsys.readouterr().out
