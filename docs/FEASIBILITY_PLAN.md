# Feasibility plan, protocol v3.0 (amendment A1)

Status: draft, 2026-12-09, updated for amendments A2, A4, A11 and A18 to A25. Implements `docs/PROTOCOL.md` section 10 and `config/prereg.yaml` → `feasibility`.
The yaml wins if this file disagrees. Every run is logged in `docs/DATA_ACCESS_LOG_v3.md` before its output is read.

## Principles

- Count events and missing values only. No outcome–predictor association is computed before registration.
- Sealed (section 9): county-level patterns of 2024–2025 all-industry cases; election results and closing types of the five study
  states, all years. The single petitions of 2024–2025 are known to the author from v2.3 (V3-26).
- Closing and election fields are split into a sealed file when the snapshot is read and are never read here, for any state.
- Case pages of nlrb.gov show these fields. Only `src/spot_check.py` and `src/missing_state.py` ask for them; they keep case
  number, filing date and Location, and nothing else (A19, A21).
- 2024–2025 county codes, and the campaigns, clusters, `own_lag`, `diff_w` and `ca_a13` built from them, are produced by script
  into sealed, hashed files; only the coded share and totals are printed.
- State-level case counts: 2015–2023 only.
- Training missingness may be event-weighted using 0/1 missing indicators only; holdout missingness is cell-weighted.
- Gates run in order. A gate runs only after the previous one passes or its fix is logged in the deviation log.

## Gates

| Gate | Checks | Level / years | Pass | If it fails |
|---|---|---|---|---|
| G0 integrity | All of protocol §10.1; snapshot date >= 2027-01-01; totals reconcile with 943 RC/RM (2013–2025) and 764 RC (2015–2025); 65 cases agree with nlrb.gov, compared by `src/spot_check.py` after five test cases from other states (A19); national petitions of fiscal years 2022–2026 at most 2% from the published numbers; RC and RM petitions without a state, whole country, one number for 2015–2023 and one for 2024–2025 (A21) | total | all pass | explain in deviation log, rebuild |
| G1 county coding | High/Medium share under the A11 script (`src/petition_county.py`), by year and state (2015–2023); one share 2024–2025; petitions with a street address and counties by step, as totals of each period (A18); where petitions without a state got theirs, and for 2015–2023 how often nlrb.gov and the employer address give the right state (A21) | case → total; state-year cells for flags, 2015–2023 | >= 0.90 each period; state-years with >= 10 petitions below 0.80 are flagged, which does not fail the gate (A13) | one logged rule revision on 2015–2023 cases and public geography files only; threshold stays; if still below, the confirmatory comparison is reported as exploratory. After unsealing only: the share by state, 2015–2023 vs 2024–2025; a gap above 5 points in any state is reported next to the confirmatory result |
| G2 Stage 1 counts | Events 2015–2017; yearly totals 2015–2023; manufacturing-unclassifiable share 2015–2023 (codes of tier High and Medium; A19, A20); secondary outcome totals; largest state share 2015–2023 | total, state (2015–2023) | first window >= 50; state share <= 0.60 (warning) | quarter → year; leave-one-state-out in main text |
| G3 predictor missingness | On the files pulled at registration (A24). Per bundle: QCEW suppression codes (private, all industries); LAUS completeness; OSHA complaint inspections by state-year (state-plan gaps in NC, SC, TN); QWI status flags and latest released quarter; WARN coverage for the sensitivity state-years only (NC 2014–2025, SC 2022–2025; A4, not a primary variable); share of CA charges with a county, share that names a section 8(a)(n), and share that `ca_a13` leaves out because of 8(a)(5) (A25); each primary variable >= 2 distinct values | county (indicators), state-year | training event-weighted <= 0.35; holdout cell-weighted <= 0.35 | bundle becomes secondary |
| G4 Stage 2 counts | Campaigns of 2015–2023 that Stage 2 can use (A24), from filing records; cluster size distribution; campaigns without a number of employees, for 2024–2025 as one share; `manufacturing = unknown` share; training petitions per national union (H1 and `union_family` need >= 30) | total | campaigns >= 300 | Stage 2 descriptive mode |
| G5 precision | M0 fitted to 2015–2023 counts; simulated IRR 1.00/1.10/1.25/1.50 per SD of ln(1 + `diff_w`), 200 reps; holdout size proxied by 2022–2023 (A26) | model | power reported | power < 0.50 at IRR 1.25 → rolling gain is the second primary result, judged by the rule of Holm (A26) |

