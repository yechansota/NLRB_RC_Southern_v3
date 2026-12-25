# QWI extract (LEHD release R2026Q4, schema V4.14.0), retrieved 2026-12-17

- Files `qwi_{st}_sa_f_{gc,gs}_ns_op_u_tot.csv`: private ownership (A05), all firms, NAICS sector level plus
  all industries (00), not seasonally adjusted, county file (`gc`, which also carries the state rows,
  `geo_level` S) and state file (`gs`). Only total rows are kept: `sex` = 0, `agegrp` = A00; years 2013–2026Q1.
- Source files are not stored (1.1 GB gz). Each source file's official md5 (uncompressed, from `qwi_{st}.md5sum`)
  was verified (all 10 match) and is listed in `MANIFEST.csv` with the gz SHA-256. The same files are archived at
  `https://lehd.ces.census.gov/data/qwi/R2026Q4/{st}/` (md5 checked identical for GA county file).
- `version_qwi_{st}.txt`: release version files (coverage: AL 2001Q1, GA 1998Q1, NC 1992Q4, SC 1998Q1, TN 1998Q1,
  all through 2026Q1 for all-firms tables).
- `schema_V4.14.0/`: official LEHD definitions used (flags, variables, ownership, industry labels).
- `scripts/qwi_fetch.py`: download, md5 check and filter (`python -I qwi_fetch.py OUTDIR`).
- Cleaning (`src/qwi_clean.py`, tests in `tests/test_qwi_clean.py`):
  W1 status flag 5 (suppressed) → value missing + `qwi_suppressed`, no imputation;
  W2 state rows separated from county rows by `geo_level`;
  W3 measures that need the following quarter (EmpEnd, EmpS, Sep, EarnS and related) are structurally missing in
  the last quarter (2026Q1) → `qwi_not_yet_available`, not treated as suppression;
  W4 `Payroll` is suppressed (flag 5) in every public cell → dropped.
- Integrity results (development snapshot; see docs/DATA_INVENTORY_v3.md and access log entry 9):
  0 duplicate keys; counties identical to QCEW; county sum vs state ±0.002% (all industries);
  sector sum vs all industries ±0.36% where all sectors are released; state QWI Emp vs QCEW month-3 employment
  of the prior quarter −1.5% to +1.6% except 2020Q2 (−4.6%). County-level QWI vs QCEW gaps are large
  (31% of counties ≥10,000 jobs beyond ±5%), so the ±2% external check is applied at state level only.
