"""Read petition addresses from the labordata NLRB database, without any sealed field and without 2024-2025 cases.

SQLite itself refuses every column that is not in ALLOWED (closing, status, election and certification fields among
them), and every query stops before SEALED_FROM. The facility address follows v2.3 `src/nlrb_cases.py`: among the
employer records of a case, the one whose city and state fit the unit best.
"""
import re, sqlite3

import pandas as pd

from src.petition_county import SEALED_FROM, STATES, norm_city

EXCLUDED = ["10-RC-305694"]   # prereg.yaml nlrb.exclude_cases
ALLOWED = {"filing": {"case_number", "case_type", "city", "state", "date_filed"},
           "participant": {"case_number", "participant", "type", "subtype", "address", "address_1", "address_2",
                           "city", "state", "zip"}}
EMPLOYER = {("Employer", "Employer"), ("Petitioner", "Employer"), ("Involved Party", "Employer"),
            ("Employer", "Union as an Employer")}
ZIP = re.compile(r"\b(\d{5})(?:-?\d{4})?\b")
CITY_STATE = re.compile(r"^\s*(.+?),\s*([A-Z]{2})\s*(\d{5}(?:-?\d{4})?)?\s*$")
PLACEHOLDER = re.compile(r"\baddress (?:city|state|zip)\s*$", re.I)
LEAD_NAME = re.compile(r"^[A-Za-z][^0-9]{3,}?\b(?:inc|llc|corp|corporation|company|co|ltd)\b\.?,?\s+(\d.*)$", re.I)


def connect(path):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def guard(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and column and column not in ALLOWED.get(table, set()):
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    con.set_authorizer(guard)
    return con


def zip5(s):
    m = ZIP.search(s) if isinstance(s, str) else None
    return m.group(1) if m else None


def parse_block(text):
    """(street, city, state, zip) from a multi-line address; empty strings where a part is missing."""
    lines = [x.strip() for x in text.replace("\r", "").split("\n") if x.strip()] if isinstance(text, str) else []
    code = zip5(lines.pop()) if lines and ZIP.fullmatch(lines[-1].replace(" ", "")) else None
    for i in range(len(lines) - 1, -1, -1):
        m = CITY_STATE.match(lines[i])
        if m:
            return ", ".join(lines[:i]), m.group(1).strip(), m.group(2), code or zip5(m.group(3)) or ""
    return "", "", "", code or ""


def clean_street(s):
    """Drop a company name in front of the house number, so that it is not sent to the geocoder."""
    m = LEAD_NAME.match(s.strip())
    return m.group(1) if m else s.strip()


def facility(rows, unit_city, unit_state):
    """Best employer address of one case: unit city counts 2, unit state 1, a street 1; the first record wins ties."""
    best, top = ("", "", "", ""), -1
    for r in rows:
        real = lambda v: "" if v is None or PLACEHOLDER.search(str(v)) else str(v).strip()
        block = parse_block(real(r["address"]))
        street = " ".join(x for x in (real(r["address_1"]), real(r["address_2"])) if x) or block[0]
        a = (street, real(r["city"]) or block[1], real(r["state"]) or block[2], zip5(real(r["zip"])) or block[3])
        points = 2 * (norm_city(a[1]) == norm_city(unit_city)) + (a[2] == unit_state) + (a[0] != "")
        if points > top:
            best, top = a, points
    return best


def petitions(path, first_year=2015, last_year=2023, case_types=("RC", "RM")):
    """One row per petition: year, case_type, unit city and state, facility street, city, state and ZIP code."""
    if last_year >= SEALED_FROM:
        raise ValueError("cases filed from 2024 on are sealed")
    con = connect(path)
    marks = lambda v: ",".join("?" * len(v))
    where = (f"f.state in ({marks(STATES)}) and f.case_type in ({marks(case_types)}) "
             f"and f.date_filed >= ? and f.date_filed < ? and f.case_number not in ({marks(EXCLUDED)})")
    args = [*STATES, *case_types, f"{first_year}-01-01", f"{last_year + 1}-01-01", *EXCLUDED]
    cases = pd.read_sql_query("select f.case_number, f.case_type, f.city as unit_city, f.state as unit_state, "
                              f"f.date_filed from filing f where {where}", con, params=args)
    fields = ", ".join(f"p.{c}" for c in sorted(ALLOWED["participant"] - {"participant"}))
    people = pd.read_sql_query(f"select {fields} from participant p join filing f on f.case_number = p.case_number "
                               f"where {where}", con, params=args)
    con.close()
    if cases.case_number.duplicated().any():
        raise ValueError("duplicate case numbers")
    people = people[[k in EMPLOYER for k in zip(people.type, people.subtype)]]
    by_case = {k: g.to_dict("records") for k, g in people.astype(object).where(people.notna(), None).groupby("case_number")}
    found = [facility(by_case.get(c.case_number, []), c.unit_city, c.unit_state) for c in cases.itertuples()]
    cases["year"] = cases.date_filed.str[:4].astype(int)
    for i, name in enumerate(["street", "city", "state", "zip"]):
        cases[f"facility_{name}"] = [f[i] for f in found]
    cases["facility_street"] = cases.facility_street.map(clean_street)
    return cases.drop(columns="date_filed")
