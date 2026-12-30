"""Compares the drawn cases with their pages on nlrb.gov, so that nobody has to open a page (protocol section 10.1, A19).

    python -m src.look <entry> src.spot_check access
    python -m src.look <entry> src.spot_check data/raw/nlrb/spot_check.csv
    python -m src.look <entry> src.spot_check data/raw/nlrb/spot_check.csv <row>

The first command is a test that needs no database: may a script read case pages, does a page come, and does it have the three
lines? It asks for one page, that of a case in Ohio which is in the access log already (entry 33), and prints no value of it. A
refusal by the site is a result of this test, not an error.

src/g0_nlrb.py draws the cases and writes the sheet: five test cases from other states, then 65 cases of the five states, all
filed 2013-2023. The second command fills in `result` and `note`. The test cases come first, and the 65 pages are asked for only
if all five match. The author runs it.

    match         number, type, filing date, city and state agree
    mismatch      at least one differs; the note names the field, not its value
    fetch error   the page did not come; it is asked for again when the command is run again
    parse error   a line is missing or stands there twice; the script stops and has to be corrected

All 65 must match. src/case_pages.py takes three lines from a page and nothing else. The case type is part of the case number.
The cause of a mismatch goes into the deviation log. To find it, the third command shows, for one row of the sheet with that
result, the value of nlrb.gov next to that of the database, for the fields that differ and for no other.

The check says nothing about cases filed from 2024 on. The script refuses them before registration; after it, the same script
could compare them, but this is not planned.
"""
import collections, sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src import case_pages
from src.g0_nlrb import SHEET
from src.look import sha256
from src.petition_county import SEALED_FROM, norm_city
from src.snapshot import registered

RESULTS = ("match", "mismatch", "fetch error", "parse error")
TEST_PAGE = "09-RM-348668"     # Ohio


def access():
    """Lines to print for the access test."""
    page, (problem, delay) = "", case_pages.permission()
    lines = ["  robots.txt: " + (problem or f"allows case pages, at least {delay} seconds between two pages")]
    if not problem:
        (_, problem, page), = case_pages.pages([TEST_PAGE])
        lines.append("  page: " + (problem or f"it came; blocks of lines: {len(case_pages.blocks(page))}, only the first is read"))
    result = "a script cannot read case pages"
    if page:
        lines += [f"  {label}: {case_pages.line(page, label)[1] or 'found'}" for label in case_pages.FORMS]
        problem = case_pages.take(page, TEST_PAGE)[1]
        result = (f"the page came, but {problem}; src/case_pages.py has to be corrected" if problem else
                  "a script can read case pages")
    return [f"Access test of nlrb.gov, {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC, with the page of one case, {TEST_PAGE} (Ohio); "
            "values are not printed", *lines, "Result: " + result]


def fields(case, page):
    """({field: value on nlrb.gov} for the fields that differ, problem) for one row of the sheet. If the page has a filing date
    from 2024 on and the database an earlier one, only this is compared, because the place would then be sealed."""
    found, problem = case_pages.take(page, case.case_number)
    if problem:
        return {}, problem
    try:
        filed = datetime.strptime(*found["Date Filed"], "%m/%d/%Y").date().isoformat()
    except ValueError:
        return {}, "Date Filed is not a date"
    if filed >= str(SEALED_FROM) > case.date_filed:
        return {"date_filed": f"a date in {SEALED_FROM} or later"}, ""
    city, state = found["Location"]
    page_has = {"case_type": case.case_number[3:5], "date_filed": filed, "unit_city": city, "unit_state": state}
    ours = {**case[list(page_has)], "date_filed": case.date_filed[:10]}
    plain = lambda k, v: norm_city(v) if k == "unit_city" else v
    return {k: v for k, v in page_has.items() if plain(k, v) != plain(k, ours[k])}, ""


def read(sheet):
    d = pd.read_csv(sheet, dtype=str, keep_default_na=False)
    if list(d.columns) != SHEET:
        raise SystemExit("this is not a sheet written by src/g0_nlrb.py")
    if d.date_filed.max() >= str(SEALED_FROM) and not registered():
        raise SystemExit(f"cases filed from {SEALED_FROM} on are not compared before registration")
    return d


def run(sheet):
    """Fill in the sheet and return the lines to print."""
    d = read(sheet)
    for step, final in (("test", ["match"]), ("check", ["match", "mismatch"])):
        todo = d.index[(d.step == step) & ~d.result.isin(final)]
        row = dict(zip(d.case_number[todo], todo))
        for number, problem, page in case_pages.pages(row) if row else ():
            i = row[number]
            if problem:
                d.loc[i, ["result", "note"]] = "fetch error", problem
            else:
                differ, problem = fields(d.loc[i], page)
                d.loc[i, ["result", "note"]] = (("parse error", problem) if problem else
                                                ("mismatch", ", ".join(differ)) if differ else ("match", ""))
            d.to_csv(sheet, index=False)
            if d.result[i] == "parse error":
                break
        mine = d[d.step == step]
        if (mine.result == "fetch error").any() and not (mine.result == "parse error").any():
            why = collections.Counter(mine.note[mine.result == "fetch error"])
            raise SystemExit("pages that did not come: " + ", ".join(f"{n} ({k})" for k, n in why.items())
                             + "; the other results are kept, run the same command again")
        if step == "test" and not (mine.result == "match").all():
            break
    years = d.date_filed.str[:4]
    lines = [f"Comparison with nlrb.gov, cases filed {years.min()} to {years.max()}"]
    for step, name in (("test", "test cases from other states"), ("check", "cases of the five states")):
        mine = d[d.step == step]
        lines.append(f"  {name}: {len(mine)}; " + ", ".join(f"{r} {int((mine.result == r).sum())}" for r in RESULTS)
                     + f", not asked for {int((mine.result == '').sum())}")
    lines += [f"  row {r.row}: {r.result}, {r.note}" for r in d[d.result.isin(["mismatch", "parse error"])].itertuples()]
    return [*lines, f"  sheet {Path(sheet).as_posix()}: SHA-256 {sha256(sheet)}"]


def show(sheet, row):
    """The fields that differ, for one row of the sheet with the result `mismatch`."""
    d = read(sheet)
    case = d[(d.row == str(row)) & (d.result == "mismatch")]
    if case.empty:
        raise SystemExit(f"row {row} of the sheet is no mismatch; nothing was read")
    case = case.iloc[0]
    (_, problem, page), = case_pages.pages([case.case_number])
    differ, problem = ({}, problem) if problem else fields(case, page)
    if problem:
        raise SystemExit(f"row {row}: {problem}")
    return [f"row {row}, {field}: database {case[field] or 'empty'}, nlrb.gov {value}" for field, value in differ.items()]


def main(sheet, row=None):
    print("\n".join(access() if sheet == "access" else run(sheet) if row is None else show(sheet, row)))


if __name__ == "__main__":
    main(*sys.argv[1:])
