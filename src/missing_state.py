"""City and state of the RC and RM petitions that have no state in the database, from the line Location of their case page on
nlrb.gov (A21).

    python -m src.look <entry> src.missing_state data/raw/nlrb/nlrb.db until_2023    before registration
    python -m src.look <entry> src.missing_state data/raw/nlrb/nlrb.db from_2024     after registration and the code freeze

Without a state it is not known whether a petition belongs to the five states, so the pages of all such petitions of the whole
country are read. Only the case number and the Location are stored, and nothing of a page is printed (src/case_pages.py). The
places of 2024 and later are sealed until registration: the second command refuses to run before `protocol.status` in
config/prereg.yaml is `registered`, and it writes a sealed file.

A petition whose page does not exist, or has no Location with a city and a state, is stored with an empty Location;
src/petition_records.py then uses the address of its employer. The file is written once every page has come. Until then the
answers are kept in a file whose name starts with `unfinished_`, and the same command goes on from there. A finished file is
never changed. The SHA-256 of the first file goes into `nlrb.location_sha256` of config/prereg.yaml before src/campaigns.py
runs; scripts refuse any other file.
"""
import collections, io, sys
from pathlib import Path

import pandas as pd

from src import case_pages, sealed
from src.look import sha256
from src.petition_records import without_state
from src.snapshot import pinned, problem, registered

PERIODS = {"until_2023": (2013, 2023, "location_until_2023.csv"),
           "from_2024": (2024, 2026, "sealed/location_from_2024.csv.b64")}   # petitions of 2026 complete campaigns (A16)
NO_PAGE = "HTTP status 404"


def load(path):
    """{case number: Location} from a file of this script."""
    text = sealed.read(path) if path.suffix == sealed.SUFFIX else path.read_text(encoding="utf-8")
    d = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    return dict(zip(d.case_number, d.location))


def save(path, locations):
    text = pd.DataFrame(sorted(locations.items()), columns=["case_number", "location"]).to_csv(index=False, lineterminator="\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(sealed.encode(text) if path.suffix == sealed.SUFFIX else text.encode("utf-8"))


def stored(database, with_sealed=False, nlrb=None):
    """({case number: (city, state)}, lines that name the files) from the files beside `database`. The file of 2024 and later is
    read only for output that is sealed itself. Stops if the first file is missing although petitions up to 2023 need it, or is
    not the one named in config/prereg.yaml."""
    nlrb, out, lines = nlrb or pinned(), {}, []
    for period, (first, last, name) in PERIODS.items():
        path = Path(database).parent / name
        if path.exists() and (with_sealed or period == "until_2023"):
            digest = sha256(path)
            if period == "until_2023" and digest != nlrb.get("location_sha256"):
                raise SystemExit(f"{path.as_posix()} is not the file named in nlrb.location_sha256 of config/prereg.yaml")
            out |= load(path)
            lines.append(f"Location file {path.as_posix()}: SHA-256 {digest}")
        elif period == "until_2023" and nlrb["snapshot_date"] and without_state(database, first, last):
            raise SystemExit("petitions filed up to 2023 have no state in the database; run src/missing_state.py first")
    return {number: tuple(place.rsplit(", ", 1)) for number, place in out.items() if place}, lines


def folder(raw):
    """Folder for sealed output: `sealed` in data/raw/nlrb, and `sealed/after_registration` once the file of 2024 and later is
    there, so that the first build stays and can be compared with the second one (A21)."""
    first = Path(raw, "nlrb", "sealed")
    return first / "after_registration" if Path(raw, "nlrb", PERIODS["from_2024"][2]).exists() else first


def added_answers(raw):
    """File for the geocoder answers of addresses that only the second build needs; None for the first build."""
    out = folder(raw)
    return out / "geocode_added.csv.b64" if out.name == "after_registration" else None


def sealed_table(raw, name, flags=()):
    """(table `name` from the sealed folder of this build, a line that names the file). All columns are text, empty cells are
    missing values, and the columns `flags` are True or False. For scripts that print totals or write another sealed file."""
    path = folder(raw) / name
    if not path.exists():
        raise SystemExit(f"{path.as_posix()} is missing; the script that writes it has to run first")
    table = pd.read_csv(io.StringIO(sealed.read(path)), dtype=str)
    return table.assign(**{c: table[c] == "True" for c in flags}), f"input {path.as_posix()}: SHA-256 {sha256(path)}"


def write(raw, name, table):
    """Seal `table` under `name` in the folder of this build. Lines that name the file and, for a table of cases in the second
    build, count the cases that changed. The first column of such a table is the case number, the third the filing date or year."""
    path, text = folder(raw) / name, table.to_csv(index=False, lineterminator="\n")
    lines = [f"sealed file {path.as_posix()}: SHA-256 {sealed.write(path, text)}"]
    first = Path(raw, "nlrb", "sealed", name)
    if path != first and first.exists() and table.columns[0] == "case_number":
        rows = [line.split(",") for line in set(sealed.read(first).splitlines()) ^ set(text.splitlines())]
        changed = {r[0]: r[2][:4] for r in rows}
        lines.append(f"  against the first build: {len(changed)} cases with another row or in one build only, of these filed up to "
                     f"2023 {sum(year <= '2023' for year in changed.values())}")
    return lines


def run(database, period):
    """Read the pages that are missing and return the lines to print."""
    first, last, name = PERIODS[period]
    path = Path(database).parent / name
    unfinished = path.with_name("unfinished_" + path.name)
    if path.exists():
        raise SystemExit(f"{path.as_posix()} is finished and is not changed")
    numbers = without_state(database, first, last)
    known, late = load(unfinished) if unfinished.exists() else {}, collections.Counter()
    todo = [n for n in numbers if n not in known]
    for number, fault, page in case_pages.pages(todo) if todo else ():
        if fault and fault != NO_PAGE:
            late[fault] += 1
            continue
        found, fault = ({}, "") if fault else case_pages.take(page, number, ("Case Number", "Location"), may_lack=("Location",))
        if fault:
            raise SystemExit(f"a page cannot be read: {fault}; the script has to be corrected")
        known[number] = ", ".join(found.get("Location") or ())
        save(unfinished, known)
    if late:
        raise SystemExit("pages that did not come: " + ", ".join(f"{n} ({why})" for why, n in late.items())
                         + "; the others are kept, run the same command again")
    given = sum(map(bool, known.values()))
    if known and not given:
        raise SystemExit("no page shows a Location, so the label may have changed; nothing was stored")
    save(path, known)
    unfinished.unlink(missing_ok=True)
    return [f"RC and RM petitions without a state in the database, whole country, filed {first}-{last}: {len(numbers)}",
            f"  Location on nlrb.gov: {given}, without one: {len(numbers) - given}",
            f"  file {path.as_posix()}: SHA-256 {sha256(path)}"]


def main(database, period):
    if period not in PERIODS:
        raise SystemExit("the period is " + " or ".join(PERIODS))
    reason = problem(pinned(), database)
    if not reason and period == "from_2024" and not registered():
        reason = "the places of 2024 and later are sealed until registration"
    if reason:
        raise SystemExit(f"refused: {reason}")
    print("\n".join(sealed.quietly(run, database, period)))


if __name__ == "__main__":
    main(*sys.argv[1:])
