"""Breakdown of access log entry 28: how far the accuracy of step 4 (city to county) carries. No NLRB data.

    python -m src.look <entry> src.city_step_detail data/raw

Prints, for step 4 at the threshold already fixed (0.70):
1. assigned and unassigned inspections and the accuracy among the assigned, by number of HUD candidate counties of the
   city (counties with a positive weight) and by metro status of the known county;
2. inspections with an Exact address match against all others, to show whom the known counties leave out;
3. how the choice of the threshold depends on the split of the cities: the rule of entry 28 repeated with other seeds;
4. step 3 (city in exactly one county) against Exact matches among the addresses geocoded in access log 12.
Nothing is chosen here: the threshold stays as it is.
"""
import collections, csv, glob, hashlib, sys

import numpy as np
import pandas as pd

from src.city_step_check import GRID, SPLIT_SEED, STORED, TARGET, half, interval, sample
from src.metro_status import metro_areas
from src.petition_county import (CITY_SHARE_MIN, PLACES, STATE_FIPS, STATES, city_county, hud_rows, hud_year, norm_city,
                                 place_counties, weight)

CLASSES = ["no HUD city", "1", "2", "3 or more"]
SPLITS = 1000


def candidates(rows):
    """{(state, city): {county: share}} for counties with a positive weight."""
    r = rows.assign(city=rows.city.map(norm_city), w=weight(rows))
    r = r[r.w > 0].groupby(["state", "city", "geoid"]).w.sum()
    out = collections.defaultdict(dict)
    for (state, city, county), w in r.items():
        out[state, city][county] = w
    return {k: {c: w / sum(v.values()) for c, w in v.items()} for k, v in out.items()}


def candidate_class(n):
    return CLASSES[min(n, 3)]


def load(raw):
    """Inspections of entry 28 with the step 4 answer, the known county, the half and the number of candidates."""
    x = sample(raw).merge(pd.read_csv(f"{raw}/{STORED}", dtype=str).astype({"activity_nr": int}), on="activity_nr")
    rows = {y: hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))) for y in range(2021, 2026)}
    cities, options = {y: city_county(r) for y, r in rows.items()}, {y: candidates(r) for y, r in rows.items()}
    x["key"] = list(zip(x.state, x.city.map(norm_city)))
    got = [cities[hud_year(y)].get(k, (None, 0)) for y, k in zip(x.year, x.key)]
    x["found"], x["share"] = [g[0] for g in got], [g[1] for g in got]
    x["n_candidates"] = [candidate_class(len(options[hud_year(y)].get(k, {}))) for y, k in zip(x.year, x.key)]
    x["half"] = [half(*k) for k in x.key]
    x["known"] = x.county_current.where(x.type_current == "Exact")
    x["assigned"] = x.found.notna() & (x.share >= CITY_SHARE_MIN)
    return x


def table(x, by):
    out = []
    for name, d in [("all", x)] + list(x.groupby(by)):
        a = d[d.assigned]
        right = int((a.found == a.known).sum())
        lo, hi = interval(d, CITY_SHARE_MIN) if len(a) else (float("nan"),) * 2
        out.append([name, d.key.nunique(), len(d), len(a), len(d) - len(a), len(a) / len(d), right,
                    right / len(a) if len(a) else float("nan"), lo, hi])
    cols = [by, "cities", "n", "assigned", "unassigned", "share assigned", "right", "accuracy", "low", "high"]
    return pd.DataFrame(out, columns=cols).set_index(by)


