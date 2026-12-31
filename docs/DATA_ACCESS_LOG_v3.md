# Data access log, protocol v3.0

Every look at study data before registration is recorded here before its output is read. The freeze hashes this
file. Format (one row per look):

- **Level**: case / county / state / total, with years.
- **Outcome**: none / filing counts / SEALED (closing, election or 2024–2025 county pattern).
- **Predictors**: none / missingness / distribution / values.
- **Joined**: N, or Y with how (e.g. "county counts × missing indicators").
- An accidental look at sealed data is logged here and in the deviation log; analyses it could have shaped leave the
  confirmatory set.
- **Procedure from entry 28 on** (V3-16): a look is run only through `python -m src.look <entry> <script>`. It refuses to run
  unless the row exists, names the script and has `pending` as output hash. The output file keeps the hash the log had
  before the run. Quick checks outside a script are not allowed on study data.
- **Commit first** (V3-17): `src/look.py` also refuses to run unless the row, still `pending`, is in the last commit. The
  author pushes that commit before the run, so its time can be checked outside this file. Entries 28 to 32 were written
  before the run but not committed before it; for 30 to 32 the output files say so.
- **Code and inputs** (V3-18, from entry 34 on): `src/look.py` also refuses to run while `src` or `config` holds an uncommitted
  change. The output file records the SHA-256 of the script and of each input file, and the Git tree of each input
  folder. Scripts that geocode petitions store the answers in `data/raw/nlrb/geocode/` (not in Git) and print the file's
  SHA-256, the benchmark, the vintage and the time of the request. A repeated run reads the stored file.

