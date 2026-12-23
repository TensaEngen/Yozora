from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw" / "tax_dashboard"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

NUMBEO_URL = (
    "https://www.numbeo.com/cost-of-living/compare_cities.jsp"
    "?country1=Nigeria&city1=Lagos&country2=Nigeria&city2=Abuja"
)
POLICY_URL = "https://policy.ng/policies/4"
MINIMUM_URL = "https://currentaffairs.com.ng/minimum-wage"
PWC_URL = "https://taxsummaries.pwc.com/nigeria/individual/significant-developments"


def naira_number(value: str) -> int | float | None:
    cleaned = value.replace(",", "").replace("₦", "").replace("NGN", "").strip()
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    number = float(match.group())
    return int(number) if number.is_integer() else number


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def clean_numbeo(raw_dir: Path, output_dir: Path) -> Path:
    path = raw_dir / "numbeo.html"
    soup = BeautifulSoup(path.read_text(encoding="utf-8-sig"), "html.parser")
    table = soup.find_all("table")[2]
    category = ""
    rows: list[dict[str, object]] = []
    updated = ""
    date_match = re.search(r"\b\d{1,2} [A-Za-z]+ 20\d{2}\b", soup.get_text(" ", strip=True))
    if date_match:
        updated = date_match.group()

    for tr in table.find_all("tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
        if len(cells) >= 3 and "Lagos Edit" in cells[1] and "Abuja Edit" in cells[2]:
            category = cells[0].strip()
            continue
        if len(cells) < 4:
            continue
        item, lagos_text, abuja_text, difference = (cells[i] for i in range(4))
        lagos = naira_number(lagos_text)
        abuja = naira_number(abuja_text)
        if lagos is None or abuja is None:
            continue
        rows.append({
            "category": category,
            "item": item,
            "lagos_ngn": lagos,
            "abuja_ngn": abuja,
            "difference_text": difference,
            "observed_label": updated,
            "source_url": NUMBEO_URL,
        })

    output = output_dir / "numbeo_lagos_abuja.csv"
    write_csv(
        output,
        ["category", "item", "lagos_ngn", "abuja_ngn", "difference_text", "observed_label", "source_url"],
        rows,
    )
    return output


def clean_minimum_wage(raw_dir: Path, output_dir: Path) -> tuple[Path, Path, Path]:
    soup = BeautifulSoup(
        (raw_dir / "minimum.html").read_text(encoding="utf-8-sig"),
        "html.parser",
    )
    tables = soup.find_all("table")
    history_rows: list[dict[str, object]] = []
    if tables:
        for tr in tables[0].find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
            if len(cells) < 6:
                continue
            year = cells[0].replace("Current", "").strip()
            year_match = re.search(r"\d{4}", year)
            monthly = naira_number(cells[1])
            history_rows.append({
                "effective_year": int(year_match.group()) if year_match else None,
                "monthly_ngn": monthly,
                "annual_ngn": naira_number(cells[2]),
                "percent_change": cells[3],
                "president": cells[4],
                "law_or_decree": cells[5],
                "source_url": MINIMUM_URL,
                "verification_status": "secondary_source",
            })

    state_rows: list[dict[str, object]] = []
    if len(tables) > 1:
        for tr in tables[1].find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
            if len(cells) < 4:
                continue
            state_rows.append({
                "state": cells[0].replace(" State", "").replace("FCT Abuja", "Federal Capital Territory"),
                "monthly_ngn": naira_number(cells[1]),
                "annual_ngn": naira_number(cells[2]),
                "page_status": cells[3],
                "effective_year": 2024,
                "source_url": MINIMUM_URL,
                "verification_status": "secondary_claim_not_independent_compliance_verification",
            })

    policy_soup = BeautifulSoup(
        (raw_dir / "policy.html").read_text(encoding="utf-8-sig"),
        "html.parser",
    )
    policy_text = policy_soup.get_text(" ", strip=True)
    policy_rows = [{
        "policy_date": "2024-07-29",
        "monthly_ngn": 70000,
        "previous_monthly_ngn": 30000,
        "review_cycle_years": 3,
        "description": "National Minimum Wage Amendment Act 2024",
        "source_url": POLICY_URL,
        "verification_status": "secondary_policy_registry",
    }]
    if "70,000" not in policy_text:
        policy_rows[0]["verification_status"] += "_value_not_found_in_snapshot"

    history_path = output_dir / "minimum_wage_history.csv"
    state_path = output_dir / "minimum_wage_by_state.csv"
    policy_path = output_dir / "minimum_wage_policy.csv"
    write_csv(
        history_path,
        ["effective_year", "monthly_ngn", "annual_ngn", "percent_change", "president", "law_or_decree", "source_url", "verification_status"],
        history_rows,
    )
    write_csv(
        state_path,
        ["state", "monthly_ngn", "annual_ngn", "page_status", "effective_year", "source_url", "verification_status"],
        state_rows,
    )
    write_csv(
        policy_path,
        ["policy_date", "monthly_ngn", "previous_monthly_ngn", "review_cycle_years", "description", "source_url", "verification_status"],
        policy_rows,
    )
    return history_path, state_path, policy_path


def amount_in_ngn(text: str) -> int | None:
    match = re.search(r"(?:NGN\s*)?([0-9][0-9,]*(?:\.[0-9]+)?)", text)
    if not match:
        return None
    number = match.group(1).replace(",", "")
    value = float(number)
    return int(value) if value.is_integer() else None


def parse_band_cell(text: str) -> tuple[str, int, float] | None:
    amount_match = re.search(
        r"(?:NGN\s*)?([0-9][0-9,]*(?:\.[0-9]+)?)",
        text,
    )
    rate_match = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    if not amount_match or not rate_match:
        return None
    amount = int(float(amount_match.group(1).replace(",", "")))
    rate = float(rate_match.group(1))
    kind = "above" if text.lower().startswith("above") else "band"
    return kind, amount, rate


def clean_tax_bands(raw_dir: Path, output_dir: Path) -> Path:
    soup = BeautifulSoup(
        (raw_dir / "pwc.html").read_text(encoding="utf-8-sig"),
        "html.parser",
    )
    band_table = soup.find_all("table")[0]
    rows = band_table.find_all("tr")
    bands: list[dict[str, object]] = []
    for regime_index, (regime, column) in enumerate((("PITA", 0), ("NTA", 1))):
        cumulative = 0
        for tr in rows[1:]:
            cells = tr.find_all(["th", "td"])
            if column >= len(cells):
                continue
            parsed = parse_band_cell(cells[column].get_text(" ", strip=True))
            if not parsed:
                continue
            kind, amount, rate = parsed
            if kind == "above":
                lower = cumulative
                upper = None
            else:
                lower = cumulative
                upper = cumulative + amount
                cumulative = upper
            bands.append({
                "regime": regime,
                "lower_ngn": lower,
                "upper_ngn": upper if upper is not None else "",
                "rate_percent": rate,
                "source_label": cells[column].get_text(" ", strip=True),
                "effective_date": "2026-01-01" if regime == "NTA" else "",
                "source_url": PWC_URL,
                "source_status": "secondary_summary",
            })

    output = output_dir / "tax_bands.csv"
    write_csv(
        output,
        ["regime", "lower_ngn", "upper_ngn", "rate_percent", "source_label", "effective_date", "source_url", "source_status"],
        bands,
    )
    return output


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(clean_numbeo(RAW_DIR, OUTPUT_DIR))
    print(*clean_minimum_wage(RAW_DIR, OUTPUT_DIR), sep="\n")
    print(clean_tax_bands(RAW_DIR, OUTPUT_DIR))


if __name__ == "__main__":
    main()
