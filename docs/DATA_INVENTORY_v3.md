# Data inventory, v3 (pre-registration stage)

Status: draft, 2026-12-09; updated 2026-12-15 with direct checks of non-sealed predictor sources (access log entry 2) and
2026-12-16 with the OSHA extract and FAME comparison (access log entries 5–6).
No NLRB case data, 2024–2025 case pattern or election outcome was looked at. Every entry below comes from the publisher's documentation, cited in
the last column and in **Sources**. Items marked **unverified** could not be confirmed from an official page and must
be checked before the protocol is frozen.

The frozen v2.3 file `docs/DATA_SOURCES.md` (repository `NLRB_RC_Southern_Manufacturing`) was read, not changed.

## 1. Summary for the design

| Bundle | Usable at county × quarter | Not usable at county level |
|---|---|---|
| Economic grievance | QCEW wages, LAUS unemployment | BEA RPP (state, metro, nonmetro portion only) [8]; CPI (national, division) |
| Workplace grievance | OSHA complaint inspections; OSHA ITA (large establishments) | BLS SOII (state only; no Georgia after 2019) [14] |
| Exit options | Census QWI separations, turnover | — |
| Employer resistance | NLRB 8(a)(1)/(3) charges (WARN notices: sensitivity only, A4) | — |
| Diffusion | NLRB petitions and outcomes | — |

## 2. Inventory