| ID | Date (UTC) | Script@commit | Snapshot SHA-256 | Level + years | Outcome | Predictors | Joined | Sealed item touched | Purpose | Output SHA-256 | Protocol § |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | before 2026-12-09 | v2.3 work (frozen repo) | v2.3 snapshot | see entry 1 | see entry 1 | see entry 1 | N (no outcome–predictor association) | press-reported results of 4 campaigns (1.4); single petitions of 2024–2025 with city and address (1.9); for some petitions, that votes were counted (1.9, V3-30) | prior knowledge disclosure | n/a | 9 |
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
| 22 | 2026-12-25 | none (README files read; no script) | n/a | national and state, by period (2013–2025Q3), README text of the two earlier public repositories; column names and row counts of `state_quarter_panel.csv` | published certification rates (national, by period), RC counts by state and period, charge–petition estimates | none | N (no new association computed) | national certification rates (sealed, §9 item 2). Of the other two outcomes, the state RC counts include 2024–2025Q3, which is not on the sealed list but is outside the 2015–2023 range §9 allows for state counts; the charge–petition estimates were read as published. No case-level or county-level sealed field | prior-work disclosure (entry 1, items 7 and 8); logged after the look (V3-13) | n/a | 9 |
| 23 | 2026-12-25 | ad hoc check (no repo script) | n/a | `state_quarter_panel.csv` and code of NLRB_Case_Analysis-2013-2025, five states | none (location of the certification columns and number of non-empty cells; no value read) | none | N | none | check where five-state certification rates were published; entry 1, item 7 corrected | n/a | 9 |
| 24 | 2026-12-25 | ad hoc chart script; readable rewrite in `figures/background/make_charts.py` | public files of the two earlier repositories at fixed commits, five input SHA-256 in the entry 24 notes | state-year totals, five states pooled, 2015–2023 (`rc_count` only); county totals 2015–2023 and study-industry campaign tables of v2.3 (already seen, entry 1, items 3 and 5) | filing counts | none | N | none | public summary charts of petition counts | c34e6cf7d3877358, aeb05f0dfe8c0a09, 00d1c80b313a55af (charts 1–3, prefixes; re-saved, V3-15) | 9 |
| 25 | 2026-12-25 | ad hoc check (no repo script) | `state_quarter_panel.csv` at `8b78bb9` 44115d8d4e7d3bcd (prefix) and at `f11ee55`; v2.3 public tables at `047db68` | state × quarter and state, RC, 2015–2023 (`rc_count` only); county totals 2015–2023 summed to states; case totals by coding tier, 2015–2025 (v2.3 `desc_rc_coding_funnel.csv`) | filing counts | none | N | none | trace the 593/594 difference; size of the county-coding gap; logged after the look (V3-14) | n/a | 4, 10 |
| 26 | 2026-12-25 | ad hoc check (no repo script) | OSHA entry 5 snapshot; HUD and geo manifests; Census `national_place_by_county2020.txt` | establishment (OSHA private complaint inspections 2013–2025) → shares, five states pooled | none | consistency (county inferred from the city name vs county from the address or ZIP) | N | none | accuracy of a city-to-county rule considered for petitions; logged after the look (V3-14) | n/a | 4 (inventory) |
| 27 | 2026-12-25 | `src/petition_county.py` | same as entry 26; `national_place_by_county2020.txt` in `data/raw/geo/MANIFEST.csv` | establishment (OSHA private complaint inspections 2013–2025) → shares, five states pooled | none | consistency (step 4 of the A11 rule vs county from the address or ZIP) | N | none | entry 26 repeated with the repository script (A11) | 5efb0dd72bcc6213 (prefix) | 4 |
| 28 | 2026-12-25 | `src/city_step_check.py` | OSHA entry 5 snapshot; HUD manifests; Census geocoder answers stored in `data/raw/geo/geocode/city_step_geocode.csv` | establishment (OSHA private complaint inspections 2013–2025 in cities that span counties or are not a Census place) → shares, five states pooled, and by inspection year | none | consistency (county from the city name vs Exact address match; geocoder match rate, two address files) | N | none | A11 step 4 re-tested without HUD in the known county, with business weights and yearly files; threshold chosen on half of the cities by the rule in the script, scored once on the other half; old addresses in the geocoder | 043dd18bb6febd81 (prefix) | 4 |
| 29 | 2026-12-25 | `src/g1_county_coding.py` | labordata nightly `nlrb.db.zip` of 2026-12-25 12:15 UTC, 669e47289bec7f47c0eaa439c23a85bf894d99ab578f532221204f1cd59df87b; development copy, not the registration snapshot | case → year × state totals, RC + RM, 2015–2023 only | filing counts | none | N | none; closing, status, election and certification columns are refused by the reader, cases from 2024 on are not selected | share of petitions with a county under A11, asked for by the author; run ahead of gate order (G0 waits for the 2027 snapshot), so it does not count as G1 | 5c01975ad4cae430 (prefix) | 4, 10 |
| 30 | 2026-12-25 | `src/city_step_detail.py` | OSHA entry 5 snapshot; HUD and geo manifests (`list1_2023.xlsx`, geocoder answers of entries 12 and 28) | establishment (OSHA private complaint inspections 2013–2025) → counts and shares, five states pooled | none | consistency (steps 3 and 4 of the A11 rule vs Exact address match, by number of candidate counties and metro status; other splits of the cities) | N | none | denominators and breakdown of entry 28, asked for in review; the 0.70 cut is not changed by the result | a0d05f3dcce2b11b (prefix) | 4 |
| 31 | 2026-12-25 | `src/hud_vintage_check.py` | HUD manifest | ZIP code and city, five states, file years 2013–2025 → counts | none | consistency (HUD county of the same ZIP code or city in different file years) | N | none | error from using the 2021Q4 file for earlier years, asked for in review | b9d86fe40f1ebf7c (prefix) | 4 |
| 32 | 2026-12-25 | `src/g1_missing_check.py` | database of entry 29 (same zip SHA-256); HUD and geo manifests; OSHA entry 5 snapshot | case → totals (Georgia, other four states), RC + RM, 2015–2023 only | filing counts | none | N; candidate counties of the unit city × metro status (geography, not a predictor of the study) | none; same reader as entry 29 | whether petitions without a county are rural or in Georgia's large metropolitan area, asked for in review | dafd5167fa6b01db (prefix) | 4, 10 |
| 33 | 2026-12-29 | browser, no script | n/a (one page of nlrb.gov) | case: 09-RM-348668, Ohio | election result of this case visible | none | N | none of the five study states (V3-28) | check the form of a case page for `src/spot_check.py` | n/a, logged after the look | 9 |
| 34 | 2026-12-30 | `src/spot_check.py` | n/a (robots.txt and one page of nlrb.gov) | case: 09-RM-348668, Ohio (entry 33) | none read; the page shows the election result of this case, and the script neither prints nor stores it | none | N | none of the five study states | whether a script can read case pages of nlrb.gov, before the snapshot is taken (V3-29) | 53c4849695e67e5e (prefix) | 9 |
| 35 | 2026-12-30 | `src/spot_check.py` | n/a (robots.txt and one page of nlrb.gov) | case: 09-RM-348668, Ohio (entry 33) | none read; the page shows the election result of this case, and the script neither prints nor stores it | none | N | none of the five study states | the test of entry 34 again, with the corrected code (V3-31) | 3298f4adb4d7fff1 (prefix) | 9 |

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
9. The coding workbook of v2.3 (its access log, entries 4 and 11 to 17): one row for each of the 943 RC and RM petitions of
   2013–2025, with filing date, employer, city, address, petitioner and unit. The author coded the industry of all 943
   petitions. Counts of RC petitions by year, union and brand made at that time include 2024 and 2025. The log of v2.3 held these
   numbers by 2026-11-25: RC petitions at Starbucks, 10 in 2024 and 11 in 2025, and petitions at contractors of military bases,
   102 of the 943 over all years. The workbook had no county. The build of v2.3 also gave the petitions a county, in a file that
   is not in its repository; no count by county was made from it for all industries in 2024 and 2025 (item 5). The unit column
   also held the voting unit where the database had one, which is only the case if votes were counted. So it showed for some
   petitions that there had been an election, not who won. The case numbers were links to the case pages, which show the result
   (V3-30). **[OPEN]** Whether case pages were opened while v2.3 was coded is to be confirmed by the author.

