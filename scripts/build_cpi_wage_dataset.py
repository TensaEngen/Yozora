from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_PATH = PROCESSED_DIR / "cpi_wage_master.csv"


def national_wage_for_date(
    observation_date: pd.Timestamp,
    history: pd.DataFrame,
) -> tuple[object, object, object, object]:
    if observation_date >= pd.Timestamp("2024-07-01"):
        return 70000, 2024, pd.Timestamp("2024-07-29"), "policy_date_month_approximation"

    eligible = history[
        pd.to_datetime(history["effective_year"].astype(str) + "-01-01")
        <= observation_date
    ]
    if eligible.empty:
        return None, None, None, None

    row = eligible.sort_values("effective_year").iloc[-1]
    return (
        int(row["monthly_ngn"]),
        int(row["effective_year"]),
        pd.Timestamp(f"{int(row['effective_year'])}-01-01"),
        "effective_year_only",
    )


def build_cpi_wage_master(
    processed_dir: Path = PROCESSED_DIR,
    output_path: Path = OUTPUT_PATH,
) -> Path:
    national_2009 = pd.read_csv(
        processed_dir / "observation_national_2009_2002_onwards.csv"
    )
    national_divisions = pd.read_csv(processed_dir / "observation_national_divisions.csv")
    state_panel = pd.read_csv(processed_dir / "observation_state_panel.csv")
    wage_history = pd.read_csv(processed_dir / "minimum_wage_history.csv")
    state_wages = pd.read_csv(processed_dir / "minimum_wage_by_state.csv")

    national_2009["source_dataset"] = "observation_national_2009_2002_onwards.csv"
    national_divisions["source_dataset"] = "observation_national_divisions.csv"
    state_panel["source_dataset"] = "observation_state_panel.csv"

    combined = pd.concat(
        [national_2009, national_divisions, state_panel],
        ignore_index=True,
        sort=False,
    )
    combined["date"] = pd.to_datetime(combined["date"])
    combined["geography_level"] = combined["region_code"].map(
        lambda code: "national" if code == "NG" else "state"
    )

    dedupe_columns = [
        "region_code",
        "location_name",
        "item_code",
        "item_name",
        "measure_name",
        "base_period",
        "date",
        "value",
    ]
    combined["source_dataset"] = combined["source_dataset"].fillna("")
    combined = (
        combined.groupby(dedupe_columns, dropna=False, as_index=False)
        .agg(
            {
                "source_dataset": lambda values: ";".join(
                    sorted(set(value for value in values if value))
                ),
                "geography_level": "first",
                "indicator_name": "first",
                "unit": "first",
                "period": "first",
                "source_url": "first",
            }
        )
    )

    wage_values = combined["date"].map(
        lambda date: national_wage_for_date(date, wage_history)
    )
    combined["national_minimum_wage_monthly_ngn"] = [value[0] for value in wage_values]
    combined["national_wage_effective_year"] = [value[1] for value in wage_values]
    combined["national_wage_effective_date"] = [value[2] for value in wage_values]
    combined["national_wage_effective_period_basis"] = [value[3] for value in wage_values]

    state_aliases = {
        "Abuja": "Federal Capital Territory",
        "Nassarawa": "Nasarawa",
    }
    state_wage_lookup = state_wages.set_index("state")["monthly_ngn"].to_dict()

    def state_wage_for_row(row: pd.Series) -> object:
        if row["geography_level"] != "state":
            return None
        if row["date"] < pd.Timestamp("2024-07-01"):
            return None
        state_name = state_aliases.get(row["location_name"], row["location_name"])
        return state_wage_lookup.get(state_name)

    combined["state_minimum_wage_monthly_ngn"] = combined.apply(
        state_wage_for_row, axis=1
    )
    combined["state_wage_snapshot_year"] = combined["state_minimum_wage_monthly_ngn"].map(
        lambda value: 2024 if pd.notna(value) else None
    )
    combined["wage_verification_status"] = combined["geography_level"].map(
        lambda level: (
            "national_history_secondary_source"
            if level == "national"
            else "national_history_secondary_source; state_2024_claim_secondary_not_independently_verified"
        )
    )

    column_order = [
        "date",
        "period",
        "geography_level",
        "region_code",
        "location_name",
        "item_code",
        "item_name",
        "indicator_name",
        "measure_name",
        "base_period",
        "unit",
        "value",
        "national_minimum_wage_monthly_ngn",
        "national_wage_effective_year",
        "national_wage_effective_date",
        "national_wage_effective_period_basis",
        "state_minimum_wage_monthly_ngn",
        "state_wage_snapshot_year",
        "wage_verification_status",
        "source_dataset",
        "source_url",
    ]
    combined = combined[column_order].sort_values(
        ["geography_level", "region_code", "date", "base_period", "item_name"]
    )
    combined.to_csv(output_path, index=False)
    return output_path


if __name__ == "__main__":
    output = build_cpi_wage_master()
    print(output)
