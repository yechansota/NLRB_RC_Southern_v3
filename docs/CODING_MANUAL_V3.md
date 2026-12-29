# Coding manual, protocol v3.0 (DRAFT)

Status: draft, 2026-12-29. Not frozen. Written without looking at case records; tested on invented cases only. Items marked
**[OPEN]** need the author's decision before the registration snapshot is read. `docs/PROTOCOL.md` and `config/prereg.yaml`
win if this file disagrees. The v2.3 manual stays frozen; §1–2 here say what is reused from it.

| Code | Made by | Section |
|---|---|---|
| Industry, `manufacturing` | coder | 1 |
| County | script (`src/petition_county.py`) | 2 |
| Episode, campaign, cluster | script (`src/campaigns.py`) | 3 |
| `same_campaign` for listed pairs | second coder | 4 |
| Spot check of 30 cases | a person | 5 |

## 1. Industry and manufacturing

- Industry group, evidence and tiers: v2.3 `CODING_MANUAL.md` §1–2.
- `manufacturing` = 1 if the NAICS code of the facility starts with 31, 32 or 33; 0 if it starts with anything else;
  `unknown` if no code can be given. Code the establishment in the petition, not the parent company.
- Contractors inside a plant (staffing, cleaning, logistics, maintenance) are coded by their own activity.
- `unknown` cases leave the subgroup analysis of Stage 1 (PROTOCOL §4) and form a third level in Stage 2 (PROTOCOL §5).
- **[OPEN]** Tier needed for `manufacturing`: High and Medium only, or also Low.

## 2. County

The script decides (A11–A13). Nobody corrects a county by hand in the primary analysis. A petition without a county stays
without one.

## 3. Campaigns and clusters

### 3.1 Fields

| Field | Rule |
|---|---|
| Employer | name on the employer record that also gives the facility address; the case name if that is empty |
| Petitioner | party listed as Petitioner; else the union listed as Involved Party; else, in RC and RM cases, the party listed as Union |
| Name comparison | lower case, `&` as "and", punctuation removed, legal suffixes (Inc, LLC, Corp, Co, ...) removed. Both names must then be equal, letter by letter |
| City | as in the county rule: lower case, st/ft/mt, no trailing "city" or "town" |
| Brand (rule 3) | `config/campaign_names.yaml` → `brands`; an employer that matches nothing is its own brand |
| Petitioner in rules 3 and 4 | `campaign_names.yaml` → `petitioners` joins spellings of one union; rules 1 and 2 use the name as filed |
| Installation (rule 4) | `campaign_names.yaml` → `installations`, looked for in facility street, facility city, unit city and employer name, in that order. Old and new names of a base are one place. A street named after a base ("Fort Benning Road") does not count |

Closing, status, election and certification fields are never used.

### 3.2 Rules

| Rule | Same | Cases | Days | Joins |
|---|---|---|---|---|
| 1 Base episode | employer, unit city, state, petitioner | RC, RM, RD | at most 180 after the previous case | cases → episode |
| 2 Repeat petitions | employer, facility county, petitioner | RC, RM | at most 365 after the previous petition | episodes → campaign |
| 3 Multi-site | brand, state, petitioner | RC, RM | at most 90 after the previous petition | campaigns → cluster |
| 4 Installation | installation, petitioner; employers differ | RC, RM | at most 180 apart | campaigns → cluster |

- Links chain. If A joins B and B joins C, all three are one unit, even if A and C are further apart than the limit. So a
  unit can last longer than the number of days in its rule.
- An episode, campaign or cluster is named after its earliest case (same day: lowest case number).
- A cluster starts on the date, and in the county, of its earliest filing. If that case has no county, the start has none;
  no county is taken from a later case.
- Rule 1 also joins cases with an empty petitioner, as v2.3 does. Rules 2 to 4 need a petitioner, rule 2 also a county.
- Units with RD cases only are kept and counted apart. They are not organizing attempts.

### 3.3 Examples (invented)

