"""Gate G0 (protocol section 10.1), NLRB side, on the registration snapshot. Predictor side: src/g0_predictors.py.

    python -m src.look <entry> src.g0_nlrb data/raw/nlrb/nlrb.db data/raw/nlrb/nlrb.db.zip data/raw/nlrb/spot_check.csv

Reads case number, case type and filing date of RC, RM and RD cases of the five states, all years, and prints totals only.
No closing or election field can be read (src/petition_records.py), and nothing on the five states is printed by state or by year.

Completeness (A18): the program behind the database looks for new cases among those filed in the last 14 days, so a case that
nlrb.gov shows later, or during a longer failure of that program, can be missing without any sign. Checks on all states
together: petitions by fiscal year against the numbers the NLRB published, and a list of weeks with few cases of any type.

Petitions without a state (A21): two numbers for the whole country, RC and RM petitions filed 2015-2023 and filed 2024-2025.
src/missing_state.py looks for their place.

Comparison with nlrb.gov (A19): if the sheet does not exist, the script draws the cases and writes it: 65 RC, RM and RD cases of
the five states filed 2013-2023, and five test cases of the same years from other states. The check is then PENDING.
src/spot_check.py fills in the results, and a second run counts them. Cases without a state in the database are not drawn. After
a correction the number 2 behind the name of a new sheet draws the next 65 cases of the same random order.

Not here: whether the county codes are valid and whether every case has one campaign and one cluster. Both are printed by
src/campaigns.py, which makes these codes and is the last part of G0.
"""
import hashlib, re, sys, zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from src.look import ROOT, sha256
from src.petition_county import STATES
from src.petition_records import EXCLUDED, PETITIONS, case_index, located_cases, national_cases, refused_columns
from src.snapshot import problem, registered

CASE_TYPES = ("RC", "RM", "RD")
FIRST, LAST = "2013-01-01", "2025-12-31"
MAX_LAG_DAYS = 31   # latest filing in the database, any state, against the snapshot date
SETTLED_DAYS = 14   # weeks that ended later than this before the snapshot date are not judged yet
DRAWN = ["row", "step", "case_number", "case_type", "date_filed", "unit_city", "unit_state"]
SHEET = [*DRAWN, "result", "note"]


def zipped_database(path):
    """SHA-256 of the one .db file in the zip file."""
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith(".db")]
        if len(names) != 1:
            return None
        digest = hashlib.sha256()
        with z.open(names[0]) as f:
            while block := f.read(1 << 20):
                digest.update(block)
        return digest.hexdigest()


def real_date(s):
    try:
        return isinstance(s, str) and date.fromisoformat(s[:10]).isoformat() == s[:10]
    except ValueError:
        return False


def case_checks(cases, known):
    """Checks on case_number, case_type and date_filed of every case of the five states and the three types."""
    out = []
    bad = int((~cases.date_filed.map(real_date)).sum())
    out.append(("Filing dates readable", bad == 0, f"{bad} of {len(cases)} cases without a readable date"))
    c = cases[cases.date_filed.map(real_date)]
    c = c[c.date_filed.str[:10].between(FIRST, LAST) & ~c.case_number.isin(EXCLUDED)]
    twice = int(c.case_number.duplicated().sum())
    out.append(("Case numbers unique after the exclusion", twice == 0, f"{len(c)} rows, {twice} repeated"))
    wrong = sum(not re.fullmatch(rf"\d{{2}}-{t}-\d{{6}}", str(n)) for n, t in zip(c.case_number, c.case_type))
    out.append(("Case number has the form of its case type", wrong == 0, f"{wrong} do not"))
    c = c.drop_duplicates("case_number")
    petition = c.case_type.isin(["RC", "RM"])
    for name, n, expected in (
            ("RC + RM, 2013-2025", int(petition.sum()), known["rc_rm_2013_2025"]),
            ("RC, 2015-2025", int(((c.case_type == "RC") & (c.date_filed >= "2015")).sum()), known["rc_2015_2025"])):
        out.append((f"Total reconciles: {name}", n == expected, f"{n}, v2.3 had {expected}, difference {n - expected:+d}"))
    return out


def completeness(cases, known, snapshot_date):
    """Rows on all states together: national petitions (RC, RM, RD) of each fiscal year (October to September) against the
    published number, RC and RM petitions without a state, and the weeks with less than half the median number of cases of their
    fiscal year."""
    day, petition = pd.to_datetime(cases.date_filed.str[:10], errors="coerce"), cases.case_type.isin(CASE_TYPES)
    fiscal = lambda d: d.dt.year + (d.dt.month >= 10)
    petitions = fiscal(day[petition].dropna()).value_counts()
    out = []
    for year, published in known["published_national_petitions"].items():
        n = int(petitions.get(year, 0))
        out.append((f"National petitions of fiscal year {year}, at most {known['max_difference']:.0%} from the published number",
                    "PASS" if abs(n - published) <= known["max_difference"] * published else "FAIL",
                    f"{n}, published {published}, difference {n / published - 1:+.1%}"))
    lacking = day[cases.case_type.isin(PETITIONS) & cases.no_state].dt.year
    out.append(("RC and RM petitions without a state in the database, whole country", "SEE",
                ", ".join(f"{a}-{b}: {int(lacking.between(a, b).sum())}" for a, b in ((2015, 2023), (2024, 2025)))))
    monday = day.dropna().dt.to_period("W-SUN").dt.start_time
    last = pd.Timestamp(snapshot_date) - pd.Timedelta(days=SETTLED_DAYS + 6)
    weeks = pd.Series(pd.date_range(FIRST, last, freq="W-MON"))
    count = weeks.map(monday.value_counts()).fillna(0)
    few = weeks[count < count.groupby(fiscal(weeks)).transform("median") / 2]
    out.append(("Weeks with less than half the usual number of cases, all states and case types", "SEE",
                f"{len(few)} of {len(weeks)}" + (", weeks from " + ", ".join(few.dt.strftime("%Y-%m-%d")) if len(few) else "")))
    return out


