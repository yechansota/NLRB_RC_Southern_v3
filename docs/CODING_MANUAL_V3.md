# Coding manual, protocol v3.0 (DRAFT)

Status: draft, 2026-12-29, changed 2026-12-30 (A22, A23). Not frozen; no point is open any more (A19). No record of a case in the
study states was opened to write it, and the scripts were tested on invented cases only, but the author knows the single petitions
of 2013–2025 from v2.3 (PROTOCOL §9, item 9). `docs/PROTOCOL.md` and `config/prereg.yaml` win if this file disagrees. The v2.3 manual
stays frozen; §1–2 here say what is reused from it.

| Code | Made by | Section |
|---|---|---|
| Industry (NAICS code) | coder | 1 |
| `manufacturing`, industry group | script (`src/case_check.py`), from the NAICS code | 1 |
| County | script (`src/petition_county.py`) | 2 |
| Campaign, cluster | script (`src/campaigns.py`) | 3 |
| `same_campaign`, `same_cluster` for pairs of petitions | second coder | 4 |
| Comparison of 65 cases with nlrb.gov | script (`src/spot_check.py`) | 5 |

The second coder gets §1 and §4 only, as a separate file. This repository is public; whether the coder reads the rest cannot be
verified (PROTOCOL §12).

## 1. Industry and manufacturing

- Industry group, evidence and tiers: v2.3 `CODING_MANUAL.md` §1–2.
- **What is entered** (A23). A NAICS code of two to six digits, as exact as the evidence allows, and a tier. If no code can be given,
  the tier is Unclassified and the code stays empty. `manufacturing` and the industry group follow from the code by script.
- `manufacturing` = 1 if the NAICS code of the facility starts with 31, 32 or 33; 0 if it starts with anything else;
  `unknown` if no code can be given. Code the establishment in the petition, not the parent company.
- Contractors inside a plant (staffing, cleaning, logistics, maintenance) are coded by their own activity.
- `unknown` cases leave the subgroup analysis of Stage 1 (PROTOCOL §4) and form a third level in Stage 2 (PROTOCOL §5).
- **Unclear cases** (A23). If a second code fits as well, write `decision:` and that code in `naics_notes`, for example
  `decision: 811310`.
- **Tier** (A19). `manufacturing` rests on codes of tier High and Medium. A Low code counts as `unknown`; a sensitivity analysis
  counts it as well.
- **Two rounds** (A20). Petitions filed up to 2023 are coded before registration, petitions of 2024–2025 after it, before the
  holdout is scored and before any closing or election field is opened. Agreement (κ) for 2024–2025 is therefore computed and
  reported after registration.
- Neither coder opens NLRB case pages or news about a campaign (A20, A23). Petition forms and decisions, which v2.3 §1 and §6 name as
  evidence, are not used, because nlrb.gov files them under the case, next to its result.
- **Sheet** (A23). It shows employer, address, filing date and the unit that the petition asks for. It leaves out the petitioner,
  because a union is no evidence for an industry (v2.3 §2, rule 3), and the voting unit, because the database has one only if votes
  were counted.

## 2. County

The script decides (A11–A13). Nobody corrects a county by hand in the primary analysis. A petition without a county stays
without one.

## 3. Campaigns and clusters

### 3.1 Fields

| Field | Rule |
|---|---|
| Employer | name on the employer record that also gives the facility address; the case name if that is empty |
| Petitioner | party listed as Petitioner; else the union listed as Involved Party; else, in RC and RM cases, the party listed as Union |
| Name comparison | a line repeated within one record counts once (V3-24); lower case, `&` as "and", punctuation removed, legal suffixes (Inc, LLC, Corp, Co, ...) removed. Both names must then be equal, letter by letter |
| City | as in the county rule: lower case, st/ft/mt, no trailing "city" or "town" |
| City and state, if the database has no state (A21) | those of the line `Location` of the case page on nlrb.gov. If that gives none: the state that all employer records with a state name, and the city if these records also name only one; a city in the database is kept. An empty city or state is never equal to another empty one. A petition that gets no state stays out |
| Brand (rule 3) | `config/campaign_names.yaml` → `brands`; an employer that matches nothing is its own brand |
| National union (rules 2 to 4) | `campaign_names.yaml` → `petitioners`. A local, sector, division or affiliate counts as the national union it belongs to, for example Workers United as SEIU and RWDSU as UFCW. A petitioner that matches no entry keeps its name as filed, with the number of the local. Rule 1 uses the name as filed |
| Installation (rule 4) | `campaign_names.yaml` → `installations`, looked for in facility street, facility city, unit city and employer name, in that order. Old and new names of a base are one place. A street named after a base ("Fort Benning Road") does not count |

