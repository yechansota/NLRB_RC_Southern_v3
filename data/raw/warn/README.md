# State WARN notices (development snapshot, retrieved 2026-12-17)

WARN is a **sensitivity predictor only** (amendment A4): NC 2014–2025 and SC 2022–2025. Other states and years are
kept for documentation. No personal contact fields are stored: Georgia entry pages (which show contact names, phone
numbers and e-mails) are not kept; only their SHA-256 (`ga/entry_pages_sha256.txt`) and non-personal fields.

| State | Files | Coverage | County | Integrity result |
|---|---|---|---|---|
| NC | `nc/nc_{2014..2025}.pdf`, `nc_parsed.csv`, `nc_reconciliation.csv` | 2014–2025 | report field from 2018; city only 2014–2017 | parsed counts and employee sums equal every report total; 2017 lists 53 rows for 52 notices (sum matches); 2016 source date typo `07/201/201`; one row per notice × location from 2018 (deduplicate on WARN No. for notice counts); out-of-state locations have county `N/A` |
| SC | 16 PDFs, `sc_raw_rows.csv` (all years, table cells), `sc_2022on_rows.csv`, `sc_2022on_reconciliation.csv` | reports 2013–2026 | report field from 2022; city only 2013–2021, no notice date | 2022 on: table + text merge equals each report's "Total WARN" header; table extraction alone drops rows; 2024 report list (56, 5,439) differs from its own county summary (50, 4,940); 2022 and 2023 reports end 12/15 and 11/28; 2024 report runs to 2025-03-07 and overlaps the 2025 report (deduplicate) |
| TN | `tn/rep.html`, `tn_parsed.csv` | 2021–2026 posted | report field | notice-number gaps: 2022 only #1–5, 2023 #1–31 missing, 2024 #1–25 missing; one number reused |
| GA | `ga/ga_ajax.json`, `ga_parsed.csv`, `pv.html` | submitted 2023-01-17 on | entry field; 98 rows put a GA county in "County (if not in Georgia)" | ID gaps; multi-location notices give first location's county only; union-represented field never used |
| AL | `al/al_warn_list.html`, `al_parsed.csv` | 1998–2026 | city only | type values "Closing \*", "Layoff \*" undefined on the page |

Scripts (`scripts/`): `nc_parse.py`, `sc_parse.py` (table cells), `sc_parse2.py` (text lines keyed on the 46 SC county
names, `sc/label_geography_sc.csv` from LEHD schema V4.14.0), `sc_merge.py`, `tn_parse.py`, `ga_entries.py`,
`ga_parse.py`. Run each with `python -I script.py DIR`. No official external count of WARN notices was found, so
reconciliation is against each report's own totals and notice-number continuity.

`tn/rep.html` and `ga/pv.html` are not in Git (`.gitignore`): the saved Tennessee page holds a page token of the state
site's public search, and the saved Georgia page holds two token-like page-state strings. Their source URLs and SHA-256
stay in `MANIFEST.csv`. The parsed rows are in `tn_parsed.csv` and `ga_parsed.csv`; `tn_parse.py` needs the Tennessee page.