Items 7 and 8 contain outcome–predictor associations. The author may have known them when `ca_a13` was chosen, so
results for the employer-resistance bundle are not read as independent of them, and Stage 2 results are reported with this
exposure stated. Neither project reported county-level petition patterns or a diffusion measure, so the single
confirmatory comparison (M_D vs M0, Stage 1) was not estimated before. No result from either project is used as evidence.

Item 9 covers the holdout years. The author has seen and coded the single petitions of 2024–2025, and this cannot be undone. What
is sealed for these two years is what has not been made or opened: the totals by county for all industries, and the outcomes,
apart from the elections that the unit column showed (V3-30).
Campaign rules 3 (one brand) and 4 (contractors at one base) and the diffusion measure were set after this work (2026-12-09), so
they are not independent of it (V3-26). Petitions of all industries were counted by county for 2015–2023 only (item 5), and the
confirmatory comparison (M_D vs M0) has never been computed.

The 40 v2.3 panel events are not used as confirmatory evidence.

Items 7 and 8 were added on 2026-12-25 (deviation log V3-10), item 9 on 2026-12-29 (V3-26) and its part on the unit column on
2026-12-30 (V3-30); they had been left out of the first version.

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

## Entry 22: correction of the row, 2026-12-25

The Outcome cell lists three things that were read, but the sealed-item cell named only one. All three are now
accounted for. Certification rates are sealed (§9 item 2). State RC counts are not on the sealed list, but §9 limits
state counts to 2015–2023 and the published ones run through 2025Q3. Charge–petition estimates are associations
published earlier; none was computed here. The row was written after the look (V3-13). What was read has not changed.

## Entry 24: inputs and outputs, 2026-12-25

The row had no hashes at first. They were added later on the same day, together with the script.

| Input | Source | SHA-256 |
|---|---|---|
| `state_quarter_panel.csv` (`state`, `year`, `rc_count` only) | NLRB_Case_Analysis-2013-2025, commit `8b78bb9` | `44115d8d4e7d3bcdc8683615601ce8285da01705e232c7562459b4629d11a610` |
| `fig11b_all_rc_2015_2023_by_county.csv` | v2.3 repository, commit `047db68` | `669d3fd0065b8575e7cd09aa2e9d06d90bd87f045772d4afd45752595de7a978` |
| `t1_campaign_features.csv` | v2.3 repository, commit `047db68` | `f841b8518fb62162475307b29b3d084f6bd220d4affc2a9b59a2e5fa498dc3b8` |
| `cb_2018_us_county_5m.zip` | Census Bureau, GENZ2018 | `6d720bef52375aaefdcddb30c06985b6ed95c1a5fc0c2239ba3fbf7473dfad9a` |
| `cb_2018_us_state_5m.zip` | Census Bureau, GENZ2018 | `bffbc1c53e4e08fbaddb5c63ee314cf209b3ecc191f7af824ab3158b9a5f5c98` |

