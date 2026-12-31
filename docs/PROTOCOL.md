# Analysis protocol, version 3.0 (draft, not yet preregistered)

`config/prereg.yaml` is the machine-readable version of this document and wins if the two disagree. Version 3.0
follows the frozen v2.3 study (github.com/yechansota/NLRB_RC_Southern_Manufacturing, frozen 2026-12-08 in descriptive
mode). No v2.3 file is changed; definitions reused from v2.3 cite the v2.3 section. This draft was written before
any outcome–predictor association was computed in this study and before any sealed data (section 9) were opened; what the
author's earlier projects had already reported is disclosed in section 9. Every look at
study data is logged in `docs/DATA_ACCESS_LOG_v3.md`. Status: design decisions D1–D10 (section 13) were approved by
the author on 2026-12-09; the protocol becomes binding when it is registered and the repository is frozen.
Amendment A1 (2026-12-09, before any v3 feasibility check was run) resolves conflicts between the feasibility rules
(section 10) and the seal (section 9); the feasibility plan is `docs/FEASIBILITY_PLAN.md`. Amendment A2
(2026-12-09, same stage) fixes six cross-check findings: PostCemex identification in rolling origins (section 4),
outcomes judged on RC/RM cases only (section 5), minimum snapshot date (section 2), sealed construction of 2024–2025
campaign and lag measures (section 9), unclassified manufacturing in Stage 2 (section 5) and timing of the spatial
permutation (section 7).
Amendment A3 (2026-12-17, before any outcome was seen) pins the data vintage of every predictor source at
registration (section 2). Amendment A4 (2026-12-17, same stage) moves WARN from the primary resistance bundle to
a sensitivity analysis after the WARN integrity checks (sections 6 and 11). Amendment A5 (2026-12-18, same stage)
fixes `qwi_sep` as the published QWI `SepBegR` with its status-flag rules (section 6). Amendment A6 (2026-12-23, same
stage; test definitions added 2026-12-24) applies a Holm adjustment to H1–H3, defines their test statistics and fixes
the bootstrap and permutation seeds (sections 7 and 8).
Amendments A7, A8 and A9 (2026-12-23, before any outcome was seen) fix the county rule of `osha_complaint` (HUD
ZIP-county crosswalk, sections 2 and 6), its form (empirical Bayes rate, section 6) and the use of QWI status
flag 10 (section 6). Amendment A10 (2026-12-24, same stage) fits the state priors of `osha_complaint` by
exposure-weighted moments (section 6). Amendment A11 (2026-12-25, before any 2024–2025 county pattern or outcome was
seen) fixes how a petition gets its county, with one scripted rule for all filing years (sections 4, 10 and 11). Amendment A12 (same day and stage) revises
its city step and the checks on it. Amendment A13 (same day and stage) adds a report by state and year to gate G1 and
four sensitivity analyses for petitions without a county (sections 10 and 11). Amendment A14 (2026-12-29, same stage) applies
campaign rule 2 from the day of the first petition instead of after 180 days (section 3). Amendment A15 (same day and stage)
keeps the outcome rule for campaigns with several petitions and adds the outcome of the first petition as a sensitivity
analysis (sections 5 and 11). Amendment A16 (same day and stage) fixes which petitions set the outcome of a campaign, when it
is `open`, and how campaigns that go on in 2026 are completed (sections 3, 5, 9, 10.1 and 11). Amendment A17 (same day and
stage) fixes when a campaign ends, what RD cases do, when a cluster starts, and how unions and employer names are compared
(sections 3, 5, 10.1 and 11). Amendment A18 (same day and stage) deals with how the source database is filled: totals on street
addresses in gate G1, a sensitivity analysis without them, a comparison with published national totals, and petitions that
lack a state (sections 4, 10, 10.1, 11 and 12). Amendment A19 (same day and stage) settles which industry codes count, what the
second coder judges and when, the comparison of 65 cases with nlrb.gov, and which states the seal on results covers (sections 3,
4 and 9 to 12). Amendment A20 (same day and stage) fixes when petitions of 2024–2025 are coded for `manufacturing` (sections 9
and 10). Amendment A21 (same day and stage) changes where the state of a petition comes from if the database has none (sections
2, 4, 9, 10.1, 11 and 12). Amendment A22 (2026-12-30, same stage) lets predictors made of cluster starts use only petitions
filed by the last day of their window (sections 3, 4, 6, 7, 11 and 12). Amendment A23 (same day and stage) settles how petitions
are drawn for the second coder, what the coders use and enter, and which κ is compared with 0.6 (sections 3 and 9 to 12).
Amendment A24 (same day and stage) fills gaps that showed when the scripts for gates G2 to G4 were written: charges without a
state, the HUD file of the ZIP step, the variables of Stage 2, and what gates G3 and G4 count (sections 4 to 7 and 9 to 12).
Amendment A25 (same day and stage) adds a sensitivity analysis that also counts charges with an 8(a)(5) allegation (sections 11
and 12).
Amendment A26 (same day and stage) sets how recent starts enter the forecasting models, adds `region_lag` to the Stage 1 baseline,
and says how two primary results are judged if gate G5 finds too little power (sections 4, 7, 8 and 10 to 12). Amendment A27 (same
day and stage) settles details of the other Stage 1 comparisons, of H1 to H3 and of the lead placebo (sections 6, 7 and 12).
Amendment A28 (same day and stage) says how a closing reason becomes an outcome, adds a weak penalty to the models of Stage 2 and
settles their details, and says how links that the second coder rejected are taken out (sections 5, 8, 11 and 12).

## 1. Question and estimand

**Question.** In five Southeastern states (GA, AL, SC, NC, TN), where and when are union organizing attempts made,
and what separates attempts that end in certification from those that do not?

**Central comparison.** Do competing theory bundles improve out-of-sample forecasts of Southern organizing over a
baseline, and in particular, does spatial diffusion (Hedström, 1994) improve them?

- The estimand is a difference in out-of-sample predictive performance, measured with proper scoring rules.
  Explaining and predicting are different questions (Shmueli, 2010); no coefficient and no forecast gain is
  interpreted causally.
- Outputs are group-level (county, campaign type) only. No workplace-level forecast or risk score is produced
  (section 12).

## 2. Scope, period and data snapshot

| Item | Specification |
|---|---|
| States | GA, AL, SC, NC, TN (all right-to-work; no RTW variation within the study area) |
| Case types | RC and RM petitions; RD cases are used only as context when building campaigns |
| Industries | All. Manufacturing (NAICS 31–33) vs non-manufacturing is a preregistered subgroup |
| Outcome period | 2015Q1–2025Q4 |
| History window | 2013Q1 onward, so every 8-quarter window is complete in 2015Q1 (v2.3 §2) |
| Training and rolling checks | 2015–2023 |
| Sealed holdout | 2024–2025 |
| Exclusion | 10-RC-305694, an NLRB system test record (v2.3 `nlrb.exclude_cases`) |
| NLRB source | One labordata/nlrb-data snapshot, pinned by SHA-256; snapshot date recorded at registration and no earlier than 2027-01-01, so that every 2025 filing has a complete 365-day Stage 2 horizon (A2). For petitions without a state, city and state from their case pages on nlrb.gov; this file is pinned by SHA-256 as well (A21) |
| Predictor snapshots | Every predictor source (QCEW, LAUS, OSHA enforcement, QWI, state WARN, HUD ZIP-county crosswalk; A7) pulled once, within 14 days before registration; retrieval time (UTC), SHA-256, request and latest release date seen recorded in `data/raw/<source>/MANIFEST.csv`; no re-pull after registration; later vintages (for example the LAUS annual benchmark or QCEW quarterly revisions) only as sensitivity; the 2026-12 extracts are development snapshots for integrity checks only (A3) |

Known sizes from the v2.3 access log (entries 4 and 6): 943 RC/RM cases in 2013–2025 after the exclusion; 764 RC
petitions in 2015–2025; 900 v2.3 campaign episodes; 628 election tallies. These counts are used only for the
feasibility checks in section 10.

2020 (representation elections suspended 19 March–3 April 2020; NLRB, 2020) and 2025Q4 (federal shutdown,
1 October–12 November 2025) are flagged, not dropped. Dropping them is a sensitivity analysis.

