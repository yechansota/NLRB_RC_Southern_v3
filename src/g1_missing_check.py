"""Where the petitions without a county are (gate G1): candidate counties by metro status, 2015-2023 only.

    python -m src.look <entry> src.g1_missing_check data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/geocode/NAME.csv

Candidate counties come from the unit city alone: the HUD counties of the city, or its Census place counties if HUD has
no such city. They are built the same way for petitions with and without a county, so the two groups can be compared.
The last file holds the geocoder answers, as in src/g1_county_coding.py; use the file of that run.
Only totals are printed: no case, employer, city or county, no predictor value, nothing filed from 2024 on.
"""
import collections, glob, sys

import pandas as pd

from src.city_step_detail import CLASSES, candidate_class, candidates, load, table
from src.g1_county_coding import petition_geocodes, zip_lookup
from src.metro_status import area_type, metro_areas
from src.petition_county import PLACES, assign, city_county, hud_rows, hud_year, norm_city, place_counties
from src.petition_records import petitions

MIN_AREA = 5   # a metropolitan area is named only if at least this many petitions without a county point to it


def shares(state, city, year, hud, places):
    """{candidate county: probability}, as in the random-county sensitivity analysis."""
    found = hud[hud_year(year)].get((state, city))
    if found:
        return found
    listed = places.get((state, city), set())
    return {c: 1 / len(listed) for c in listed}


def main(raw, database, answers):
    cases, places, metro = petitions(database), place_counties(f"{raw}/{PLACES}"), metro_areas(raw)
    geocodes, source = petition_geocodes(raw, cases, answers)
    cases = cases.join(geocodes)
    rows = {y: hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))) for y in range(2021, 2024)}
    x = assign(cases, places, zip_lookup(raw, range(2015, 2024)), {y: city_county(r) for y, r in rows.items()})
    hud = {y: candidates(r) for y, r in rows.items()}
    x["options"] = [shares(s, norm_city(c), y, hud, places) for s, c, y in zip(x.unit_state, x.unit_city, x.year)]
    x["hud_candidates"] = [candidate_class(len(hud[hud_year(y)].get((s, norm_city(c)), {})))
                           for s, c, y in zip(x.unit_state, x.unit_city, x.year)]
    x["area"] = [area_type(o, metro) for o in x.options]
    x["metro_probability"] = [sum(p for c, p in o.items() if c in metro) if o else None for o in x.options]
    x["state"] = x.unit_state.where(x.unit_state == "GA", "other four")
    x["result"] = x.county_fips.notna().map({True: "with county", False: "without county"})
    order = ["geocoder", "hud_zip", "single_county_city", "hud_city", "none"]

    print(source + "\n")
    print("Petitions by step of the rule (RC + RM, 2015-2023)")
    print(pd.crosstab(x.state, x.county_method, margins=True).reindex(columns=order + ["All"], fill_value=0).to_string())
    print("\nCandidate counties of the unit city")
    print(pd.crosstab([x.state, x.result], x.area).to_string())
    print("\nMean probability that the county is metro (petitions with a candidate)")
    print(x.groupby(["state", "result"]).metro_probability.agg(["count", "mean"]).round(3).to_string())
    missing = x[x.county_fips.isna()]
    print("\nPetitions without a county, by period and state")
    print(pd.crosstab(missing.state, missing.year.eq(2015).map({True: "2015", False: "2016-2023"})).to_string())
    print("Unit city empty:", int((missing.unit_city.map(norm_city) == "").sum()),
          "| no address city:", int((missing.facility_city == "").sum()),
          "| address city differs from unit city:",
          int(((missing.facility_city != "") & (missing.facility_city.map(norm_city) != missing.unit_city.map(norm_city))).sum()))
    areas = collections.Counter()
    for o in missing.options:
        inside = {metro.get(c) for c in o}
        if len(inside) == 1 and None not in inside:
            areas[next(iter(inside))] += 1
    print("All candidates in one metropolitan area:", {k: n for k, n in areas.most_common() if n >= MIN_AREA},
          "| smaller groups together:", sum(n for n in areas.values() if n < MIN_AREA))

    print("\nStep 4 accuracy of the test half, weighted to the petitions that step 4 decides")
    e = load(raw)
    accuracy = table(e[e.known.notna() & (e.half == "test")], "n_candidates").accuracy
    used = x[x.county_method == "hud_city"].hud_candidates.value_counts()
    reached = x[x.county_method.isin(["hud_city", "none"])].hud_candidates.value_counts()
    for c in CLASSES:
        print(f"  {c}: reached step 4 {reached.get(c, 0)}, assigned {used.get(c, 0)}, accuracy {accuracy.get(c, float('nan')):.3f}")
    if used.sum():
        print(f"  weighted accuracy {sum(n * accuracy[c] for c, n in used.items()) / used.sum():.3f} on {used.sum()} petitions")


if __name__ == "__main__":
    main(*sys.argv[1:])
