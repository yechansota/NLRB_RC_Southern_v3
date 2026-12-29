# Feasibility plan, protocol v3.0 (amendment A1)

Status: draft, 2026-12-09, updated for amendments A2, A4 and A11. Implements `docs/PROTOCOL.md` section 10 and `config/prereg.yaml` → `feasibility`.
The yaml wins if this file disagrees. Every run is logged in `docs/DATA_ACCESS_LOG_v3.md` before its output is read.

## Principles

- Count events and missing values only. No outcome–predictor association is computed before registration.
- Sealed (section 9): county-level patterns of 2024–2025 all-industry cases; all closing and election fields, all years.
- Closing and election fields are split into a sealed file when the snapshot is read and are never read here.
- 2024–2025 county codes, and the campaigns, clusters, `own_lag` and `diff_w` built from them, are produced by script
  into sealed, hashed files; only the coded share and totals are printed.
- State-level case counts: 2015–2023 only.
- Training missingness may be event-weighted using 0/1 missing indicators only; holdout missingness is cell-weighted.
- Gates run in order. A gate runs only after the previous one passes or its fix is logged in the deviation log.

## Gates

| Gate | Checks | Level / years | Pass | If it fails |
|---|---|---|---|---|
| G0 integrity | All of protocol §10.1; snapshot date >= 2027-01-01; totals reconcile with 943 RC/RM (2013–2025) and 764 RC (2015–2025); 30-case spot check vs nlrb.gov; national petitions of fiscal years 2022–2026 at most 2% from the published numbers; petitions without a state counted, all states together (A18) | total | all pass | explain in deviation log, rebuild |
| G1 county coding | High/Medium share under the A11 script (`src/petition_county.py`), by year and state (2015–2023); one share 2024–2025; petitions with a street address and counties by step, as totals of each period (A18) | case → total; state-year cells for flags, 2015–2023 | >= 0.90 each period; state-years with >= 10 petitions below 0.80 are flagged, which does not fail the gate (A13) | one logged rule revision on 2015–2023 cases and public geography files only; threshold stays; if still below, the confirmatory comparison is reported as exploratory. After unsealing only: the share by state, 2015–2023 vs 2024–2025; a gap above 5 points in any state is reported next to the confirmatory result |
| G2 Stage 1 counts | Events 2015–2017; yearly totals 2015–2023; manufacturing-unclassifiable share; secondary outcome totals; largest state share 2015–2023 | total, state (2015–2023) | first window >= 50; state share <= 0.60 (warning) | quarter → year; leave-one-state-out in main text |
| G3 predictor missingness | Per bundle: QCEW suppression codes (private, all industries); LAUS completeness; OSHA complaint inspections by state-year (state-plan gaps in NC, SC, TN); QWI status flags and latest released quarter; WARN coverage for the sensitivity state-years only (NC 2014–2025, SC 2022–2025; A4, not a primary variable); CA charge county coding share and 8(a)(5) flag parse share; each primary variable >= 2 distinct values | county (indicators), state-year | training event-weighted <= 0.35; holdout cell-weighted <= 0.35 | bundle becomes secondary |
| G4 Stage 2 counts | RC/RM campaigns 2015–2023 from filing records; cluster size distribution; missing `log_unit_size`, `union_family`; `manufacturing = unknown` share; training petitions per union family (H1 needs >= 30) | total | campaigns >= 300 | Stage 2 descriptive mode |
| G5 precision | M0 fitted to 2015–2023 counts; simulated IRR 1.10/1.25/1.50 per SD of `diff_w`, 200 reps; holdout size proxied by 2022–2023 | model | power reported | power < 0.50 at IRR 1.25 → rolling gain co-primary |

## Run order on the registration snapshot (V3-19)

Each script runs once per access log row. Rows are written with `pending`, committed and pushed before the run; after it,
the printed hash replaces `pending`. Everything in `data/raw/nlrb/` stays out of Git.

1. Save the zip file as `data/raw/nlrb/nlrb.db.zip` and unzip it there. Set `snapshot_date`, `snapshot_sha256` (zip file) and
   `snapshot_db_sha256` (database) in `config/prereg.yaml`. Commit and push.
2. G0: `python -m src.look N src.g0_nlrb data/raw/nlrb/nlrb.db data/raw/nlrb/nlrb.db.zip data/raw/nlrb/spot_check.csv`.
   The first run writes the spot-check sheet. After it is filled in, run again under a new row.
3. G0, campaigns and counties:
   `python -m src.look N src.campaigns data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
   It sends each address to the geocoder once and stores the answers for the next two steps.
   It also reads the RC and RM petitions of 2026, only to complete campaigns started by 2025-12-31 (A16).
4. G1, 2015–2023:
   `python -m src.look N src.g1_county_coding data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
5. G1, 2024–2025:
   `python -m src.look N src.g1_sealed_share data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
   It prints one share, the number of petitions with a street address and the counties by step of the rule, for both years and
   all five states together (A18). Counties go to `data/raw/nlrb/sealed/`, and only the SHA-256 of the files is printed.

G0 passes when `src/g0_predictors.py`, `src/g0_nlrb.py` and `src/campaigns.py` show no FAIL and no PENDING of their own. The
open points of `docs/CODING_MANUAL_V3.md` are settled before step 1.

## Not checked before registration

Stage 2 class sizes, `open` share, closing dates, certified unit sizes, H3 terms. These follow the mechanical rules
in protocol §10 after unsealing.

## Known risks (judgment, to verify)

- G1: the v2.3 county rule reached only 86.5–87.4% of RC petitions in 2015–2023 (access log 25). The share under the
  A11 script is in access log 29 (development snapshot); the registration snapshot decides.
  Petitions without a county cluster in the Atlanta metropolitan area; 8 of the 21 are Georgia petitions of 2015 (access log 32).
- G0, completeness: if a fiscal year is more than 2% off, or a week outside the federal shutdown (2025-10-01 to 2025-11-12) has
  few cases, the missing cases are looked for before the next step, and the finding goes into the deviation log. The source found
  no new cases from 2026-05-20 to 2026-06-15, and whether that gap was filled later is not known (A18).
- G0, petitions without a state: the comparison with the published numbers cannot show them, because it does not use the state.
  They take the state of their employer's address, and their number goes into the deviation log. G1 shows for 2015–2023 how often
  that address gives the right state of petitions that have one (A18).
- G1: petitions filed after the last file with street addresses, and petitions with a repeated name, can lack a street address.
  The totals by step show whether the counties of 2024–2025 rest on other steps than those of 2015–2023 (A18).
- The step 4 cut of 0.70 depends on the split of the cities (access log 30); other cuts are a sensitivity analysis (A13).
- QWI is released with a lag of about three quarters; t-1 values for late 2025 may be missing at the snapshot date.
- OSHA state-plan inspections may be recorded differently from federal inspections; state FE absorb levels only.

## Code guards

- The loader refuses to return sealed columns unless `unsealed=True`, which is disabled before registration.
- The feasibility module refuses to fit any model other than M0 to observed outcomes.
- Output tables have no county identifiers for 2024–2025 and no workplace identifiers.
