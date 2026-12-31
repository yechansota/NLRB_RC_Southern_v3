"""County of an NLRB petition or charge, protocol amendment A11: one scripted rule for every filing year.

Steps, in order. A step is used only if it gives a county inside the case state; otherwise the next one is tried.

1. `geocoder`: Census geocoder match of the street address, if the address is consistent with the unit city.
2. `hud_zip`: HUD county of the ZIP code by the A7 rule (largest bus_ratio, tot_ratio if bus_ratio sums to 0, ties to
   the lowest GEOID), if the address is consistent with the unit city. HUD file: as in step 4 (A24).
3. `single_county_city`: the unit city is a 2020 Census place in exactly one county.
4. `hud_city`: all ZIP codes whose USPS city is the unit city; the county with the largest share of their summed
   business ratios (same weight rule as step 2), if that share is at least CITY_SHARE_MIN. HUD file: Q4 of the filing
   year from 2021 on, 2021Q4 before that, because whole-state files start in 2021. HUD gives shares within a ZIP code, not
   numbers of addresses, so every ZIP code of a city counts the same.
5. Otherwise `none`: no county. Such a case is left out of the county counts and only counted; it is never imputed.

An address is consistent when its city and state equal the unit city and state, or when its HUD county is one of the
counties of the unit city. Tiers: an exact geocoder match is High, every other assigned county Medium.

No NLRB record is read by this module. The accuracy of step 4 is tested in src/city_step_check.py.
"""
import json, re

import pandas as pd

STATES = ["AL", "GA", "NC", "SC", "TN"]
STATE_FIPS = {"AL": "01", "GA": "13", "NC": "37", "SC": "45", "TN": "47"}
CITY_SHARE_MIN = 0.70
SEALED_FROM = 2024
PLACES = "geo/national_place_by_county2020.txt"


def norm_city(s):
    """City name as in v2.3 src/utils.py: lower case, st/ft/mt, no trailing place type, no punctuation."""
    if not isinstance(s, str):
        return ""
    s = s.lower().replace(".", " ").replace("-", " ")
    for word, short in (("saint", "st"), ("fort", "ft"), ("mount", "mt")):
        s = re.sub(rf"\b{word}\b", short, s)
    s = re.sub(r"\b(city|town|village|cdp|borough)$", "", s.strip())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def place_counties(path):
    """{(state, city): set of county GEOIDs} from the Census 2020 place-by-county list."""
    p = pd.read_csv(path, sep="|", dtype=str)
    p = p[p.STATE.isin(STATES)]
    city = p.PLACENAME.str.replace(r"\s*\(.*\)$", "", regex=True).map(norm_city)
    out = {}
    for state, name, county in zip(p.STATE, city, p.STATEFP + p.COUNTYFP):
        out.setdefault((state, name), set()).add(county)
    return out


def hud_rows(paths):
    return pd.concat([pd.DataFrame(json.load(open(f))["data"]["results"]) for f in paths], ignore_index=True)


def weight(rows):
    """A7 weight: bus_ratio, or tot_ratio in a ZIP code whose business ratios sum to 0."""
    return rows.bus_ratio.where(rows.groupby("zip").bus_ratio.transform("sum") > 0, rows.tot_ratio)


def hud_year(year):
    """HUD vintage of steps 2 and 4: the filing year, but never before 2021 (A24)."""
    return max(int(year), 2021)


def zip_county(rows):
    """{zip: county} by the A7 rule. `rows` holds one HUD vintage: zip, geoid, bus_ratio, tot_ratio."""
    r = rows.assign(w=weight(rows))
    r = r.sort_values(["zip", "w", "geoid"], ascending=[True, False, True]).drop_duplicates("zip")
    return dict(zip(r.zip, r.geoid))


def city_county(rows):
    """{(state, city): (county, share)}: the county with the largest share of the summed weights; ties to lowest GEOID."""
    r = rows.assign(city=rows.city.map(norm_city), w=weight(rows))
    r = r.groupby(["state", "city", "geoid"], as_index=False).w.sum()
    total = r.groupby(["state", "city"]).w.transform("sum")
    r = r.assign(share=r.w / total)[total > 0]
    r = r.sort_values(["state", "city", "share", "geoid"], ascending=[True, True, False, True])
    r = r.drop_duplicates(["state", "city"])
    return {(s, c): (g, x) for s, c, g, x in zip(r.state, r.city, r.geoid, r.share)}


def assign(cases, places, zips, cities, city_share_min=CITY_SHARE_MIN):
    """Add county_fips, county_method and county_confidence to `cases`.

    Columns used: year, unit_city, unit_state, facility_city, facility_state, facility_zip, geo_county, geo_match_type
    (the last two from the Census geocoder; empty if there is no match). `zips` maps a filing year to its {zip: county},
    `cities` maps a HUD year (`hud_year`) to its `city_county` table.
    """
    def one(r):
        prefix = STATE_FIPS[r.unit_state]
        ok = lambda c: isinstance(c, str) and c[:2] == prefix
        city = norm_city(r.unit_city)
        candidates = places.get((r.unit_state, city), set())
        from_zip = zips[r.year].get(r.facility_zip)
        same_city = city != "" and norm_city(r.facility_city) == city and r.facility_state == r.unit_state
        if same_city or from_zip in candidates:
            if ok(r.geo_county):
                return r.geo_county, "geocoder", "High" if r.geo_match_type == "Exact" else "Medium"
            if ok(from_zip):
                return from_zip, "hud_zip", "Medium"
        if len(candidates) == 1:
            return next(iter(candidates)), "single_county_city", "Medium"
        county, share = cities[hud_year(r.year)].get((r.unit_state, city), (None, 0))
        if ok(county) and share >= city_share_min:
            return county, "hud_city", "Medium"
        return None, "none", "Unclassified"

    found = [one(r) for r in cases.itertuples(index=False)]
    out = cases.copy()
    for i, col in enumerate(["county_fips", "county_method", "county_confidence"]):
        out[col] = pd.Series([f[i] for f in found], index=cases.index, dtype=object)
    return out


def unassigned(assigned):
    """Cases without a county: a year x state table up to 2023, and for 2024-2025 only the assigned share (sealed)."""
    missing = assigned.county_fips.isna()
    early = assigned.year < SEALED_FROM
    table = (assigned[early].assign(cases=1, no_county=missing[early].astype(int))
             .groupby(["year", "unit_state"])[["cases", "no_county"]].sum())
    late = float(1 - missing[~early].mean()) if (~early).any() else None
    return table, late
