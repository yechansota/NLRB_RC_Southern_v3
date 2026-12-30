"""Gate G1, training years only: share of RC and RM petitions of 2015-2023 that get a county under the A11 rule.

    python -m src.look <entry> src.g1_county_coding data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64
        data/raw/nlrb/spot_check.csv

Prints assigned and all petitions by filing year and state, the total, pass or fail against 90%, and flagged state-years
(A13). Also, for all years and states together: petitions with a street address, counties by step of the rule, how often steps
2 to 4 alone find the county of an exact geocoder match (A18), where petitions without a state in the database got theirs, and
how often each of the two sources gives the right state for petitions that have one (A21). The last file is the sheet of
src/spot_check.py; from its 65 cases comes the number for the Location on nlrb.gov. The years 2024-2025 are in
src/g1_sealed_share.py. No county, case or employer is printed, and no case filed from 2024 on is read.

Addresses are geocoded without names or case numbers. The answers are stored in the last file, which must be in data/raw/nlrb
(never committed); if it exists already, it is used and the geocoder is not asked. On the registration snapshot it is the
file written by src/campaigns.py. HUD ZIP files before 2021 exist here only for ZIP codes needed for the OSHA measure; other
ZIP codes use the 2021Q4 file. The registration run needs its own pull for petition ZIP codes (A3, A7).
"""
import glob, json, re, sys, tarfile
from pathlib import Path

import pandas as pd

from src import census_geocoder as cg
from src.missing_state import stored
from src.petition_county import PLACES, STATE_FIPS, STATES, assign, city_county, hud_rows, norm_city, place_counties, unassigned, zip_county
from src.petition_records import PETITIONS, petitions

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


def petition_geocodes(raw, cases, answers, added=None):
    """Geocoder answers for the petitions that have a street, from the file `answers` or stored in it. `added`: a second file
    for addresses that the first one lacks (src/census_geocoder.py)."""
    if not Path(answers).resolve().is_relative_to(Path(raw, "nlrb").resolve()):
        raise SystemExit(f"{answers}: petition addresses are kept in {raw}/nlrb only")
    address = cases[["facility_street", "facility_city", "facility_state", "facility_zip"]].set_axis(cg.KEY, axis=1)
    return cg.geocode_stored(address[address.street != ""], answers, added=added)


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


def without_a_state(cases):
    """Where the petitions without a state in the database got theirs (A21). `cases` holds those of the whole country."""
    lacking = cases[cases.state_from != "database"]
    n = lacking.state_from.value_counts()
    return (f"without a state in the database, whole country: {len(lacking)}; state from nlrb.gov {n.get('nlrb.gov', 0)}, from the "
            f"employer's address {n.get('employer', 0)}, from neither {n.get('none', 0)} (left out); in the five states "
            f"{int(lacking.unit_state.isin(STATES).sum())}")


def employer_right(cases):
    """How often the common place of the employer records is the one in the database, for petitions that have a state there."""
    known = cases[cases.state_from == "database"]
    gives, city = known.employer_state != "", (known.employer_state != "") & (known.employer_city != "")
    same = gives & (known.employer_state == known.unit_state)
    both = same & city & (known.employer_city.map(norm_city) == known.unit_city.map(norm_city))
    return (f"employer's address: of the {len(known)} petitions with a state in the database it gives a state for {int(gives.sum())}, "
            f"the same one for {int(same.sum())}; it gives a city as well for {int(city.sum())}, the same place for {int(both.sum())}")


def location_right(sheet):
    """How often the Location on nlrb.gov has the state and the city of the database, for the RC and RM petitions of 2015-2023
    among the cases of the spot check. The sheet names the fields that differ."""
    d = pd.read_csv(sheet, dtype=str, keep_default_na=False)
    d = d[(d.step == "check") & d.case_type.isin(PETITIONS) & d.date_filed.str[:4].between("2015", "2023")]
    if d.empty or not d.result.isin(["match", "mismatch"]).all():
        raise SystemExit("the spot check is not finished; run src/spot_check.py first")
    lacks = lambda field: int((~d.note.str.split(", ").map(lambda fields: field in fields)).sum())
    return (f"Location on nlrb.gov: of the {len(d)} petitions among the cases of the spot check it has the same state for "
            f"{lacks('unit_state')}, the same city for {lacks('unit_city')}")


def main(raw, database, answers, sheet):
    right = location_right(sheet)
    locations, files = stored(database)
    everywhere = petitions(database, locations=locations, everywhere=True)
    cases = everywhere[everywhere.unit_state.isin(STATES)].reset_index(drop=True)
    geocodes, source = petition_geocodes(raw, cases, answers)
    done = with_counties(raw, cases, geocodes)
    print("\n".join([source, *files]) + "\n")
    print(report(unassigned(done)[0]))
    print("\n".join([*steps(done), same_without_street(done, with_counties(raw, cases, geocodes, street=False)),
                     without_a_state(everywhere), "Right state, petitions filed 2015-2023 (A21)", "  " + right,
                     "  " + employer_right(everywhere)]))
    print("G0 county codes valid and in the case state, tier recorded:", "PASS" if codes_valid(done, raw) else "FAIL")


if __name__ == "__main__":
    main(*sys.argv[1:])