| Dataset | Publisher / access | Period | Geography, frequency | Release lag, revisions | Disclosure, missingness, caveats | Sources |
|---|---|---|---|---|---|---|
| QCEW (employment, wages, establishments) | BLS open-data CSV slices, industry 10; extract in `data/raw/qcew/` with `MANIFEST.csv` and source hashes | Slices 2014Q1–2025Q4 (2013 not served as a slice; would need the annual archive) | County, state; quarterly | About 4.5–5 months after quarter end. Q1 published 5 times, Q2 4, Q3 3, Q4 2; revisions rarely exceed ±0.1% for employment and wages. Retrieved 2026-12-16 (latest vintage) | **Definitions (BLS classification pages):** own_code 5 private, 0 total covered; agglvl 71 county by ownership, 51 statewide by ownership; county 999 = Unknown or Undefined; disclosure_code blank or N. **Integrity checks (access log 7):** 0 duplicate keys; county count constant every quarter (AL 67, GA 159, NC 100, SC 46, TN 95); with no suppressed county, counties incl. 999 sum exactly to the state for employment, establishments and wages (gap 0.0000%); recomputed `avg_wkly_wage` matches within $1 in every disclosed cell. **Suppression:** private total suppressed in SC 1 county × 25 quarters (2014–2023), AL 6 counties × 7 quarters (2022–2025), GA 1 county × 1 quarter, NC and TN none; a 999 cell is suppressed alongside. **Suppressed cells are published as 0**: rule Q1 sets them to missing and flags them (`src/qcew_clean.py`, tests pass); no imputation | [1][2][3][4][31] |
| LAUS (labor force, unemployment rate) | BLS Public Data API v2 (free key); extract in `data/raw/laus/` with `MANIFEST.csv` | Extract 2014–2025, monthly | County (467), state; not seasonally adjusted | Substate data about 4–5 weeks after the reference month. At each year end, estimates revised for up to 5 previous years. Retrieved 2026-12-17 | Counties use the Handbook (building-block) method. **Integrity checks (access log 8):** every series has 144 months, no duplicates; **the only missing month is 2025 M10, in all 1,868 county series, footnote X** (lapse in appropriations; not collected retroactively [7]); labor force = employment + unemployment in all 66,781 county-months; published rate matches 100 × unemployed / labor force within rounding (0.05 pt); county sums equal the not-seasonally-adjusted state series within ±0.001% (labor force) and ±0.011% (unemployed). **Rules (`src/laus_clean.py`, tests pass):** L1 missing flagged, no imputation; L2 quarterly mean records `n_months` (2025Q4 = 2); L3 identity and additivity checks. File downloads (`download.bls.gov`, `www.bls.gov` xlsx) refuse scripted access; use the API | [5][6][7][32] |
| BEA RPP (regional price parities) | BEA; interactive tables, downloads | 2008 onward, annual | State, state metro and nonmetro portions, MSA. **No county RPPs** | Normally December, 12 months after reference year. 2024 data released 2026-02-19; next release 2026-12-10. 2008–2019 revised in December 2021 | County values require assigning MSA or nonmetro-portion RPPs, which adds measurement error. Sensitivity use only | [8][9] |
| OSHA enforcement (inspections) | DOL API v4 `OSHA/inspection` and `OSHA/related_activity` (free key); extract in `data/raw/osha/` with `MANIFEST.csv` | Extract: open_date 2013-01-02 to 2025-12-31, 103,534 inspections (AL 13,239; GA 22,727; SC 8,576; NC 37,320; TN 21,672); related_activity 74,188 rows for these inspections | Establishment; county from `site_zip`/address (no county field) | Catalog: daily; dataset updated 2026-06-03; retrieved 2026-12-15. Max 5 MB or 10,000 records per request; `in` filters over ~50 values are refused (HTTP 403) | **Definitions (DOL metadata):** `insp_type` B = Complaint; `insp_scope` A complete, B partial, C records, D no inspection; `owner_type` A private, B local, C state, D federal; `state_flag` "not populated". **Integrity checks (access log 5–6):** 0 duplicate `activity_nr`; 0 state mismatches; ZIP format errors ≤ 0.3%; `nr_in_estab` missing up to 10% (SC). **Jurisdiction:** `reporting_id` zero-padded to 7 digits; State Plan offices start `045` (NC 04537xx, SC 0454510, TN 04547xx), federal GA/AL 0418xxx; 6-digit values (missing leading zero) occur (NC 515). Rule is empirical, no official code table found. **External check:** state-plan counts with `insp_scope` ≠ D match FAME SAMM 7 (safety + health, federal FY) in all 33 state-years NC/SC/TN FY2015–2025 within ±2% (NC −0.1 to +0.3%, SC −1.0 to +1.8%, TN −0.1 to +1.8%); including D gives +1 to +19%. GA and AL (federal) have no FAME; no official state × year count found yet. **Comparability:** public-sector share of inspections TN 36%, GA/AL 0.2% (federal OSHA does not cover state and local government). Accidents coded `M` by federal offices, `A` also used by state offices. **Complaint grouping:** ≥ 99.6% of private B inspections link to a complaint (`rel_type` C); grouping inspections that share a complaint lowers counts 3–9% by state. `union_status` exists (post-treatment for organised sites; not used) | [10][11][12][20][21][25][30] |
| OSHA ITA (Form 300A summaries; 300/301 case detail) | OSHA; annual CSV | 300A 2016–2025; 300/301 2023–2025 | Establishment, aggregated to county; annual | 2025 file covers submissions 2026-01-01 to 2026-08-31 | Only establishments meeting size/industry rules must submit (250+, or 20–249 in listed industries; 300/301 from 100+ in listed industries since 2024). Counts not validated by OSHA; non-required submissions kept. Includes State Plan establishments | [13] |
| BLS SOII | BLS; state tables | Varies by state | **State only**; annual | Annual | **Georgia: no state data after 2019.** AL, NC, SC, TN: tables for 2023–2025 listed. State samples often too small for national detail. Sensitivity use only | [14] |
| Census QWI (hires, separations, turnover) | Census LEHD; API and bulk files | Release R2026Q4 (Nov 2026), checked in `version_qwi.txt`: AL 2001Q1, GA 1998Q1, NC 1992Q4, SC 1998Q1, TN 1998Q1 to **2026Q1** (firm age/size tables to 2025Q4) [29] | County, CBSA, WIA, state; quarterly. NAICS 5–6 digit only at state level | Latest data about 3 quarters behind the production quarter; firm age/size tables one quarter later. States released on a rolling basis; a state can skip quarters | Multiplicative noise infusion. Status flags: −2 no data, −1 not computable, 1 OK, 5 suppressed, 9 distorted value released, 11 aggregate withheld, among others. Missing values imputed and can change across runs [15, p. 8]. Voluntary and involuntary separations cannot be told apart. **Checked 2026-12-17 (R2026Q4, `data/raw/qwi/`):** all 10 source files match official md5; 0 duplicate keys; county list identical to QCEW; 2013–2025 all-industry private cells: no flag 5 except HirA 0.01%, no flag 9; manufacturing (31-33) flag 5 in 2.3% of county-quarters (GA 4–8% by year, TN 1–2%, NC 0–0.8%, AL and SC 0); EmpEnd, EmpS, Sep, EarnS flag −1 in the latest quarter (2026Q1) by construction; `Payroll` flag 5 in every public cell (not usable). County sum vs state ±0.002% (all industries); sector sum vs all industries ±0.36% where all sectors released. State QWI `Emp` vs QCEW month-3 employment of the prior quarter: −1.5% to +1.6%, except 2020Q2 (−4.6%); county gaps large (31% of counties with ≥10,000 jobs beyond ±5%), consistent with QWI weighting to QCEW only at higher aggregation [15, pp. 4, 19] | [15, 33, 34] |
| NLRB cases (RC, RM, CA) | labordata/nlrb-data nightly SQLite mirror of nlrb.gov; fallback nlrb.gov case search | About 2010 onward | Case, geocoded to county; continuous | Nightly mirror; repeated downloads can differ slightly, so the snapshot hash is recorded | Address placeholders in structured fields; RM petitioner is the employer; case handling stopped 2025-10-01 to 2025-11-12. **2024–2025 county patterns and all election outcomes are sealed until pre-registration** | [3] (v2.3 DATA_SOURCES.md) |
| WARN notices — Alabama | Alabama workforce WARN list | 1998–2026; 1,082 notices on one page (the year selector returns the same page) | Company, **city** (no county field); initial report date, planned start date, planned affected | Ongoing | City only. Type values "Closing \*" and "Layoff \*" are not defined on the page. Not used (A4) | [16, 35] |
| WARN — Georgia | TCSG WARN public view (from 2023-01-01) | Submitted 2023-01-17 to 2026-12-16; 296 notices. No official public list before 2023 found [26] | List: WARN ID, company, submitted date, total affected. Entry pages: county, ZIP, NAICS (often blank), separation dates, union-represented flag; also contact names and phones (not stored) | Ongoing | WARN ID sequence has gaps; 98 entries put a GA county in the out-of-state county field; multi-location notices give the first location's county only. Not used (A4); union field never used | [17, 26, 27, 35] |
| WARN — North Carolina | NC Commerce annual WARN summary reports (PDF) | 2014–2025, plus 2026 list | **2014–2017: city only**, notice date, effective date, affected, type. **2018 onward: county**, WARN number, notice, received and effective dates, affected at location, address | Annual archive; 2025 file dated 2026-07-17 | **Checked 2026-12-17:** parsed counts and employee sums equal every report's own totals (12 of 12 years); one source date typo (2016); one row per notice × location from 2018; out-of-state locations `N/A`. Sensitivity use (A4) | [18, 35] |
| WARN — South Carolina | SC DEW / SC Works PDF reports | Reports for **2013–2026** (corrects the earlier "from 2015") | **2013–2021: city only**, projected date, positions, type, NAICS; no notice date. **2022 onward: county**, notice date, layoff date, impacted, type, address | Report reissued during the year | **Checked 2026-12-17:** 2022 on, merged table and text rows equal each report's "Total WARN" header; table extraction alone drops rows. 2024 report list (56, 5,439) differs from its own county summary (50, 4,940). 2022 and 2023 reports end 12/15 and 11/28; 2024 report runs to 2025-03-07 and overlaps 2025. Served at `scworks.org` (not `www.`). Sensitivity use 2022–2025 (A4) | [23, 28, 35] |
| WARN — Tennessee | TN Department of Labor WARN reports | Posted 2021–2026; 189 entries | Posting date, company, county (sometimes several or out of state), affected workers, closure/layoff date, notice number | Ongoing | **Notice-number gaps:** 2022 only #1–5 listed, 2023 #1–31 missing, 2024 #1–25 missing; one number used twice. Not used (A4) | [24, 35] |

