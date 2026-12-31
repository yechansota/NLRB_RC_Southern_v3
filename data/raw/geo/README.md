# Geography crosswalks (ZIP → county)

- `tab20_zcta520_county20_natl.txt`: Census 2020 ZCTA5–county relationship file (pipe-delimited; land and water area
  of each ZCTA–county part). Area weights only; ZCTAs approximate USPS ZIP areas and PO-box-only ZIPs have none.
  Used as the cross-check source (integrity plan step 4); the primary source is the HUD-USPS ZIP crosswalk
  (`type=2`, business address ratio), stored in `data/raw/hud/`.
- `zcta_osha_check_2026-12-17.txt` (`scripts/zcta_check.py`): private OSHA inspections, 2013–2025, by state:
  ZIP not in ZCTA 1.4–2.6% (complaints 1.4–2.1%); inspections in multi-county ZCTAs 30–47%; dominant county
  < 90% of ZCTA land area 16–26%. Counts and missingness only; no outcome data used.
- Rule (A7): county = HUD crosswalk county with the largest `bus_ratio`. Inspections in multi-county ZIPs were geocoded
  by site address (Census Geocoder) and compared with the HUD assignment. Sensitivity: ZCTA area-dominant county, with
  the HUD county where no ZCTA county exists.
- `national_place_by_county2020.txt`: Census 2020 list of places by county. Used for the county of petitions (A11,
  `src/petition_county.py`).
- `geocode/city_step_geocode.csv`: Census geocoder answers (current and Census 2020 address files) for OSHA complaint
  inspections in cities that span counties or are not a Census place; input of `src/city_step_check.py`.
- `list1_2023.xlsx`: OMB metropolitan and micropolitan delineation of July 2023, from Census. Metro counties are codes 1–3 of
  the 2023 USDA Rural-Urban Continuum Codes, all others codes 4–9 (`src/metro_status.py`).
- `CenPop2020_Mean_CO.txt`: Census 2020 centers of population by county. Used for the distances between counties in `diff_w`
  (PROTOCOL §7, `src/stage1_panel.py`).

## Address geocoding cross-check (2026-12-18)

- Scope: private complaint inspections (owner_type A, insp_type B), 2013–2025, whose ZIP falls in a multi-county
  ZCTA: 9,207 of 21,829 inspections; 7,912 unique site addresses (`geocode/part_0*.csv` in, `out_part_0*.csv` out;
  Census Geocoder batch, benchmark Public_AR_Current, vintage Current_Current; `geocode/activity_uid.csv` links
  inspections to address ids).
- Result (`geocode/geocode_eval_summary_2026-12-17.txt`): address match 80.8% of inspections (AL 68.1%, GA 79.1%,
  NC 83.5%, SC 81.8%, TN 84.1%); matched county lies inside the ZIP's ZCTA counties 99.9%; matched county equals the
  ZCTA land-area dominant county for 89.4% of matched inspections (SC 80.1% to TN 93.5%).
- Implication: a ZIP-only, area-dominant assignment would put about one in ten multi-county-ZIP inspections in a
  different county than the address geocode. The HUD business-ratio assignment agrees with the
  same geocodes for 92.45% of matched complaints (`data/raw/hud/README.md`).
