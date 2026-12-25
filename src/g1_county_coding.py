"""Gate G1, training years only: share of RC and RM petitions of 2015-2023 that get a county under the A11 rule.

    python -m src.look <entry> src.g1_county_coding data/raw PATH/nlrb.db

Prints assigned and all petitions by filing year and state, the total, pass or fail against 90%, and flagged state-years
(A13). No county, case,
employer or method is printed, and no case filed from 2024 on is read. Addresses are geocoded without names or case
numbers. HUD ZIP files before 2021 exist here only for ZIP codes needed for the OSHA measure; other ZIP codes use the
2021Q4 file. The registration run needs its own pull for petition ZIP codes (A3, A7).
"""
import glob, json, re, sys, tarfile

import pandas as pd

from src import census_geocoder as cg
from src.petition_county import PLACES, assign, city_county, hud_rows, place_counties, unassigned, zip_county
from src.petition_records import petitions

THRESHOLD = 0.90
FLAG_BELOW, FLAG_MIN_PETITIONS = 0.80, 10   # A13: reported, does not fail the gate


def zip_lookup(raw, years):
    """{year: {zip: county}} by the A7 rule."""
    state_files = {y: zip_county(hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))))
                   for y in range(2021, 2026)}
    out = {y: dict(state_files[max(y, 2021)]) for y in years}
    with tarfile.open(f"{raw}/hud/hud_zip_county_per_zip_pre2021.tar.gz") as tar:
        for member in tar:
            m = re.fullmatch(r"zip/(\d{5})_(\d{4})q4\.json", member.name)
            if m and int(m[2]) in out:
                answer = json.load(tar.extractfile(member))
                if isinstance(answer, dict):
                    out[int(m[2])].update(zip_county(pd.DataFrame(answer["data"]["results"]).assign(zip=m[1])))
    return out


def report(table):
    done = table.cases - table.no_county
    text = (done.astype(int).astype(str) + "/" + table.cases.astype(int).astype(str)).unstack("unit_state")
    share = done.sum() / table.cases.sum()
    lines = ["Petitions with a county / all petitions (RC + RM)", text.fillna("0/0").to_string(), ""]
    for name, level in (("by year", "year"), ("by state", "unit_state")):
        g = table.groupby(level=level).sum()
        lines.append(name + ": " + ", ".join(f"{k} {(r.cases - r.no_county) / r.cases:.1%}" for k, r in g.iterrows()))
    lines.append(f"total 2015-2023: {int(done.sum())}/{int(table.cases.sum())} = {share:.1%}")
    lines.append(f"G1 for 2015-2023 (at least {THRESHOLD:.0%}): {'PASS' if share >= THRESHOLD else 'FAIL'}")
    low = table[(table.cases >= FLAG_MIN_PETITIONS) & (done / table.cases < FLAG_BELOW)]
    lines.append(f"flagged state-years (at least {FLAG_MIN_PETITIONS} petitions, below {FLAG_BELOW:.0%}): "
                 + (", ".join(f"{s} {y}" for y, s in low.index) or "none"))
    return "\n".join(lines)


def main(raw, database):
    cases = petitions(database)
    address = cases[["facility_street", "facility_city", "facility_state", "facility_zip"]]
    address = address.set_axis(["street", "city", "state", "zip"], axis=1)
    usable = address.street != ""
    cases = cases.join(cg.geocode(address[usable]))
    rows = {y: hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))) for y in range(2021, 2024)}
    done = assign(cases, place_counties(f"{raw}/{PLACES}"), zip_lookup(raw, range(2015, 2024)),
                  {y: city_county(r) for y, r in rows.items()})
    print(report(unassigned(done)[0]))


if __name__ == "__main__":
    main(*sys.argv[1:3])
