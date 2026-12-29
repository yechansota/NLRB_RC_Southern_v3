"""Accuracy of step 4 of the A11 rule (city to county), and of the geocoder on old addresses. No NLRB data.

    python -m src.city_step_check geocode data/raw   # sends OSHA site addresses to the Census geocoder, stores answers
    python -m src.city_step_check test data/raw      # reads the stored answers

Sample: private OSHA complaint inspections 2013-2025 whose city is in several counties or is not a Census place, the
only cities step 4 is meant for. The known county is an Exact address match of the Census geocoder and nothing else.
HUD is never used for the known county, because the rule under test comes from HUD.

Threshold rule, fixed before the run (access log 28). Cities, not inspections, are split at random into a development
and a test half, since all inspections of a city share one answer. The threshold is the lowest value of GRID with which
at least TARGET of the assigned development inspections are right. TARGET is the agreement of the A7 ZIP rule with
geocoded addresses, so the city step is not less accurate than the ZIP step before it. The test half is scored
once, at that threshold only.
"""
import glob, hashlib, json, sys

import numpy as np
import pandas as pd

from src import census_geocoder as cg
from src.petition_county import PLACES, STATES, city_county, hud_rows, hud_year, norm_city, place_counties

GRID = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95]
TARGET = 0.9245
SPLIT_SEED = "20261225"
STORED = "geo/geocode/city_step_geocode.csv"


def sample(raw):
    x = pd.concat([pd.DataFrame(json.load(open(f"{raw}/osha/inspection_{s}.json"))).assign(state=s) for s in STATES])
    x = x[(x.owner_type == "A") & (x.insp_type == "B")]
    x = pd.DataFrame({"activity_nr": x.activity_nr, "year": x.open_date.str[:4].astype(int), "street": x.site_address,
                      "city": x.site_city, "state": x.state, "zip": x.site_zip.astype(str).str[:5]})
    places = place_counties(f"{raw}/{PLACES}")
    n = pd.Series([len(places.get(k, ())) for k in zip(x.state, x.city.map(norm_city))], index=x.index)
    x["group"] = np.where(n > 1, "several counties", np.where(n == 0, "not a Census place", ""))
    return x[x.group != ""].reset_index(drop=True)


def half(state, city):
    digest = hashlib.sha256(f"{SPLIT_SEED}|{state}|{city}".encode()).digest()
    return "development" if digest[0] % 2 else "test"


def score(x, threshold):
    hit = x[x.found.notna() & (x.share >= threshold)]
    return len(x), len(hit) / len(x), float((hit.found == hit.known).mean()) if len(hit) else float("nan")


def interval(x, threshold, draws=999, seed=20261225):
    """95% percentile interval of the accuracy, resampling cities."""
    hit = x[x.found.notna() & (x.share >= threshold)]
    g = (hit.found == hit.known).groupby(hit.key).agg(["sum", "size"]).to_numpy()
    pick = np.random.default_rng(seed).integers(0, len(g), (draws, len(g)))
    return np.percentile(g[pick, 0].sum(1) / g[pick, 1].sum(1), [2.5, 97.5])


def choose(dev):
    ok = [t for t in GRID if score(dev, t)[2] >= TARGET]
    return ok[0] if ok else None


def test(raw):
    x = sample(raw).merge(pd.read_csv(f"{raw}/{STORED}", dtype=str).astype({"activity_nr": int}), on="activity_nr")
    cities = {y: city_county(hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))))
              for y in range(2021, 2026)}
    x["key"] = list(zip(x.state, x.city.map(norm_city)))
    got = [cities[hud_year(y)].get(k, (None, 0)) for y, k in zip(x.year, x.key)]
    x["found"], x["share"] = [g[0] for g in got], [g[1] for g in got]
    x["half"] = [half(*k) for k in x.key]

    print("Inspections:", len(x), "| Exact match:", int((x.type_current == "Exact").sum()),
          "| other match:", int(x.county_current.notna().sum() - (x.type_current == "Exact").sum()),
          "| no match:", int(x.county_current.isna().sum()))
    e = x[x.type_current == "Exact"].assign(known=lambda d: d.county_current)
    dev, held = e[e.half == "development"], e[e.half == "test"]
    print(f"\nDevelopment half: {dev.key.nunique()} cities")
    for t in GRID:
        n, cover, right = score(dev, t)
        print(f"  share >= {t:.2f}: n {n}, get a county {cover:.3f}, right {right:.4f}")
    t = choose(dev)
    print(f"Chosen threshold: {t} (target {TARGET})")
    if t is not None:
        print(f"\nTest half, scored once at {t:.2f}")
        for label, d in [("all", held)] + list(held.groupby("group")):
            n, cover, right = score(d, t)
            lo, hi = interval(d, t)
            print(f"  {label}: {d.key.nunique()} cities, n {n}, get a county {cover:.3f}, right {right:.4f} "
                  f"[{lo:.3f}, {hi:.3f}]")

    print("\nGeocoder by inspection year: match rate (any type), current vs Census 2020 address file; same county if both")
    both = x.county_current.notna() & x.county_2020.notna()
    same = (x.county_current == x.county_2020).where(both)
    table = pd.DataFrame({"n": x.groupby("year").size(), "current": x.county_current.notna().groupby(x.year).mean(),
                          "census2020": x.county_2020.notna().groupby(x.year).mean(),
                          "same_county": same.astype(float).groupby(x.year).mean()})
    print(table.round(4).to_string())
    print("Same county, all years:", int(same.sum()), "of", int(both.sum()))


def geocode(raw):
    x = sample(raw)
    now, old = cg.geocode(x, cg.CURRENT), cg.geocode(x, cg.CENSUS2020)
    pd.DataFrame({"activity_nr": x.activity_nr, "county_current": now.geo_county, "type_current": now.geo_match_type,
                  "county_2020": old.geo_county, "type_2020": old.geo_match_type}
                 ).to_csv(f"{raw}/{STORED}", index=False)
    digest = hashlib.sha256(open(f"{raw}/{STORED}", "rb").read()).hexdigest()
    print(len(x), "inspections stored")   # no result is shown here
    print(f"geocoder answers {STORED}: SHA-256 {digest}; benchmarks {cg.CURRENT[0]} and {cg.CENSUS2020[0]}")


if __name__ == "__main__":
    {"geocode": geocode, "test": test}[sys.argv[1]](sys.argv[2])
