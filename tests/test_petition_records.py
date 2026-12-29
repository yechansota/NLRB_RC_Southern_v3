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


@pytest.mark.parametrize("text, name", [
    ("Acme Foods\nAcme Foods", "Acme Foods"), ("Acme Foods\r\n  Acme  Foods\nAcme Foods", "Acme Foods"),   # V3-24: an empty line was filled
    ("Jane Doe\nAcme Foods", "Jane Doe Acme Foods"), ("Walla Walla", "Walla Walla"), ("", ""), (None, "")])
def test_a_repeated_line_counts_once(text, name):
    row = {"participant": text, "type": "Petitioner", "subtype": "Union", **dict.fromkeys(["address", "address_1", "address_2", "city", "state", "zip"])}
    assert pr.one_name(text) == name == pr.facility([row], "Alpha", "GA")[4] == pr.petitioner([row], "RC")


def test_sealed_columns_and_years_are_refused(db):
    con = pr.connect(db)
    for column in ("status", "reason_closed"):
        with pytest.raises(sqlite3.DatabaseError):
            con.execute(f"select {column} from filing").fetchall()
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("select phone_number from participant").fetchall()
    with pytest.raises(ValueError):
        pr.petitions(db, last_year=2024)


def test_national_cases_have_no_number_and_no_place(db):
    cases = pr.national_cases(db)
    assert list(cases.columns) == ["case_type", "date_filed", "no_state"] and len(cases) == 6 and not cases.no_state.any()


def test_a_petition_without_a_state_takes_the_place_of_its_employer(db):
    """A18: city and state are empty if the search of nlrb.gov did not list the case."""
    con = sqlite3.connect(db)
    con.executemany("insert into filing values (?,?,?,?,?,?,?)", [
        ("10-RC-6", "RC", None, None, "2017-01-01", "Closed", "x"),     # its second employer record is in Georgia
        ("10-RC-7", "RC", "", "", "2017-01-01", "Closed", "x"),         # employer in another state
        ("10-RC-8", "RC", None, None, "2017-01-01", "Closed", "x"),     # only the union has an address
        ("10-RC-9", "RC", None, None, "2024-01-01", "Closed", "x")])    # sealed year
    con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?,?)", [
        ("10-RC-6", "B", "Employer", "Employer", None, None, None, None, None, None, "1"),
        ("10-RC-6", "B", "Employer", "Employer", "Beta, GA\n30002", None, None, None, None, None, "1"),
        ("10-RC-7", "C", "Employer", "Employer", None, "1 A St", None, "Miami", "FL", "33101", "1"),
        ("10-RC-8", "U", "Petitioner", "Union", None, "9 Hall", None, "Alpha", "GA", "30001", "1"),
        ("10-RC-9", "D", "Employer", "Employer", None, "1 B St", None, "Alpha", "GA", "30001", "1")])
    con.commit()
    con.close()
    p = pr.petitions(db).set_index("case_number")
    assert p.state_from_employer.to_dict() == {"10-RC-1": False, "10-RM-2": False, "10-RC-6": True}
    assert p.loc["10-RC-6", ["unit_city", "unit_state", "facility_city", "facility_zip"]].tolist() == ["Beta", "GA", "Beta", "30002"]
    assert p.loc["10-RC-1", ["unit_city", "unit_state", "employer_state"]].tolist() == ["Alpha", "GA", "IL"]
    assert pr.national_cases(db).no_state.sum() == 4
    assert g1.by_employer(p).endswith("placed by the employer's address: 1")
    assert g1.employer_state_right(p) == "of the other 2 petitions, 1 have a state in that address, the same one in 0"


def test_what_the_counties_rest_on():
    """A18: street addresses, steps, and how well steps 2 to 4 do on exact geocoder matches."""
    done = pd.DataFrame({"facility_street": ["1 A St", "2 A St", "3 A St", ""], "county_method": ["geocoder"] * 3 + ["none"],
                         "county_confidence": ["High", "High", "Medium", "Unclassified"], "county_fips": ["13121", "13089", "13121", None]})
    assert g1.steps(done) == ["with a street address: 3 = 75.0%", "county by step of the rule: geocoder 3 = 75.0%, hud_zip 0 = 0.0%, "
                              "single_county_city 0 = 0.0%, hud_city 0 = 0.0%, none 1 = 25.0%"]
    other = done.assign(county_fips=["13121", "13121", None, None])
    assert g1.same_without_street(done, other).endswith("matches: 2; steps 2 to 4 alone find a county for 2, the same one for 1")
    assert g1.same_without_street(done, other.assign(county_fips=None)).endswith("find a county for 0, the same one for 0")


def test_report_gives_counts_and_verdict_only():
    index = pd.MultiIndex.from_tuples([(2015, "GA"), (2015, "TN"), (2016, "GA")], names=["year", "unit_state"])
    table = pd.DataFrame({"cases": [10, 5, 5], "no_county": [1, 0, 1]}, index=index)
    text = g1.report(table)
    assert "9/10" in text and "18/20 = 90.0%" in text and "(at least 90%): PASS" in text
    assert "(at least 90%): FAIL" in g1.report(table.assign(no_county=[2, 0, 1]))
