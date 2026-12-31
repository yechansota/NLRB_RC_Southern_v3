"""G0 checks of the NLRB snapshot, on an invented database."""
import hashlib, itertools, sqlite3, zipfile

import pandas as pd
import pytest

from src import g0_nlrb as g0
from src.petition_records import case_index, refused_columns

STATES = ["AL", "GA", "NC", "SC", "TN"]


SPOT = {"cases": 15, "seed": 1, "filed": [2013, 2023], "case_types": ["RC", "RM", "RD"], "test_first": {"cases": 5}}


def make(path, extra=()):
    """40 RC, 5 RM and 5 RD cases of 2013-2025, 12 cases of Florida from 2016 and one from 2026, the excluded test record."""
    kinds = ["RC"] * 40 + ["RM"] * 5 + ["RD"] * 5
    rows = [(f"10-{t}-{100000 + i}", t, "Alpha", STATES[i % 5], f"{2013 + i % 13}-03-{i % 28 + 1:02d}", "Closed", "Dismissed")
            for i, t in enumerate(kinds)]
    rows += [("12-RC-200000", "RC", "Miami", "FL", "2026-12-28", "Open", None),
             ("10-RC-305694", "RC", "Atlanta", "GA", "2022-10-22", "Closed", "x"), *extra]
    rows += [(f"12-RC-2001{i:02d}", "RC", "Tampa", "FL", "2016-05-02", "Closed", "Dismissed") for i in range(12)]
    con = sqlite3.connect(path)
    con.execute("create table filing (case_number, case_type, name, city, state, date_filed, status, reason_closed, "
                "number_of_voters_on_petition_or_charge)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, "
                "city, state, zip, phone_number)")
    con.execute("create table sought_unit (case_number, unit_sought)")
    con.execute("create table allegation (case_number, allegation)")
    con.executemany("insert into filing (case_number, case_type, city, state, date_filed, status, reason_closed) values (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


@pytest.fixture
def snap(tmp_path):
    """Database, zip file, sheet path and matching settings."""
    db, zipped = make(tmp_path / "nlrb.db"), tmp_path / "nlrb.db.zip"
    with zipfile.ZipFile(zipped, "w") as z:
        z.write(db, "nlrb.db")
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    config = {"nlrb": {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": digest(zipped),
                       "snapshot_db_sha256": digest(db)},
              "known_counts": {"rc_rm_2013_2025": 45, "rc_2015_2025": sum(i % 13 >= 2 for i in range(40))},
              "feasibility": {"spot_check": SPOT,
                              "source_completeness": {"published_national_petitions": {2022: 4, 2027: 1}, "max_difference": 0.02}}}
    return db, zipped, tmp_path / "sheet.csv", config


def status(rows):
    return {name: s for name, s, _ in rows}


def test_everything_passes_but_the_empty_sheet(snap):
    s = status(g0.run(*snap))
    assert [n for n, x in s.items() if x == "PENDING"] == ["Comparison with nlrb.gov"]
    assert "FAIL" not in s.values()


@pytest.mark.parametrize("key, value", [("snapshot_date", "2026-12-25"), ("snapshot_date", None), ("snapshot_sha256", "0"),
                                        ("snapshot_db_sha256", "0"), ("snapshot_date", "2027-03-01")])
def test_wrong_snapshot_fails(snap, key, value):
    snap[3]["nlrb"][key] = value
    assert "FAIL" in list(status(g0.run(*snap)).values())[:3]


@pytest.mark.parametrize("row, name", [
    (("10-RC-100000", "RC", "Alpha", "GA", "2016-01-01", "", ""), "Case numbers unique after the exclusion"),
    (("10-RM-300000", "RC", "Alpha", "GA", "2016-01-01", "", ""), "Case number has the form of its case type"),
    (("10-RC-300000", "RC", "Alpha", "GA", "01/02/2016", "", ""), "Filing dates readable"),
    (("10-RC-300000", "RC", "Alpha", "GA", None, "", ""), "Filing dates readable"),
    (("10-RC-300000", "RC", "Alpha", "GA", "2016-01-01", "", ""), "Total reconciles: RC, 2015-2025")])
def test_each_fault_is_found(tmp_path, snap, row, name):
    cases, _ = case_index(make(tmp_path / "bad.db", [row]), g0.CASE_TYPES)
    assert not {n: ok for n, ok, _ in g0.case_checks(cases, snap[3]["known_counts"])}[name]


def national(start="2023-10-02", weeks=60, per_week=40, petitions=4, skip=()):
    """Cases of all states: `per_week` a week, `petitions` of them RC, RM or RD, none in the weeks named in `skip`."""
    rows = [(["RC", "RM", "RD"][i % 3] if i < petitions else "CA", day)
            for monday in pd.date_range(start, periods=weeks, freq="W-MON") if str(monday.date()) not in skip
            for i, day in zip(range(per_week), itertools.cycle(pd.date_range(monday, periods=5).strftime("%Y-%m-%d")))]
    return pd.DataFrame(rows, columns=["case_type", "date_filed"]).assign(no_state=False)


def check(cases, published, until="2024-12-08"):
    known = {"published_national_petitions": published, "max_difference": 0.02}
    return [(status, detail) for _, status, detail in g0.completeness(cases, known, until)]


def test_national_petitions_by_fiscal_year(monkeypatch):
    """A18: 2023-10-02 to 2024-09-29 are 52 weeks with 4 petitions each; 2024-09-30 is still in fiscal year 2024."""
    monkeypatch.setattr(g0, "FIRST", "2023-10-02")
    cases = national()
    n = int(((cases.case_type != "CA") & (cases.date_filed <= "2024-09-30")).sum())
    assert n == 52 * 4 + 1
    assert check(cases, {2024: n})[0] == ("PASS", f"{n}, published {n}, difference +0.0%")
    assert check(cases, {2024: 213})[0][0] == "PASS" and check(cases, {2024: 214})[0] == ("FAIL", "209, published 214, difference -2.3%")
    assert check(cases, {2024: 200})[0][0] == "FAIL" and check(cases, {2026: 5})[0] == ("FAIL", "0, published 5, difference -100.0%")


def test_petitions_without_a_state_are_counted():
    """A21: two numbers for the whole country, RC and RM only, from 2015 on."""
    cases = national(start="2023-09-25")            # Monday RC, Tuesday RM, Wednesday RD, Thursday RC, other types on all days
    cases["no_state"] = cases.date_filed.between("2023-10-02", "2023-10-06") | cases.date_filed.isin(["2024-01-08", "2024-01-10"])
    cases.loc[len(cases)] = ["RC", "2014-12-31", True]
    row = next(r for r in g0.completeness(cases, {"published_national_petitions": {}}, "2024-12-08") if "without a state" in r[0])
    assert row == ("RC and RM petitions without a state in the database, whole country", "SEE", "2015-2023: 3, 2024-2025: 1")


def test_weeks_with_few_cases_are_listed(monkeypatch):
    monkeypatch.setattr(g0, "FIRST", "2023-10-02")
    lost = ["2023-12-25", "2024-05-20", "2024-05-27"]
    assert check(national(), {})[-1] == ("SEE", "0 of 60")
    assert check(national(skip=lost), {})[-1] == ("SEE", "3 of 60, weeks from " + ", ".join(lost))
    few = pd.concat([national(skip=lost), national(lost[0], 1, 19), national(lost[1], 1, 20)])
    assert check(few, {})[-1] == ("SEE", "2 of 60, weeks from 2023-12-25, 2024-05-27")
    # the cases end on 2024-11-22; the week from 2024-11-25 is judged once it ended 14 days before the snapshot
    assert check(national(), {}, "2024-12-14")[-1][1] == "0 of 60"
    assert check(national(), {}, "2024-12-15")[-1][1] == "1 of 61, weeks from 2024-11-25"


def test_registration_file_has_the_published_numbers_and_readable_keys():
    config = g0.yaml.safe_load((g0.ROOT / "config" / "prereg.yaml").read_text(encoding="utf-8"))
    known = config["feasibility"]["source_completeness"]
    assert list(known["published_national_petitions"]) == [2022, 2023, 2024, 2025, 2026] and known["max_difference"] == 0.02

    def keys(x):
        return [k for k in x] + [i for v in x.values() for i in keys(v)] if isinstance(x, dict) else [i for v in x for i in keys(v)] if isinstance(x, list) else []

    assert [k for k in keys(config) if not isinstance(k, str)] == [2022, 2023, 2024, 2025, 2026]   # V3-25


def test_sheet_for_the_comparison_with_nlrb_gov(snap):
    db, _, sheet, _ = snap
    check = lambda number=1: g0.spot_check(db, sheet, SPOT, number)
    assert check() == ("PENDING", "sheet with 15 cases and 5 test cases written; run src/spot_check.py, then this script again")
    d = pd.read_csv(sheet, dtype=str, keep_default_na=False)
    assert list(d.columns) == g0.SHEET and d.date_filed.max() < "2024"           # no sealed year, no outcome column
    assert d.step.tolist() == ["test"] * 5 + ["check"] * 15 and d.row.tolist() == [str(i) for i in range(1, 21)]
    assert set(d.unit_state[:5]) == {"FL"} and set(d.unit_state[5:]) <= set(STATES)
    assert check() == ("PENDING", "0 of 15 cases match nlrb.gov, 0 of 5 test cases")
    d.assign(result="match").to_csv(sheet, index=False)
    assert check() == ("PASS", "15 of 15 cases match nlrb.gov, 5 of 5 test cases")
    d.assign(result=["match"] * 19 + ["mismatch"]).to_csv(sheet, index=False)
    assert check() == ("FAIL", "14 of 15 cases match nlrb.gov, 5 of 5 test cases")
    d.assign(result=["match"] * 19 + ["parse error"]).to_csv(sheet, index=False)
    assert check()[0] == "PENDING"
    for changed in (d.iloc[1:], d.assign(unit_city="Beta"), d.drop(columns="note")):
        changed.to_csv(sheet, index=False)
        assert check() == ("FAIL", "the cases in the sheet are not the drawn ones")


def test_a_second_draw_holds_other_cases(snap):
    """A19: after a correction the corrected cases would pass by construction."""
    first, second = (g0.draw(snap[0], SPOT, number) for number in (1, 2))
    assert len(first) == len(second) == 20 and not set(first.case_number) & set(second.case_number)
    assert first.equals(g0.draw(snap[0], SPOT))


def test_a_case_without_a_state_is_not_drawn(tmp_path):
    extra = [(f"10-RC-3000{i}", "RC", None, state, "2016-01-01", "", "") for i, state in enumerate([None, ""] * 25, 10)]
    every = SPOT | {"cases": 500}
    assert g0.draw(make(tmp_path / "x.db", extra), every).equals(g0.draw(make(tmp_path / "y.db"), every))


def test_repeated_case_does_not_stop_the_report(tmp_path):
    db = make(tmp_path / "bad.db", [("10-RC-100000", "RC", "Alpha", "GA", "2016-01-01", "", "")])
    assert g0.spot_check(db, tmp_path / "s.csv", SPOT) == ("FAIL", "no draw: duplicate case numbers")


def test_index_has_no_place_and_refused_columns_are_named(snap):
    cases, latest = case_index(snap[0], g0.CASE_TYPES)
    assert list(cases.columns) == ["case_number", "case_type", "date_filed"] and latest == "2026-12-28"
    assert refused_columns(snap[0]) == {"filing": ["reason_closed", "status"], "participant": ["phone_number"], "sought_unit": [],
                                        "allegation": []}


def test_output_has_totals_only(snap, capsys, monkeypatch, tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "prereg.yaml").write_text(g0.yaml.safe_dump(snap[3]))
    monkeypatch.setattr(g0, "ROOT", tmp_path)
    g0.main(*map(str, snap[:3]))
    text = capsys.readouterr().out
    assert "Result of these checks: PENDING" in text
    for word in ["Alpha", "Tampa", "10-RC-", "12-RC-", "Dismissed", "Closed", *STATES]:
        assert word not in text