Closing, status, election and certification fields are never used.

### 3.2 Rules

| Rule | Same | Days | Joins |
|---|---|---|---|
| 1 Base episode | employer, unit city, state, petitioner as filed | at most 180 after the previous petition | petitions → series |
| 2 Repeat petitions | employer, facility county, national union | at most 365 after the previous petition | petitions → series |
| 3 Multi-site | brand, state, national union | at most 90 after the previous petition | campaigns → cluster |
| 4 Installation | installation, national union; employers differ | at most 180 apart | campaigns → cluster |

- Only RC and RM petitions join anything.
- Links chain. If A joins B and B joins C, all three are one series, even if A and C are further apart than the limit.
- A series is cut into campaigns in filing order. A campaign holds the petitions filed at most 365 days after its first one;
  the next petition starts a new campaign.
- Clusters are not cut. A cluster can last longer than the number of days in its rule.
- A series, campaign or cluster is named after its first petition (same day: lowest case number).
- A cluster starts on the date, and in the county, of its first petition. If that petition has no county, the start has none;
  no county is taken from a later case.
- A later petition can join two clusters, and the start of the younger one is then gone. Predictors count starts as they stood
  on the last day of their window (A22; PROTOCOL §3). The script therefore also lists from which day to which day a petition was
  a start.
- Rule 1 also joins petitions with an empty petitioner, as v2.3 does. Rules 2 to 4 need a petitioner, rule 2 also a county.
- An RD case is placed in the campaign of a petition with the same employer, unit city, state and petitioner, if the v2.3 rule
  puts both in one episode. If there are several, the closest in time counts; on a tie, the earlier one. Other RD cases are
  units of their own, kept and counted apart. They are not organizing attempts.
- The table column `episode` is the v2.3 unit, in which RD cases do join and nothing is cut. It serves only to compare with
  v2.3.

### 3.3 Examples (invented)

| Cases | Result |
|---|---|
| Acme Foods, Inc. (1 March) and ACME FOODS LLC (1 June), same city, same local | one campaign (rule 1) |
| The same employer, city and local 200 days apart | one campaign (rule 2) |
| The same employer and county, two cities, two locals of one national union, 120 days apart | one campaign (rule 2) |
| Two stores of one brand in one county but two cities, same union, 60 days apart | one campaign (rule 2), if the employer name is the same |
| The same employer, county and union on days 0, 300 and 600 | two campaigns, days 0 and 300, and day 600; two clusters |
| The same employer, county and union every two months for three years | a new campaign about once a year, all in one cluster |
| The same employer and local 400 days apart | two campaigns |
| Two stores of one brand in Atlanta and Savannah, same union, 60 days apart | two campaigns, one cluster (rule 3) |
| The same two stores, one in Georgia and one in Alabama | two clusters |
| A food contractor and a maintenance contractor at one base, same union, 150 days apart | two campaigns, one cluster (rule 4) |
| The same contractors, different national unions | two clusters |
| One contractor outside a base in April, another one at the base in May, the first one at the base in September; one county, same union | two clusters at first; the petition of September joins them (rules 2 and 4), and the start in May is gone. `own_lag` counts two starts for the quarter from July to September and one for the quarter after it (A22) |
| An RD case and, 100 days later, a petition with the same names in the same city | one campaign that starts with the petition |

### 3.4 Choices and reasons

Point 1 is decided (A14, 2026-12-29): rule 2 counts from day 0, so petitions of one employer and one union in one county
are one campaign even if the cities differ. Two sites of a brand in one county, filed at most 365 days apart, are therefore
one campaign, not two campaigns in one cluster, if the employer name is the same after cleaning.

Points 2 to 6 are decided (A17, 2026-12-29).

