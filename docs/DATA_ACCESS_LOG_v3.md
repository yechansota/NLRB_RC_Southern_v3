# Data access log, protocol v3.0

Every look at study data before registration is recorded here before its output is read. The freeze hashes this
file. Format (one row per look):

- **Level**: case / county / state / total, with years.
- **Outcome**: none / filing counts / SEALED (closing, election or 2024–2025 county pattern).
- **Predictors**: none / missingness / distribution / values.
- **Joined**: N, or Y with how (e.g. "county counts × missing indicators").
- An accidental look at sealed data is logged here and in the deviation log; analyses it could have shaped leave the
  confirmatory set.

| ID | Date (UTC) | Script@commit | Snapshot SHA-256 | Level + years | Outcome | Predictors | Joined | Sealed item touched | Purpose | Output SHA-256 | Protocol § |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | before 2026-12-09 | v2.3 work (frozen repo) | v2.3 snapshot | see entry 1 | see entry 1 | see entry 1 | N (no outcome–predictor association) | press-reported results of 4 campaigns (1.4) | prior knowledge disclosure | n/a | 9 |
| 2 | 2026-12-15 | ad hoc shell checks (no repo script) | see entry 2 | county (LAUS 5 series, 2025); establishment (WARN NC 2014–2025, GA 3 entries); release metadata (QWI) | none | missingness; values (incidental, see entry 2) | N | none | data inventory verification | n/a | 4 (inventory) |
| 3 | 2026-12-15 | ad hoc shell check (no repo script) | 427c789351b2b01c (prefix) | establishment, aggregated to year (file `warn_clean.csv` in the author's Google Drive) | none | missingness; distribution (counts by notice year) | N | none | check whether 2013–2025 WARN for study states exists in the author's Google Drive | n/a | 4 (inventory) |
| 4 | 2026-12-15 | ad hoc shell check (no repo script) | n/a (metadata endpoint) | none (field metadata of DOL `OSHA/inspection`) | none | none (field definitions and code lists only; no records) | N | none | confirm OSHA field names for data inventory | n/a | 4 (inventory) |
| 5 | 2026-12-15 | ad hoc scripts (`dol_pull.py`, `dol_related_range.py`; not yet in repo) | AL c006d3932f0b03e6, GA 84b6cee6da2380e3, SC e4756c50b7aa9f8f, NC bcf53dba528da220, TN 2a10cd8c6335e03b, related 1eaaedcac5cfa072 (prefixes) | establishment → state × year counts; OSHA inspections, 5 states, open_date 2013–2025 | none | missingness; distribution (counts by state, year, insp_type, insp_scope, owner_type, reporting_id) | N | none | OSHA integrity checks (duplicates, jurisdiction, complaint grouping) | n/a | 4 (inventory) |
| 6 | 2026-12-16 | ad hoc script (not yet in repo) | entry 5 snapshot; FAME files supplied by the author | state × fiscal year counts (NC, SC, TN FY2015–2025) | none | distribution (inspection counts by FY, safety/health, scope, owner type) | N | none | external check of OSHA counts against FAME SAMM 7 | n/a | 4 (inventory) |
| 7 | 2026-12-16 | ad hoc script (not yet in repo) | 48 QCEW slices `industry/10`, 2014Q1–2025Q4; SHA256SUMS file hash 1b19a8f2ee6f89c9 (prefix) | county and state × quarter, private and total covered, 5 states | none | missingness; consistency (county sums vs state, suppression, wage recompute) | N | none | QCEW integrity checks | n/a | 4 (inventory) |
| 8 | 2026-12-17 | ad hoc script `laus_pull.py` (not yet in repo) | county 247ee53f41e391ac, state NSA 270d285e463eed82, state SA a8471c2ea81249fb (prefixes) | county and state × month, LAUS measures 03–06, 5 states, 2014–2025 | none | missingness; consistency (identities, county sums vs state) | N | none | LAUS integrity checks | n/a | 4 (inventory) |
| 9 | 2026-12-17 | `data/raw/qwi/scripts/qwi_fetch.py`, ad hoc checks | R2026Q4; 10 source files md5-verified, filtered file SHA-256 in `data/raw/qwi/MANIFEST.csv` | county and state × quarter, private, all industries and NAICS sectors, 5 states, 2013Q1–2026Q1 | none | missingness (status flags); consistency (county sums vs state, sector sums, state and county Emp vs QCEW) | N | none | QWI integrity checks | n/a | 4 (inventory) |
| 10 | 2026-12-17 | `data/raw/warn/scripts/*.py`, ad hoc checks | file SHA-256 in `data/raw/warn/MANIFEST.csv` | establishment notices (AL, GA, NC, SC, TN) → state × year counts | none | missingness; consistency (report totals, notice-number continuity, duplicates, date validity) | N | none | WARN integrity checks; led to amendment A4 | n/a | 4 (inventory) |
| 11 | 2026-12-17 | `data/raw/geo/scripts/zcta_check.py` | Census `tab20_zcta520_county20_natl.txt` SHA-256 in `data/raw/geo/MANIFEST.csv`; OSHA entry 5 snapshot | establishment ZIP (OSHA private inspections 2013–2025) → state-level shares | none | missingness (ZIP not in ZCTA); consistency (multi-county ZCTAs, dominant-county area share) | N | none | ZIP→county cross-check (integrity plan step 4) | n/a | 4 (inventory) |
| 12 | 2026-12-18 | `data/raw/geo/scripts/geocode_prep.py`, `geocode_eval.py` | output SHA-256 in `data/raw/geo/MANIFEST.csv` | establishment addresses (OSHA private complaint inspections in multi-county ZIPs, 2013–2025) → state-level shares | none | missingness (geocode match); consistency (geocoded county vs ZCTA counties and area-dominant county) | N | none | ZIP→county cross-check by address geocoding | n/a | 4 (inventory) |
| 13 | 2026-12-18 | `data/raw/hud/scripts/hud_pull.py`, `hud_zip_pull.py`, `hud_assign_eval.py` | SHA-256 in `data/raw/hud/MANIFEST.csv` | ZIP–county ratios; OSHA private complaint inspections → county assignment, state-level shares | none | missingness (ZIP not in HUD); consistency (HUD vs geocoded county, vs ZCTA area county, vintage check) | N | none | ZIP→county primary assignment (integrity plan step 4) | n/a | 4 (inventory) |
| 14 | 2026-12-18 | ad hoc checks with `src/qcew_clean.py`; `src/g0_predictors.py` | `data/raw/qcew/MANIFEST.csv` (2013 row) | county and state × quarter, QCEW 2013, private and total | none | missingness; consistency (duplicates, establishments > 0, county sums vs state, suppression); G0 predictor checks on all predictor extracts | N | none | fill 2013 gap found while preparing G0 | n/a | 4 (inventory) |
| 15 | 2026-12-18 | `data/raw/laus/scripts/laus_pull.py` (BLS API v2, key from env, not stored); `src/g0_predictors.py` | `data/raw/laus/MANIFEST.csv` (2013 rows) | county and state NSA × month, LAUS 2013, measures 03–06 | none | missingness; consistency (duplicates, LF = E + U, county sums vs state); G0 predictor checks and panel missingness re-run | N | none | fill 2013 gap found in G0 (access log 14) | n/a | 4 (inventory) |
| 16 | 2026-12-23 | `data/raw/geo/scripts/geocode_prep.py`, `geocode_eval.py`, `zcta_check.py`; `data/raw/hud/scripts/hud_assign_eval.py` (after path, part-name and tie-break fixes) | OSHA entry 5 snapshot; `data/raw/geo/MANIFEST.csv`; `data/raw/hud/MANIFEST.csv` | same as entries 11–13 → state-level shares; ZIP-year counts of vintage fallback and ratio ties | none | missingness; consistency (re-run against stored outputs) | N | none | code review item 6 | 939c66200851a5f8 (HUD summary, prefix); geo outputs unchanged | 4 (inventory) |
| 17 | 2026-12-23 | `src/osha_checks.py` | OSHA entry 5 snapshot; HUD, ZCTA and QCEW manifests | complaint groups 2013–2025 → totals; county × quarter `osha_complaint` 2015–2023 → shares and correlations | none | values (complaint-group count; HUD-county vs ZCTA area-dominant-county versions of `osha_complaint`) | N | none | code review items 2 and 4 | 4286fe4174cc56d2 (prefix) | 4 (inventory) |
| 18 | 2026-12-23 | `src/osha_checks.py` | same as entry 17 | county × quarter, 2015–2023 | none | distribution (zero share, p50, p90, p99, max); values (counties in the top 1%) | N | none | input to the author's decision on review item 3 (form of `osha_complaint`) | 4286fe4174cc56d2 (prefix) | 6 |
| 19 | 2026-12-24 | `src/osha_checks.py`; `src/panel_predictors.py` (after amendments A7–A9) | same as entry 17 | complaint groups 2013–2025 → totals; county × quarter 2015–2023; state priors fitted on 2015–2023 | none | values and distribution (raw rate and ln empirical Bayes rate; HUD county vs ZCTA area-dominant county with HUD fill; four prior parameters per state; missingness of the predictor panel) | N | none | check of amendments A7 and A8 after merging | b7d522937ba48e99 (prefix) | 6 |
| 20 | 2026-12-24 | ad hoc check with `src/panel_predictors.py` (no repo script) | same as entry 17 | county × quarter 2015–2023 → state-level summaries | none | distribution (between-county variance of the complaint rate by state under other estimators; share of county-quarters by shrinkage) | N | none | entry 19 showed a prior without between-county variance in one state | n/a | 6 |
| 21 | 2026-12-24 | `src/osha_checks.py`; `src/panel_predictors.py` (after amendment A10) | same as entry 17 | complaint groups 2013–2025 → totals, groups without a county by year; county × quarter 2015–2023; state priors for 2015–2023 and each rolling-origin training window | none | values and distribution (raw rate and ln empirical Bayes rate; prior parameters per state) | N | none | check of amendment A10 | ea0bf98cf8aa0842 (prefix) | 6 |
| 22 | 2026-12-25 | none (README files read; no script) | n/a | national and state, by period (2013–2025Q3), README text of the two earlier public repositories; column names and row counts of `state_quarter_panel.csv` | published certification rates (national, by period), RC counts by state and period, charge–petition estimates | none | N (no new association computed) | national certification rates; no case-level or county-level sealed field | prior-work disclosure (entry 1, items 7 and 8); logged after the look | n/a | 9 |
| 23 | 2026-12-25 | ad hoc check (no repo script) | n/a | `state_quarter_panel.csv` and code of NLRB_Case_Analysis-2013-2025, five states | none (location of the certification columns and number of non-empty cells; no value read) | none | N | none | check where five-state certification rates were published; entry 1, item 7 corrected | n/a | 9 |
| 24 | 2026-12-25 | ad hoc chart script (not in repo) | public files of the two earlier repositories | state-year totals, five states pooled, 2015–2023 (`rc_count` only); county totals 2015–2023 and study-industry campaign tables of v2.3 (already seen, entry 1, items 3 and 5) | filing counts | none | N | none | public summary charts of petition counts | n/a | 9 |

## Entry 1: seen before v3 (from protocol §9)

1. v2.3 target-industry descriptive statistics (bin rates; distributions by year, state, industry group).
2. Yearly manufacturing/non-manufacturing RC counts, 2015–2025, state totals.
3. Unit-size distribution and repeat facilities among target-industry petitions.
4. Press-reported campaign results (VW Chattanooga, Mercedes-Benz Vance, Boeing North Charleston, Blue Bird). Exception
   to the outcome seal; dropped in a Stage 2 sensitivity analysis.
5. December 2026 exploratory map (v2.3 deviation log DL-3): county counts only, target industries 2015–2025 and all
   industries 2015–2023.
6. Aggregate counts in v2.3 access log entries 3, 4 and 6 (CA charges 14,882, of which 8(a)(1)/(3) 7,369; unit size
   median 26; 943 RC/RM; 764 RC; RM share before/after Cemex).

7. NLRB_Case_Analysis-2013-2025 (public repository of the author; national data, 2013Q1–2025Q3): state × quarter and
   employer-level associations between CA charges, their allegation types and RC petitions; certification rates by
   period; RC petition counts by state and period. Its README and figures show certification rates for the whole
   country only, never by state. Its public state × quarter file does hold certification counts and rates for the five
   study states; the author states that they have not looked at these values (2026-12-24), and they stay sealed.
   State-level petition counts through 2025Q3 are treated as already seen.
8. NLRB-EXIT-VOICE-GEO (public repository of the author; same case data): state-level associations between quit rates
   and 8(a)(3) charges, and closing types of charge cases.

Items 7 and 8 contain outcome–predictor associations. The author may have known them when `ca_a13` was chosen, so
results for the employer-resistance bundle are not read as independent of them, and Stage 2 results are reported with this
exposure stated. Neither project reported county-level petition patterns or a diffusion measure, so the single
confirmatory comparison (M_D vs M0, Stage 1) was not estimated before. No result from either project is used as evidence.

The 40 v2.3 panel events are not used as confirmatory evidence.

Items 7 and 8 were added on 2026-12-25 (deviation log V3-10); they had been left out of the first version.

## Entry 2: data inventory checks, 2026-12-15

Logged after the look, not before; this breaks the "record before reading" rule and is noted for the deviation log.
No NLRB data were touched.

1. BLS LAUS API, unemployment rate, 2025, one county per state (FIPS 13001, 01001, 37001, 45001, 47001). Purpose:
   whether October 2025 is missing. Two monthly values of one Georgia county were shown on screen incidentally;
   otherwise only presence flags and footnotes were printed. Response SHA-256 prefix cf556be30455bec0.
2. NC Commerce WARN annual PDFs 2014–2018, 2021, 2022, 2025: column headers read; for 2025 the first 17 rows
   (county, employer, affected count) were shown incidentally. PDF SHA-256 prefixes: 2014 0cb87d08775c7bd5,
   2015 3de8423a78d2be85, 2016 1fd4529e85673d83, 2017 c94d5705195921a8, 2018 134c194e57e6c8cb,
   2021 15e85bb1f981550a, 2022 5bf66ca40053fbc0, 2025 36245a5b653f6c89.
3. Georgia TCSG WARN: list page headers and 3 entry pages (field labels, one county name, separation dates).
4. SC Works 2015 WARN PDF: column headers only (read through a summarising fetch, no rows).
5. Census QWI `version_qwi.txt` for AL, GA, NC, SC, TN: release metadata only.

None of these were joined with petition counts or any outcome.

## Entry 3: WARN file in the author's Google Drive, 2026-12-15

Logged after the look. Column names, fill rates, notice-year counts and area names were read. The file is Texas WARN
(Texas workforce development areas), notice dates 2019-01-04 to 2026-04-06; it covers none of the five study states.
No other Drive file was opened. NLRB case exports found in the same Drive (`cases_and_decisions___advanced__*.csv`)
were not opened because they may contain sealed closing and election fields.

## Entry 5: OSHA inspection and related_activity integrity checks, 2026-12-15

Source: DOL API v4 (`apiprod.dol.gov/v4/get/OSHA/inspection`, `.../related_activity`), pulled 2026-12-15 UTC. Filters:
inspection `site_state` = state and 2012-12-31 < `open_date` < 2026-01-01; related_activity `activity_nr` between the
minimum and maximum inspection numbers above (national range, then restricted to the 103,534 inspections). Only
counts and missingness were computed; no join with any NLRB data. At the time of this entry the files were in
temporary storage, not yet in the project folder.

## Entries 16-18: code review fixes, 2026-12-23

Rows were written before the outputs were read; output hashes and these results were added after. No NLRB data were
touched, no outcome was joined, and no 2024–2025 county values were printed.

1. Entry 16. Geocode address parts, `activity_uid.csv`, `geocode_eval.csv` and both geo summaries reproduce the
   stored files. HUD: of 3,372 multi-county ZIP-years, 0 returned a 404, so 0 fell back to 2021Q4 for that reason.
   All pre-2021 fallbacks: 3,709 ZIP-years (7,955 complaints), 0 multi-county in 2021Q4. Ratio ties: 3 ZIP-years, 3
   complaints; all 3 changed county under the lowest-geoid rule (activity numbers 345714505, 339454282, 343850624).
2. Entry 17, groups. 20,311 inspections form 19,058 complaint groups; the earlier smallest-number rule gave 19,075
   (17 components had been split in two). 1,135 groups hold more than one inspection; largest 9; longest span 364
   days. An ad hoc count, not in a script, reproduced 19,075 and listed QWI `sSepBegR` flags (only 6, 5 and -1
   occur).
3. Entry 17, county. HUD vs ZCTA area-dominant `osha_complaint`, 16,812 county-quarters 2015–2023: 1,904 differ
   (11.33%), Pearson 0.947, Spearman 0.967; among the 10,651 with a nonzero value under either, 17.88% differ.
   Median absolute difference where changed 0.485, maximum 23.81 per 1,000 establishments. Groups with no county
   (2013–2025): HUD 33, ZCTA 327. A first run before the tie rule was applied gave 1,920 (11.42%).
4. Entry 18. `osha_complaint` per 1,000 establishments, HUD county, 16,812 county-quarters: zero share 37.50%, mean
   1.938, p50 1.210, p90 4.862, p99 11.765, max 71.429. Above p99: 163 county-quarters in 51 counties; median
   establishments 132 against 615 overall. Counties (number of quarters above p99): 13301 (10), 01085 (8), 37177
   (7), 47085 (7), 13093 (6), 47121 (6), 13183 (5), 13065 (5), 13265 (4), 13307 (4), 13007 (4), 13003 (4), 13249
   (4), 47097 (4), 37187 (4), 37077 (4), 37181 (4), 13269 (4), 13309 (4), 01129 (4), 13197 (4), 13315 (4), 01037
   (3), 47127 (3), 13319 (3), 47055 (3), 13289 (3), 01113 (3), 01027 (2), 13283 (2), 13165 (2), 13155 (2), 45005
   (2), 37041 (2), 37069 (2), 13257 (2), 01007 (2), 45039 (2), 13159 (2), 13267 (2), 47169 (1), 13049 (1), 13043
   (1), 13191 (1), 13251 (1), 01075 (1), 13019 (1), 13075 (1), 47117 (1), 47061 (1), 13119 (1).

## Document wording change, 2026-12-23 (no data read)

By the author's decision, two exclusion rules for the second coder now say "machine-generated": `docs/PROTOCOL.md`
section 3 (coders who saw machine-generated suggestions are excluded) and `docs/SECOND_CODER_PLAN.md` section 3 (any
machine-generated output about these cases). The rules themselves are unchanged. First recorded here because v3
had no deviation log at the time; now also in `docs/DEVIATION_LOG.md` (V3-08).

## Entries 19-20: check of amendments A7 and A8, 2026-12-24

Rows were written before the outputs were read. No NLRB data were touched and no 2024–2025 county values were printed.

1. Entry 19, county. With HUD fill, the ZCTA rule changes the raw rate in 1,348 of 16,812 county-quarters 2015–2023
   (8.02%; 11.33% without the fill, entry 17); Pearson 0.948, Spearman 0.969. Groups with no county (2013–2025):
   HUD 33, ZCTA with HUD fill 32.
2. Entry 19, form. The raw-rate distribution is unchanged from entry 18. `osha_complaint` (ln empirical Bayes
   rate): mean 0.368, p50 0.575, p90 1.097, p99 1.720, max 2.635; no missing or infinite value. Missing share of
   the other predictors is unchanged from `G0_CHECKLIST.md`. State prior shape a: AL 1.74, GA 0.24, NC 2.08, SC
   0.77.
3. Entry 19, Tennessee. The moment estimate of the between-county variance is negative (-9.8e-08), in 2015–2023 and
   in every rolling-origin training window. The prior then shrinks fully, and `osha_complaint` takes one value in
   all 3,420 Tennessee county-quarters 2015–2023 of 95 counties.
4. Entry 20. Tennessee counts do vary beyond Poisson: twice the log-likelihood gain of a negative binomial over a
   Poisson model is 716, and the dispersion of county totals is 4.3. The moment estimator in A8 weights all county-
   quarters equally, so counties with few establishments dominate it. An exposure-weighted moment estimator gives a
   positive variance in all five states (a: AL 5.25, GA 1.48, NC 2.99, SC 3.76, TN 5.13), close to maximum
   likelihood (7.39, 2.12, 3.49, 9.49, 5.75). The estimator is not changed here; the choice is open.

## Entry 21: check of amendment A10, 2026-12-24

The row was written before the output was read. No NLRB data were touched and no 2024–2025 county values were
printed. With exposure-weighted moments the between-county variance is positive in all five states and in every
rolling-origin training window. Prior shape a, 2015–2023: AL 5.25, GA 1.48, NC 2.99, SC 3.76, TN 5.13.
`osha_complaint` (ln empirical Bayes rate), 16,812 county-quarters 2015–2023: mean 0.446, p50 0.542, p90 0.962, p99
1.361, max 2.025. The raw rate and the HUD vs ZCTA comparison are unchanged from entry 19. Groups without a county
(HUD), by year of the earliest open date: 2013 7, 2014 8, 2015 5, 2016 3, 2017 2, 2018 0, 2019 5, 2020 1, 2021 0,
2022 0, 2023 1, 2024 1, 2025 0 (total 33).
