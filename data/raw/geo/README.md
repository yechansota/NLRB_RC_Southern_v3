# Geography crosswalks (ZIP → county)

- `tab20_zcta520_county20_natl.txt`: Census 2020 ZCTA5–county relationship file (pipe-delimited; land and water area
  of each ZCTA–county part). Area weights only; ZCTAs approximate USPS ZIP areas and PO-box-only ZIPs have none.
  Used as the cross-check source (integrity plan step 4); the primary source is the HUD-USPS ZIP crosswalk
  (`type=2`, business address ratio), pulled once a HUD token is available.
- `zcta_osha_check_2026-12-17.txt` (`scripts/zcta_check.py`): private OSHA inspections, 2013–2025, by state:
  ZIP not in ZCTA 1.4–2.6% (complaints 1.4–2.1%); inspections in multi-county ZCTAs 30–47%; dominant county
  < 90% of ZCTA land area 16–26%. Counts and missingness only; no outcome data used.
- Planned rule: county = HUD crosswalk county with the largest `bus_ratio`; record that ratio. Inspections in
  multi-county ZIPs are geocoded by site address (Census Geocoder) and compared with the HUD assignment; agreement
  rate reported. Low-ratio and fractional allocation are sensitivity analyses.

## Address geocoding cross-check (2026-12-18)

- Scope: private complaint inspections (owner_type A, insp_type B), 2013–2025, whose ZIP falls in a multi-county
  ZCTA: 9,207 of 21,829 inspections; 7,912 unique site addresses (`geocode/part_0*.csv` in, `out_part_0*.csv` out;
  Census Geocoder batch, benchmark Public_AR_Current, vintage Current_Current; `geocode/activity_uid.csv` links
  inspections to address ids).
- Result (`geocode/geocode_eval_summary_2026-12-17.txt`): address match 80.8% of inspections (AL 68.1%, GA 79.1%,
  NC 83.5%, SC 81.8%, TN 84.1%); matched county lies inside the ZIP's ZCTA counties 99.9%; matched county equals the
  ZCTA land-area dominant county for 89.4% of matched inspections (SC 80.1% to TN 93.5%).
- Implication: a ZIP-only, area-dominant assignment would put about one in ten multi-county-ZIP inspections in a
  different county than the address geocode. The HUD business-ratio assignment is compared with the same geocodes
  once the HUD token is available.