## Run order on the registration snapshot (V3-19, A19, A21, A23, A24, A26)

Each script runs once per access log row. Rows are written with `pending`, committed and pushed before the run; after it,
the printed hash replaces `pending`. Everything in `data/raw/nlrb/` stays out of Git. N is the number of the row.

Steps 3 and 4 read case pages of nlrb.gov by script. On 2026-12-30 this worked for one page (access log 34 and 35, V3-29, V3-31).

1. Save the zip file as `data/raw/nlrb/nlrb.db.zip` and unzip it there. Set `snapshot_date`, `snapshot_sha256` (zip file) and
   `snapshot_db_sha256` (database) in `config/prereg.yaml`. Commit and push.
2. G0, first run: `python -m src.look N src.g0_nlrb data/raw/nlrb/nlrb.db data/raw/nlrb/nlrb.db.zip data/raw/nlrb/spot_check.csv`.
   It writes the sheet with 65 cases and five test cases, and prints how many petitions have no state.
3. G0, comparison with nlrb.gov: `python -m src.look N src.spot_check data/raw/nlrb/spot_check.csv`.
4. Petitions without a state, filed up to 2023: `python -m src.look N src.missing_state data/raw/nlrb/nlrb.db until_2023`.
   Write the printed SHA-256 of the file into `nlrb.location_sha256` of `config/prereg.yaml`. Commit and push.
5. G0, second run: the command of step 2 under a new row. It counts the results of step 3.
6. G0, campaigns and counties:
   `python -m src.look N src.campaigns data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
   It sends each address to the geocoder once and stores the answers for the next steps.
   It also reads the RC and RM petitions of 2026, only to complete campaigns started by 2025-12-31 (A16).
   One of its sealed files lists from which day to which day a petition was the start of a cluster (A22).
7. G1, 2015–2023: `python -m src.look N src.g1_county_coding data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64
   data/raw/nlrb/spot_check.csv`.
8. G1, 2024–2025:
   `python -m src.look N src.g1_sealed_share data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
   It prints one share, the number of petitions with a street address and the counties by step of the rule, for both years and
   all five states together (A18). Counties go to `data/raw/nlrb/sealed/`, and only the SHA-256 of the files is printed.
9. The author codes the industry of the petitions filed up to 2023 (A20, A23):
   `python -m src.look N src.case_check sheet 1 data/raw data/raw/nlrb/nlrb.db` makes the sheet.
10. Second coder, session 1 (A19, A23):
    `python -m src.look N src.pair_check draw 1 data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
    The coder gets the pairs. When the answers are in: `python -m src.look N src.pair_check score 1 data/raw`.
    Then the cases, after step 9 is finished:
    `python -m src.look N src.case_check draw 1 data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
    When the codes are in: `python -m src.look N src.case_check score 1 data/raw`.
11. G2: `python -m src.look N src.g2_stage1_counts data/raw data/raw/nlrb/nlrb.db`.
12. Charges for `ca_a13` (A24):
    `python -m src.look N src.charges data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_charges.csv.b64`.
    It sends each address to the geocoder once. The table of charges is sealed, and only totals are printed.
13. G3: `python -m src.look N src.g3_predictor_missing data/raw`. In January this is a preview; if it passes, step 14 follows (A24).
14. G4: `python -m src.look N src.g4_stage2_counts data/raw data/raw/nlrb/nlrb.db`.
15. G5: `python -m src.look N src.g5_precision data/raw data/raw/nlrb/nlrb.db`. It takes about 5 minutes. In January this is a preview
    (A26).

Steps 11 to 15 do not wait for steps 9 and 10. Until step 9 is finished, G2 and G4 print PENDING for `manufacturing`, which has no
limit. Both run once more after step 9, under new rows (A24).

At registration all predictor files are pulled again (A3). Steps 13 and 15 then run on them under
new rows, and these runs decide G3 (A24) and G5 (A26).
If a HUD file differs from the one that steps 6 to 8 and 12 used, this goes into the deviation log first.

If a page does not come in step 3 or 4, the script stops, keeps what it has, and the same row is used again. If a case does not
match in step 3, `python -m src.look N src.spot_check data/raw/nlrb/spot_check.csv ROW` shows the field that differs. The cause goes
into the deviation log. After the correction, step 2 draws 65 other cases if it gets the name of a new sheet and the number 2:
`... data/raw/nlrb/spot_check_2.csv 2`. Step 7 then gets the new sheet as well.

