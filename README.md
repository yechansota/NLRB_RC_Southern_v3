# Union Organizing in Five Southeastern States
## Where do workers try to unionize, how do those attempts end, and do they spread to nearby places?

> **Status (December 2026).** Draft protocol v3.0, not yet preregistered. This repository holds the protocol, the
> predictor data and the code that builds and checks the predictors. It contains no NLRB case records and no results
> from this study. Three background charts in [`figures/background/`](figures/background/README.md) show petition counts
> drawn from the author's earlier public projects. The predictor extracts are development snapshots and will be pulled
> again at registration (amendment A3).

---

## Abstract

This study asks two questions about union organizing in Georgia, Alabama, South Carolina, North Carolina and Tennessee.
First, where and when do workers, unions or employers ask the National Labor Relations Board (NLRB) to settle whether
a union will represent a workplace? Second, how do those attempts end?

The first part counts these requests, called petitions, in every county and quarter from 2015 to 2025, in all
industries. The second part follows each organizing campaign for one year and records whether the union was certified,
lost, or the case was withdrawn or dismissed.

Five explanations are compared: economic pressure, workplace safety complaints, how easily workers can change jobs,
employer resistance, and spread from nearby counties. Each is judged by how well it predicts data that were not used to
build the model. The main test is whether recent petitions in nearby counties improve predictions of the number of
petitions in 2024 and 2025.

All data come from public government records. The analysis plan is a draft and has not been registered yet, so there are
no results to report. Better predictions would not prove a cause, and the study makes no predictions about individual
workplaces.

## Motivation

My last study looked at seven manufacturing groups in these five states. Only 40 petitions could be used, too few to run
a model. This project covers every industry and asks a broader question: does union organizing spread from one place to
the next?