The first script (SHA-256 `37639df0af4d6fdebe21d7543df2db628f250d1df01d633fbb7f24f42af1049c`) had the numbers of charts
1 and 3 typed in. The version in the repository computes them from the files and gives the same images, pixel by
pixel. The three PNG files were then re-saved from that script, without the provenance metadata embedded in the first
files (V3-15). The pixels are identical. First files: `1ce1929459b8af37`, `77626dca62ab274e`,
`5f5f739336912d7c` (prefixes). Full hashes of the current files are in `figures/background/README.md`.

## Entries 25-26: county coding of petitions, 2026-12-25

Both rows were written after the look. No sealed file or column was opened, no 2024–2025 county value was read, and
nothing was joined with a predictor.

1. Entry 25, one-petition difference. The current and the earlier public version of the state × quarter file add up to
   593 and 594 petitions for 2015–2023. They differ in one of 180 state-quarters, Georgia 2022Q4 (7 and 8). What this
   does and does not explain is in `figures/background/README.md`.
2. Entry 25, coding gap. In v2.3, 519 of 594 petitions of 2015–2023 have a county (87.4%). At most 5 of them are Low
   tier, so the High/Medium share is between 86.5% and 87.4%, below the 90% that gate G1 asks for. This covers RC only;
   G1 also counts RM. By state, state totals minus mapped petitions: AL 11, GA 25, NC 21, SC 5, TN 12 (sum 74, because
   the state totals add up to 593). For 2015–2025 together, 93 of 764 petitions have no county; with the 75 above, this
   implies 18 of 170 for 2024–2025, a scalar share that §9 allows.
3. Entry 26. Rule tested on 21,778 complaint inspections with a known county: take all ZIP codes whose USPS city is the
   named city, add up their HUD `tot_ratio` by county (2021Q4 files), and pick the county with the largest share. Reference
   county: geocoded address where matched, otherwise the HUD county of the ZIP, so the check is partly circular for
   single-county ZIPs. With a share of at least 0.70, for cities in more than one county (4,503 inspections): 81.2%
   get a county and 93.3% of those are right. For cities that are not a Census place (1,723): 85.5% and 98.6%. With no
   minimum share the first group drops to 89.5% right. No NLRB data were used.

## Entry 27: check of amendment A11, 2026-12-25

The row was written before the output was read. Entry 26 was repeated with `src/petition_county.py`, which uses the v2.3
spelling rules for city names, so the groups differ slightly. With a share of at least 0.70, 80.8% of 4,387 inspections
in cities that span counties get a county, and 93.2% of those are right; for 1,976 inspections in cities that are not a
Census place it is 85.2% and 98.5%. No NLRB data were used.

## Entries 28-29: revised city step and share of petitions with a county, 2026-12-25

Both rows were written before the output was read, and both runs went through `src/look.py`. The full outputs are in
`outputs/looks/`. Entry 27 used the first version of step 4 and is replaced by entry 28.

1. Entry 28, city step. 6,378 OSHA inspections; 3,975 have an Exact match and only these are scored. On the development
   half (148 cities, 1,713 inspections) the rule picks 0.70, just above the target (92.5% right, target 92.45%). On the
   test half (167 cities, 2,262 inspections) 90.8% get a county and 95.8% of those are right (95% interval 91.6–98.0%).
   Cities in several counties: 94.5% (88.8–97.7%); not a Census place: 98.7% (95.2–99.8%).
2. Entry 28, old addresses. The current and the Census 2020 address files give the same county in all 4,858 cases that
   both match. The current file matches 85% of the 2013 addresses and 80% of the 2025 addresses.
3. Entry 29. 586 of 607 RC and RM petitions of 2015–2023 get a county (96.5%), above the 90% of G1. Lowest cells: 2015
   89.9% over all states, because of Georgia (19 of 27); Georgia over all years 91.1%. The run used a development copy
   of the database, which was deleted afterwards. HUD files of ZIP codes that no OSHA complaint needed were not
   available before 2021; the 2021Q4 file was used. No county count was printed.

## Entries 30-32: review of the county rule, 2026-12-25

The three rows were written before the outputs were read, but not committed before the runs (option `--uncommitted`).
Full outputs are in `outputs/looks/`. No rule for assigning a county was changed after these results.

