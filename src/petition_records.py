"""Read petitions and charges from the labordata NLRB database, without any sealed field.

SQLite itself refuses every table and column that is not in ALLOWED (closing, status, election and certification fields among
them). Addresses of cases filed from SEALED_FROM on are read only with `sealed_output=True`, which is reserved for
scripts that seal what they write or run after registration; `case_index` gives number, type and filing date of all years,
without a place. The facility address follows v2.3 `src/nlrb_cases.py`: among the employer records of a case, the one whose city
and state fit the unit best. In a charge against an employer (CA) the employer is the charged party.

What the program behind the database (github.com/labordata) does with a case page: street addresses are not read there, but come
from files that the NLRB released, the last one added on 2025-11-12, so petitions filed later can lack one (A18). Until
2026-05-13 it also repeated a name where the page had an empty line (`one_name`, V3-24). The addresses are attached by the
exact name, so a record with a repeated name has no street address either. City and state of a case, and the number of employees
on a petition, come from the search of nlrb.gov, and stay empty or are erased if its answer does not list the case; this can
concern cases of all years (V3-27). Such a petition takes its place from its case page on nlrb.gov (src/missing_state.py) or from
its employer (`placed`, A21), a charge from its employer only (A24).
"""
import re, sqlite3

import pandas as pd

from src.petition_county import SEALED_FROM, STATES, norm_city

EXCLUDED = ["10-RC-305694"]   # prereg.yaml nlrb.exclude_cases
PETITIONS = ("RC", "RM")
ALLOWED = {"filing": {"case_number", "case_type", "name", "city", "state", "date_filed", "number_of_voters_on_petition_or_charge"},
           "participant": {"case_number", "participant", "type", "subtype", "address", "address_1", "address_2",
                           "city", "state", "zip"},
           "sought_unit": {"case_number", "unit_sought"}, "allegation": {"case_number", "allegation"}}
EMPLOYER = {"R": {("Employer", "Employer"), ("Petitioner", "Employer"), ("Involved Party", "Employer"),
                  ("Employer", "Union as an Employer")},                         # petitions, by the first letter of the case type
            "C": {("Charged Party / Respondent", "Employer"), ("Involved Party", "Employer"),
                  ("Charged Party / Respondent", "Union as an Employer")}}       # charges; both as in v2.3
UNION = {("Petitioner", "Union"): 0, ("Petitioner", "Individual"): 0, ("Involved Party", "Union"): 1, ("Union", "Union"): 2}
ZIP = re.compile(r"\b(\d{5})(?:-?\d{4})?\b")
CITY_STATE = re.compile(r"^\s*(.+?),\s*([A-Z]{2})\s*(\d{5}(?:-?\d{4})?)?\s*$")
PLACEHOLDER = re.compile(r"\baddress (?:city|state|zip)\s*$", re.I)
LEAD_NAME = re.compile(r"^[A-Za-z][^0-9]{3,}?\b(?:inc|llc|corp|corporation|company|co|ltd)\b\.?,?\s+(\d.*)$", re.I)


