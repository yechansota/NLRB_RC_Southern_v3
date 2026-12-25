# Feasibility plan, protocol v3.0 (amendment A1)

Status: draft, 2026-12-09, updated for amendment A2. Implements `docs/PROTOCOL.md` section 10 and `config/prereg.yaml` → `feasibility`.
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
| G0 integrity | All of protocol §10.1; snapshot date >= 2027-01-01; totals reconcile with 943 RC/RM (2013–2025) and 764 RC (2015–2025); 30-case spot check vs nlrb.gov | total | all pass | explain in deviation log, rebuild |
| G1 county coding | High/Medium share by year and state (2015–2023); scalar share 2024–2025 | case → total | >= 0.90 each period | code remaining 2015–2023 cases |
| G2 Stage 1 counts | Events 2015–2017; yearly totals 2015–2023; manufacturing-unclassifiable share; secondary outcome totals; largest state share 2015–2023 | total, state (2015–2023) | first window >= 50; state share <= 0.60 (warning) | quarter → year; leave-one-state-out in main text |
| G3 predictor missingness | Per bundle: QCEW suppression codes (private, all industries); LAUS completeness; OSHA complaint inspections by state-year (state-plan gaps in NC, SC, TN); QWI status flags and latest released quarter; WARN coverage for the sensitivity state-years only (NC 2014–2025, SC 2022–2025; A4, not a primary variable); CA charge county coding share and 8(a)(5) flag parse share; each primary variable >= 2 distinct values | county (indicators), state-year | training event-weighted <= 0.35; holdout cell-weighted <= 0.35 | bundle becomes secondary |
| G4 Stage 2 counts | RC/RM campaigns 2015–2023 from filing records; cluster size distribution; missing `log_unit_size`, `union_family`; `manufacturing = unknown` share; training petitions per union family (H1 needs >= 30) | total | campaigns >= 300 | Stage 2 descriptive mode |
| G5 precision | M0 fitted to 2015–2023 counts; simulated IRR 1.10/1.25/1.50 per SD of `diff_w`, 200 reps; holdout size proxied by 2022–2023 | model | power reported | power < 0.50 at IRR 1.25 → rolling gain co-primary |

## Not checked before registration

Stage 2 class sizes, `open` share, closing dates, certified unit sizes, H3 terms. These follow the mechanical rules
in protocol §10 after unsealing.

## Known risks (judgment, to verify)

- QWI is released with a lag of about three quarters; t-1 values for late 2025 may be missing at the snapshot date.
- OSHA state-plan inspections may be recorded differently from federal inspections; state FE absorb levels only.

## Code guards

- The loader refuses to return sealed columns unless `unsealed=True`, which is disabled before registration.
- The feasibility module refuses to fit any model other than M0 to observed outcomes.
- Output tables have no county identifiers for 2024–2025 and no workplace identifiers.