| Cases | Result |
|---|---|
| Acme Foods, Inc. (1 March) and ACME FOODS LLC (1 June), same city, same local | one episode |
| The same employer, city and local 200 days apart | two episodes, one campaign (rule 2) |
| The same employer, county and local, two cities, 120 days apart | two episodes, one campaign (rule 2) |
| Two stores of one brand in one county but two cities, same union, 60 days apart | one campaign (rule 2), if the employer name is the same |
| The same employer and local 400 days apart | two campaigns |
| Two stores of one brand in Atlanta and Savannah, same union, 60 days apart | two campaigns, one cluster (rule 3) |
| The same two stores, one in Georgia and one in Alabama | two clusters |
| A food contractor and a maintenance contractor at one base, same union, 150 days apart | two campaigns, one cluster (rule 4) |
| The same contractors, different unions | two clusters |

### 3.4 Choices to confirm

Point 1 is decided (A14, 2026-12-29): rule 2 counts from day 0, so petitions of one employer and one union in one county
are one campaign even if the cities differ. Two sites of a brand in one county, filed at most 365 days apart, are therefore
one campaign, not two campaigns in one cluster, if the employer name is the same after cleaning.

The protocol leaves points 2 to 7 open. The script does what the third column says.
Points 8 to 11 concern outcomes and follow below the table.

| # | Point | Now in the script | Other option |
|---|---|---|---|
| 2 | Long chains, for example one brand with a petition every two months | one cluster for as long as the chain runs | limit counted from the first petition **[OPEN]** |
| 3 | RD cases | petitioner is mostly a person, so an RD case rarely joins the union's campaign | compare with the incumbent union **[OPEN]** |
| 4 | Start of a cluster whose earliest case is an RD case | the RD filing, because PROTOCOL §10.1 says earliest filing | earliest RC or RM petition **[OPEN]** |
| 5 | Locals of one union ("Local 42", "Local 1055") | different petitioners | national affiliation, as in H1 **[OPEN]** |
| 6 | Misspelled names | not joined; no fuzzy matching | list of near matches for hand review, 2013–2023 only **[OPEN]** |
| 7 | Installation list | bases from the public lists named in the file; NC, SC and TN come from an unofficial list | check against official lists **[OPEN]** |

**Outcome of a campaign with several petitions.** No script makes outcomes yet.

Point 8 is decided (A15, 2026-12-29). If the sites of one campaign end differently, option A below is the primary analysis
and option C a sensitivity analysis. "First petition" is the earliest RC or RM case; on the same day, the lowest case number.

Points 9 to 11 are open. The last column is a recommendation, not a decision.

| # | Point | Now in the protocol | Options | Recommended |
|---|---|---|---|---|
| 9 | On day 365 no case is certified, one is lost or withdrawn and another is still open | not settled: PROTOCOL §5 calls "campaigns still open" `open`, but does not say whether one open case is enough | (a) `open` if any case is open; (b) judge the closed cases only | (a) **[OPEN]** |
| 10 | Petitions filed late in a campaign. Rule 2 chains, so petitions on days 0, 300 and 600 are one campaign | 365 days from the first filing: the petition of day 300 has 65 days to end, the one of day 600 never counts | (a) as now; (b) 365 days for each petition; (c) only petitions filed at most 180 days after the first set the outcome, all judged on day 365 | (c), with (a) as a sensitivity analysis **[OPEN]** |
| 11 | Campaigns that start in 2025 and go on in 2026. The script reads cases filed 2013–2025, so their petitions of 2026 are missing, while a campaign of 2016 has its petitions of 2017 | not mentioned | (a) leave as is; (b) read RC and RM petitions of 2026 only to complete campaigns that started by 2025-12-31; they enter no Stage 1 count and no cluster start | (b) **[OPEN]** |

Reasons for the recommendations:

- **9 (a).** The open case can still be certified, so `lost` would be a guess. Cost: more campaigns are `open` and left out,
  and the holdout comes closer to the 20% limit of PROTOCOL §10. Report how many campaigns are `open` for this reason alone.
- **10 (c).** Every petition that counts has at least 185 days to end, and a late petition cannot turn a finished campaign
  into an `open` one. 180 days is already the limit of rule 1, so no new number is chosen. Cost: a win from a later petition
  is not counted. Option (b) needs a later snapshot: a petition filed in October 2026 in a campaign of 2025 has 365 days only
  in October 2027.
