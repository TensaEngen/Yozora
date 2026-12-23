import csv
from pathlib import Path

from scripts.clean_tax_dashboard_sources import (
    naira_number,
    parse_band_cell,
)


def test_naira_number() -> None:
    assert naira_number("₦5,000.00") == 5000
    assert naira_number("NGN 2,200,000") == 2200000


def test_parse_band_cell() -> None:
    assert parse_band_cell("First NGN 800,000 at 0%") == ("band", 800000, 0)
    assert parse_band_cell("Above NGN 50,000,000 at 25%") == ("above", 50000000, 25)


def test_clean_outputs_exist_and_have_source_status(tmp_path: Path) -> None:
    processed = Path(__file__).resolve().parents[1] / "data" / "processed"
    tax_path = processed / "tax_bands.csv"
    wage_path = processed / "minimum_wage_by_state.csv"
    numbeo_path = processed / "numbeo_lagos_abuja.csv"

    assert tax_path.exists()
    assert wage_path.exists()
    assert numbeo_path.exists()

    with tax_path.open(encoding="utf-8", newline="") as handle:
        assert all(row["source_status"] for row in csv.DictReader(handle))
    with wage_path.open(encoding="utf-8", newline="") as handle:
        assert all("secondary" in row["verification_status"] for row in csv.DictReader(handle))