## 3. Campaign construction

Campaigns are the unit of Stage 2 and the building block of the diffusion and history measures in Stage 1. The
rules use case-record fields only, never outcomes. Only RC and RM petitions join anything (A17).

1. **Base episode** (from the v2.3 `episode_id`): petitions of the same normalized employer, unit city, state and petitioner,
   each filed at most 180 days after the one before, share one campaign.
2. **Repeat petitions in one county**: same employer, facility county and national union, each petition at most 365 days
   after the one before → same campaign, also when the unit cities differ (A14, A17).
3. **Multi-site campaigns** (for example Starbucks): same employer brand and same national union, petitions in the same
   state within 90 days → one `campaign_cluster`; each site's campaign stays a `campaign` inside it.
   Sites in one county that file under one employer name are already one campaign under rule 2 (A14).
4. **Military-installation contractor clusters**: different contractor employers at the same installation (address
   or place match), same national union, within 180 days → one `campaign_cluster`.

- **End of a campaign** (A17): a campaign holds petitions filed at most 365 days after its first one. The next petition that
  rules 1 and 2 would join starts a new campaign. Clusters have no such limit, so a wave of petitions by one brand without a
  gap of more than 90 days counts as one start.
- **National union** (A17): rules 2 to 4 compare the national union of the petitioner, taken from a list of public names in
  `config/campaign_names.yaml`. A union that is not on the list counts under its name as filed. Rule 1 compares the name as
  filed, as v2.3 does.
- **Employer names** must be equal after cleaning. Names that are nearly equal are joined in a sensitivity analysis only (A17).
- **RD cases** (A17) are placed with the petitions of their base episode for context. They change no campaign, start or
  outcome. RD cases without such a petition are units of their own and are counted apart.
- A `campaign_cluster` start is the filing date and facility county of its first RC or RM petition (A17). Stand-alone
  campaigns are clusters of size one.
- **Starts as predictors** (A22). A later petition can join two clusters, and the start of the younger one is then gone.
  Predictors therefore count starts as they stood on the last day of the window in which they are counted: only petitions
  filed by that day build the clusters. Otherwise a petition of the forecast quarter could change the predictors of that
  quarter. Stage 1 outcomes, the campaigns of Stage 2 and the secondary outcome "campaign-cluster starts" use the whole
  snapshot.
- Thresholds (180/365/90 days) are varied in sensitivity analyses (section 11).
- RC and RM petitions filed in 2026 are read only to complete campaigns that started by 2025-12-31 (A16). They enter no
  Stage 1 count, change no cluster start and start no campaign. Without them, campaigns of 2025 would miss later petitions
  that campaigns of earlier years have. Their HUD county step uses the 2025Q4 files.
- Name normalization and matching rules go in the v3 coding manual.
- A second coder codes a random 10% of the RC petitions and of the RM petitions, at least 20 RM, and every petition whose industry
  the author marked as unclear (A23), and judges all pairs that the rules joined and up to 100 others (A19). Coders who saw
  machine-generated suggestions are excluded.

## 4. Stage 1: attempts (county × quarter)

- **Outcome** `Y_ct`: RC + RM petitions filed in quarter t with facility county c, all industries, counted per case.
  Only petitions with a county under the rule below count (High and Medium tiers).
