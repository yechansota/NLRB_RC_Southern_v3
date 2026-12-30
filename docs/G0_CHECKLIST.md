# G0 integrity gate — status (2026-12-18, development snapshot)

G0 = protocol §10.1 plus the FEASIBILITY_PLAN G0 row. Predictor checks are automated in `src/g0_predictors.py`
(`python -c "from src import g0_predictors as g; print(g.run('data/raw'))"`; test `tests/test_g0_predictors.py`).
NLRB checks need the registered snapshot (no earlier than 2027-01-01, A2) and are pending. G0 passes only when every
row is PASS or its fix is logged in the deviation log.

## Predictor side (run now)

| Check | Status | Detail / evidence |
|---|---|---|
| QCEW panel complete, every county × quarter 2013Q1–2025Q4 once | PASS | 467 counties × 52 quarters; 0 missing, 0 duplicates (2013 added from the annual archive, access log 14) |
| QCEW establishments > 0 | PASS | 0 private county-quarters ≤ 0 |
| QCEW suppression counted, never imputed | PASS | 50 private county-quarters masked (`src/qcew_clean.py`, rule Q1) |
| LAUS covers 2013Q4 (needed for `d_unemp` at t-1 in 2015Q1) | PASS | 2013 pulled 2026-12-18 (1,868 county + 20 state series, all months, 0 duplicates, LF = E + U, county sums vs state ±0.0051%; access log 15); years present 2013–2025 |
| LAUS identities and county-to-state sums | PASS | LF = E + U in all county-months; sums within ±0.011% (access log 8) |
| QWI panel complete 2013Q1–2025Q4 (all industries) | PASS | 0 missing, 0 duplicates; manufacturing flag 5 in 2.3% of cells (access log 9) |
| OSHA unique inspections, jurisdiction, complaint grouping | PASS | 0 duplicates; FAME match ±2% for NC, SC, TN; GA and AL internal only (access logs 5, 6) |
| OSHA complaint county valid and inside the state | PASS | 0.24% unassigned or out of state (threshold 5%); HUD vs geocode agreement 92.4% (access logs 11–13) |
| WARN (sensitivity only, A4) reconciles with report totals | PASS for NC 2014–2025 and SC 2022–2025 | `tests/test_warn_reconcile.py` (access log 10) |
| Lags joined on a quarter index, never by row shifts | PASS | `src/panel_predictors.py` joins on (fips, qidx); `tests/test_panel_predictors.py` checks shuffled rows and a missing quarter |

## NLRB side (after the registered snapshot)

| Check | Status |
|---|---|
| Case numbers unique after exclusion; case type in {RC, RM, RD}; filing dates 2013-01-01 to 2025-12-31 | PENDING |
| Facility county FIPS valid and inside the five states; county tier recorded for every case | PENDING |
| Every case maps to one campaign and one cluster; campaigns within 365 days; cluster start = first RC or RM petition (A17) | PENDING |
| Totals reconcile with 943 RC/RM (2013–2025) and 764 RC (2015–2025) | PENDING |
| Snapshot date ≥ 2027-01-01, pinned by SHA-256 | PENDING |
| National petitions of fiscal years 2022–2026 at most 2% from the published numbers; weeks with few cases listed (A18) | PENDING |
| RC and RM petitions without a state in the database, whole country: one number for 2015–2023, one for 2024–2025 (A21) | PENDING |
| 65 cases filed 2013–2023 agree with nlrb.gov, compared by `src/spot_check.py` after five test cases from other states (A19) | PENDING |

## Open fixes

1. Done 2026-12-18: LAUS 2013 pulled and checked; G0 predictor side re-run, all PASS.
2. Predictor panel (2026-12-18, development snapshot; 467 counties × 52 quarters, unique keys): cell-weighted missing
   share 2015–2023 / 2024–2025 — `g_wage` 0.24% / 0.35% (QCEW suppression), `d_unemp` 0% / 0% (2.78% before LAUS 2013
   was added), `qwi_sep` 0.02% / 0%, `osha_complaint` and offset 0%. OSHA: 20,311 complaint
   inspections (scope ≠ D) form 19,058 complaint groups (connected components since
   2026-12-23; 19,075 under the earlier smallest-number rule). `qwi_sep` uses the published `SepBegR`.