1. Entry 30, denominators of entry 28. Test half: 2,262 inspections in 167 cities; 2,054 get a county, 208 do not (78 of
   them in cities with three or more candidate counties, 17 with two, 113 in cities HUD does not list); 1,968 of the
   2,054 are right (95.8%). The interval is wide because all inspections of a city share one answer, so there are 167
   independent units, not 2,054. By number of candidate counties: one 325 of 325; two 710 of 758 (93.7%, 85.0–97.9%);
   three or more 933 of 971 (96.1%, 88.2–98.8%).
2. Entry 30, area. If the known county is nonmetro, 145 of 166 are right (87.3%, 78.4–93.9%); if metro, 1,823 of 1,888
   (96.6%, 92.6–98.7%). The step is less accurate in nonmetro counties. Exact matches are not rarer there: 62.7% of
   inspections with a nonmetro HUD county have one, 62.5% with a metro county. Inspections without an Exact match get a
   county less often (79.9%, against 87.7%), and their accuracy cannot be known.
3. Entry 30, split. The seed of the split is `20261225` (`SPLIT_SEED` in `src/city_step_check.py`). With 1,000 other seeds
   the same rule picks 0.70 in 25.1% of the splits, 0.50 in 46.7% and 0.65 in 11.5%. The cut therefore depends on the
   split. It stays at 0.70 and is varied in a sensitivity analysis (A13).
4. Entry 30, step 3. For cities in exactly one county, 3,636 of 3,838 Exact matches are right (94.7%, 93.2–96.1%). These
   are only addresses in ZIP codes that span counties, the hard cases.
5. Entry 31. Between 2021Q4 and 2025Q4 the HUD county changes for 17 of 4,003 ZIP codes (0.42%), all of them among the
   1,256 ZIP codes in several counties (1.35%), and for 1 of 2,643 cities that step 4 can use. This is not an upper bound
   for the years before 2021. For those, the file of each year was compared with 2021Q4 for the ZIP codes that have one:
   0 to 0.46% a year for 2015–2020, 0.65% for 2014 and 1.63% for 2013.
6. Entry 32. Of the 21 petitions without a county, 17 are in Georgia. For 14 of these every candidate county is in the
   Atlanta metropolitan area; the other 3, and the 4 in other states, have no candidate county at all. None has a
   nonmetro candidate. The loss is thus mostly in one large metropolitan area that spans many counties, not in rural
   counties. For the 7 without a candidate nothing can be said about the area. In 20 of the 21 the employer address is in
   another city than the unit, so the address is not used; the last one has no address city.
7. Entry 32, use of the city steps. 330 petitions get a county from the geocoder, 151 from the ZIP code, 53 from step 3 and
   52 from step 4. The test-half accuracy weighted to the candidate counts of those 52 is 96.7%. This weights by the number
   of candidates only, not by area.

## Entry 33: page of a case outside the study states, 2026-12-29

The page of 09-RM-348668 was opened in a browser to see how nlrb.gov writes `Case Number`, `Date Filed` and `Location`. The
election result was visible on the same page. The case is in Ohio, so it is in no sample, count or model of this study. The look
was logged after it was made, not before, which breaks the rule of this file.

**[OPEN]** By whom the page was opened, and whether another case page was opened, is to be confirmed by the author.

## Entry 34: access test of nlrb.gov, 2026-12-30

The row was committed and pushed before the run (`6d341e2`). The full output is in `outputs/looks/`.

1. The robots.txt of nlrb.gov allows case pages, and the page came. The site did not refuse the script.
2. The script found the line `Case Number` twice on the page and stopped, as it should. No value was printed. It had searched
   the whole page. Behind the details of the case, a page has a block with lines of the same form for each tally of votes. The
   program that fills the database takes the details from the first block only
   ([`nlrb.py`](https://github.com/labordata/nlrb-scrapy/blob/9c877310710c195ce2a2d615f39a48bc2480ff4f/nlrb_scrapy/spiders/nlrb.py)),
   and so does the corrected code (V3-31).
3. That the second line belongs to a tally is likely but not checked, because the page was not opened to find out. Entry 35
   repeats the test.

## Entry 35: access test with the corrected code, 2026-12-30

The row was committed and pushed before the run (`e9285d0`). The full output is in `outputs/looks/`.

1. A script can read a case page. The page came with two blocks of lines. The script read the first one only and found
   `Case Number`, `Date Filed` and `Location` once each. No value was printed.
2. The robots.txt of nlrb.gov asks for at least 3 seconds between two pages. The scripts keep to this.
3. One page was read. Whether many pages in a row come as well will show in steps 3 and 4 of the run order.