- **11 (b).** Under option A a missing petition can only lower the chance of `certified`, and this happens in campaigns
  of 2025 only, which are in the holdout. Training and holdout would be measured differently. The outcome of the first petition (option C) is not
  affected. Under 10 (c), petitions filed up to June 2026 are enough.

**Options that were compared for point 8**

| Option | Outcome of the campaign | For | Against |
|---|---|---|---|
| A Any certified (**primary**) | `certified` if any case is certified | already in the protocol; no tie; asks whether the effort won anywhere | one win and nine losses count as `certified`; more sites mean more chances to win, and the number of sites is not known at the first filing, so the model cannot adjust for it |
| B Majority of sites | the most frequent outcome among the sites | closer to the usual result of the effort | two sites that differ are always a tie, so a tie rule is needed; needs a list of sites, which the script does not make (an episode is one city, not one site) |
| C First petition (**sensitivity**) | outcome of the earliest case; on the same day, the lowest case number | fits predictors measured at the first filing; does not depend on the number of sites; points 9 to 11 do not arise | later sites are ignored; a first petition that is withdrawn and filed again counts as `withdrawn_dismissed` even if the second one wins. Taking the first episode instead of the first case avoids this for a new petition within 180 days |
| D Each site by itself | one outcome for each site; the campaign stays the unit for clusters and `diff_w` | nothing is averaged away; more units | sites of one campaign are not independent, so standard errors and the bootstrap must be grouped by campaign; changes the Stage 2 unit and gate G4 (300 campaigns); needs a list of sites; a repeat petition at one site is hard to tell from a second site |

Example (invented), one campaign with three sites, all closed by day 365: first lost, second certified, third lost. A gives
`certified`, B `lost`, C `lost`, D two `lost` and one `certified`.

`diff_win` and `diff_loss` (H3) use the primary outcome.

Choice for point 9: ________  Point 10: ________  Point 11: ________  Date: ____________

Any change is made before the registration snapshot is read and is recorded in `docs/DEVIATION_LOG.md`.

## 4. Pairs for the second coder

`src/campaigns.py` writes every pair of cases that a rule joined, with the rule, the days between them and whether the names
differ as written, to a sealed file. The boundary list of `docs/SECOND_CODER_PLAN.md` §1 (b) is taken from it: all pairs of
rules 2, 3 and 4, and pairs of rule 1 whose names differ. The second coder answers yes or no: are both cases part of one
organizing effort by one union? The answer rests on names, places and dates only.

**[OPEN]** Pairs with a case filed in 2024 or later show a sealed place. Either they wait until unsealing, or the coder sees
them and only the agreement rate is reported.

## 5. Spot check of 30 cases against nlrb.gov

`src/g0_nlrb.py` draws 30 RC, RM and RD cases filed 2013–2023 and writes `data/raw/nlrb/spot_check.csv`.

**What is compared.** Case number, case type, filing date, city and state. `match` is `yes` if all agree and `no` otherwise;
`note` says which field differs. Nothing else is written down.

**What must not be opened or recorded**

1. Open only the page of the listed case, through the link in the sheet.
2. Do not open links to related cases filed in 2024 or later. If a related case shows no filing date, do not open it either.
3. Do not use the search, list or map pages of nlrb.gov for this check; they can show cases of 2024 and 2025.
4. Case pages also show status, closing reason, tallies and documents. These are sealed for all years (PROTOCOL §9). Do not
   read them on purpose, open the documents, note them, or talk about them.
5. If a sealed item, or a page of a case filed in 2024 or later, was seen by accident, write down the case number and what
   was seen. It goes into the data access log and the deviation log (PROTOCOL §9).

**Who does it: [OPEN]**

| Option | For | Against |
|---|---|---|
| A person outside the analysis | the author sees no outcome | someone has to be found and briefed |
| The second coder | already briefed and bound to silence | sees outcomes of cases that may be in the coding sample |
| The author | no one else needed | sees outcomes of up to 30 cases before registration; has to be logged as a look at sealed data |

Decision: ____________________  Date: ____________  Name kept with the access log, not published.