def connect(path):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def guard(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and (table not in ALLOWED or column and column not in ALLOWED[table]):
            return sqlite3.SQLITE_DENY          # an empty column name stands for a count of rows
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


def one_name(text):
    """Name of a participant on one line, with every line of the record only once (V3-24)."""
    lines = (" ".join(x.split()) for x in str(text or "").split("\n"))
    return " ".join(dict.fromkeys(x for x in lines if x))


def record_address(r):
    """(street, city, state, ZIP code, name) of one employer record; empty strings where a part is missing."""
    real = lambda v: "" if v is None or PLACEHOLDER.search(str(v)) else str(v).strip()
    block = parse_block(real(r["address"]))
    street = " ".join(x for x in (real(r["address_1"]), real(r["address_2"])) if x) or block[0]
    return (street, real(r["city"]) or block[1], real(r["state"]) or block[2], zip5(real(r["zip"])) or block[3],
            one_name(r.get("participant")))


def facility(rows, unit_city, unit_state):
    """Best employer address of one case: unit city counts 2, unit state 1, a street 1; the first record wins ties. An empty city
    or state never counts as equal to another empty one (A21). The fifth value is the employer name of that record, if the
    records hold names."""
    best, top = ("", "", "", "", ""), -1
    for a in map(record_address, rows):
        points = 2 * (norm_city(a[1]) == norm_city(unit_city) != "") + (a[2] == unit_state != "") + (a[0] != "")
        if points > top:
            best, top = a, points
    return best


def common_place(rows):
    """(city, state) that the employer records of one case agree on (A21): the state if all records that have one name the same,
    the city if those of them that have one name the same; otherwise empty. A head office in another state thus gives no state."""
    found = [(a[1], a[2]) for a in map(record_address, rows) if a[2]]
    states, cities = {state for _, state in found}, {norm_city(city): city for city, _ in reversed(found) if norm_city(city)}
    return ("", "") if len(states) != 1 else ("" if len(cities) != 1 else next(iter(cities.values())), states.pop())


def placed(cases, by_case, locations=None):
    """`cases` with the place that the rules use. `state_from` says where the state comes from: `database`; for a case without a
    state there (A21) `nlrb.gov`, if `locations` ({case number: (city, state)}, src/missing_state.py) holds an RC or RM petition,
    else `employer`, by `common_place`, which keeps a city that the database has; else `none`. RD cases and charges (A24) use the
    employer only. `employer_city` and `employer_state` are the common place, for every case."""
    rows, locations = [], locations or {}
    for number, kind, city, state in zip(cases.case_number, cases.case_type, cases.unit_city.fillna(""),
                                         cases.unit_state.fillna("")):
        its_city, its_state = common_place(by_case.get(number, []))
        source = ("database" if state else "nlrb.gov" if kind in PETITIONS and number in locations else
                  "employer" if its_state else "none")
        place = {"nlrb.gov": locations.get(number), "employer": (city or its_city, its_state)}.get(source, (city, state))
        rows.append((*place, source, its_city, its_state))
    columns = ["unit_city", "unit_state", "state_from", "employer_city", "employer_state"]
    return cases.assign(**pd.DataFrame(rows, columns=columns, index=cases.index, dtype=object))


def petitioner(rows, case_type):
    """Petitioner as in v2.3: the party listed as Petitioner, else the Involved Party union, else, in RC and RM cases, the
    party listed as Union (in an RD case that party is the incumbent). Several names are joined."""
    ranked = [(UNION[r["type"], r["subtype"]], one_name(r["participant"])) for r in rows
              if (r["type"], r["subtype"]) in UNION and (r["type"] != "Union" or case_type in ("RC", "RM"))]
    best = min((rank for rank, _ in ranked), default=None)
    return " ; ".join(dict.fromkeys(name for rank, name in ranked if rank == best and name))


def entries(path, table, column, numbers):
    """{case number: values of one column}, for the cases in `numbers` that the table holds."""
    con, numbers, out = connect(path), list(numbers), {}
    for i in range(0, len(numbers), 500):
        part = numbers[i:i + 500]
        for number, value in con.execute(f"select case_number, {column} from {table} where case_number in "
                                         f"({','.join('?' * len(part))})", part):
            out.setdefault(number, []).append(value)
    con.close()
    return out


def units_sought(path, numbers):
    """{case number: the unit that the petition asks for}, for the cases in `numbers`; several units of a case are separated by
    a bar. The table voting_unit is not read, because it shows that an election was held (A23)."""
    units = {number: {" ".join(str(text or "").split()) for text in texts}
             for number, texts in entries(path, "sought_unit", "unit_sought", numbers).items()}
    return {number: " | ".join(sorted(filter(None, texts))) for number, texts in units.items()}


def employees(path, numbers):
    """{case number: number of employees on the petition}, for the cases in `numbers`; None if it is empty or not a number above
    0 (A24). The number of eligible voters is not read, because it shows that an election was held."""
    found = entries(path, "filing", "number_of_voters_on_petition_or_charge", numbers)
    count = pd.to_numeric(pd.Series({number: values[0] for number, values in found.items()}, dtype=object), errors="coerce")
    return {number: int(n) if n > 0 else None for number, n in count.items()}


def refused_columns(path):
    """{table: columns the reader cannot read}, names only, for the tables in ALLOWED; stops if a needed one is missing."""
    con, out = connect(path), {}
    for table, allowed in ALLOWED.items():
        names = {r[1] for r in con.execute(f"pragma table_info({table})")}
        if allowed - names:
            raise ValueError(f"table {table} lacks {sorted(allowed - names)}")
        out[table] = sorted(names - allowed)
    con.close()
    return out


def case_index(path, case_types):
    """Number, type and filing date of all cases of the study states, any year, and the latest filing date of any case."""
    con = connect(path)
    marks = lambda v: ",".join("?" * len(v))
    cases = pd.read_sql_query(f"select case_number, case_type, date_filed from filing where state in ({marks(STATES)}) "
                              f"and case_type in ({marks(case_types)})", con, params=[*STATES, *case_types])
    latest = con.execute("select max(date_filed) from filing").fetchone()[0]
    con.close()
    return cases, latest


def national_cases(path):
    """Case type and filing date of every case in the database, all case types and states, and whether its state is missing; no
    number and no place."""
    con = connect(path)
    cases = pd.read_sql_query("select case_type, date_filed, ifnull(state, '') = '' as no_state from filing", con)
    con.close()
    return cases.astype({"no_state": bool})


def located_cases(path, first_year, last_year, case_types, sealed_output=False):
    """Number, type, filing date, city and state of the cases of all states that have a state in the database."""
    if last_year >= SEALED_FROM and not sealed_output:
        raise ValueError("cases filed from 2024 on are sealed")
    con, marks = connect(path), lambda v: ",".join("?" * len(v))
    cases = pd.read_sql_query("select case_number, case_type, date_filed, ifnull(city, '') as unit_city, state as unit_state from "
                              f"filing where ifnull(state, '') <> '' and case_type in ({marks(case_types)}) and date_filed >= ? "
                              f"and date_filed < ? and case_number not in ({marks(EXCLUDED)})", con,
                              params=[*case_types, f"{first_year}-01-01", f"{last_year + 1}-01-01", *EXCLUDED])
    con.close()
    return cases


def without_state(path, first_year, last_year):
    """Numbers of the RC and RM petitions of the whole country that have no state in the database."""
    con = connect(path)
    numbers = con.execute("select case_number from filing where ifnull(state, '') = '' and case_type in ('RC', 'RM') and "
                          "date_filed >= ? and date_filed < ? order by case_number",
                          [f"{first_year}-01-01", f"{last_year + 1}-01-01"]).fetchall()
    con.close()
    return [n for n, in numbers if n not in EXCLUDED]


def petitions(path, first_year=2015, last_year=2023, case_types=PETITIONS, sealed_output=False, keep_date=False,
              parties=False, locations=None, everywhere=False):
    """One row per petition: year, case_type, unit city and state, facility street, city, state and ZIP code; with `parties`
    also the employer (the case name if no employer record has a name) and the petitioner. For petitions without a state in
    the database see `placed`; with `everywhere` those that it puts in another state or in none are kept as well. With the case
    type CA it gives charges in the same form."""
    if last_year >= SEALED_FROM and not sealed_output:
        raise ValueError("cases filed from 2024 on are sealed")
    if len({kind[0] for kind in case_types}) != 1:
        raise ValueError("petitions and charges are read apart")
    roles = EMPLOYER[case_types[0][0]]
    con = connect(path)
    marks = lambda v: ",".join("?" * len(v))
    where = (f"(f.state in ({marks(STATES)}) or ifnull(f.state, '') = '') and f.case_type in ({marks(case_types)}) "
             f"and f.date_filed >= ? and f.date_filed < ? and f.case_number not in ({marks(EXCLUDED)})")
    args = [*STATES, *case_types, f"{first_year}-01-01", f"{last_year + 1}-01-01", *EXCLUDED]
    cases = pd.read_sql_query("select f.case_number, f.case_type, f.city as unit_city, f.state as unit_state, "
                              f"f.date_filed{', f.name' if parties else ''} from filing f where {where}", con, params=args)
    fields = ", ".join(f"p.{c}" for c in sorted(ALLOWED["participant"] - (set() if parties else {"participant"})))
    people = pd.read_sql_query(f"select {fields} from participant p join filing f on f.case_number = p.case_number "
                               f"where {where}", con, params=args)
    con.close()
    if cases.case_number.duplicated().any():
        raise ValueError("duplicate case numbers")
    is_employer = [role in roles for role in zip(people.type, people.subtype)]
    everyone, people = people, people[pd.Series(is_employer, index=people.index, dtype=bool)]
    records = lambda d: {k: g.to_dict("records") for k, g in d.astype(object).where(d.notna(), None).groupby("case_number")}
    by_case = records(people)
    cases = placed(cases, by_case, locations)
    cases = cases[everywhere | cases.unit_state.isin(STATES)].reset_index(drop=True)
    found = [facility(by_case.get(c.case_number, []), c.unit_city, c.unit_state) for c in cases.itertuples()]
    cases["year"] = cases.date_filed.str[:4].astype(int)
    for i, name in enumerate(["street", "city", "state", "zip"]):
        cases[f"facility_{name}"] = [f[i] for f in found]
    cases["facility_street"] = cases.facility_street.map(clean_street)
    if parties:
        by_party = records(everyone)
        cases["employer"] = [f[4] or name for f, name in zip(found, cases.pop("name"))]
        cases["petitioner"] = [petitioner(by_party.get(c.case_number, []), c.case_type) for c in cases.itertuples()]
    return cases if keep_date else cases.drop(columns="date_filed")
