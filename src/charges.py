"""Charges against employers (CA cases), the source of `ca_a13` (PROTOCOL sections 4 and 6).

    python -m src.look <entry> src.charges data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_charges.csv.b64

A charge gets its county by the rule for petitions (A11), from the address of the charged employer. A charge without a state in
the database takes it from that address, as an RD case does; no page of nlrb.gov is read for it (A24). The allegations of a charge
name sections of the law. It counts for `ca_a13` if they name 8(a)(1) or 8(a)(3) and not 8(a)(5), as in v2.3. For the sensitivity
analysis `ca_a13_incl_a5` it counts with 8(a)(5) as well, and the share of these additional charges is printed (A25). A charge whose
allegations name no section cannot be sorted; it does not count, and the share of the others is printed.

Counties of charges filed in 2024-2025 are sealed like those of petitions. The table therefore goes to a sealed file, and only
totals for 2013-2023 and for 2024-2025 are printed, all states together. The last file holds the geocoder answers for the
addresses of the charges; if it exists already, the geocoder is not asked.
"""
import re, sys

from src import sealed
from src.g1_county_coding import codes_valid, petition_geocodes, steps, with_counties
from src.missing_state import write
from src.petition_county import SEALED_FROM, STATES
from src.petition_records import entries, petitions
from src.snapshot import pinned, problem

YEARS = (2013, 2025)
NAME = "charges_2013_2025.csv.b64"
SECTION = re.compile(r"8\(a\)\((\d)\)")
FLAGS = ["section_named", "a13", "a13_incl_a5"]
TABLE = ["case_number", "case_type", "date_filed", "unit_state", "state_from", "county_fips", *FLAGS]


def sections(allegations):
    """Numbers n of the sections 8(a)(n) that the allegations of one charge name."""
    return {n for text in allegations for n in SECTION.findall(str(text or ""))}


def sorted_by_section(cases, allegations):
    """`cases` with the columns `FLAGS`. `allegations`: {case number: list of texts}."""
    named = [sections(allegations.get(number, ())) for number in cases.case_number]
    return cases.assign(section_named=[bool(s) for s in named], a13=["5" not in s and bool(s & {"1", "3"}) for s in named],
                        a13_incl_a5=[bool(s & {"1", "3"}) for s in named])


def shares(table):
    """Lines with the share of charges that have a county and that name a section, before 2024 and from 2024 on."""
    lines, late = [], table.date_filed >= str(SEALED_FROM)
    for period, d in ((f"{YEARS[0]}-{SEALED_FROM - 1}", table[~late]), (f"{SEALED_FROM}-{YEARS[1]}", table[late])):
        part = lambda rows: f"{int(rows.sum())} = {rows.mean():.1%}" if len(d) else "0"
        placed = d.county_fips.notna()
        lines.append(f"Charges filed {period}: {len(d)}; with a county {part(placed)}; naming a section 8(a)(n) "
                     f"{part(d.section_named)}; for ca_a13 {part(d.a13)}, of these with a county {int((d.a13 & placed).sum())}; "
                     f"left out because they name 8(a)(5) as well {part(d.a13_incl_a5 & ~d.a13)}")
    return lines


def run(raw, database, answers):
    """Lines to print."""
    everywhere = petitions(database, *YEARS, ("CA",), sealed_output=True, keep_date=True, everywhere=True)
    cases = everywhere[everywhere.unit_state.isin(STATES)].reset_index(drop=True)
    geocodes, source = petition_geocodes(raw, cases, answers)
    done = with_counties(raw, cases, geocodes)
    done = sorted_by_section(done, entries(database, "allegation", "allegation", done.case_number))
    lacking = everywhere[everywhere.state_from != "database"]
    return [*shares(done), *steps(done),
            f"without a state in the database, whole country: {len(lacking)}; state from the employer's address "
            f"{int((lacking.state_from == 'employer').sum())}, none {int((lacking.state_from == 'none').sum())} (left out); in the "
            f"five states {int(lacking.unit_state.isin(STATES).sum())}",
            f"county codes valid and in the case state, tier recorded: {'PASS' if codes_valid(done, raw) else 'FAIL'}",
            "", *write(raw, NAME, done[TABLE].sort_values("case_number")), source]


def main(raw, database, answers):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    sealed.check_path(raw, answers)
    print("\n".join(sealed.quietly(run, raw, database, answers)))


if __name__ == "__main__":
    main(*sys.argv[1:])
