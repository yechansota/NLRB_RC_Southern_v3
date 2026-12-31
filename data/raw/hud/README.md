# HUD-USPS ZIP–county crosswalk (type 2), retrieved 2026-12-18

Primary ZIP→county source for OSHA (integrity plan step 4), and used in steps 2 and 4 of the county rule for petitions and charges
(A11). Token is read from env `HUD_TOKEN` and never stored.

- `hud_zip_county_{st}_{2021..2025}q4.json`: state queries (available from 2021Q1 only).
- `hud_zip_county_per_zip_pre2021.tar.gz`: per-ZIP Q4 queries for 2013–2020 — `zip/` covers the 3,372 ZIP-years of
  private complaint inspections whose ZIP is multi-county in HUD 2021–2025 or in the 2020 ZCTA file
  (`zipyears_pre2021_complaints.csv`, ZIP list `multi_zips.txt`); `zip_single/` is a random check of 200 other
  pre-2021 ZIP-years (`zipyears_single_sample.csv`, seed 1). These files serve the OSHA measure only. Petitions and charges filed
  before 2021 use the state files of 2021Q4 (A24).
- Assignment rule (`scripts/hud_assign_eval.py`; reads the per-ZIP files from the tarball when it is not extracted): county with the
  largest `bus_ratio` in the inspection year's Q4 file (per-ZIP file before 2021; 2021Q4 file for pre-2021 ZIPs
  that are single-county); if every `bus_ratio` of a ZIP is 0, `tot_ratio` is used (`fallback_tot`).
  Ties for the largest ratio go to the lowest geoid (since 2026-12-23; 3 complaints changed county). Output
  `osha_complaint_county_hud.csv` keeps `hud_ratio` and `vintage`.
- Results (`hud_assign_eval_2026-12-18.txt`): ZIP not in HUD 0.1–0.35% by state; assigned county outside the
  inspection state 0–0.02%; `hud_ratio` < 0.9 for 4.4% (TN) to 13.6% (SC) of complaints; single-county sample:
  195 of 195 returned ZIP-years single-county and equal to 2021 (5 returned 404). Against address geocodes
  (7,440 matched multi-county-ZIP complaints): HUD county agrees 92.4% (SC 86.7% to TN 95.4%) vs 89.5% for the
  ZCTA area-dominant county; agreement 96.9% where `hud_ratio` ≥ 0.9 (79.3% of those inspections).
- Re-run 2026-12-23 (`hud_assign_eval_2026-12-23.txt`): none of the 3,372 multi-county ZIP-years returned a 404, so none
  fell back to the 2021Q4 file for that reason. The 2021Q4 fallback covers 3,709 pre-2021 ZIP-years (7,955 complaints),
  all outside the multi-county list; 35 of them (46 complaints) have no county in 2021Q4 either and stay unassigned.
  HUD vs geocode agreement is 92.45% after the tie rule (92.43% before).