## 3. Implications recorded for the protocol

1. BLS SOII and BEA RPP carry no county variation; they stay sensitivity-only, as `docs/PROTOCOL.md` already states.
2. `osha_complaint` (recommended definition): private (`owner_type` A), complaint (`insp_type` B), inspected
   (`insp_scope` A, B or C; D excluded, as in FAME SAMM 7), counted once per complaint group (`related_activity`
   `rel_type` C). Sensitivities: D included; ungrouped counts. State Plan vs federal differences are absorbed by state
   fixed effects; GA/AL counts have internal checks only. Completeness by state and year is counted in the feasibility
   check (counts only, no outcome relation).
3. LAUS October 2025 is missing at least for metro areas; the rule for 2025Q4 (2-month average or flag) must be fixed
   before freezing.
4. WARN coverage differs by state: AL 1998 on (city only), NC 2014 on (county from 2018), SC reports 2013 on (county
   from 2022), TN 2021 on with notice-number gaps, GA 2023 on. Only NC reconciles with its own report totals in every
   year. **Decision (A4, 2026-12-17):** WARN is dropped from the primary set and used only as a sensitivity predictor in
   NC 2014–2025 and SC 2022–2025.
6. QWI covers the 2024–2025 holdout in all five states as of release R2026Q4.
7. QWI rules (`src/qwi_clean.py`): flag 5 → missing + `qwi_suppressed_<var>`, no imputation; latest-quarter flag −1 → `qwi_not_yet_available_<var>`, kept distinct from suppression; state rows separated by `geo_level`; `Payroll` dropped. The ±2% external check against QCEW is applied at state level only. Because imputed values can change across releases, the registered QWI vintage is pinned (A3).
8. ZIP→county (OSHA): ZIP not in a 2020 ZCTA for 1.4–2.6% of private inspections; 30–47% sit in multi-county ZCTAs and 16–26% have a dominant county below 90% of land area (`data/raw/geo/`). Primary assignment: HUD crosswalk county with the largest business-address ratio; multi-county ZIPs cross-checked by address geocoding [36]. Geocoding check (2026-12-18): 80.8% of those inspections match an address (AL 68%); the geocoded county equals the area-dominant county for 89.4% of matches. HUD assignment (2026-12-18, `data/raw/hud/`): ZIP not in HUD ≤ 0.35%; HUD county agrees with the geocode for 92.4% of matched multi-county-ZIP complaints (96.9% where the business ratio ≥ 0.9). Rule: largest `bus_ratio` in the inspection year's Q4 file; ratio kept; low-ratio exclusion and fractional allocation are sensitivities.
9. First-quarter lags (2026-12-18): the first model quarter 2015Q1 needs 2013Q4 for `g_wage` and `d_unemp`. QCEW 2013 was added from the annual archive (`data/raw/qcew/qcew_i10_5states_2013.csv`); LAUS 2013 was pulled through the BLS API on 2026-12-18 (`data/raw/laus/laus_county_2013.json`, `laus_state_nsa_2013.json`; G0 PASS, `d_unemp` missing 0%). Status in `docs/G0_CHECKLIST.md`.
5. QWI and QCEW lags fit the rolling-origin design only if predictors are lagged at least one quarter beyond release.

