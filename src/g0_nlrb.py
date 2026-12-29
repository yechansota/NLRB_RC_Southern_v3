"""Gate G0 (protocol section 10.1), NLRB side, on the registration snapshot. Predictor side: src/g0_predictors.py.

    python -m src.look <entry> src.g0_nlrb data/raw/nlrb/nlrb.db data/raw/nlrb/nlrb.db.zip data/raw/nlrb/spot_check.csv

Reads case number, case type and filing date of RC, RM and RD cases of the five states, all years, and prints totals only.
No closing or election field can be read (src/petition_records.py), and nothing on the five states is printed by state or by year.

Completeness (A18): the program behind the database looks for new cases among those filed in the last 14 days, so a case that
nlrb.gov shows later, or during a longer failure of that program, can be missing without any sign. Three checks on all states
together: petitions by fiscal year against the numbers the NLRB published, petitions without a state in the database (they
take the state of their employer's address, src/petition_records.py), and a list of weeks with few cases of any type.

Spot check: if spot_check.csv does not exist, the script draws the cases and writes the sheet; the check is then PENDING.
Someone fills in `match` (yes or no) from the public case pages, and a second run counts the answers. Cases filed from
2024 on are left out of the draw. The case pages also show closing reasons and tallies, which are sealed in all years:
docs/CODING_MANUAL_V3.md section 5 says what may be opened, and leaves open who fills in the sheet.

Not here: whether the county codes are valid and whether every case has one campaign and one cluster. Both are printed by
src/campaigns.py, which makes these codes and is the last part of G0.
"""
import hashlib, re, sys, zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import yaml

from src.look import ROOT, sha256
from src.petition_records import EXCLUDED, case_index, national_cases, petitions, refused_columns
from src.snapshot import problem

CASE_TYPES = ("RC", "RM", "RD")
FIRST, LAST = "2013-01-01", "2025-12-31"
MAX_LAG_DAYS = 31   # latest filing in the database, any state, against the snapshot date
SETTLED_DAYS = 14   # weeks that ended later than this before the snapshot date are not judged yet
SHEET = ["case_number", "case_type", "date_filed", "unit_city", "unit_state", "url", "match", "note"]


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
    published number, petitions without a state, and the weeks with less than half the median number of cases of their fiscal
    year."""
    day, petition = pd.to_datetime(cases.date_filed.str[:10], errors="coerce"), cases.case_type.isin(CASE_TYPES)
    fiscal = lambda d: d.dt.year + (d.dt.month >= 10)
    petitions = fiscal(day[petition].dropna()).value_counts()
    out = []
    for year, published in known["published_national_petitions"].items():
        n = int(petitions.get(year, 0))
        out.append((f"National petitions of fiscal year {year}, at most {known['max_difference']:.0%} from the published number",
                    "PASS" if abs(n - published) <= known["max_difference"] * published else "FAIL",
                    f"{n}, published {published}, difference {n / published - 1:+.1%}"))
    filed = lambda first, last: petition & day.dt.year.between(first, last)
    out.append(("Petitions without a state in the database, all states together", "SEE", ", ".join(
        f"{a}-{b} {int((filed(a, b) & cases.no_state).sum())} of {int(filed(a, b).sum())}"
        for a, b in ((2013, 2023), (2024, 2025)))))
    monday = day.dropna().dt.to_period("W-SUN").dt.start_time
    last = pd.Timestamp(snapshot_date) - pd.Timedelta(days=SETTLED_DAYS + 6)
    weeks = pd.Series(pd.date_range(FIRST, last, freq="W-MON"))
    count = weeks.map(monday.value_counts()).fillna(0)
    few = weeks[count < count.groupby(fiscal(weeks)).transform("median") / 2]
    out.append(("Weeks with less than half the usual number of cases, all states and case types", "SEE",
                f"{len(few)} of {len(weeks)}" + (", weeks from " + ", ".join(few.dt.strftime("%Y-%m-%d")) if len(few) else "")))
    return out


def draw(database, n, seed):
    """Cases for the spot check: RC, RM and RD filed 2013-2023, same draw for the same database and seed."""
    c = petitions(database, 2013, 2023, CASE_TYPES, keep_date=True).sort_values("case_number")
    c = c.sample(min(n, len(c)), random_state=seed).sort_values("case_number")
    return c.assign(url="https://www.nlrb.gov/case/" + c.case_number, match="", note="")[SHEET]


def spot_check(database, sheet, n, seed):
    try:
        expected, path = draw(database, n, seed), Path(sheet)
    except ValueError as e:   # repeated case numbers
        return "FAIL", f"no draw: {e}"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        expected.to_csv(path, index=False)
        return "PENDING", f"sheet with {len(expected)} cases written; fill in `match` and run again"
    got = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if "match" not in got or got.get("case_number", pd.Series()).tolist() != expected.case_number.tolist():
        return "FAIL", "the cases in the sheet are not the drawn ones"
    answer = got.match.str.strip().str.lower()
    if not answer.isin(["yes", "no"]).all():
        return "PENDING", f"{int((~answer.isin(['yes', 'no'])).sum())} of {len(got)} answers missing or not yes/no"
    return ("PASS" if (answer == "yes").all() else "FAIL"), f"{int((answer == 'yes').sum())} of {len(got)} match nlrb.gov"


def run(database, zipped, sheet, config):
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
    rows.append(("Spot check against nlrb.gov", *spot_check(database, sheet, spot["cases"], spot["seed"])))
    rows.append(("Every case in one campaign and one cluster; county codes valid", "SEE", "output of src/campaigns.py"))
    return rows


def main(database, zipped, sheet):
    config = yaml.safe_load((ROOT / "config" / "prereg.yaml").read_text(encoding="utf-8"))
    rows = run(database, zipped, sheet, config)
    print("G0, NLRB side (RC, RM and RD cases, five states unless noted; totals only)")
    for name, status, detail in rows:
        print(f"  {status:8}{name}: {detail}")
    states = [r[1] for r in rows]
    print("Result of these checks:", "FAIL" if "FAIL" in states else "PENDING" if "PENDING" in states else "PASS")
    if Path(sheet).exists():
        print(f"spot check sheet {sheet}: SHA-256 {sha256(sheet)}")
    print("\nColumns the reader refuses in the tables it uses (names only)")
    for table, columns in refused_columns(database).items():
        print(f"  {table}: {', '.join(columns) or 'none'}")


if __name__ == "__main__":
    main(*sys.argv[1:])
