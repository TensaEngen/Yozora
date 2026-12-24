# Tax, Minimum Wage and Cost-of-Living Dashboard - Data Notes

## Sources

Raw HTML snapshots are preserved under `data/raw/tax_dashboard/`:

- Numbeo Lagos/Abuja cost-of-living comparison
- Policy.ng National Minimum Wage Amendment Act 2024 page
- Current Affairs minimum-wage page
- PwC Nigeria individual significant developments page

The snapshot URLs are recorded in cleaned CSVs where applicable.

## Cleaning cautions

- Numbeo values are crowdsourced snapshots, not an official CPI or household
  budget survey. The page's displayed update date is retained as an observed
  label, not treated as a publication/revision date.
- The minimum-wage state table on the secondary Current Affairs page is not
  independent evidence of state compliance or implementation. It is retained
  with `verification_status=secondary_claim_not_independent_compliance_verification`.
- Policy.ng is also a secondary policy registry and links to an implementation
  circular. Its `70,000` and `2024-07-29` values should be cross-checked against
  the gazette/Act before legal or payroll use.
- PwC is a secondary tax summary. Effective dates and brackets should be
  cross-checked against the Nigeria Tax Act and official guidance before use in
  calculations or payroll.
- PITA bands shown by the source are retained as the current PITA comparison.
  NTA bands are retained with 2026-01-01 effective-date labeling as reported
  by the page.

## Outputs

`scripts/clean_tax_dashboard_sources.py` creates:

- `numbeo_lagos_abuja.csv`
- `minimum_wage_history.csv`
- `minimum_wage_by_state.csv`
- `minimum_wage_policy.csv`
- `tax_bands.csv`
- `macro_indicators.csv`
- `sdg_indicators.csv`
- `observation_metadata_lookup.csv`
- `observation_national_divisions.csv`
- `observation_state_panel.csv`
- `observation_national_2009_2002_onwards.csv`
- `observation_national_monthly_averages.csv`
- `observation_state_monthly_averages.csv`
- `observation_national_2009_monthly_averages.csv`
- `cpi_wage_master.csv`

`cpi_wage_master.csv` is a tidy union of the national CPI, national divisions,
and state CPI cleaned panels. CPI rows with the same geography, item, measure,
base period, date, and value are de-duplicated across source panels and their
source datasets are recorded. The file deliberately keeps CPI bases in separate
rows; it does not create a comparable single CPI level across rebasings.

The master file adds the secondary national minimum-wage history as an as-of
year join. Historical wage effective dates are only year-grained in the source,
so 2024 is approximated at the monthly policy month and the exact policy date is
retained. Pre-2024 state wages are not invented; a secondary 2024 state wage
snapshot is attached to 2024/2025 state CPI rows only where a state name matches.
Wage fields do not turn this dataset into an official household purchasing-power
or compliance dataset.

### Observation Data Notes

The observation workbook contains location, item, indicator, and measure metadata in
separate rows. `observation_metadata_lookup.csv` maps the workbook columns to
`region_code`, `location_name`, `item_code`, `item_name`, `indicator_code`,
`indicator_name`, `measure_code`, `measure_name`, and `unit`.

The cleaned observations are kept in two panels:

- `observation_national_divisions.csv`: Nigeria national CPI divisions and selected
  housing/utility components, tagged by `measure_name` and `base_period`.
- `observation_state_panel.csv`: state-level All Items and Food observations for
  regional comparisons.

The panels are tidy/long rather than cross-base pivots. `base_period` identifies
whether a value belongs to the September 1985, May 2003, November 2009, or 2024
base. Index levels with different bases should not be mixed in one pivot or model.
The workbook's 2024 series is rebased/identified separately; the NBS rebased CPI
is reported with 2024 = 100 and 2023 weights, so pre- and post-rebasing levels
need separate handling or growth-rate comparisons.

`observation_national_2009_2002_onwards.csv` is the dedicated national
November 2009-base export beginning in 2002. It contains 100 item codes and
11,065 observations, subject to sparse coverage for some item codes.

The monthly-average outputs average observations for each
item/month/region/measure/base-period combination. The workbook observations
are already monthly, so normally `observation_count` is 1 and
`monthly_average` equals the source value.

The raw HTML is read-only source material. Cleaning outputs should not silently
overwrite raw snapshots.