Past research points in different directions. In Sweden between 1890 and 1940, the growth of unions was driven in part
by spread between nearby places (Hedström, [1994](https://doi.org/10.1086/230408)). In the United States, narrow union
wins are followed by more wins in the same state and industry ([Derenoncourt et al.,
2026](https://www.nber.org/papers/w35571)), and counties with a Starbucks union election later saw more elections at
other employers ([Schaller, McCollum & Shakya, 2025](https://www.aeaweb.org/conference/2026/program/paper/E9bFrEZD)).
But another study found that an election in the same commuting area raises the chance of a new one only very slightly
([Schaller & Thomaz, 2023](https://aeaweb.org/conference/2023/program/paper/bhfi9SsS)).

I want to know something practical: if I already know a county's own history, does knowing what happened in nearby
counties help me predict what comes next?

These five states are a hard test, because unions are rare there. In 2025, 2.5% of workers in North Carolina and 6.3% in
Alabama were union members ([BLS](https://www.bls.gov/news.release/union2.t05.htm); averages exclude October). All five
have right-to-work laws, so differences in those laws cannot explain differences between them. In August 2023 the NLRB's
*Cemex* decision changed the rules for union recognition nationwide. I adjust for that change, but I do not measure its
effect.

**About me.** I work in human resources for a manufacturer in the study region. This is an independent project. I use
only public data, and I publish nothing about individual workplaces.

## How it works

The study has two parts.

1. **Attempts.** I count the petitions filed in each county and quarter.
2. **Endings.** I follow each campaign for 365 days after its first petition. The union is certified, it loses, or the
   case is withdrawn or dismissed. I keep that last group separate because unions tend to go ahead where they expect to
   win ([Farber, 2001](https://ideas.repec.org/a/sae/ilrrev/v54y2001i2p329-348.html)).

I then compare five explanations.

| Explanation | What I measure | Source |
|---|---|---|
| Economic pressure | wage growth (`g_wage`), change in unemployment (`d_unemp`) | BLS |
| Workplace safety | complaints that led to OSHA inspections (`osha_complaint`) | OSHA |
| Changing jobs | how often workers leave their jobs (`qwi_sep`) | Census |
| Employer resistance | charges that an employer violated organizing rights (`ca_a13`) | NLRB |
| Spread | recent petitions in other counties, with closer ones counting more (`diff_w`) | NLRB |

I add each explanation, one at a time, to the same basic model. First I practice on 2018–2023, predicting each year only
from earlier years. The final test is 2024–2025, and I will run it once. The main question is whether nearby petitions
improve the predicted number of petitions in those two years. If a check with invented petitions shows that two years are too few to
tell, the practice years count as a second main result, under a stricter rule for both.

Full definitions are in [`docs/PROTOCOL.md`](docs/PROTOCOL.md). [`config/prereg.yaml`](config/prereg.yaml) is the
machine-readable version and wins if the two disagree.

## What I have not looked at

A fair test needs data I have not seen. Until I publicly register my plan, I will not open two things: how many petitions each
county had in 2024–2025, all industries together, and how cases in the five states ended. I also will not calculate how petitions
relate to the five explanations.

I did not start from zero.

- I already knew the reported results of four well-known campaigns, and my earlier projects showed national certification rates.
- For my last study I worked with a list of all 943 petitions filed in these states in 2013–2025. It has one row for each, with
  employer, city and filing date, and I coded their industry myself. So I have seen the single petitions of 2024 and 2025. That
  cannot be undone. For some petitions the list also showed that there had been an election, but not who won.
- I also knew by November 2026 that workers or unions filed 10 petitions at Starbucks in 2024 and 11 in 2025, and that 102 of
  the 943 petitions were at contractors on military bases. I wrote the two campaign rules for such cases, one brand and one
  base, after that.
- I have counted petitions of all industries by county for 2015–2023 only, and I have never run the main test.

For 2024–2025 the seal therefore covers county totals and results, not single petitions. Everything I knew or looked at is in
the [data access log](docs/DATA_ACCESS_LOG_v3.md), and every change to the plan is in the
[deviation log](docs/DEVIATION_LOG.md).

## Data

Sources, coverage and limits are in [`docs/DATA_INVENTORY_v3.md`](docs/DATA_INVENTORY_v3.md). Each folder in `data/raw/`
has a `README.md` and a `MANIFEST.csv` with SHA-256 hashes and requests.

| Folder | Content |
|---|---|
| `qcew/`, `laus/`, `qwi/` | county establishments and wages, unemployment, separations |
| `osha/` | inspections and related activities, five states, 2013–2025 |
| `hud/`, `geo/` | ZIP–county crosswalks, county centers and the geocoding check |
| `warn/` | state layoff notices (sensitivity analysis only) |

Three items are not in Git: the full OSHA related-activity extract (over GitHub's file limit; archived on Zenodo,
DOI [10.5281/zenodo.25402645](https://doi.org/10.5281/zenodo.25402645), openly accessible under CC0) and two saved
state web pages, Georgia and Tennessee (`data/raw/warn/README.md`).

## Reproduce

```bash
python -m pip install -r requirements.txt
python -m pytest -q                       # unit tests and checks on the stored extracts
python -m src.g0_predictors data/raw      # integrity gate, predictor side
python -m src.osha_checks data/raw        # OSHA complaint grouping, county rule and distribution
```

`src.panel_predictors.build("data/raw")` returns the county × quarter predictor panel. The download scripts are in
`data/raw/<source>/scripts/`; those that need a key read it from an environment variable, and no key is stored here.

## Repository layout

```
config/prereg.yaml        every analysis choice (single source of truth)
config/campaign_names.yaml  brands, national unions and military installations for the campaign rules
config/installation_sites.csv  every site of the official installation lists and what was done with it
docs/                     protocol, data inventory, feasibility plan, integrity checklist, second-coder plan, coding manual,
                          data access log, deviation log
data/raw/                 public source extracts, manifests, download and check scripts
figures/background/       three charts of petition counts from earlier public projects, with sources and the script
src/qcew_clean.py         QCEW suppression rules and additivity checks
src/laus_clean.py         LAUS quarterly rates and identity checks
src/qwi_clean.py          QWI status flags and total-cell checks
src/panel_predictors.py   predictor panel, lags by quarter index, OSHA complaint groups
src/petition_county.py    county of a petition, one rule for all years (A11, A12)
src/city_step_check.py    accuracy of the city step of that rule, tested on OSHA addresses
src/census_geocoder.py    Census batch geocoder; stores its answers with benchmark and hash
src/city_step_detail.py   that accuracy by number of candidate counties and by area
src/hud_vintage_check.py  change of HUD counties between file years
src/g1_missing_check.py   area of the petitions without a county, 2015–2023
src/metro_status.py       metropolitan counties, OMB delineation of 2023
src/petition_records.py   addresses of petitions and charges; blocks sealed columns, and cases from 2024 on except for sealed output
src/case_pages.py         takes three lines from a case page of nlrb.gov; keeps and prints nothing else
src/missing_state.py      place of petitions that have no state in the database, from these pages
src/spot_check.py         compares 65 drawn cases with these pages
src/g1_county_coding.py   share of petitions with a county, 2015–2023
src/g1_sealed_share.py    the same as one number for 2024–2025; counties go to a sealed file
src/sealed.py             writes sealed files and names them by SHA-256
src/snapshot.py           checks a database against the snapshot pinned in prereg.yaml
src/look.py               runs a look at study data only if row and code are committed; records input hashes
outputs/looks/            output of each logged run
src/g0_predictors.py      integrity gate, predictor side
src/g0_nlrb.py            integrity gate, NLRB side, for the registration snapshot
src/campaigns.py          campaigns and clusters (protocol section 3); totals printed, case table sealed
src/charges.py            charges against employers, the source of `ca_a13`; totals printed, table sealed
src/stage1_panel.py       outcomes, `own_lag`, `diff_w` and `ca_a13` by county and quarter; prints nothing
src/g2_stage1_counts.py   gate G2: petitions by year and by state, 2015–2023
src/g3_predictor_missing.py  gate G3: missing values of the predictors and state of their sources
src/g4_stage2_counts.py   gate G4: number of campaigns that Stage 2 can use, 2015–2023
src/stage1_model.py       forecasting models of Stage 1: terms, fit, log score, interval of a gain
src/g5_precision.py       gate G5: how often the main comparison would find spread of a given size
src/baseline_simulation.py  invented studies behind the choice of the basic model (A26)
outputs/baseline_simulation.txt  what that script printed
src/stage1_ladder.py      each Stage 1 model against the basic model, holdout and rolling origins
src/stage1_hypotheses.py  H1, H2 and the placebo checks
src/h1_simulation.py      invented studies behind the rules for H1 (A27)
outputs/h1_simulation.txt  what that script printed
src/stage2_outcomes.py    how a campaign ended, and wins and losses near a county for H3; refuses to run before registration
src/stage2_model.py       forecasting models of Stage 2: terms, fit with a weak penalty, scores, calibration
src/without_links.py      campaigns without the links that the second coder rejected; sealed, totals printed
src/pair_check.py         pairs of petitions for the second coder, and what the answers say about the campaign rules
src/case_check.py         sheets for the industry codes, 10% sample for the second coder, and how far the two coders agree
src/osha_checks.py        checks of the OSHA complaint measure
tests/                    unit tests and checks on the stored extracts
```

## What this project cannot tell you

- A better prediction does not prove a cause.
- Some organizing never goes through the NLRB, so I cannot see it. Charges also understate how much employers resist.
- I read the NLRB cases from a public copy of nlrb.gov. The copy can miss cases that appeared late, and it does not update
  closed cases. I will compare 65 cases with the original pages, but only cases filed up to 2023.
- A second person will check my campaign rules and a sample of my industry codes. The rules are public here, and the codes of my
  last study are public in its repository, so I cannot prove that this person has not read them.
- The rules changed shortly before the 2024–2025 test period, which makes the test harder to read.
- I report groups, never single workplaces. Please do not use this project to screen, rank or monitor employees or
  facilities.
- The OSHA and layoff files name employers because the agencies published them that way. Being listed says nothing about
  organizing there.

## Earlier projects

1. [NLRB_Case_Analysis-2013-2025](https://github.com/yechansota/NLRB_Case_Analysis-2013-2025): I compared charges of
   unfair treatment with later union petitions across the country.
2. [NLRB-EXIT-VOICE-GEO](https://github.com/yechansota/NLRB-EXIT-VOICE-GEO): I compared how often workers quit with
   charges of anti-union discrimination, state by state.
3. [NLRB_RC_Southern_Manufacturing](https://github.com/yechansota/NLRB_RC_Southern_Manufacturing) (v2.3): I studied
   seven manufacturing groups in the same five states. I had set a minimum of 50 petitions in advance and could use only
   40, so I reported counts and ran no model.

The first two used some of the same records as this study. I list what I learned from them in the [data access
log](docs/DATA_ACCESS_LOG_v3.md) and do not use it as evidence here. Their advice to employers is not part of this
project.

## License and citation

Code and documents are under the [MIT License](LICENSE). Source data remain subject to the terms of the agencies that
publish them. Citation details are in [`CITATION.cff`](CITATION.cff).

## Tools

The author used Claude (Anthropic) to help draft code and documentation, and reviewed and takes responsibility for all
content.

## Author
**Yechan (Sean) Kim** · [GitHub @yechansota](https://github.com/yechansota) · Previous study: [NLRB_RC_Southern_Manufacturing](https://github.com/yechansota/NLRB_RC_Southern_Manufacturing)
