"""How often the HUD county of a ZIP code or city changes between file years. Public geography files only.

    python -m src.look <entry> src.hud_vintage_check data/raw

2021Q4 stands in for earlier years in the city step and for ZIP codes without an own file. Two comparisons:
1. 2021Q4 against 2025Q4, all ZIP codes and cities of the five states (four years apart);
2. the file of each year 2013-2020 against 2021Q4, for the ZIP codes that have one (ZIP codes in several counties that an
   OSHA complaint needed). This measures the years in question directly, for the ZIP codes most likely to change.
"""
import glob, json, re, sys, tarfile

import pandas as pd

from src.petition_county import CITY_SHARE_MIN, city_county, hud_rows, weight, zip_county


def compare(old, new):
    """(in both, of these changed, only in old, only in new)"""
    both = old.keys() & new.keys()
    return len(both), sum(old[k] != new[k] for k in both), len(old.keys() - new.keys()), len(new.keys() - old.keys())


def line(name, r):
    print(f"  {name}: in both {r[0]}, other county {r[1]} = {r[1] / r[0]:.2%}; only in the first {r[2]}, only in the second {r[3]}")


def main(raw):
    rows = {y: hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))) for y in (2021, 2025)}
    zips = {y: zip_county(r) for y, r in rows.items()}
    several = {z for y, r in rows.items() for z, n in r[weight(r) > 0].groupby("zip").geoid.nunique().items() if n > 1}
    print("2021Q4 against 2025Q4")
    line("ZIP codes, all", compare(zips[2021], zips[2025]))
    line("ZIP codes in several counties in either year",
         compare(*({z: c for z, c in zips[y].items() if z in several} for y in (2021, 2025))))
    cities = {y: city_county(r) for y, r in rows.items()}
    line("cities, largest county", compare(*({k: v[0] for k, v in cities[y].items()} for y in (2021, 2025))))
    kept = {y: {k: v[0] for k, v in cities[y].items() if v[1] >= CITY_SHARE_MIN} for y in (2021, 2025)}
    line(f"cities with a share of at least {CITY_SHARE_MIN} (the only ones step 4 uses)", compare(kept[2021], kept[2025]))

    early, unanswered = {}, 0
    with tarfile.open(f"{raw}/hud/hud_zip_county_per_zip_pre2021.tar.gz") as tar:
        for member in tar:
            m = re.fullmatch(r"zip/(\d{5})_(\d{4})q4\.json", member.name)
            if not m:
                continue
            answer = json.load(tar.extractfile(member))
            if not isinstance(answer, dict):
                unanswered += 1
                continue
            early.setdefault(int(m[2]), {}).update(zip_county(pd.DataFrame(answer["data"]["results"]).assign(zip=m[1])))
    print("\nYearly file against 2021Q4, ZIP codes with an own file")
    total = [0, 0]
    for y in sorted(early):
        r = compare(early[y], {z: c for z, c in zips[2021].items() if z in early[y]})
        total = [total[0] + r[0], total[1] + r[1]]
        print(f"  {y}: in both {r[0]}, other county {r[1]} = {r[1] / r[0]:.2%}; not in 2021Q4 {r[2]}")
    print(f"  all years: {total[1]} of {total[0]} ZIP-years = {total[1] / total[0]:.2%}; files without an answer: {unanswered}")


if __name__ == "__main__":
    main(sys.argv[1])
