# QCEW extract (BLS open-data CSV slices), retrieved 2026-12-16

- `qcew_i10_5states_2014q1_2025q4.csv`: industry 10 (total, all industries), own_code 0 and 5, agglvl_code 50/51/70/71,
  states AL, GA, NC, SC, TN, 2014Q1–2025Q4, columns as published. Built by `scripts/qcew_fetch.py`.
- `SHA256SUMS_source_slices.txt`: SHA-256 of the 48 national slices it was built from
  (`https://data.bls.gov/cew/data/api/{year}/{qtr}/industry/10.csv`; 2013 is not served as a slice).
- Slices carry the latest revision at download time; QCEW revises each quarter up to four times
  (https://www.bls.gov/cew/revisions/).
- Cleaning rule Q1 (`src/qcew_clean.py`): suppressed cells (`disclosure_code` = N) are published with 0 employment and
  wages; they are set to missing and flagged, never imputed. Rule Q2: with no suppressed county, counties incl. 999
  sum exactly to the state (tests in `tests/test_qcew_clean.py`).

## 2013 (added 2026-12-18)

- `qcew_i10_5states_2013.csv`: 2013 is not served by the CSV slice endpoint (404), so it was taken from the annual
  archive `2013_qtrly_by_industry.zip` (member dated 2015-04-30). Same rows per year as 2014–2025 (3,816) and the same
  filters. Column `qtrly_estabs_count` in this file is `qtrly_estabs` in the slice files; `src/qcew_clean.load_extract`
  renames it. Checks: 0 duplicate keys; establishments > 0 in all 1,868 private county-quarters; county sum equals
  state exactly where no county is suppressed; suppressed private county cells in SC and TN only.
- Needed because `g_wage` (4-quarter growth at t-1) for the first model quarter 2015Q1 uses 2013Q4.