- **County of a petition** (A11; `src/petition_county.py`). One scripted rule for all filing years, so that training and
  holdout years are measured the same way. The first step that gives a county inside the case state is used:
  1. Census geocoder match of the street address, if the address is consistent with the unit city.
  2. HUD county of the address ZIP code by the A7 weights (section 6), under the same condition. HUD file: as in step 4 (A24).
  3. Unit city that is a 2020 Census place in exactly one county.
  4. All ZIP codes whose USPS city is the unit city: the county with the largest share of their summed business
     ratios (the A7 weight), if that share is at least 0.70. HUD file: Q4 of the filing year; 2021Q4 for earlier
     years, because whole-state files start in 2021. HUD gives shares within a ZIP code, not address counts, so every
     ZIP code of a city counts the same.

  An address is consistent if its city and state match the unit city and state, or if its HUD county is one of the
  unit city's counties; this keeps headquarters addresses out. The rule also applies to RD cases and to the CA charges
  in `ca_a13`.
  The geocoder uses the current address file for all years. For OSHA inspections of 2013–2025 the current and the
  Census 2020 address files gave the same county in all 4,858 cases that both matched, and the match rate was not lower
  for early years (access log 28). Both files are recent, so an address that was renamed or renumbered before 2020 is not
  tested. The answers are saved with their SHA-256 at registration.
  The 2021Q4 HUD file stands in for earlier years in steps 2 and 4. For ZIP codes with an own file, the county of the 2015–2020
  file differs from 2021Q4 in 0 to 0.46% of ZIP codes a year (access log 31).
  Accuracy of step 4, tested on OSHA addresses in cities it was not tuned on: 2,054 of 2,262 inspections get a county and
  1,968 of these (95.8%) the right one; in nonmetro counties 145 of 166 (87.3%) (access log 30).
  Step 1 needs a street address. The source database takes street addresses from files that the NLRB released, the last one added
  on 2025-11-12 ([commit](https://github.com/labordata/nlrb-data/commit/483d185d755b06fb43d54dbec4c45d57bb112adb)),
  so petitions filed later can lack one. It attaches them by the exact name of the party
  ([code](https://github.com/labordata/nlrb-data/blob/f6bc7e1abd20898695e9e454f453aa010e4b63be/scripts/participant_full_address.sql)),
  so a petition whose name was stored twice (V3-24) lacks one as well. An RM petition can lack one, because the employer is also
  the petitioner and the released record then holds the name twice. The county of such petitions rests on the ZIP code or the
  city. In the development snapshot step 1 gave the county of 330 of 607 petitions of 2015–2023 (access log 32). Gate G1
  therefore reports, for 2015–2023 and for 2024–2025, how many petitions have a street address and how many counties come from
  each step, for all years and states of the period together. For 2015–2023 it also reports how often steps 2 to 4 alone find the
  county of an exact geocoder match, a measure of their accuracy. A sensitivity analysis leaves step 1 out for all years
  (section 11) (A18).
- **Petitions without a state** (A18, A21). The source database takes city and state of a case from the search of nlrb.gov
  ([code](https://github.com/labordata/nlrb-scrapy/blob/9c877310710c195ce2a2d615f39a48bc2480ff4f/nlrb_scrapy/spiders/nlrb.py#L200-L219)).
  If the search does not list the case, both stay empty or are erased; petitions of all years can be concerned (V3-27). A
  selection by state misses such petitions without any sign. An RC or RM petition without a state therefore takes city and state
  from
  1. the line `Location` of its case page on nlrb.gov (`src/missing_state.py`; only the case number and the Location are stored);
  2. if that gives none, the address of its employer, if all employer records that have a state name the same one. The city is
     taken in the same way, unless the database has it.

  A petition that gets no state from either stays out and is counted. For petitions filed in 2024 or later, step 1 waits until
  registration and the code freeze; step 2 is used until then. RD cases serve as context only and use step 2. CA charges use step 2
  as well; their employer is the charged party (A24). G0 prints how many RC and RM petitions of the whole country have no state, one
  number for 2015–2023 and one for 2024–2025. For petitions of 2015–2023 that have a state, G1 reports how often each step gives the
  right one: step 1 in the 65 cases of section 10.1, step 2 in all of them.
- **Petitions without a county** are left out of `Y_ct`, `own_lag` and `diff_w`. They are never imputed. Their number is
  reported by year and state for 2015–2023, and as one share for 2024–2025 until unsealing. Counts and
  `diff_w` are therefore too low in the counties these petitions belong to. If they cluster, for example in rural or
  unincorporated places or in cities that span counties, this is selection, not random loss. In the development
  snapshot 21 of 607 petitions of 2015–2023 have no county: 14 can only be in the Atlanta metropolitan area, 7 have no
  candidate county, and none has a nonmetro candidate (access log 32). Counts in Atlanta-area counties are therefore
  somewhat too low. Three checks address it: the analyses without Georgia and without flagged
  state-years (sections 10 and 11), the random-county sensitivity analysis (section 11), and after unsealing a
  comparison by state of the share with a county in 2015–2023 and 2024–2025 (section 10). Hand-coded counties are used only in a sensitivity
  analysis (section 11). In Stage 2, a campaign without a county has no county predictors; it is left out of the bundle
  comparisons and counted.
- **Secondary outcomes**: RC only; campaign-cluster starts; unique employers, that is the different employer names, after cleaning
  (section 3), among the RC and RM petitions of a county and quarter (A24).
- **Exposure**: offset ln N_{c,t-1}, QCEW private establishments, all industries (own_code 5). Establishment counts
  are never suppressed (v2.3 §3.2).
- **Subgroup**: manufacturing vs non-manufacturing petitions, coded with the v2.3 coding manual. The analysis rests on codes of
  tier High and Medium; a Low code counts as unclassified, and a sensitivity analysis counts it as well (A19). Cases that cannot
  be classified are dropped from the subgroup analysis only.

**Forecasting model.**

```
log E[Y_ct | .] = ln N_{c,t-1} + alpha_{s(c)} + tau * trend_t + sum_{q=2..4} kappa_q * 1[qtr_t = q]
                  + lambda * PostCemex_t + gamma * ln(1 + own_lag_ct) + delta * ln(1 + region_lag_t) + x_{c,t-L}' beta
```

- `alpha_s`: state fixed effects. County fixed effects give a forecast of zero to counties with no petition in the
  training data, so a later petition there gets an infinite log score; they are a sensitivity analysis.
- Year-quarter fixed effects cannot be projected to a test period (v2.3 §8). Common shocks enter through the trend,
  quarter-of-year terms, `region_lag_t` and `PostCemex_t = 1[t >= 2023Q3]` (*Cemex Construction Materials Pacific*, 372 NLRB No. 130,
  25 August 2023). Only two post-Cemex quarters fall in the 2015–2023 training data, so `lambda` is weakly identified;
  this is reported. In rolling origins whose training data contain no post-Cemex quarter (test years 2018–2023),
  `PostCemex` is dropped and lambda is set to 0 in the test year (A2).
- `own_lag_ct`: campaign-cluster starts in county c in [t-4, t-1], as they stood at the end of quarter t-1 (A22). Allowed
  because the model has no county fixed effects (a lagged outcome in a county-FE Poisson model violates strict exogeneity;
  Wooldridge, 1997).
- `region_lag_t` (A26): the sum of `own_lag` over all counties of the five states, so one number for each quarter. Section 8 gives
  the reason.
- **Recent starts enter as ln(1 + number)** (A26): `own_lag`, `region_lag`, `diff_w`, and `diff_same` and `diff_other` for H1. With
  the number itself, each further start multiplies the forecast by the same factor. The forecast then runs far too high when there
  are more starts than in the training years, and the number of petitions in the whole country did rise, from 2,510 in fiscal year 2022
  to 3,286 in 2024 (`docs/DATA_INVENTORY_v3.md`, source 38). Count models for time series and networks use this form
  (Fokianos & Tjøstheim, 2011; Armillotta & Fokianos, 2023). The explanatory model keeps the numbers.
- **Explanatory companion model**: the same terms with year-quarter fixed effects, estimated by PPML (Santos Silva &
  Tenreyro, 2006) with county-clustered errors. Coefficients are reported; no hypothesis decision rests on them.
- **Predictive distribution**: NB2, dispersion estimated on the training data. Poisson is a sensitivity analysis. Each model has its
  own dispersion, fitted together with the coefficients by maximum likelihood. A state without a petition in the training data gets
  no forecast; its cells are left out of the gain and counted (A26).

## 5. Stage 2: outcomes (campaign)

Stage 2 forecasts how a campaign ends from information available at its first filing. Elections are held where a
union expects to win, so elections are a selected sample (Farber, 2001); withdrawal and dismissal are therefore kept
as a separate outcome.

Outcomes are judged on the campaign's RC and RM cases only; RD cases in a campaign never set its outcome (A2).

| Outcome | Definition (case closing data) |
|---|---|
| `certified` | Certification of representative issued in any case of the campaign |
| `lost` | Certification of results (union lost), or an RM election lost by the union, and no certification in the campaign |
| `withdrawn_dismissed` | All cases closed by withdrawal or dismissal, and no certification (A28; was: before a tally) |

- **From closing reason to outcome** (A28): the text of the closing reason alone gives the class of a case, by the words listed in
  `prereg.yaml`. A petition that was withdrawn or dismissed after a vote is `withdrawn_dismissed`; such campaigns are counted. The
  closing reasons are sealed, so the list was written without reading them. If a text fits no class or more than one, the
  script stops and shows this text, without case numbers and without counts. Its class goes into the deviation log and into
  `prereg.yaml` before any outcome is counted.
- **Several petitions in one campaign** (A15): the primary outcome follows the table, in its order. One certified case makes
  the campaign `certified`, whatever happened at its other sites. More sites give more chances to win, and the number of
  sites is not known at first filing, so section 11 repeats Stage 2 with the outcome of the first petition only.
- **Petitions that set the outcome** (A16): the RC and RM petitions of the campaign filed at most 180 days after its first
  one. Each has at least 185 days to end. A later petition stays in the campaign but does not change its outcome. A petition
  filed after day 365 starts a new campaign with an outcome of its own (A17).
- **Fixed horizon**: outcome = status 365 days after the first RC or RM petition (A16; an earlier RD case does not start the
  clock). A campaign is `open` if none of these petitions is certified by then and at least one is still open (A16). `open`
  campaigns are left out of the primary analysis and counted; those with a closed petition are also counted apart. The 2025 Board quorum gap (section 5.1) and the 2025 shutdown may
  concentrate open cases in 2024–2025.
- **Recognition outside an election** (Cemex bargaining order, voluntary recognition) is coded separately when the
  case record shows it, and merged into `certified` in the primary analysis.
- **Predictors** are known at first filing: county variables at t-L; log petitioned unit size; RC/RM; manufacturing;
  union affiliation family. Campaigns whose industry cannot be classified take `manufacturing = unknown` as a third
  level; their share is counted at feasibility gate G4 (A2).
- **Campaign variables** (A24): the first RC or RM petition of a campaign gives its county and its variables; of several petitions
  filed on that day, the one with the lowest case number.
  - Unit size is the number of employees on this petition. If it is empty or 0, the campaign is left out of Stage 2 and counted. If
    more than 35% of the campaigns with a county lack it, in 2015–2023 or in 2024–2025, the variable is not used; limit and periods
    are those of gate G3. The number comes from the same search of nlrb.gov as the state, so petitions without a state in the
    database lack it as well.
  - Union affiliation family: each national union with at least 30 petitions with a county in 2015–2023 is a family of its own, as
    in H1; all others form one.
- **Model**: multinomial logit (reference `certified`), state FE + trend + PostCemex. Campaign-level predicted
  probabilities are used only to compute scores and are never stored or released.
- **Weak penalty** (A28): if a union won or lost all of its campaigns in the training years, the usual estimate of its coefficient
  does not exist (Albert & Anderson, 1984). All models of Stage 2 therefore have the same penalty, a normal prior with mean 0 and SD
  2.5 on each coefficient but the constants, with columns scaled to SD 1 in the training rows. Gelman et al. (2008) propose a Cauchy
  prior with scale 2.5 for this problem, on inputs that are not binary scaled to SD 0.5. The normal prior and the scaling to SD 1 are
  the author's choice; with a normal prior there is always a single solution.
  Each state, union family and level of `manufacturing` has a column of its own.
- **Employer-resistance timing (descriptive, not a forecast)**: the distribution of 8(a)(1)/(3) charge dates against
  the same employer in [-180, +180] days around the first filing, by campaign type. Post-filing charges are never
  predictors. The distribution by outcome is computed only after unsealing.
- **Post-filing process variables** (days to election, unit-scope disputes, requests for review, blocking charges)
  drive outcomes in practice but are not known at filing; they are excluded from forecasts and described after
  unsealing.

### 5.1 Legal regime changes inside the study period

These events are common shocks. They are documented, not modeled one by one, and the holdout is read in their
light.

| Date | Event | Source |
|---|---|---|
| 2022-12-14 | *American Steel Construction*, 372 NLRB No. 23, restores the *Specialty Healthcare* unit standard | Littler (2022) |
| 2023-08-25 | *Cemex* bargaining-order standard; RM share of RC+RM rises from 1.8% to 7.1% (v2.3 log entry 6) | v2.3 protocol |
| 2023-12-26 | 2023 representation-case procedures rule takes effect | NLRB (2023) |
| 2024-11-13 | *Amazon.com Services LLC* bans mandatory captive-audience meetings, prospectively | NLRB (2024) |
| 2025-01 to 2025-12-18 | Board without a quorum for most of 2025 (member removed January 2025; quorum restored with Senate confirmations on 18 December 2025) | Morgan Lewis (2025) |
| 2025-10-01 to 2025-11-12 | Federal shutdown; NLRB case handling stopped | NLRB FY2026 |

The 2024–2025 holdout therefore lies in a legal regime that the training data barely contain. A forecast gain or
loss in the holdout may reflect this shift; results are reported with and without 2025.

## 6. Theory bundles and predictors

One or two primary variables per bundle. All are county-level and lagged; other candidates are sensitivity analyses.

| Bundle | Primary variables (window) | Source | Notes |
|---|---|---|---|
| Economic grievance | `g_wage`: 4-quarter log growth of QCEW private average weekly wage, t-1; `d_unemp`: 4-quarter change in LAUS unemployment rate, t-1 | BLS QCEW, BLS LAUS | National CPI adds only time variation, so it is not a primary variable (v2.3 §3.3). Division CPI and BEA RPP (published for states and metro areas, not counties) are sensitivities |
| Workplace grievance | `osha_complaint`: ln of the empirical Bayes (Gamma-Poisson) rate of complaint groups per 1,000 establishments, [t-5, t-2]; state priors fitted by exposure-weighted moments (Marshall, 1991) on predictor data of each training window (A8, A10). County from the HUD ZIP-county crosswalk, largest business ratio, ties to the lowest GEOID; unassigned groups excluded and counted (A7) | OSHA enforcement data, HUD USPS crosswalk | Single complaints over small denominators dominate the raw rate; shrinkage weights each county by its denominator (A8). A campaign can generate complaints, so the quarter before t is dropped (Li, Rohlin & Singleton, 2022). NC, SC and TN run state plans; GA and AL are federal (OSHA State Plans). State FE absorb level differences; whether state-plan inspections are complete in the federal data is checked in the data inventory |
| Exit options | `qwi_sep`: published QWI `SepBegR` (beginning-of-quarter separation rate, 2·SepBeg/(Emp+EmpEnd)), private, all industries, t-1 (A5) | Census QWI | Noise-infused; flags 1/6/10 used (A5, A9), 5/−1/−2/11 missing (no imputation), 7/9/12 flagged as distorted; does not separate quits from layoffs |
| Employer resistance | `ca_a13`: CA charges alleging 8(a)(1)/(3) without 8(a)(5) per 1,000 private establishments at t-1 (A24), [t-4, t-2] (v2.3 §3.4) | NLRB | Charges undercount resistance (Bronfenbrenner, 2009). WARN notices are not a primary variable (A4): official lists are complete and reconcile with their own totals only in NC; GA starts in 2023, TN has notice-number gaps, AL and SC before 2022 give city only. WARN is a sensitivity (section 11) |
| Diffusion | `diff_w`: distance-weighted prior campaign-cluster starts in other counties (section 7) | NLRB | H1–H3 are preregistered decompositions |

- **Conditional forecasts**: lagged covariates in a test period take their realized values, so forecasts are
  conditional one-quarter-ahead forecasts, not forecasts made at the end of the prior year (as in v2.3 §8). Late
  sources such as QWI are treated the same way. `own_lag` and the diffusion terms use only petitions filed before the
  forecast quarter (A22).
- **Not primary**: OSHA ITA injury rates (large establishments, 2016 onward) and BLS SOII (state level only; no GA
  state estimates after 2019).
- **Missing values**: the share of suppressed QCEW county totals is counted first (section 10). Primary analysis uses
  complete cases; missing indicators are a sensitivity analysis. Both models of a comparison are fitted to the same rows and score the
  same rows: those in which every variable of the bundle has a value (A27). `diff_w` always has one, so M_D is compared with M0 on all
  rows.

## 7. Diffusion and hypotheses H1–H3

```
diff_w_ct = sum_{c' != c} exp(-d_cc' / h) * P_{c', [t-4, t-1]}
```

- P = campaign-cluster starts in county c' in the prior four quarters, as they stood at the end of quarter t-1 (A22). Using
  cluster starts rather than cases keeps one multi-site wave from counting as many neighbors' attempts.
- d = great-circle distance in km between 2020 Census county centers of population (A24); h = 100 km. Counties outside the five states
  are not included, which understates diffusion at state borders.
- Stage 2 uses the same measure over the 365 days before first filing, with the starts as they stood on the last of these
  days (A22).
- Forecasting models of both stages use ln(1 + `diff_w`), and H1 uses ln(1 + `diff_same`) and ln(1 + `diff_other`) (A26, section 4).
  The tests of H2 and H3 and the lead placebo rest on the explanatory model and use the numbers.

| Hypothesis | Decomposition | Comparison |
|---|---|---|
| H1 same union vs other union | `diff_same`, `diff_other` (national affiliation of the petitioner). Stage 1 uses a county × quarter × union-family panel (unions with at least 30 training petitions; the rest pooled) | Score gain over the `diff_w` model. Same-union spillover mixes in strategy (for example the UAW Southern campaign) and is not read as diffusion alone |
| H2 distance decay | rings `ring_0_50`, `ring_50_150` (km) | near-ring coefficient above far-ring coefficient; score gain |
| H3 after a win vs after a loss | `diff_win`, `diff_loss` (by resolution date and outcome of nearby campaigns) | difference of the two coefficients; score gain |

- H3 needs sealed election outcomes. Its code is written and tested on synthetic fixtures; the variables are built
  only after registration and unsealing, from campaigns resolved before the forecast quarter. These campaigns are built from
  petitions filed before that quarter (A22).
- H1–H3 are secondary and form one family; their p-values are Holm-adjusted (A6). The single confirmatory comparison
  (section 8) is outside this family and unchanged.

**Tests for H1–H3** (A6). One p-value per hypothesis enters the Holm step (family-wise level 0.05).

| Hypothesis | Test statistic | Alternative | p-value |
|---|---|---|---|
| H1 | Mean Stage 1 log-score gain in the holdout of the model with `diff_same` and `diff_other` in place of `diff_w`, over M_D; both fitted on the same county × quarter × union-family panel | gain > 0 | Pairs cluster bootstrap over counties (section 8), recentred at the observed gain: (1 + number of draws with gain_b - gain >= gain) / (draws + 1) |
| H2 | beta(`ring_0_50`) - beta(`ring_50_150`) | difference > 0 | Wald test, county-clustered |
| H3 | beta(`diff_win`) - beta(`diff_loss`) | two-sided | Wald test, county-clustered |

- The Wald tests use the explanatory companion model (section 4) for 2015–2023 with the two terms in place of `diff_w`.
  z = difference / standard error, where the standard error includes the covariance of the two coefficients; the
  reference distribution is standard normal.
- A hypothesis whose statistic cannot be estimated gets p = 1, so the family stays at three.
- Score gains for H2 and H3 are reported with intervals and do not enter the Holm step.
- Clustering by county does not remove correlation between neighboring counties, so the H2 and H3 p-values may be too
  small; they are read together with the placebo checks below.

**Details** (A27)

- **H1.** Each row is a county, a quarter and a union family. Both models have a constant for each family, and `own_lag` and
  `region_lag` are split into starts of the same union and starts of all others. Without the split, `diff_same` can stand in for the
  union's own history in a county. The pooled family holds different unions, so all starts count as `diff_other` there. A cluster
  belongs to the union of the petition that starts it.
- **H2.** `ring_0_50` counts the starts in other counties at most 50 km away, `ring_50_150` those more than 50 and at most 150 km
  away, without weights. For the score gain they enter as ln(1 + number) in place of `diff_w`, and the gain is over M_D.
- **H3.** A campaign counts as won on the closing date of its first certified case, and as lost on the closing date of its last case
  if none is certified and at least one was lost. Withdrawn and dismissed campaigns count as neither. Only what was known at the end
  of quarter t-1 is used. Weights are those of `diff_w`. The score gain is computed as for H2.
- **Explanatory model of H2, H3 and the lead placebo.** State and year-quarter effects, `own_lag` and the diffusion terms; no other
  bundle. The clustered variance is multiplied by G / (G - 1) for G counties.
- **Lead placebo.** `diff_lead` of 2023 needs starts of 2024, so it runs only after registration and unsealing. Both coefficients,
  their difference and its 95% interval are reported, without a decision.

**Placebo checks** (preregistered). Spatially correlated common shocks can look like diffusion.

1. **Lead placebo**: in the explanatory model, add `diff_lead` (nearby starts in [t+1, t+4]) next to `diff_w`. A
   lead coefficient similar to the lag coefficient points to correlated shocks, not diffusion. Never used in
   forecasts. The starts count as they stood at the end of quarter t+4, so `diff_lead` of quarter t is `diff_w` of quarter
   t+5 (A22).
2. **Spatial permutation**: permute county locations within each state (500 draws, seed 20261224; A6),
   rebuild `diff_w`, and recompute the rolling-origin gain. It needs `M_D` fitted to observed outcomes, so it runs
   only after registration (A2). Report where the observed gain falls in this distribution
   (95th percentile reference).

Freeman's (1998) spurts model is an interpretive frame, not tested. 2024 union membership rates range only from
2.4% (NC) to 6.6% (AL) (BLS, 2025), too narrow to identify nonlinear dynamics within the South.

## 8. Model ladder and forecast evaluation

| Model | Terms |
|---|---|
| M0 baseline | Stage 1: state FE + trend + quarter-of-year + PostCemex + offset + `own_lag` + `region_lag` (A26). Stage 2: state FE + trend + PostCemex + campaign variables |
| M_E | M0 + `g_wage`, `d_unemp` |
| M_W | M0 + `osha_complaint` |
| M_X | M0 + `qwi_sep` |
| M_R | M0 + `ca_a13` |
| M_D | M0 + `diff_w` (central comparison) |
| M_full | M0 + all bundles |

- Bundles are added to M0 one at a time, not cumulatively, because cumulative gains depend on the order. M_full shows
  overlap between bundles.
- **Why `own_lag` is in the baseline**: counties with frequent petitions tend to cluster. Without own history,
  `diff_w` could improve forecasts by standing in for persistent local propensity. With it, the diffusion gain is
  what diffusion adds beyond a county's own history.
- **Why `region_lag` is in the baseline** (A26): when petitions rise or fall in all counties, `diff_w` rises or falls with them. It
  could then improve a forecast because it shows this common change, not because petitions spread from county to county. The
  explanatory model has year-quarter fixed effects for this, which a forecast cannot use. In invented studies without spread, the
  interval of the holdout gain lay above zero in 12.0% of the studies without `region_lag` and in 7.0% with it; 2.5% is the aim
  (`outputs/baseline_simulation.txt`). When all counties changed together at random, it was 20.5% and 4.5%.
- **Rolling origin**: each year t = 2018, …, 2023 is forecast from a fit to 2015 through t-1 (expanding window;
  Tashman, 2000; v2.2 design). Used for stability, never for model choice.
- **Holdout**: fit to 2015–2023, forecast 2024–2025, once, after registration and unsealing.

**Scores** (lower is better; Czado, Gneiting & Held, 2009; Gneiting & Raftery, 2007)

| Stage | Scores |
|---|---|
| 1 | log score -ln p(y; mu_hat) under NB2; ranked probability score (RPS) |
| 2 | multinomial log score; multiclass Brier score; calibration by class (reliability curve, calibration slope) |

- Gain = mean(s_M0 - s_M); positive means the bundle helps. 95% intervals from a pairs cluster bootstrap over counties
  (999 draws, seed 20261223; A6). They are percentile intervals; a county is drawn with all its cells, and the models are not
  refitted, as in v2.3 (A26). Strata with fewer than 30 counties are flagged (Cameron, Gelbach & Miller,
  2008).
- **Details of Stage 2** (A28). Both models of a comparison use the same campaigns, as in Stage 1 (A27). The number of classes
  (section 10) is settled once, from the campaigns of 2015–2023, and holds for the rolling origins too. Calibration is shown for each
  class: ten bins of about equal size, and the slope of a logit of the outcome on the logit of the forecast. The rule on fewer than
  50 events (section 10) is applied to each class.
- Stage 1 cell-quarters are mostly zeros, so gains are also reported per 1,000 cell-quarters and split into cells with
  and without a petition (descriptive only; that split is outcome-defined).

**Primary comparison and decision rule.** One confirmatory comparison: Stage 1, holdout, mean log-score gain of M_D
over M0. If the lower bound of its 95% interval is above zero, the report states that diffusion improved forecasts of
Southern organizing. All other comparisons (other bundles, RPS, Stage 2, H1–H3, M_full) are reported with intervals
and no decision; H1–H3 also carry Holm-adjusted p-values from the tests in section 7 (A6). An interval that
includes zero is reported as "no evidence of improvement at this precision", never as "no diffusion" (v2.3 §5 wording). If rolling-origin and holdout gains differ in sign, both are reported side by
side and neither is preferred.

**If gate G5 finds too little power** (section 10), there are two primary results: the holdout gain and the pooled gain of the rolling
origins 2018–2023. They are judged by the rule of Holm (1979). If the 97.5% interval of one of them lies above zero, this one counts as
an improvement; then the other one counts as well if its 95% interval lies above zero (A26).

- **Auxiliary analysis (scale)**: newly represented workers by county × year. It uses certified unit sizes, which are
  sealed, so it is built after registration. A few large campaigns dominate, so results without the five largest
  campaigns are also reported.
- **Interpretation limit**: a forecast gain does not establish a cause. The results report states this in its first
  paragraph.

## 9. Sealing and access log

Before registration (public registry entry plus repository freeze), sealed data are not opened and no
outcome–predictor association is computed.

- **Sealed**: (1) county-level patterns of all-industry cases filed in 2024–2025; (2) election results and closing types
  (certified, lost, withdrawn, dismissed) of cases in the five study states, all years, for single cases as well as for counts
  and rates.
- **Other states** (A19). Results of cases in other states are not an outcome of this study, and the seal does not cover them.
  Before registration nobody looks for them: `src/petition_records.py` blocks the closing and election fields of all states. If a
  page of another state is opened for a technical test, the case number and what was visible go into the access log. This was
  written down on 2026-12-29, after the page of one case in Ohio had been opened to check the form of the pages; its election
  result was visible (access log 33, V3-28).
- **Allowed before registration**: total case counts, campaign and cluster counts, cluster sizes, covariate missing
  rates and distributions, 2015–2023 county case counts not joined to predictor values. 2015–2023 county case counts
  may be joined to 0/1 missing-value indicators only, to compute the event-weighted missing share (section 10); this
  join never uses predictor values (A1). State-level case counts are used for 2015–2023 only.
- **Column-level seal**: the case loader splits closing and election fields (closing date, closing type, case status,
  tallies, certification) into a sealed file when the snapshot is read; exact field names are listed after the
  snapshot is pinned. Pre-registration code never reads that file (A1).
- **County coding of 2024–2025 cases**: done by script only; county codes are written straight to a sealed, hashed
  file and only the coded share (one number) is printed. No 2024–2025 county code is reviewed by hand before
  unsealing (A1). The same applies to everything built from those codes: 2024–2025 campaign and cluster construction,
  `own_lag` and `diff_w` for test quarters; only totals are printed (A2). Petitions of 2026 are handled in the same way (A16), and
  so are the counties of CA charges filed in 2024–2025 and `ca_a13` for test quarters (A24).
- **Case pages of nlrb.gov** show sealed fields. Only `src/spot_check.py` and `src/missing_state.py` ask for them. They take case
  number, filing date and Location from a page, and neither store nor print anything else (A19, A21).
- **Industry coding** (A20). `manufacturing` is coded by hand in two rounds: petitions filed up to 2023 before registration,
  petitions of 2024–2025 after it, before the holdout is scored and before any closing or election field is opened. Neither
  coder opens NLRB case pages or news about a campaign (A20, A23). Both see the unit that a petition asks for, but not the voting
  unit, because the database has one only if votes were counted (A23).
- **Code for sealed data** (Stage 2, H3, scale analysis) is written and tested on synthetic fixtures only. Sealed files
  are split out and hashed (SHA-256) at registration.
- **Order after registration** (A19 to A21): (1) the Location of petitions filed in 2024 or later that have no state is read;
  (2) the sealed files are built once more with the frozen code and get a second SHA-256, and the number of petitions that
  changed is reported; (3) the author codes `manufacturing` for 2024–2025; (4) the second coder does session 2; (5) the holdout is
  scored and results are opened.
- **Access log** `docs/DATA_ACCESS_LOG_v3.md`: every look records date, script and commit, snapshot hash, Level
  (case/county/state/total) and years, Outcome (none / filing counts / sealed), Predictors (none / missingness /
  distribution / values), whether outcome and predictors were joined, any sealed item touched, purpose and output
  hash. The freeze hashes this file. An accidental look at sealed data is logged in the access log and the deviation
  log, and any analysis it could have shaped is moved out of the confirmatory set.

**Access log entry 1 (already seen before v3)**

1. v2.3 target-industry descriptive statistics (bin rates; distributions by year, state, industry group).
2. Yearly manufacturing/non-manufacturing RC counts, 2015–2025, state totals.
3. Unit-size distribution and repeat facilities among target-industry petitions.
4. Press-reported campaign results (VW Chattanooga, Mercedes-Benz Vance, Boeing North Charleston, Blue Bird). These four
   campaigns are an exception to the outcome seal and are dropped in a Stage 2 sensitivity analysis.
5. December 2026 exploratory map (v2.3 deviation log DL-3): county counts only, target industries 2015–2025 and all
   industries 2015–2023.
6. Aggregate counts in v2.3 access log entries 3, 4 and 6 (section 2; CA charges 14,882, of which 8(a)(1)/(3) 7,369;
   unit size median 26).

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
   (V3-30).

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

## 10. Feasibility and stop rules

Pre-registration checks count events and missing values only. Rules that need the outcome distribution are
registered now and applied mechanically after unsealing. Checks run as ordered gates G0–G5 (`docs/FEASIBILITY_PLAN.md`);
a gate runs only after the previous gate passes or its fix is logged. G0 is the integrity check set in section 10.1. G3 is decided
on the predictor files that are pulled at registration (A3). A run on older files is a preview; if it passes, G4 and G5 can start. A
bundle is missing in a county and quarter if one of its variables is (A24).

**Before registration (outcomes not seen)**

| Rule | Threshold | If it fails |
|---|---|---|
| G1: Share of Stage 1 cases with a High/Medium county code (by script in both periods, A11; 2024–2025 one share, and totals by step of the rule, A18) | >= 90% in each period | one logged revision of the rule, using 2015–2023 cases and public geography files only; the threshold stays; if still below, the confirmatory comparison is reported as exploratory |
| G1, by state and year (A13): share with a county in each state-year with at least 10 petitions | >= 80% | the state-year is flagged and reported; the gate does not fail; the confirmatory comparison is repeated without flagged state-years. The floor was set after the 2015–2023 shares were seen; Georgia 2015 (19 of 27) is below it |
| G2: Training events in the first rolling window (2015–2017) | >= 50 (v2.3 threshold) | quarter → year |
| G3: Event-weighted share of missing covariates, per bundle, training 2015–2023 (missing indicators only, A1) | <= 35% (v2.3 threshold) | bundle becomes secondary |
| G3: Cell-weighted share of missing covariates, per bundle, holdout 2024–2025 (no outcome used, A1) | <= 35% | bundle becomes secondary |
| G4: Campaigns of 2015–2023 that Stage 2 can use, that is with a county and, if `log_unit_size` is used, with a number of employees (A24); counted from filing records only | >= 300 | Stage 2 frozen in descriptive mode |
| G3: Each primary variable takes at least two values in the model sample | required (v2.3 §7 input check) | fix inputs and rebuild |
| G2: Largest single-state share of events, 2015–2023 | <= 60% | warning; leave-one-state-out in main text |

**Precision simulation** (before registration; no observed outcome–predictor association)

1. Fit M0 to 2015–2023 county counts (allowed, as in v2.3 §7). No model containing a predictor bundle is fitted to
   observed outcomes; the code refuses it (A1).
2. Standardize ln(1 + `diff_w`) built from observed 2015–2023 starts; simulate petitions with true IRR 1.10, 1.25 and 1.50 per
   SD, and 1.00 to see how often the interval lies above zero by chance (A26). Holdout size is proxied by 2022–2023 event counts:
   the simulated holdout is the counties and quarters of 2022–2023 with new petitions. Recent starts and establishments stay as
   observed, and the expected total of petitions is the observed one (A26).
3. 200 replications per effect size; report the share with the gain's interval above zero (power). The gain of the
   rolling origins is simulated as well. A replication with a fit that does not converge counts as not above zero (A26).
4. If the power of the holdout at IRR 1.25 is below 50%, the registration states that the confirmatory comparison is
   underpowered, and the pooled rolling-origin gain becomes the second primary result (section 8; A26). The share itself decides, not
   its interval. As for G3, the run on the predictor files pulled at registration decides; an earlier run is a preview (A26).

**After unsealing (preregistered mechanical rules)**

- If any Stage 2 class has fewer than 50 training campaigns, the outcome becomes `certified` vs `not certified`.
- If the holdout has fewer than 50 events, calibration bins are replaced by state × year aggregates and the
  calibration slope (v2.3 §8).
- The share of petitions with a county is compared by state between 2015–2023 and 2024–2025 (A11). A gap above 5
  percentage points in any state is reported next to the confirmatory result. No rule or threshold changes.
- If `open` campaigns exceed 20% of holdout campaigns, the Stage 2 holdout is reported for 2024 only.

Agreement is computed once per session, before the coders discuss disagreements. For pairs of petitions, shares of yes answers
replace κ in the rule for action; κ stays the rule for `manufacturing` (A19). The weighted share of all strata is always shown
together with the share of each stratum (A19). κ of `manufacturing` for 2024–2025 is computed and reported after registration,
because these petitions are coded then (A20). The number compared with 0.6 is the weighted κ of the random sample, for
`manufacturing` against everything else: 0, tier Low and unknown. κ by case type and κ of the petitions marked as unclear are shown,
but decide nothing (A23). If no second coder is available, this is reported as the main measurement limitation, not a stop rule.
Every change is logged in the deviation log before the panel is rebuilt.

### 10.1 Data integrity checks (run on every build)

- Case numbers unique after the exclusion; case type in {RC, RM, RD}; filing dates within 2013-01-01 to 2025-12-31.
  RC and RM petitions of 2026 are kept in a file of their own (A16).
- Facility county FIPS valid and inside the five states; county coding tier recorded for every case.
- Every case maps to exactly one campaign and one cluster; no campaign holds a petition filed more than 365 days after its
  first one; cluster start = first RC or RM petition in the cluster (A17).
- QCEW: establishments > 0 for every county-quarter in the panel; suppression codes counted, never imputed silently.
- Panel completeness: every county × quarter in 2013Q1–2025Q4 present once; lags joined on a quarter index, never by
  row shifts (v2.3 §3.2).
- Totals reconcile with the counts in section 2 (943 RC/RM, 764 RC 2015–2025); any difference is explained in the
  deviation log before modeling.
- Completeness of the source (A18): the national number of RC, RM and RD petitions in each fiscal year from 2022 to 2026 is at
  most 2% (about one week) from the number the NLRB published (`docs/DATA_INVENTORY_v3.md`, source 38). Weeks with less than half
  the usual number of cases, all types and states together, are listed and looked into, and RC and RM petitions without a state
  are counted (section 4, A21). Reason: the program behind the database looks for new cases only among those filed in the last 14 days ([commit](https://github.com/labordata/nlrb-data/commit/2cd2ba4c8e9d39f0b11b1c3a204d6cacdfc52044)),
  and it failed from 2026-05-20 to 2026-06-15 ([commit](https://github.com/labordata/nlrb-scrapy/commit/e661c317a5b078f990aacce6c5eb40fdda54b191)).
- 65 cases are compared with nlrb.gov by `src/spot_check.py` on every build, after a test on five cases from other states; all
  must match (A19; was: a 30-case sheet). The cases were filed 2013–2023 (section 12).

## 11. Sensitivity analyses

Each changes one element of the primary setup and is reported as a gain over the matching baseline; none is used to
choose a model.

| Area | Change |
|---|---|
| Outcome | RC only; campaign-cluster starts; unique employers; Stage 2 with the outcome of the campaign's first RC or RM petition (same day: lowest case number) instead of any certified case (A15); Stage 2 with all petitions filed by day 365 instead of the first 180 days (A16) |
| Sample | drop 2020; drop 2025; leave one state out; drop Starbucks campaigns; drop the four press-reported campaigns (Stage 2) |
| Subgroup | manufacturing vs non-manufacturing (preregistered); codes of tier Low counted as well (A19) |
| Petitions and charges without a state (A21, A24) | all analyses without the petitions and CA charges that got their state from nlrb.gov or from the employer address. Always reported |
| Model | recent starts as numbers instead of ln(1 + number), and baseline without `region_lag` (A26); county FE; Poisson predictive distribution; year-quarter FE in the explanatory model; split at 2023Q3; Stage 2 without the last training year, 2023 for the holdout (A28) |
| Campaign rules | 180/365/90-day thresholds halved and doubled; employer names that are nearly equal joined as well, by one script for all years (A17); without the links that the second coder rejected, if less than 90% of the joined pairs are confirmed (A19). "No" to `same_campaign` cuts links of rules 1 and 2, "no" to `same_cluster` those of rules 3 and 4; "cannot tell" cuts none, and petitions that other links hold together stay together (A28). If more than 10% (weighted) of the other pairs get a yes from the second coder, the analysis with nearly equal names stands next to the primary one; if most of these answers come from strata 3 and 4, the analysis with doubled day limits stands there as well (A19; `docs/SECOND_CODER_PLAN.md` §6) |
| Diffusion | h = 50 and 150 km; 8-quarter window; queen contiguity weights; case counts instead of cluster starts |
| Starts as predictors (A22) | `own_lag`, `diff_w` and its parts from the clusters of the whole snapshot |
| Economic | division CPI deflation (from 2019Q1); BEA RPP (state and metro) deflation |
| Workplace | OSHA ITA injury rate (2016 onward); BLS SOII (state level); `osha_complaint` as ln(1 + raw rate) (A8) and with the 2020 ZCTA area-dominant county, HUD county where no ZCTA county exists (A7) |
| Resistance | charge window [t-4, t-1] without donut; distinct charged employers (v2.3 `CA^{a13,emp}`); charges that name 8(a)(5) next to 8(a)(1) or 8(a)(3) counted as well (`ca_a13_incl_a5`, A25); `warn` (notices per 1,000 establishments, [t-4, t-1], one count per notice) added to M_R in NC 2014–2025 and SC 2022–2025 only, compared with M_R on the same state-years; no imputation; the GA union-represented field is never used (A4) |
| Missing data | missing indicators; QWI fill for suppressed QCEW cells (v2.3 `S_qwi_fill`) |
| Measurement | without boundary cases (petitions whose industry the author marked as unclear, A23); High tier only; petition county (A11): hand-coded counties for 2015–2023, the v2.3 rule, and petitions without a county placed at random (100 draws, seed 20261225, after registration). The draw is weighted, not uniform: a candidate county has the probability of its HUD city share (step 4). A city with no HUD entry gets a uniform draw over its Census place counties; a petition with no candidate county stays out and is counted. Step 4 with a cut of 0.50 and of 0.80 instead of 0.70; without Georgia; without the state-years flagged in G1 (A13). Counties left out in the last two leave the fitted and scored rows but still count as neighbors in `diff_w`. Counties from steps 2 to 4 only, for all years, with the campaigns and predictors built from them (A18) |

RM petitions rose after Cemex, so RC-only results may understate post-Cemex activity.

## 12. Limits and prohibited uses

**Prohibited uses** (carried over from v2.3 §9)

- Estimating individual union support, the organizing likelihood of a specific workplace, or organizing targets.
- Screening, ranking or monitoring employees or facilities. No workplace-level forecast or risk score is produced or
  released.
- Causal interpretation of any coefficient or forecast gain.
- Public outputs name workplaces only for widely reported campaigns, with a source. Petitioner contact details and the
  contents of `data/raw/nlrb_petitions` are not shared.

**Limits**

- NLRB petitions miss organizing outside the Board process (voluntary recognition without a petition, neutrality
  agreements), so the data lean toward contested campaigns.
- Charge counts understate employer resistance.
- Diffusion is understated at state borders; same-union spillover cannot be separated from union strategy.
- Forecasts are conditional on realized lagged covariates.
- The holdout falls in a different legal regime (section 5.1).
- Two years hold few petitions. In invented studies of the size of this one, with 1.25 times as many petitions for each SD of `diff_w`,
  the holdout alone showed the spread in 50% of the studies (30% to 85%, depending on the condition). "No evidence of improvement" is
  therefore a likely result even if petitions do spread (A26).
- The primary comparison can take something else for spread. In invented studies without spread, its interval lay above zero in 7.0%
  of the studies, not in 2.5%. It happened more often where counties with many petitions in all years lie next to each other,
  which `own_lag` does not fully show. `region_lag` takes out only what all counties share. The placebo checks of section 7 look for this (A26).
- The test of H1 is weak and not exact. In invented studies in which petitions did not follow those of the same union, p was below 0.05
  in 8.5% of the studies, not in 5%. When they did, it was below 0.05 in 25.5% (`outputs/h1_simulation.txt`) (A27).
- Campaigns have 365 days to end, so part of the outcomes of 2023 became known only in 2024. The holdout forecast of Stage 2 learns from
  them although nobody could have known them at the start of 2024. The same holds for the last training year of each rolling origin.
  Section 11 repeats Stage 2 without that year (A28).
- The database holds one closing date and one closing reason for each case. For a case that was reopened these are the latest ones it
  has read. Recognition outside an election counts as `certified` only if the closing reason says so (A28).
- The source database does not read closed cases again ([code](https://github.com/labordata/nlrb-data/blob/f6bc7e1abd20898695e9e454f453aa010e4b63be/scripts/to_scrape.sql)).
  Later corrections and reopened cases are missing. A case that nlrb.gov showed more than 14 days after it was filed can be missing
  altogether (section 10.1), and petitions of the later years can lack a street address (section 4) (A18).
- A state taken from an employer address can be wrong, and a petition or charge that gets no state is missing from the counts (A21,
  A24).
- Starts that serve as predictors are rebuilt from filing dates (A22). Names and places are those of the snapshot, so a
  correction made after the window is used as well. The complaint groups behind `osha_complaint` are built from all years at
  once, and a later inspection can join two of them. This concerns at most 17 of 19,075 groups (V3-02).
- The allegations of a charge are those of the snapshot as well. A charge can be amended after it was filed
  ([NLRB manual](https://www.nlrb.gov/sites/default/files/attachments/pages/node-174/ulp-manual-november-2026.pdf), section 10062).
  The source database replaces the allegations of a case only if its page shows a new one
  ([code](https://github.com/labordata/nlrb-data/blob/f6bc7e1abd20898695e9e454f453aa010e4b63be/scripts/allegation.sql)).
  So an 8(a)(5) allegation that was added after the window takes the charge out of `ca_a13`, and one that was dropped can still do
  so. How often this happens is not known (V3-32).
- Since *Cemex* (25 August 2023), charges from organizing campaigns can name 8(a)(5) more often. A union can file such a charge when an
  employer neither recognizes it nor asks for an election ([Perkins Coie](https://perkinscoie.com/insights/update/nlrb-general-counsel-issues-cemex-guidance)).
  On 2 November 2023 the General Counsel advised unions that want an order to bargain to name 8(a)(5) as well
  ([OnLabor](https://onlabor.org/general-counsel-memo-offers-guidance-on-cemex-bargaining-orders/)); this advice was
  withdrawn on 14 February 2025 ([NLRB](https://www.nlrb.gov/news-outreach/news-story/gc-25-05-rescission-of-certain-general-counsel-memoranda)).
  Such charges leave `ca_a13`. Its window ends two quarters before the forecast quarter, so charges filed after *Cemex* enter the
  predictors of the holdout years only, and a lower `ca_a13` there need not mean less resistance. How often this happens is not known.
  `ca_a13_incl_a5` (section 11) counts these charges as well (A25).
- The secondary outcome "campaign-cluster starts" can be slightly too high in the last quarters of 2025, because petitions of
  2026 join no clusters (A16).
- The author has seen and coded the single petitions of 2024–2025 in v2.3 (section 9, item 9), and this cannot be undone. The
  holdout is sealed for county totals and outcomes only (V3-26).
- Pairs that the campaign rules miss are looked for in five strata only; others stay unknown. Pairs of one employer are not
  independent, so the intervals of the shares can be too narrow. The repositories are public. This one holds the campaign rules,
  that of v2.3 the author's industry codes and machine-generated suggestions for the same petitions. The second coder is told not to
  look them up, but whether this is kept cannot be verified (A19, A23).
- The comparison with nlrb.gov covers cases filed up to 2023 and says nothing about later ones (A19). After registration the same
  script could compare cases of 2024–2025; this is not planned.

## 13. Design decisions (approved 2026-12-09)

| ID | Decision | Section |
|---|---|---|
| D1 | Diffusion bundle: one primary variable `diff_w`; H1–H3 as decompositions | 7 |
| D2 | H3 variables built after unsealing; code tested on fixtures | 7, 9 |
| D3 | Forecast models: trend + quarter-of-year + PostCemex; year-quarter FE only in the explanatory model | 4 |
| D4 | Stage 2 outcome at a fixed 365-day horizon | 5 |
| D5 | Bundles added to M0 one at a time, plus M_full | 8 |
| D6 | NB2 predictive distribution | 4 |
| D7 | State FE rather than county FE | 4 |
| D8 | Campaign thresholds 180/365/90 days | 3 |
| D9 | Stop rules: 90% county coding, 300 campaigns, 20% open | 10 |
| D10 | English registration text; OSF Registries recommended | — |

Added on 2026-12-09 after review: `own_lag` in M0; a single confirmatory comparison; lead and permutation placebos;
precision simulation; diffusion built from campaign-cluster starts; legal-regime table; data integrity checks.

## 14. References

- Albert, A., & Anderson, J. A. (1984). On the existence of maximum likelihood estimates in logistic regression models. *Biometrika*, 71(1), 1–10. https://doi.org/10.1093/biomet/71.1.1
- Armillotta, M., & Fokianos, K. (2023). Count network autoregression. *Journal of Time Series Analysis*. https://doi.org/10.1111/jtsa.12728
- Bronfenbrenner, K. (2009). *No holds barred: The intensification of employer opposition to organizing*. EPI Briefing Paper 235. https://www.epi.org/publication/bp235/
- Bureau of Labor Statistics (2025, 28 January). Union members — 2024, Table 5. https://www.bls.gov/news.release/archives/union2_01282025.htm
- Bureau of Economic Analysis. RPP states release, additional information. https://bea.gov/rpcerpirpp-states-release-additional-information
- Cameron, A. C., Gelbach, J. B., & Miller, D. L. (2008). Bootstrap-based improvements for inference with clustered errors. *Review of Economics and Statistics*, 90(3), 414–427. https://doi.org/10.1162/rest.90.3.414
- Czado, C., Gneiting, T., & Held, L. (2009). Predictive model assessment for count data. *Biometrics*, 65(4), 1254–1261. https://doi.org/10.1111/j.1541-0420.2009.01191.x
- Farber, H. S. (2001). Union success in representation elections: Why does unit size matter? *ILR Review*, 54(2), 329–348. https://ideas.repec.org/a/sae/ilrrev/v54y2001i2p329-348.html
- Fokianos, K., & Tjøstheim, D. (2011). Log-linear Poisson autoregression. *Journal of Multivariate Analysis*, 102(3), 563–578. https://doi.org/10.1016/j.jmva.2010.11.002
- Freeman, R. B. (1998). Spurts in union growth: Defining moments and social processes. In M. Bordo, C. Goldin & E. White (Eds.), *The defining moment*. University of Chicago Press / NBER. https://www.nber.org/papers/w6012
- Gelman, A., Jakulin, A., Pittau, M. G., & Su, Y.-S. (2008). A weakly informative default prior distribution for logistic and other regression models. *Annals of Applied Statistics*, 2(4), 1360–1383. https://doi.org/10.1214/08-AOAS191
- Gneiting, T., & Raftery, A. E. (2007). Strictly proper scoring rules, prediction, and estimation. *JASA*, 102(477), 359–378. https://doi.org/10.1198/016214506000001437
- Hedström, P. (1994). Contagious collectivities: On the spatial diffusion of Swedish trade unions, 1890–1940. *American Journal of Sociology*, 99(5), 1157–1179. https://doi.org/10.1086/230408
- Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65–70.
- Li, L., Rohlin, S., & Singleton, P. (2022). Labor unions and workplace safety. *ILR Review*, 75(2), 402–426. https://ideas.repec.org/a/sae/ilrrev/v75y2022i2p402-426.html
- Littler (2022, December). With *American Steel*, micro-units are again a likely possibility. https://www.littler.com/publication-press/publication/american-steel-micro-units-are-again-likely-possibility
- Marshall, R. J. (1991). Mapping disease and mortality rates using empirical Bayes estimators. *Applied Statistics*, 40(2), 283–294. https://ideas.repec.org/a/bla/jorssc/v40y1991i2p283-294.html
- Morgan Lewis (2025, December). The Board is back: Impact of NLRB's restored quorum and new General Counsel on employers. https://www.morganlewis.com/de/pubs/2025/12/the-board-is-back-impact-of-nlrbs-restored-quorum-and-new-general-counsel-on-employers
- National Labor Relations Board (2020, 19 March). NLRB suspends representation elections through April 3, 2020. https://www.nlrb.gov/news-outreach/news-story/national-labor-relations-board-suspends-representation-elections-through
- National Labor Relations Board (2023, 24 August). Final rule to restore fair and efficient procedures for union elections (effective 26 December 2023). https://www.nlrb.gov/news-outreach/news-story/national-labor-relations-board-issues-final-rule-to-restore-fair-and
- National Labor Relations Board (2024, 13 November). Board rules captive-audience meetings unlawful (*Amazon.com Services LLC*). https://nlrb.gov/news-outreach/news-story/board-rules-captive-audience-meetings-unlawful
- National Labor Relations Board. FY2026 case processing (shutdown 1 October–12 November 2025). https://www.nlrb.gov/news-outreach/news-story/despite-hurdles-board-and-general-counsel-report-favorable-case-processing
- OSHA. Approved state plans. https://www.osha.gov/stateplans/approvedstateplans
- Santos Silva, J. M. C., & Tenreyro, S. (2006). The log of gravity. *Review of Economics and Statistics*, 88(4), 641–658. https://doi.org/10.1162/rest.88.4.641
- Shmueli, G. (2010). To explain or to predict? *Statistical Science*, 25(3), 289–310. https://doi.org/10.1214/10-STS330
- Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy. *International Journal of Forecasting*, 16(4), 437–450. https://ideas.repec.org/a/eee/intfor/v16y2000i4p437-450.html
- Wooldridge, J. M. (1997). Multiplicative panel data models without the strict exogeneity assumption. *Econometric Theory*, 13(5), 667–678. https://doi.org/10.1017/S0266466600006125
- *Cemex Construction Materials Pacific, LLC*, 372 NLRB No. 130 (2023).
- *American Steel Construction, Inc.*, 372 NLRB No. 23 (2022).