def draw(database, spot, number=1):
    """Cases for the comparison with nlrb.gov: first the test cases from other states, then those of the five states. The same
    database, seed and number give the same cases; draw 2 holds the next cases of the same random order."""
    cases = located_cases(database, *spot["filed"], spot["case_types"], sealed_output=registered()).sort_values("case_number")
    if cases.case_number.duplicated().any():
        raise ValueError("duplicate case numbers")
    parts = []
    for step, n, ours in (("test", spot["test_first"]["cases"], False), ("check", spot["cases"], True)):
        pool = cases[cases.unit_state.isin(STATES) == ours].sample(frac=1, random_state=spot["seed"])
        parts.append(pool.iloc[(number - 1) * n:number * n].sort_values("case_number").assign(step=step))
    d = pd.concat(parts, ignore_index=True)
    return d.assign(row=[str(i + 1) for i in range(len(d))], result="", note="")[SHEET]


def spot_check(database, sheet, spot, number=1):
    try:
        expected, path = draw(database, spot, number), Path(sheet)
    except ValueError as e:   # repeated case numbers
        return "FAIL", f"no draw: {e}"
    n = (expected.step == "check").sum()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        expected.to_csv(path, index=False)
        return "PENDING", (f"sheet with {n} cases and {len(expected) - n} test cases written; run src/spot_check.py, then this "
                           "script again")
    got = pd.read_csv(path, dtype=str, keep_default_na=False)
    if list(got.columns) != SHEET or not got[DRAWN].equals(expected[DRAWN]):
        return "FAIL", "the cases in the sheet are not the drawn ones"
    matched = got.result == "match"
    text = ", ".join(f"{int(matched[got.step == step].sum())} of {int((got.step == step).sum())} {name}"
                     for step, name in (("check", "cases match nlrb.gov"), ("test", "test cases")))
    return ("PASS" if matched.all() else "FAIL" if (got.result == "mismatch").any() else "PENDING"), text


def run(database, zipped, sheet, config, number=1):
    nlrb, known, spot = config["nlrb"], config["known_counts"], config["feasibility"]["spot_check"]
    cases, latest = case_index(database, CASE_TYPES)
    rows = []
    reason = problem(nlrb, database)
    rows.append(("Database is the pinned snapshot, dated 2027-01-01 or later", not reason, reason or str(nlrb["snapshot_date"])))
    rows.append(("Zip file is the pinned one and holds this database",
                 sha256(zipped) == nlrb["snapshot_sha256"] and zipped_database(zipped) == sha256(database), "by SHA-256"))
    lag = (date.fromisoformat(str(nlrb["snapshot_date"])) - date.fromisoformat(latest[:10])).days if nlrb["snapshot_date"] else None
    rows.append((f"Latest filing of any state at most {MAX_LAG_DAYS} days before the snapshot date",
                 lag is not None and 0 <= lag <= MAX_LAG_DAYS, f"latest filing {latest[:10]}"))
    rows += case_checks(cases, known)
    rows = [(name, "PASS" if ok else "FAIL", detail) for name, ok, detail in rows]
    if nlrb["snapshot_date"]:
        rows += completeness(national_cases(database), config["feasibility"]["source_completeness"], str(nlrb["snapshot_date"]))
    rows.append(("Comparison with nlrb.gov", *spot_check(database, sheet, spot, number)))
    rows.append(("Every case in one campaign and one cluster; county codes valid", "SEE", "output of src/campaigns.py"))
    return rows


def main(database, zipped, sheet, number=1):
    config = yaml.safe_load((ROOT / "config" / "prereg.yaml").read_text(encoding="utf-8"))
    rows = run(database, zipped, sheet, config, int(number))
    print("G0, NLRB side (RC, RM and RD cases, five states unless noted; totals only)")
    for name, status, detail in rows:
        print(f"  {status:8}{name}: {detail}")
    states = [r[1] for r in rows]
    print("Result of these checks:", "FAIL" if "FAIL" in states else "PENDING" if "PENDING" in states else "PASS")
    if Path(sheet).exists():
        print(f"sheet {sheet}, draw {number}: SHA-256 {sha256(sheet)}")
    print("\nColumns the reader refuses in the tables it uses (names only)")
    for table, columns in refused_columns(database).items():
        print(f"  {table}: {', '.join(columns) or 'none'}")


if __name__ == "__main__":
    main(*sys.argv[1:])
