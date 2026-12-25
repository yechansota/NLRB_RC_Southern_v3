# Union Organizing in Five Southeastern States
## Where attempts happen, how they end, and whether diffusion helps forecast them: Georgia, Alabama, South Carolina, North Carolina and Tennessee, 2015–2025

> **Status (December 2026).** Draft protocol v3.0, not yet preregistered. This repository holds the protocol, the
> predictor data and the code that builds and checks the predictors. It contains no NLRB case data and no outcome
> results. The predictor extracts are development snapshots and will be pulled again at registration (amendment A3).

---

## 1. Question

In five Southeastern states, where and when are union organizing attempts made, and what separates attempts that end in
certification from those that do not? The central comparison asks whether competing theories, and spatial diffusion
([Hedström, 1994](https://ae-info.org/ae/User/Hedström_Peter/Publications)) in particular, improve out-of-sample
forecasts over a baseline.

The study follows the frozen v2.3 study of Southern manufacturing
([NLRB_RC_Southern_Manufacturing](https://github.com/yechansota/NLRB_RC_Southern_Manufacturing)), which ended in
descriptive mode because too few petitions reached its panel. Version 3.0 covers all industries.

## 2. Design

| Stage | Question | Unit | Outcome |
|---|---|---|---|
| 1: attempts | Where and when are petitions filed? | county × quarter | number of RC + RM petitions |
| 2: outcomes | How does a campaign end? | campaign | certified / lost / withdrawn or dismissed, 365 days after first filing |

Elections are a selected sample, because unions file and proceed where they expect to win
([Farber, 2001](https://ideas.repec.org/a/sae/ilrrev/v54y2001i2p329-348.html)), so withdrawal and dismissal are a
separate outcome.

| Bundle | Primary variables | Source |
|---|---|---|
| Economic grievance | `g_wage`, `d_unemp` | BLS QCEW, BLS LAUS |
| Workplace grievance | `osha_complaint` | OSHA enforcement data |
| Exit options | `qwi_sep` | Census QWI |
| Employer resistance | `ca_a13` | NLRB charges |
| Diffusion | `diff_w` | NLRB petitions in nearby counties |

Each bundle is added to the same baseline and judged by out-of-sample scores: rolling origins for 2018–2023 and one
sealed holdout, 2024–2025. The single confirmatory comparison is the holdout log-score gain of the diffusion model in
Stage 1. Full definitions are in [`docs/PROTOCOL.md`](docs/PROTOCOL.md); [`config/prereg.yaml`](config/prereg.yaml) is
the machine-readable version and wins if the two disagree.

## 3. Sealing and records

- Before registration, no sealed data are opened and no outcome–predictor association is computed. Sealed: county
  patterns of cases filed in 2024–2025, and all closing and election results.
- Every look at study data is recorded in [`docs/DATA_ACCESS_LOG_v3.md`](docs/DATA_ACCESS_LOG_v3.md), including what
  was already known from v2.3.
- Amendments and corrections are listed in [`docs/DEVIATION_LOG.md`](docs/DEVIATION_LOG.md).

## 4. Data

Sources, coverage and limits are in [`docs/DATA_INVENTORY_v3.md`](docs/DATA_INVENTORY_v3.md). Each folder in `data/raw/`
has a `README.md` and a `MANIFEST.csv` with SHA-256 hashes and requests.

| Folder | Content |
|---|---|
| `qcew/`, `laus/`, `qwi/` | county establishments and wages, unemployment, separations |
| `osha/` | inspections and related activities, five states, 2013–2025 |
| `hud/`, `geo/` | ZIP–county crosswalks and the geocoding check |
| `warn/` | state layoff notices (sensitivity analysis only) |

Three items are not in Git: the full OSHA related-activity extract (over GitHub's file limit; archived on Zenodo,
DOI [10.5281/zenodo.25402645](https://doi.org/10.5281/zenodo.25402645), restricted access) and two saved state web
pages, Georgia and Tennessee (`data/raw/warn/README.md`).

## 5. Reproduce

```bash
python -m pip install -r requirements.txt
python -m pytest -q                       # unit tests and checks on the stored extracts
python -m src.g0_predictors data/raw      # integrity gate, predictor side
python -m src.osha_checks data/raw        # OSHA complaint grouping, county rule and distribution
```

`src.panel_predictors.build("data/raw")` returns the county × quarter predictor panel. The download scripts are in
`data/raw/<source>/scripts/`; those that need a key read it from an environment variable, and no key is stored here.

## 6. Repository layout

```
config/prereg.yaml        every analysis choice (single source of truth)
docs/                     protocol, data inventory, feasibility plan, integrity checklist, second-coder plan,
                          data access log, deviation log
data/raw/                 public source extracts, manifests, download and check scripts
src/qcew_clean.py         QCEW suppression rules and additivity checks
src/laus_clean.py         LAUS quarterly rates and identity checks
src/qwi_clean.py          QWI status flags and total-cell checks
src/panel_predictors.py   predictor panel, lags by quarter index, OSHA complaint groups
src/g0_predictors.py      integrity gate, predictor side
src/osha_checks.py        checks of the OSHA complaint measure
tests/                    unit tests and checks on the stored extracts
```

## 7. Limits and use

- A forecast gain does not establish a cause.
- NLRB petitions miss organizing outside the Board process, and charge counts understate employer resistance.
- The holdout falls in a different legal regime from the training years (protocol section 5.1).
- Results are reported for groups only. This project does not produce workplace-level forecasts or risk scores, and it
  must not be used to screen, rank or monitor employees or facilities (protocol section 12).
- The OSHA and WARN extracts are public records and name establishments as published by the agencies. A listing says
  nothing about organizing at that establishment.

## 8. License and citation

Code and documents are under the [MIT License](LICENSE). Source data remain subject to the terms of the agencies that
publish them. Citation details are in [`CITATION.cff`](CITATION.cff).

## Tools

The author used Claude (Anthropic) to help draft code and documentation, and reviewed and takes responsibility for all
content.

## Author
**Yechan (Sean) Kim** · [GitHub @yechansota](https://github.com/yechansota) · Previous study: [NLRB_RC_Southern_Manufacturing](https://github.com/yechansota/NLRB_RC_Southern_Manufacturing)