| # | Point | Rule | Reason | Cost |
|---|---|---|---|---|
| 2 | Long chains, for example one employer with a petition every few months | a campaign ends 365 days after its first petition; clusters go on | without an end, petitions of many years could be one campaign, and only those of its first 180 days would set an outcome (point 10). Clusters go on, because they keep the wave of one brand from counting as diffusion | one effort can be split at the 365-day line |
| 3 | RD cases | placed for context, they join nothing | an RD case asks to remove a union ([form NLRB-4812](https://www.nlrb.gov/sites/default/files/attachments/pages/node-195/form-nlrb-4812-filed-after-12-25-23.pdf)); it is not an organizing attempt | nothing is said about the union that is already there |
| 4 | Start of a cluster | first RC or RM petition | PROTOCOL §3 speaks of the first petition, and point 10 counts from it | none known |
| 5 | Locals of one union | rules 2 to 4 compare national unions | H1 compares national unions too, and two spellings of one union no longer count as two unions | petitions of locals that have nothing to do with each other can be joined |
| 6 | Misspelled names | only equal names are joined; nearly equal names in a sensitivity analysis | hand review would be possible up to 2023 only, because later cases are sealed, so training and holdout years would be measured differently | one firm written in two ways counts twice in the primary analysis |

**Nearly equal names** (point 6, sensitivity analysis only). Within one state, two employer names are nearly equal if they
hold the same numbers and either the `difflib` ratio of Python is at least 0.90 or all words of the shorter name, at least two,
are in the longer one; "the" is ignored. The cut of 0.90 is a choice, not a standard from the literature. Look-alike names of
different firms are joined too (Southern Tire and Southern Wire). Equal names can give too many campaigns and nearly equal names
too few, so the two results together show how much spelling matters.

Point 7 is settled (V3-23, 2026-12-29): the installation list was checked against the lists of the Department of Defense and
the Coast Guard. `config/installation_sites.csv` shows what was done with every site.

Points 8 to 11 concern outcomes.

**Outcome of a campaign with several petitions.** No script makes outcomes yet.

Point 8 is decided (A15, 2026-12-29). If the sites of one campaign end differently, option A below is the primary analysis
and option C a sensitivity analysis. "First petition" is the earliest RC or RM case; on the same day, the lowest case number.

Points 9 to 11 are decided (A16, 2026-12-29).

| # | Point | Rule |
|---|---|---|
| 9 | On day 365 no case is certified, one is lost or withdrawn and another is still open | the campaign is `open`. The open case can still be certified, so `lost` would be a guess. The number of campaigns that are `open` for this reason is reported |
| 10 | Petitions filed late in a campaign, for example on days 0 and 300 | only RC and RM petitions filed at most 180 days after the first one set the outcome; all are judged on day 365. A sensitivity analysis uses all petitions filed by day 365 |
| 11 | Campaigns that start in 2025 and go on in 2026 | RC and RM petitions of 2026 are read only to complete campaigns that started by 2025-12-31. They enter no Stage 1 count and no cluster start |

- The days of points 9 and 10 are counted from the first RC or RM petition. An RD case never sets the outcome, so it does not
  start the clock either.
- Costs: point 9 leaves more campaigns out and brings the holdout closer to the 20% limit of PROTOCOL §10; point 10 does not
  count a win from a petition filed on days 181 to 365. This includes a petition that is withdrawn and filed again if the
  union has to wait six months, as press reports of two campaigns say
  ([2014](https://insidehighered.com/node/36116),
  [2017](https://www.gwhatchet.com/2017/05/04/ras-left-in-the-dark-about-decision-to-cancel-unionization-election/)); the text of
  the NLRB Casehandling Manual, §11118, has not been checked.
- `src/campaigns.py` marks the petitions that set the outcome (`sets_outcome`) and writes the petitions of 2026 to a sealed
  file of their own. A petition of 2026 that belongs to two campaigns goes to the one that started first; the two stay apart.

Examples (invented; days after the first petition):

| Petitions | Outcome |
|---|---|
| day 0 lost on day 60; day 100 still open on day 365 | `open` |
| day 0 certified on day 60; day 100 still open on day 365 | `certified` |
| day 0 lost on day 60; day 300 certified on day 350 | `lost`; `certified` in the sensitivity analysis of point 10 |

**Options that were compared for point 8**

| Option | Outcome of the campaign | For | Against |
|---|---|---|---|
| A Any certified (**primary**) | `certified` if any case is certified | already in the protocol; no tie; asks whether the effort won anywhere | one win and nine losses count as `certified`; more sites mean more chances to win, and the number of sites is not known at the first filing, so the model cannot adjust for it |
| B Majority of sites | the most frequent outcome among the sites | closer to the usual result of the effort | two sites that differ are always a tie, so a tie rule is needed; needs a list of sites, which the script does not make (an episode is one city, not one site) |
| C First petition (**sensitivity**) | outcome of the earliest case; on the same day, the lowest case number | fits predictors measured at the first filing; does not depend on the number of sites | later sites are ignored; a first petition that is withdrawn and filed again counts as `withdrawn_dismissed` even if the second one wins. Taking the first episode instead of the first case avoids this for a new petition within 180 days |
| D Each site by itself | one outcome for each site; the campaign stays the unit for clusters and `diff_w` | nothing is averaged away; more units | sites of one campaign are not independent, so standard errors and the bootstrap must be grouped by campaign; changes the Stage 2 unit and gate G4 (300 campaigns); needs a list of sites; a repeat petition at one site is hard to tell from a second site |

Example (invented), one campaign with three sites, all closed by day 365: first lost, second certified, third lost. A gives
`certified`, B `lost`, C `lost`, D two `lost` and one `certified`.

`diff_win` and `diff_loss` (H3) use the primary outcome.

Any change is made before the registration snapshot is read and is recorded in `docs/DEVIATION_LOG.md`.

## 4. Pairs for the second coder

For both petitions of a pair the coder sees the names of employer and petitioner, the address and the filing date. If the
address has none or another city than the case, the city of the case is shown as well. Every pair gets both questions (A19).

| Question | Meaning |
|---|---|
| `same_campaign` | Do both petitions belong to one organizing effort at the same employer? The same employer is one firm, however its name is written. The second petition can repeat the first one, or cover another unit or another site in the same local area (a town and the places around it). Sites in different parts of a state are separate efforts, even if one union organizes them one after another |
| `same_cluster` | Do both petitions belong to one connected wave of organizing by the same national union? Employers and places can differ. Sites of a chain that one union organizes one after another are such a wave |

- Answers: `yes`, `no` or `cannot tell`. A yes to `same_campaign` is also a yes to `same_cluster`.
- The answers rest on names, places and dates only. There is no fixed number of days or miles. If these facts do not settle a
  question, the answer is `cannot tell`.
- Case pages of nlrb.gov, news about a campaign and results are not used.
- The coder is not told what the rules did with a pair or how the pairs were chosen, and does not get §3 of this manual. The
  coder does not look the rules up either, in this repository or elsewhere, before all pairs are answered.
- The answers change no campaign of the primary analysis.

## 5. Check of 65 cases against nlrb.gov

`src/g0_nlrb.py` draws 65 RC, RM and RD cases of the five states filed 2013–2023, and five test cases of the same years from
other states (A19). Cases without a state in the database are not drawn. `src/spot_check.py` compares them with their case pages.
The author runs it; nobody opens the pages.

**Number of cases.** The attribute sampling table of the HUD Consolidated Audit Guide
([2000.04 REV-2, Appendix A](https://hudoig.gov/sites/default/files/2024-02/appendix.pdf)) gives 65 for a confidence level of 95%,
a tolerable error rate of 5% and no expected error. The guide is written for audits of housing programs; using its table here is
the author's choice. If all 65 match, the exact one-sided 95% upper bound of the error rate is 4.5%.

**What the script reads.** Three lines of the page: `Case Number`, `Date Filed` and `Location`. The case type comes from the case
number. Nothing else of the page is stored or printed. If a line is missing or appears twice, the script takes nothing and stops.

**Order.** First the five test cases. If one of them does not match, the 65 pages are not read until the cause is found and
corrected.

| Result | Meaning |
|---|---|
| `match` | number, type, filing date, city and state agree |
| `mismatch` | at least one differs; only the name of the field is written down |
| `fetch error` | the page did not come; it is asked for again later |
| `parse error` | a line is missing or appears twice; the script stops and has to be corrected |

The check passes only if all 65 cases match. The cause of a mismatch is explained in the deviation log, then the error is
corrected and the data are built again. To find the cause, the script can show the value of nlrb.gov for that one field. After a
correction 65 other cases are drawn, because the corrected ones would pass by construction.

**Limit.** The check covers cases filed up to 2023. It says nothing about the cases of 2024–2025, which are the holdout. After
registration the same script could compare cases of these years as well; this is not planned (PROTOCOL §12).
