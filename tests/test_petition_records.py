"""Reader for petition addresses, on an invented database: sealed columns and sealed years cannot be read."""
import sqlite3

import pandas as pd
import pytest

from src import g1_county_coding as g1
from src import petition_records as pr


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "x.db"
    con = sqlite3.connect(path)
    con.execute("create table filing (case_number, case_type, city, state, date_filed, status, reason_closed)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, "
                "city, state, zip, phone_number)")
    con.executemany("insert into filing values (?,?,?,?,?,?,?)", [
        ("10-RC-1", "RC", "Alpha", "GA", "2016-05-01", "Closed", "x"),
        ("10-RM-2", "RM", "Beta", "GA", "2023-12-31", "Closed", "x"),
        ("10-RC-3", "RC", "Alpha", "GA", "2024-01-01", "Open", "x"),
        ("10-RC-305694", "RC", "Atlanta", "GA", "2022-10-22", "Closed", "x"),
        ("10-RD-4", "RD", "Alpha", "GA", "2016-05-01", "Closed", "x"),
        ("12-RC-5", "RC", "Miami", "FL", "2016-05-01", "Closed", "x")])
    con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?,?)", [
        ("10-RC-1", "A", "Employer", "Employer", None, "1 Head St", None, "Omega", "IL", "60000", "1"),
        ("10-RC-1", "A", "Employer", "Employer", "Demo Foods Inc 22 Mill Rd\nAlpha, GA\n30001-1234", None, None, None,
         None, None, "1"),
        ("10-RC-1", "U", "Petitioner", "Union", None, "9 Hall", None, "Alpha", "GA", "30009", "1")])
    con.commit()
    con.close()
    return path


def test_scope_years_and_best_address(db):
    p = pr.petitions(db).set_index("case_number")
    assert sorted(p.index) == ["10-RC-1", "10-RM-2"]
    assert p.loc["10-RC-1", ["facility_street", "facility_city", "facility_state", "facility_zip"]].tolist() == [
        "22 Mill Rd", "Alpha", "GA", "30001"]
    assert p.loc["10-RM-2", "facility_street"] == ""


def test_sealed_columns_and_years_are_refused(db):
    con = pr.connect(db)
    for column in ("status", "reason_closed"):
        with pytest.raises(sqlite3.DatabaseError):
            con.execute(f"select {column} from filing").fetchall()
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("select phone_number from participant").fetchall()
    with pytest.raises(ValueError):
        pr.petitions(db, last_year=2024)


def test_report_gives_counts_and_verdict_only():
    index = pd.MultiIndex.from_tuples([(2015, "GA"), (2015, "TN"), (2016, "GA")], names=["year", "unit_state"])
    table = pd.DataFrame({"cases": [10, 5, 5], "no_county": [1, 0, 1]}, index=index)
    text = g1.report(table)
    assert "9/10" in text and "18/20 = 90.0%" in text and "(at least 90%): PASS" in text
    assert "(at least 90%): FAIL" in g1.report(table.assign(no_county=[2, 0, 1]))
