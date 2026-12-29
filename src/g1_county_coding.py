"""Gate G1, training years only: share of RC and RM petitions of 2015-2023 that get a county under the A11 rule.

    python -m src.look <entry> src.g1_county_coding data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64

Prints assigned and all petitions by filing year and state, the total, pass or fail against 90%, and flagged state-years
(A13). Also, for all years and states together (A18): petitions with a street address, counties by step of the rule, how often
steps 2 to 4 alone find the county of an exact geocoder match, and petitions placed by the employer's address. The years
2024-2025 are in src/g1_sealed_share.py. No county, case or employer is printed, and no case filed from 2024 on is read.

Addresses are geocoded without names or case numbers. The answers are stored in the last file, which must be in data/raw/nlrb
(never committed); if it exists already, it is used and the geocoder is not asked. On the registration snapshot it is the
file written by src/campaigns.py. HUD ZIP files before 2021 exist here only for ZIP codes needed for the OSHA measure; other
ZIP codes use the 2021Q4 file. The registration run needs its own pull for petition ZIP codes (A3, A7).
"""
import glob, json, re, sys, tarfile
from pathlib import Path

import pandas as pd

from src import census_geocoder as cg
from src.petition_county import PLACES, STATE_FIPS, assign, city_county, hud_rows, place_counties, unassigned, zip_county
from src.petition_records import petitions

THRESHOLD = 0.90
FLAG_BELOW, FLAG_MIN_PETITIONS = 0.80, 10   # A13: reported, does not fail the gate
METHODS = ["geocoder", "hud_zip", "single_county_city", "hud_city", "none"]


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


def codes_valid(done, raw):
    """G0 check: every county given is one of the study states and in the case state, and every case has its tier."""
    z = pd.read_csv(f"{raw}/geo/tab20_zcta520_county20_natl.txt", sep="|", dtype=str, encoding="utf-8-sig",
                    usecols=["GEOID_COUNTY_20"])
    counties, got = set(z.GEOID_COUNTY_20.dropna()), done.county_fips.notna()
    in_state = done.county_fips[got].str[:2] == done.unit_state[got].map(STATE_FIPS)
    tiers = done.county_confidence.isin(["High", "Medium"]).where(got, done.county_confidence == "Unclassified")
    return bool(done.county_fips[got].isin(counties).all() and in_state.all() and tiers.all())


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


def petition_geocodes(raw, cases, answers):
    """Geocoder answers for the petitions that have a street, from the file `answers` or stored in it."""
    if not Path(answers).resolve().is_relative_to(Path(raw, "nlrb").resolve()):
        raise SystemExit(f"{answers}: petition addresses are kept in {raw}/nlrb only")
    address = cases[["facility_street", "facility_city", "facility_state", "facility_zip"]].set_axis(cg.KEY, axis=1)
    return cg.geocode_stored(address[address.street != ""], answers)


def with_counties(raw, cases, geocodes, street=True):
    """`cases` with county, method and tier under the A11 rule; with `street=False` without step 1, the geocoder (A18)."""
    if not street:
        geocodes = geocodes.assign(geo_county=None, geo_match_type=None)
    years = range(int(cases.year.min()), int(cases.year.max()) + 1)
    rows = {y: hud_rows(sorted(glob.glob(f"{raw}/hud/hud_zip_county_*_{y}q4.json"))) for y in sorted({max(y, 2021) for y in years})}
    return assign(cases.join(geocodes), place_counties(f"{raw}/{PLACES}"), zip_lookup(raw, years),
                  {y: city_county(r) for y, r in rows.items()})


def steps(done):
    """What the counties of `done` rest on, all its years and states together."""
    share = lambda n: f"{n} = {n / len(done):.1%}"
    return [f"with a street address: {share(int((done.facility_street != '').sum()))}",
            "county by step of the rule: " + ", ".join(f"{m} {share(int((done.county_method == m).sum()))}" for m in METHODS)]


def same_without_street(done, other):
    """How often steps 2 to 4 alone (`other`) find the county of an exact geocoder match, a measure of their accuracy."""
    exact = (done.county_method == "geocoder") & (done.county_confidence == "High")
    n, found = int(exact.sum()), int(other.county_fips[exact].notna().sum())
    same = int((other.county_fips[exact] == done.county_fips[exact]).sum())
    return f"exact geocoder matches: {n}; steps 2 to 4 alone find a county for {found}, the same one for {same}"


def by_employer(cases):
    """Petitions without a state in the database that their employer's address places in the five states (A18)."""
    return f"without a state in the database, placed by the employer's address: {int(cases.state_from_employer.sum())}"


def employer_state_right(cases):
    """How often the employer's address gives the state of petitions that have one in the database."""
    known = cases[~cases.state_from_employer]
    return (f"of the other {len(known)} petitions, {int((known.employer_state != '').sum())} have a state in that address, "
            f"the same one in {int((known.employer_state == known.unit_state).sum())}")


def main(raw, database, answers):
    cases = petitions(database)
    geocodes, source = petition_geocodes(raw, cases, answers)
    done = with_counties(raw, cases, geocodes)
    print(source + "\n")
    print(report(unassigned(done)[0]))
    print("\n".join([*steps(done), same_without_street(done, with_counties(raw, cases, geocodes, street=False)),
                     by_employer(cases), employer_state_right(cases)]))
    print("G0 county codes valid and in the case state, tier recorded:", "PASS" if codes_valid(done, raw) else "FAIL")


if __name__ == "__main__":
    main(*sys.argv[1:])