## Sources

1. BLS, QCEW release calendar: https://www.bls.gov/cew/release-calendar.htm
2. BLS, QCEW revisions: https://www.bls.gov/cew/revisions/
3. v2.3 `docs/DATA_SOURCES.md` (cites BLS CSV data slices and labordata/nlrb-data README)
4. BLS Handbook of Methods, QCEW presentation: https://www.bls.gov/opub/hom/cew/presentation.htm
5. BLS, LAUS FAQ: https://www.bls.gov/lau/laufaq.htm
6. BLS Handbook of Methods, LAUS presentation: https://www.bls.gov/opub/hom/lau/presentation.htm
7. BLS, Metropolitan Area Employment and Unemployment, release of 2026-01-16: https://www.bls.gov/news.release/archives/metro_01162026.pdf
8. BEA, Methodology for Regional Price Parities (§3.1, §4.27, §5.1–5.4): https://bea.gov/sites/default/files/methodologies/Methodology-for-Regional-Price-Parities_0.pdf
9. BEA, Regional Price Parities by State and Metro Area: https://www.bea.gov/data/prices-inflation/regional-price-parities-state-and-metro-area
10. OSHA, Data and Statistics: https://www.osha.gov/data
11. Data.gov, DOL Enforcement Data – Inspection: https://catalog.data.gov/dataset/dol-enforcement-data-inspection
12. OSHA, Approved State Plans: https://www.osha.gov/stateplans/approvedstateplans
13. OSHA, Establishment-Specific Injury and Illness Data: https://www.osha.gov/Establishment-Specific-Injury-and-Illness-Data
14. BLS, IIF state data: https://www.bls.gov/iif/state-data.htm
15. Census LEHD, QWI 101: https://lehd.ces.census.gov/doc/QWI_101.pdf
16. Alabama WARN list: https://workforce.alabama.gov/warn-list/?warn-year=
17. TCSG, Georgia WARN portal: https://www.tcsg.edu/warn/
18. NC Commerce, WARN summary report archives: https://www.commerce.nc.gov/documents/warn-summary-report-archives
19. warn-scraper source list (third party, used only to locate state pages): https://warn-scraper.readthedocs.io/en/latest/sources.html
20. OSHA, Inspection Detail Definitions: https://www.osha.gov/data/inspection-detail-definitions
21. OSHA, Inspection Information Search Help: https://www.osha.gov/help/inspection-search-help
22. IRE, OSHA data file layout (secondary): https://www.ire.org/wp-content/uploads/2019/03/OSHA.txt
23. SC DEW, 2025 South Carolina WARN report (12/29/2025): https://www.scworks.org/sites/scworks/files/2025%20South%20Carolina%20WARN_Report%2012292025.pdf
24. TN Department of Labor, WARN and closure/layoff reports: https://www.tn.gov/workforce/general-resources/major-publications0/major-publications-redirect/reports.html
25. DOL API user guide (2024-08-05) and API metadata for `OSHA/inspection`, retrieved 2026-12-15 (registered key; key not stored). Guide: https://dataportal.dol.gov/pdf/dol-api-user-guide.pdf
26. Georgia DOL, Rapid Response notice (2022-12-31): https://dol.georgia.gov/blog/rapid-response
27. TCSG WARN public view: https://www.tcsg.edu/warn-public-view/
28. SC Works, 2015 layoff notifications: https://scworks-dev.sc.gov/sites/scworks/files/content/2015_layoff_notifications.pdf
29. Census LEHD, QWI latest release (per-state `version_qwi.txt`): https://lehd.ces.census.gov/data/qwi/latest_release/
30. OSHA FAME reports, FY2015–2025: https://www.osha.gov/stateplans/famereport/NC, .../SC, .../TN (comparison table `data/raw/osha/fame_samm7_comparison.csv`)
31. BLS QCEW classification pages: https://www.bls.gov/cew/classifications/ownerships/ownership-titles.htm, https://www.bls.gov/cew/classifications/aggregation/agg-level-titles.htm, https://www.bls.gov/cew/classifications/areas/area-guide.htm
32. BLS API FAQ (limits) https://www.bls.gov/developers/api_faqs.htm; series ID format https://www.bls.gov/help/hlpforma.htm
33. LEHD schema V4.14.0 (flags, variables, ownership, industry): https://lehd.ces.census.gov/data/schema/V4.14.0/ (copies in `data/raw/qwi/schema_V4.14.0/`)
34. LEHD QWI release R2026Q4 archive and md5sum files: https://lehd.ces.census.gov/data/qwi/R2026Q4/
35. WARN snapshot and integrity results: `data/raw/warn/README.md`, `MANIFEST.csv`; reconciliation files `nc/nc_reconciliation.csv`, `sc/sc_2022on_reconciliation.csv`
36. Census 2020 ZCTA5–county relationship file: https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/ ; HUD USPS Crosswalk API: https://www.huduser.gov/portal/dataset/uspszip-api.html (type 2 = zip-county; state/All queries only from 2021Q1)
