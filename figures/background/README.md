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
  file starts from 594 petitions. The difference has been narrowed down but not closed; see "593 or 594" below.
- Chart 2: 519 petitions in 141 of 467 counties; 326 counties show none. Another 75 petitions have no known county and
  are not on the map. These are counts, not rates.
- Chart 3: fewer than 200 workers, 32 petitions and 3,213 workers; 200 to 999, 5 and 1,807; 1,000 or more, 9 and 23,049;
  size not stated, 1. A site that filed more than once is counted each time. One person classified the industries.

All-industry petitions from 2024 and 2025 are left out because they belong to the sealed holdout (`docs/PROTOCOL.md`
section 9). The look at these counts is recorded in `docs/DATA_ACCESS_LOG_v3.md`, entry 24.

## 593 or 594

The two charts come from two separate copies of the NLRB records: chart 1 from an export of the NLRB website, chart 2
from a public mirror of it (labordata). The totals differ by one petition.

- An earlier version of the chart 1 file (commit `f11ee55`, May 2026) also adds up to 594. It differs from the current
  version (`8b78bb9`) in one of 180 state-quarters: Georgia, 2022Q4, 8 petitions then and 7 now.
- The NLRB test record that this study excludes, `10-RC-305694`, was filed in Atlanta on 2022-10-22, in that same
  state-quarter. The simplest reading is that the newer export no longer holds the test record. This has not been
  checked against the case list.
- That does not explain chart 2. The v2.3 total already leaves the test record out, so v2.3 still holds one petition
  that the chart 1 file lacks. The published totals cannot show which one. It takes a comparison of case numbers for
  2015–2023, planned for the integrity gate G0.

## Redraw the charts

```bash
python -m pip install -r figures/background/requirements.txt
python figures/background/make_charts.py --check
```

The script downloads its inputs from fixed commits, checks their SHA-256 and compares the new charts with the stored
ones. It is a readable rewrite of the script that first drew them (SHA-256 `37639df0af4d6fde...`), and its images match the
stored charts pixel by pixel. The stored PNGs are its direct output. File hashes can still differ on another system,
because image compression can vary, so the check compares pixels.

| Stored file | SHA-256 of the file | SHA-256 of the pixels (RGB) |
|---|---|---|
| `1_petitions_by_year.png` | `c34e6cf7d3877358fea6b708e532861d4d03af81fce8d5ab744353145d36db84` | `cf3d4b151db3bebe99446252f4435938a9b52e71e7e33b73944edf094d78802a` |
| `2_petitions_by_county.png` | `aeb05f0dfe8c0a094394cf8a932d23d76f7256d4960ecc47431b885f606feeb9` | `23e6ebdbb057b1eed64de8d65858c6843c33a4c8c146d1d920c249945178b1b1` |
| `3_manufacturing_size.png` | `00d1c80b313a55af7d78c7cda9dca32af23b61649dec9ff0737c4960053d3c9f` | `94820f727c042b0105c23462b7ee1b402b444a30c78a5be20dd045eb734c941b` |

Input hashes are in the `INPUTS` table of the script and in `docs/DATA_ACCESS_LOG_v3.md`, entry 24.
