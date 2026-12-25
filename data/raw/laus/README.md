# LAUS extract (BLS Public Data API v2), retrieved 2026-12-17

- `laus_county_2014_2025.json`: series `LAUCN{county FIPS}00000000{03,04,05,06}` (not seasonally adjusted), 467
  counties in AL, GA, NC, SC, TN, monthly 2014–2025. Measures: 03 unemployment rate, 04 unemployment,
  05 employment, 06 labor force (BLS `la.measure`).
- `laus_state_nsa_2014_2025.json`: state series `LAUST{state FIPS}00000000000{03..06}` (not seasonally adjusted).
- `fips_list.txt`: county and state FIPS used (taken from the QCEW extract, county 999 excluded).
- `scripts/laus_pull.py`: download script; the key is read from env `BLS_API_KEY` and is not stored.
  Register at https://data.bls.gov/registrationEngine/ (v2: 500 queries/day, 50 series, 20 years per query).
- Cleaning (`src/laus_clean.py`): L1 "-" → missing + flag (only 2025 M10, footnote X); L2 quarterly mean with
  `n_months`; L3 identity and county-to-state checks (tests in `tests/test_laus_clean.py`).
- Note: an `LASST...` ID is the seasonally adjusted state series; county series are not seasonally adjusted, so
  comparisons must use `LAUST...`.
- 2013 added 2026-12-18 (`laus_county_2013.json`, `laus_state_nsa_2013.json`) for `d_unemp` at t-1 in 2015Q1:
  1,868 county and 20 state series, 12 months each, no missing values; LF = E + U in all 5,604 county-months;
  county sums vs state NSA within ±0.0005% (labor force) and ±0.0051% (unemployed).
