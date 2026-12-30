"""Gate G1, holdout years: one share of RC and RM petitions of 2024-2025 that get a county under the A11 rule.

    python -m src.look <entry> src.g1_sealed_share data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64

Printed: number of petitions, number with a county, the share, pass or fail against 90%, the number with a street address, the
counties by step of the rule (A18), the number without a state in the database and where it came from (A21, whole country),
whether the codes are valid, and the SHA-256 of two sealed files. All numbers are for both years and all states together. Not
printed: any state, year, county, case, or error text that could name one.

The county of each petition goes to data/raw/nlrb/sealed/county_2024_2025.csv.b64 (src/sealed.py; the folder is never
committed). The geocoder answers, which also hold counties, are read from the sealed file written by src/campaigns.py; if
it does not exist, the geocoder is asked and the file is written. Only the snapshot pinned in config/prereg.yaml is
accepted, so that a development copy cannot show the share early.

After registration, once src/missing_state.py has read the pages of 2024 and later, a second run writes the second build to
data/raw/nlrb/sealed/after_registration/ and counts the petitions that changed (A21).
"""
import sys

from src import sealed
from src.g1_county_coding import THRESHOLD, codes_valid, petition_geocodes, steps, with_counties, without_a_state
from src.missing_state import added_answers, stored, write
from src.petition_county import STATES
from src.petition_records import petitions
from src.snapshot import pinned, problem

YEARS = (2024, 2025)
COLUMNS = ["case_number", "case_type", "year", "unit_state", "state_from", "county_fips", "county_method", "county_confidence"]


def run(raw, database, answers):
    """Lines to print."""
    locations, files = stored(database, with_sealed=True)
    everywhere = petitions(database, *YEARS, sealed_output=True, locations=locations, everywhere=True)
    cases = everywhere[everywhere.unit_state.isin(STATES)].reset_index(drop=True)
    if cases.empty:
        raise SystemExit("no petitions of 2024-2025 in the database")
    geocodes, source = petition_geocodes(raw, cases, answers, added=added_answers(raw))
    done = with_counties(raw, cases, geocodes)
    sealed_files = write(raw, "county_2024_2025.csv.b64", done[COLUMNS].sort_values("case_number"))
    n, coded = len(done), int(done.county_fips.notna().sum())
    return [f"RC and RM petitions filed 2024-2025: {n}, with a county: {coded} = {coded / n:.1%}",
            f"G1 for 2024-2025 (at least {THRESHOLD:.0%}): {'PASS' if coded / n >= THRESHOLD else 'FAIL'}",
            *steps(done), without_a_state(everywhere),
            f"G0 county codes valid and in the case state, tier recorded: {'PASS' if codes_valid(done, raw) else 'FAIL'}",
            "", *sealed_files, source, *files]


def main(raw, database, answers):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    sealed.check_path(raw, answers)
    print("\n".join(sealed.quietly(run, raw, database, answers)))


if __name__ == "__main__":
    main(*sys.argv[1:])
