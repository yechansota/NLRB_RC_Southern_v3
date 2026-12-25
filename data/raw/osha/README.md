# OSHA raw extracts (DOL API v4), retrieved 2026-12-15

- `inspection_<ST>.json`: OSHA `inspection` records, site_state = AL/GA/SC/NC/TN, open_date 2013-01-01 to 2025-12-31.
- `related_activity_range.jsonl`: OSHA `related_activity` rows for the activity_nr range of the inspection files
  (national range; restrict to the inspection files' activity_nr before use; drop exact duplicate rows, which the
  inclusive restart creates).
- `metadata_*.json`: DOL API field metadata (definitions, code lists).
- `MANIFEST.csv`: SHA-256, size, record count and request for each file.
- `fame_samm7_comparison.csv`: state-plan inspection counts by federal fiscal year (Oct–Sep) against FAME SAMM 7
  (safety + health), NC/SC/TN FY2015–2025. FAME reports: https://www.osha.gov/stateplans/famereport/{NC,SC,TN}.
  State-plan rule: `reporting_id` zero-padded to 7 digits starts with `045` (empirical; matches FAME within ±2%
  once `insp_scope` = D is excluded).
- `scripts/`: download scripts. The API key is read from the environment variable `DOL_KEY` and is not stored.
  `dol_pull.py inspection <ST> <OUT_DIR>` pulls inspections; `dol_related_range.py <lo> <hi> <out>` pulls related_activity.
  Register for a key at https://dataportal.dol.gov/registration.
- `related_activity_inspections.jsonl` (2026-12-18): the committed subset of `related_activity_range.jsonl`, i.e.
  rows whose `activity_nr` is one of the 103,534 inspections, all `rel_type` values, exact duplicates dropped,
  sorted (ties broken by the full row, so a rebuild gives the same SHA-256; regenerated 2026-12-24). Built by
  `scripts/related_subset.py`; `src/panel_predictors.py` reads it when present.
  `tests/test_osha_related_subset.py` checks that it equals the restricted full file when the full file is present.
- `related_activity_range.jsonl` (155 MB) exceeds GitHub's 100 MiB file limit and is listed in `.gitignore`.
  The original is kept outside Git (compressed copy archived on Zenodo, see below); its SHA-256 is in `MANIFEST.csv`.
- `related_activity_range.jsonl.gz` (2026-12-19): gzip -9 -n copy of the full extract for archive upload (7.95 MB).
  `gzip -t` passes; the decompressed SHA-256 equals the original's row in `MANIFEST.csv`. Check with
  `gunzip -c related_activity_range.jsonl.gz | shasum -a 256`.
- Archive: the `.gz` copy is deposited on Zenodo, DOI 10.5281/zenodo.25402645 (openly accessible under CC0,
  published 2026-12-19). Expected md5 of the deposited file: 78c75462f5ab478af918537fedb02569.
