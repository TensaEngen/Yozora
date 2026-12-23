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

The raw HTML is read-only source material. Cleaning outputs should not silently
overwrite raw snapshots.
