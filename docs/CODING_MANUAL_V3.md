# Coding manual, protocol v3.0 (DRAFT)

Status: draft, 2026-12-29. Not frozen. Written without looking at case records; tested on invented cases only. Items marked
**[OPEN]** need the author's decision before the registration snapshot is read. `docs/PROTOCOL.md` and `config/prereg.yaml`
win if this file disagrees. The v2.3 manual stays frozen; §1–2 here say what is reused from it.

| Code | Made by | Section |
|---|---|---|
| Industry, `manufacturing` | coder | 1 |
| County | script (`src/petition_county.py`) | 2 |
| Campaign, cluster | script (`src/campaigns.py`) | 3 |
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
| Name comparison | a line repeated within one record counts once (V3-24); lower case, `&` as "and", punctuation removed, legal suffixes (Inc, LLC, Corp, Co, ...) removed. Both names must then be equal, letter by letter |
| City | as in the county rule: lower case, st/ft/mt, no trailing "city" or "town" |
| City and state, if the database has no state | those of the first employer record that has a state (A18) |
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

`src/campaigns.py` writes every pair of cases that a rule joined, with the rule, the days between them and whether the names
differ as written, to a sealed file. The boundary list of `docs/SECOND_CODER_PLAN.md` §1 (b) is taken from it: all pairs of
rules 2, 3 and 4, and pairs of rule 1 whose names differ. The second coder answers yes or no: are both cases part of one
organizing effort by one national union? The answer rests on names, places and dates only. The list holds joined pairs only, so
it cannot show links that the rules miss; the analysis with nearly equal names (§3.4) covers a part of these.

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