G0 passes when `src/g0_predictors.py`, `src/g0_nlrb.py` and `src/campaigns.py` show no FAIL and no PENDING of their own.
`docs/CODING_MANUAL_V3.md` has no open point left (A19).

**After registration** (PROTOCOL §9; A19 to A21)

1. The commit that freezes the code sets `protocol.status: registered` in `config/prereg.yaml`. Push it.
2. Petitions of 2024 and later without a state: `python -m src.look N src.missing_state data/raw/nlrb/nlrb.db from_2024`.
3. Steps 6, 8 and 12 once more, under new rows. They write the second build to `data/raw/nlrb/sealed/after_registration/` and print
   how many petitions and charges changed. The first build stays.
4. The author codes `manufacturing` for petitions of 2024–2025 (A20): step 9 with `sheet 2`.
5. Second coder, session 2: step 10 with `draw 2` and `score 2`. κ of `manufacturing` for 2024–2025 is computed.
   If less than 90% of the joined pairs are confirmed in either session or in both together (A19, A28):
   `python -m src.look N src.without_links data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64`.
6. The holdout is scored, and closing and election fields are opened. If a closing reason has no class, its class goes into the
   deviation log and into `prereg.yaml` first (A28).

## Not checked before registration

Stage 2 class sizes, `open` share, closing dates, certified unit sizes, H3 terms. These follow the mechanical rules
in protocol §10 after unsealing.

The codes for `manufacturing` of 2024–2025 and their κ (A20), and pairs with a petition filed in 2024 or later (A19). These follow
after registration, before the holdout is scored.

Whether the cases of 2024–2025 agree with nlrb.gov. The 65 cases were filed up to 2023 and say nothing about later ones. After
registration the same script could compare cases of 2024–2025; this is not planned (A19).

## Known risks (judgment, to verify)

- G1: the v2.3 county rule reached only 86.5–87.4% of RC petitions in 2015–2023 (access log 25). The share under the
  A11 script is in access log 29 (development snapshot); the registration snapshot decides.
  Petitions without a county cluster in the Atlanta metropolitan area; 8 of the 21 are Georgia petitions of 2015 (access log 32).
- G0, completeness: if a fiscal year is more than 2% off, or a week outside the federal shutdown (2025-10-01 to 2025-11-12) has
  few cases, the missing cases are looked for before the next step, and the finding goes into the deviation log. The source found
  no new cases from 2026-05-20 to 2026-06-15, and whether that gap was filled later is not known (A18).
- G0, petitions without a state: the comparison with the published numbers cannot show them, because it does not use the state.
  They can be from any year, because a later reading with an empty answer also erased states that were stored before (V3-27). How
  many there are is not known yet; their number goes into the deviation log. They take their place from nlrb.gov, then from the
  employer address. G1 shows for 2015–2023 how often each of the two gives the right state, and one analysis always leaves these
  petitions out (A21).
- G0, case pages: nlrb.gov can refuse a script. Then steps 3 and 4 cannot be finished and G0 stays open until a decision is written
  into the deviation log (A19, A21). On 2026-12-30 a script could read one page (access log 35). Many pages in a row have not been
  tried, and the site can change.
- G1: petitions filed after the last file with street addresses, and petitions with a repeated name, can lack a street address.
  The totals by step show whether the counties of 2024–2025 rest on other steps than those of 2015–2023 (A18).
- The step 4 cut of 0.70 depends on the split of the cities (access log 30); other cuts are a sensitivity analysis (A13).
- G4: petitions without a state in the database lack the number of employees as well. If more than 35% of the campaigns lack it,
  `log_unit_size` is not used (A24).
- QWI is released with a lag of about three quarters; t-1 values for late 2025 may be missing at the snapshot date.
- OSHA state-plan inspections may be recorded differently from federal inspections; state FE absorb levels only.

## Code guards

- `src/petition_records.py` refuses every closing, status and election column, for all states; no option turns this off. Cases
  filed from 2024 on are returned only to scripts that seal what they write or run after registration. Gates G3 and G4 read sealed
  tables that hold these cases; of 2024–2025 they print totals and shares only (A24).
- The feasibility module refuses to fit any model other than M0 to observed outcomes.
- Output tables have no county identifiers for 2024–2025 and no workplace identifiers.
