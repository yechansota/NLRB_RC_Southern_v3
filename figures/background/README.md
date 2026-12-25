# Background charts

These charts describe union petitions in Georgia, Alabama, South Carolina, North Carolina and Tennessee. They use counts
from the author's earlier public projects. They are not results of this study: no model was fitted, no predictor was
used, and no election result is shown. A petition asks for a vote; it does not mean the union won.

| File | What it shows | Source |
|---|---|---|
| `1_petitions_by_year.png` | Petitions for a union vote (RC cases) per year, all industries, 2015–2023 | `state_quarter_panel.csv`, column `rc_count` only, in [NLRB_Case_Analysis-2013-2025](https://github.com/yechansota/NLRB_Case_Analysis-2013-2025) |
| `2_petitions_by_county.png` | The same petitions by county, 2015–2023 | `fig11b_all_rc_2015_2023_by_county.csv` in [v2.3](https://github.com/yechansota/NLRB_RC_Southern_Manufacturing/tree/main/outputs/exploratory); county outlines from the U.S. Census Bureau (2018) |
| `3_manufacturing_size.png` | 47 petitions in seven manufacturing groups by size, 2015–2025 | `t1_campaign_features.csv` in the same v2.3 folder |

## Values

- Chart 1: 2015 76, 2016 70, 2017 68, 2018 62, 2019 59, 2020 41, 2021 48, 2022 87, 2023 82; total 593. The v2.3 county
  file starts from 594 petitions; the one-petition difference between the two sources has not been traced.
- Chart 2: 519 petitions in 141 of 467 counties; 326 counties show none. Another 75 petitions have no known county and
  are not on the map. These are counts, not rates.
- Chart 3: fewer than 200 workers, 32 petitions and 3,213 workers; 200 to 999, 5 and 1,807; 1,000 or more, 9 and 23,049;
  size not stated, 1. A site that filed more than once is counted each time. One person classified the industries.

All-industry petitions from 2024 and 2025 are left out because they belong to the sealed holdout (`docs/PROTOCOL.md`
section 9). The look at these counts is recorded in `docs/DATA_ACCESS_LOG_v3.md`, entry 24.
