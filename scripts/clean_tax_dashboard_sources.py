from __future__ import annotations

import csv
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, cast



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


def monthly_averages_by_item(observations: "pd.DataFrame") -> "pd.DataFrame":
    """Average observations for each item/month/region/measure/base combination."""
    import pandas as pd

    frame = observations.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame = frame.dropna(subset=["date", "value"])
    frame["month"] = frame["date"].dt.to_period("M").dt.to_timestamp()

    metadata_columns = [
        "region_code",
        "location_name",
        "item_code",
        "item_name",
        "indicator_name",
        "measure_name",
        "base_period",
        "unit",
    ]
    available_metadata = [column for column in metadata_columns if column in frame.columns]
    group_columns = available_metadata + ["month"]

    return (
        frame.groupby(group_columns, dropna=False, as_index=False)
        .agg(monthly_average=("value", "mean"), observation_count=("value", "size"))
        .sort_values(group_columns)
    )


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


def clean_macro_and_sdg(output_dir: Path) -> tuple[Path, ...]:
    try:
        import pandas as pd
    except Exception as exc:
        raise ImportError(
            "pandas is required to clean macro, SDG, and observation data "
            f"(Python: {sys.executable}; import error: {exc})"
        ) from exc
    import openpyxl
    
    # 1. Macro Nigeria
    macro_df = pd.read_excel(r'c:\Users\HomePC\Downloads\MACRO_Nigeria.xls', sheet_name='NGA', header=7)
    macro_rows = []
    years = [2020, 2001, 2002, 2005, 2021, 2022, '2023', '2024', '2025 (e)', '2026 (p)']
    year_cols = [11, 12, 13, 14, 15, 16, 17, 18, 19, 20]
    for idx, row in macro_df.iterrows():
        code = row.iloc[0]
        indicator = row.iloc[6]
        unit = row.iloc[7]
        if pd.isna(code) or not isinstance(code, str) or '.' not in code:
            continue
        for yr, col_idx in zip(years, year_cols):
            val = row.iloc[col_idx]
            if pd.isna(val) or val == '...':
                continue
            macro_rows.append({
                "indicator_code": code.strip(),
                "indicator_name": str(indicator).strip(),
                "unit": str(unit).strip(),
                "year": str(yr).replace(' (e)', '').replace(' (p)', '').strip(),
                "value": val,
                "source_url": "MACRO_Nigeria.xls",
            })
    macro_path = output_dir / "macro_indicators.csv"
    write_csv(macro_path, ["indicator_code", "indicator_name", "unit", "year", "value", "source_url"], macro_rows)

    # 2. SDG files
    sdg_rows = []
    for sheet_name in ['SDG1_NGA', 'SDG2_NGA']:
        sdg_df = pd.read_excel(r'c:\Users\HomePC\Downloads\SDG_Nigeria.xls', sheet_name=sheet_name, header=8)
        for idx, row in sdg_df.iterrows():
            code = row.iloc[0]
            desc = row.iloc[3]
            if pd.isna(code) or not isinstance(code, str) or '.' not in code:
                continue
            # columns 5, 6, 7 correspond to 2005, 2010, 2025 (or similar period estimates)
            for yr_label, col_idx in zip(['2005', '2010', '2025'], [5, 6, 7]):
                val = row.iloc[col_idx]
                if pd.isna(val) or val == '...':
                    continue
                sdg_rows.append({
                    "goal_sheet": sheet_name,
                    "indicator_code": code.strip(),
                    "indicator_description": str(desc).strip(),
                    "period": yr_label,
                    "value": val,
                    "source_url": "SDG_Nigeria.xls",
                })
    sdg_path = output_dir / "sdg_indicators.csv"
    write_csv(sdg_path, ["goal_sheet", "indicator_code", "indicator_description", "period", "value", "source_url"], sdg_rows)

    # 3. Observation Data (Fixed XML)
    import zipfile, re
    obs_path_in = r'c:\Users\HomePC\Downloads\ObservationData_ftrsnjb.xlsx'
    with zipfile.ZipFile(obs_path_in, 'r') as z:
        content = z.read('xl/styles.xml').decode('utf-8')
    content_fixed = content.replace('rgb="#FFFFFF"', 'rgb="FFFFFF"').replace('rgb=""', 'rgb="FFFFFF"')
    fixed_xlsx = PROJECT_ROOT / "data" / "raw" / "fixed_obs.xlsx"
    with zipfile.ZipFile(obs_path_in, 'r') as zin:
        with zipfile.ZipFile(fixed_xlsx, 'w') as zout:
            for item in zin.infolist():
                buf = zin.read(item.filename)
                if item.filename == 'xl/styles.xml':
                    buf = content_fixed.encode('utf-8')
                zout.writestr(item, buf)

    workbook = pd.read_excel(fixed_xlsx, header=None)
    fixed_xlsx.unlink(missing_ok=True)

    def clean_text(value: object) -> str:
        return re.sub(r"\s+", " ", "" if pd.isna(value) else str(value)).strip()

    def normalize_measure(value: object) -> str:
        return clean_text(value).replace(" 2024 ", " 2024 ")

    # Build one metadata lookup before reshaping/pivoting the observations.
    lookup_rows = []
    for col in range(1, workbook.shape[1]):
        region_code = clean_text(workbook.iloc[2, col])
        location_name = clean_text(workbook.iloc[1, col])
        item_code = clean_text(workbook.iloc[3, col])
        item_name = clean_text(workbook.iloc[4, col])
        indicator_code = clean_text(workbook.iloc[6, col])
        indicator_name = clean_text(workbook.iloc[7, col])
        measure_code = clean_text(workbook.iloc[8, col])
        measure_name = normalize_measure(workbook.iloc[9, col])
        if not region_code or not item_code or not measure_name:
            continue
        lookup_rows.append({
            "region_code": region_code,
            "location_name": location_name,
            "item_code": item_code,
            "item_name": item_name,
            "indicator_code": indicator_code,
            "indicator_name": indicator_name,
            "measure_code": measure_code,
            "measure_name": measure_name,
            "unit": clean_text(workbook.iloc[13, col]),
        })
    lookup = pd.DataFrame(lookup_rows).drop_duplicates()
    lookup_path = output_dir / "observation_metadata_lookup.csv"
    lookup.to_csv(lookup_path, index=False)

    obs_rows = []
    for col in range(1, workbook.shape[1]):
        region_code = clean_text(workbook.iloc[2, col])
        item_code = clean_text(workbook.iloc[3, col])
        item_name = clean_text(workbook.iloc[4, col])
        indicator_name = clean_text(workbook.iloc[7, col])
        measure_name = normalize_measure(workbook.iloc[9, col])
        unit = clean_text(workbook.iloc[13, col])
        location_name = clean_text(workbook.iloc[1, col])
        if not region_code or not item_code or not measure_name:
            continue
        for row in range(14, workbook.shape[0]):
            period = clean_text(workbook.iloc[row, 0])
            value = workbook.iloc[row, col]
            if not period or pd.isna(value):
                continue
            obs_rows.append({
                "region_code": region_code,
                "location_name": location_name,
                "item_code": item_code,
                "item_name": item_name,
                "indicator_name": indicator_name,
                "measure_name": measure_name,
                "unit": unit,
                "period": period,
                "value": value,
                "source_url": "ObservationData_ftrsnjb.xlsx",
            })

    observations = pd.DataFrame(obs_rows)
    observations["date"] = pd.to_datetime(
        observations["period"].str.replace(r"M", "-", regex=False), format="mixed"
    )
    observations["base_period"] = "not applicable"
    observations.loc[observations["measure_name"].str.contains("1985", na=False), "base_period"] = "September 1985"
    observations.loc[observations["measure_name"].str.contains("2003", na=False), "base_period"] = "May 2003"
    observations.loc[observations["measure_name"].str.contains("2009", na=False), "base_period"] = "Nov 2009"
    observations.loc[observations["measure_name"].str.contains("2024", na=False), "base_period"] = "2024"

    national_item_codes = {
        "KN.I5", "KN.I8", "KN.I9", "KN.I11", "KN.I12", "KN.I15",
        "411", "441", "451", "452", "453", "454",
    }
    national = observations[
        (observations["region_code"] == "NG")
        & observations["item_code"].isin(national_item_codes)
        & observations["measure_name"].str.startswith("Index,", na=False)
    ].copy()
    national["panel"] = "national_divisions"

    # State All Items/Food observations are kept separate from national divisions.
    state = observations[
        observations["region_code"].str.startswith("NG-", na=False)
        & observations["item_code"].isin({"KN.I1", "KN.I5"})
        & observations["measure_name"].str.startswith("Index,", na=False)
    ].copy()
    state["panel"] = "state_all_items_food"
    state["rebasing_note"] = "Pre- and post-rebasing index levels should not be mixed; 2024 = 100 uses 2023 weights."

    national_path = output_dir / "observation_national_divisions.csv"
    state_path = output_dir / "observation_state_panel.csv"
    national.sort_values(["measure_name", "date", "item_name"]).to_csv(national_path, index=False)
    state.sort_values(["measure_name", "date", "region_code", "item_name"]).to_csv(state_path, index=False)

    national_2009 = observations[
        (observations["region_code"] == "NG")
        & (observations["measure_name"] == "Index, Nov 2009 = 100")
        & (observations["date"] >= pd.Timestamp("2002-01-01"))
    ].copy()
    national_2009_path = output_dir / "observation_national_2009_2002_onwards.csv"
    national_2009.sort_values(["date", "item_name"]).to_csv(national_2009_path, index=False)

    national_monthly_path = output_dir / "observation_national_monthly_averages.csv"
    state_monthly_path = output_dir / "observation_state_monthly_averages.csv"
    national_2009_monthly_path = output_dir / "observation_national_2009_monthly_averages.csv"
    monthly_averages_by_item(national).to_csv(national_monthly_path, index=False)
    monthly_averages_by_item(state).to_csv(state_monthly_path, index=False)
    monthly_averages_by_item(national_2009).to_csv(national_2009_monthly_path, index=False)

    return (
        macro_path,
        sdg_path,
        national_path,
        state_path,
        lookup_path,
        national_2009_path,
        national_monthly_path,
        state_monthly_path,
        national_2009_monthly_path,
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(clean_numbeo(RAW_DIR, OUTPUT_DIR))
    print(*clean_minimum_wage(RAW_DIR, OUTPUT_DIR), sep="\n")
    print(clean_tax_bands(RAW_DIR, OUTPUT_DIR))
    (
        macro_path,
        sdg_path,
        national_path,
        state_path,
        lookup_path,
        national_2009_path,
        national_monthly_path,
        state_monthly_path,
        national_2009_monthly_path,
    ) = clean_macro_and_sdg(OUTPUT_DIR)
    print(macro_path)
    print(sdg_path)
    print(national_path)
    print(state_path)
    print(lookup_path)
    print(national_2009_path)
    print(national_monthly_path)
    print(state_monthly_path)
    print(national_2009_monthly_path)


if __name__ == "__main__":
    main()