def split_check(x):
    """Threshold the rule of entry 28 picks when the cities are split with other seeds."""
    keys = sorted(set(x.key))
    at = {k: i for i, k in enumerate(keys)}
    hit, right = np.zeros((len(keys), len(GRID))), np.zeros((len(keys), len(GRID)))
    for k, found, share, known in zip(x.key, x.found, x.share, x.known):
        for j, t in enumerate(GRID):
            if isinstance(found, str) and share >= t:
                hit[at[k], j] += 1
                right[at[k], j] += found == known
    picks = collections.Counter()
    for i in range(SPLITS):
        dev = np.array([hashlib.sha256(f"{SPLIT_SEED}-{i}|{s}|{c}".encode()).digest()[0] % 2 for s, c in keys]) == 1
        ok = right[dev].sum(0) / hit[dev].sum(0) >= TARGET
        picks[GRID[int(np.argmax(ok))] if ok.any() else None] += 1
    return picks


def single_county_step(raw, places):
    """Right and all Exact-matched inspections whose city is in one county (step 3), by state."""
    uid = pd.read_csv(f"{raw}/geo/geocode/activity_uid.csv", dtype=str)
    known = {}
    for f in sorted(glob.glob(f"{raw}/geo/geocode/out_part_0*.csv")):
        for r in csv.reader(open(f, encoding="utf-8")):
            if len(r) >= 12 and r[3] == "Exact":
                known[r[0]] = r[8] + r[9]
    uid = uid.assign(known=uid.uid.map(known)).dropna()
    x = pd.concat([pd.read_json(f"{raw}/osha/inspection_{s}.json", dtype=str)[["activity_nr", "site_city"]].assign(state=s)
                   for s in STATES])
    x = x.merge(uid, on="activity_nr")
    options = [places.get(k, set()) for k in zip(x.state, x.site_city.map(norm_city))]
    x["found"] = [next(iter(o)) if len(o) == 1 else None for o in options]
    x = x[x.found.notna()]
    x["key"] = list(zip(x.state, x.site_city.map(norm_city)))
    return x.assign(share=1.0)


def main(raw):
    x, metro = load(raw), metro_areas(raw)
    e = x[x.known.notna()].copy()
    e["area of the known county"] = np.where(e.known.isin(metro), "metro", "nonmetro")
    e["known county in case state"] = [k[:2] == STATE_FIPS[s] for k, s in zip(e.known, e.state)]
    show = lambda d: print(d.round(3).to_string(), "\n")
    print(f"Split seed {SPLIT_SEED}, threshold {CITY_SHARE_MIN}. Intervals: 95%, cities resampled.\n")
    for name, d in [("Test half", e[e.half == "test"]), ("Both halves (the threshold was chosen on one of them)", e)]:
        print(name)
        show(table(d, "n_candidates"))
        show(table(d, "area of the known county"))

    print("Known county (Exact match) against all other inspections")
    x["exact"] = np.where(x.known.notna(), "Exact", "other or none")
    show(pd.crosstab(x.exact, x.n_candidates, normalize="index", margins=True))
    x["area of the HUD county"] = np.where(x.found.isna(), "no HUD city", np.where(x.found.isin(metro), "metro", "nonmetro"))
    show(pd.crosstab(x.exact, x["area of the HUD county"], normalize="index", margins=True))
    show(x.groupby("exact").assigned.agg(["size", "sum", "mean"]))
    show(x.groupby("area of the HUD county").exact.agg(lambda s: (s == "Exact").mean()).to_frame("share with Exact match"))

    print(f"Threshold picked with {SPLITS} other splits of the cities")
    for t, n in sorted(split_check(e).items(), key=lambda p: (p[0] is None, p[0] or 0)):
        print(f"  {t}: {n / SPLITS:.1%}")

    s = single_county_step(raw, place_counties(f"{raw}/{PLACES}"))
    lo, hi = interval(s, 0)
    print("\nStep 3, city in one county, Exact matches in ZIP codes that span counties (hard cases only)")
    print(f"  {s.key.nunique()} cities, n {len(s)}, right {int((s.found == s.known).sum())} = "
          f"{(s.found == s.known).mean():.3f} [{lo:.3f}, {hi:.3f}]")


if __name__ == "__main__":
    main(sys.argv[1])
