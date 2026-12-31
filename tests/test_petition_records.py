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
    con.execute("create table sought_unit (case_number, unit_sought, created_at)")
    con.execute("create table voting_unit (case_number, description)")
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


def test_the_unit_sought_is_read_and_the_voting_unit_is_not(db):
    """A23: a voting unit in the database shows that an election was held."""
    con = sqlite3.connect(db)
    con.executemany("insert into sought_unit values (?,?,?)", [
        ("10-RC-1", "All  drivers\nand helpers", "x"), ("10-RC-1", "All drivers and helpers", "y"), ("10-RC-1", "Office clerks", "z"),
        ("10-RM-2", None, "x"), ("10-RC-3", "Sealed year", "x")])
    con.execute("insert into voting_unit values ('10-RC-1', 'x')")
    con.commit()
    con.close()
    assert pr.units_sought(db, ["10-RC-1", "10-RM-2", "10-RC-9"]) == {"10-RC-1": "All drivers and helpers | Office clerks", "10-RM-2": ""}
    assert len(pr.units_sought(db, [f"10-RC-{i}" for i in range(1200)])) == 2 and pr.units_sought(db, []) == {}
    for query in ("select description from voting_unit", "select count(*) from voting_unit", "select created_at from sought_unit"):
        with pytest.raises(sqlite3.DatabaseError):
            pr.connect(db).execute(query).fetchall()


def test_national_cases_have_no_number_and_no_place(db):
    cases = pr.national_cases(db)
    assert list(cases.columns) == ["case_type", "date_filed", "no_state"] and len(cases) == 6 and not cases.no_state.any()


def employer(street="", city="", state="", zip="", block=None, name="Acme Foods"):
    return {"participant": name, "type": "Employer", "subtype": "Employer", "address": block, "address_1": street, "address_2": None,
            "city": city, "state": state, "zip": zip}


PLANT, OFFICE = employer("10 Mill Rd", "Macon", "GA", "31201"), employer("1 Main St", "Chicago", "IL", "60601")
NOWHERE, NO_CITY = employer(), employer(state="GA")
TWICE = employer(block="Macon, GA\n31201", name="Acme Foods\nAcme Foods")      # the page had an empty line (V3-24)


@pytest.mark.parametrize("rows, place", [
    ([PLANT], ("Macon", "GA")), ([NOWHERE, PLANT], ("Macon", "GA")), ([NO_CITY, PLANT], ("Macon", "GA")),
    ([OFFICE, PLANT], ("", "")), ([PLANT, OFFICE], ("", "")),                    # a head office in another state: no guess
    ([PLANT, employer("2 Elm St", "Rome", "GA")], ("", "GA")),                   # one state, two cities
    ([PLANT, employer("2 Elm St", "MACON", "GA")], ("Macon", "GA")), ([TWICE], ("Macon", "GA")), ([TWICE, PLANT], ("Macon", "GA")),
    ([NOWHERE], ("", "")), ([], ("", ""))])
def test_the_place_that_all_employer_records_share(rows, place):
    """A21 (c), on invented records."""
    assert pr.common_place(rows) == place


def test_an_empty_place_is_not_equal_to_another_empty_one():
    """A21 (c): without city and state the first record with a street is taken, not the first one without a place."""
    assert pr.facility([NOWHERE, PLANT], "", "")[:3] == ("10 Mill Rd", "Macon", "GA")
    assert pr.facility([NOWHERE, PLANT], None, "GA")[:3] == ("10 Mill Rd", "Macon", "GA")
    assert pr.facility([OFFICE, PLANT], "Macon", "GA")[:3] == ("10 Mill Rd", "Macon", "GA")


def test_a_petition_without_a_state(db):
    """A21: first the Location on nlrb.gov, RC and RM only, then the employer records."""
    con = sqlite3.connect(db)
    con.executemany("insert into filing values (?,?,?,?,?,?,?)", [
        (n, n[3:5], None, None, day, "Closed", "x") for n, day in [
            ("10-RC-6", "2017-01-01"), ("10-RC-7", "2017-01-01"), ("10-RC-8", "2017-01-01"), ("10-RC-9", "2024-01-01"),
            ("10-RC-10", "2017-01-01"), ("10-RD-11", "2017-01-01")]] + [("10-RM-12", "RM", "Rome", "", "2018-01-01", "Closed", "x")])
    con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?,?)", [
        ("10-RC-6", "B", "Employer", "Employer", None, None, None, None, None, None, "1"),
        ("10-RC-6", "B", "Employer", "Employer", "Beta, GA\n30002", None, None, None, None, None, "1"),
        ("10-RC-7", "C", "Employer", "Employer", None, "1 A St", None, "Miami", "FL", "33101", "1"),       # another state
        ("10-RC-8", "U", "Petitioner", "Union", None, "9 Hall", None, "Alpha", "GA", "30001", "1"),       # only the union has an address
        ("10-RC-9", "D", "Employer", "Employer", None, "1 B St", None, "Alpha", "GA", "30001", "1"),       # sealed year
        ("10-RC-10", "E", "Employer", "Employer", None, "1 C St", None, "Chicago", "IL", "60601", "1"),    # head office
        ("10-RD-11", "F", "Employer", "Employer", None, "1 D St", None, "Alpha", "GA", "30001", "1"),
        ("10-RM-12", "G", "Employer", "Employer", None, "1 E St", None, "Atlanta", "GA", "30303", "1")])
    con.commit()
    con.close()
    p = pr.petitions(db).set_index("case_number")
    assert p.state_from.to_dict() == {"10-RC-1": "database", "10-RM-2": "database", "10-RC-6": "employer", "10-RM-12": "employer"}
    assert p.loc["10-RC-6", ["unit_city", "unit_state", "facility_city", "facility_zip"]].tolist() == ["Beta", "GA", "Beta", "30002"]
    assert p.loc["10-RM-12", ["unit_city", "unit_state"]].tolist() == ["Rome", "GA"]                      # the city of the database stays
    assert p.loc["10-RC-1", ["unit_state", "employer_state"]].tolist() == ["GA", ""]                     # its records name IL and GA
    assert pr.without_state(db, 2015, 2023) == ["10-RC-10", "10-RC-6", "10-RC-7", "10-RC-8", "10-RM-12"]
    assert pr.without_state(db, 2024, 2026) == ["10-RC-9"]

    found = {"10-RC-6": ("Rome", "GA"), "10-RC-10": ("Macon", "GA"), "10-RC-8": ("Tampa", "FL"), "10-RD-11": ("Mobile", "AL")}
    p = pr.petitions(db, case_types=("RC", "RM", "RD"), locations=found, everywhere=True).set_index("case_number")
    place = p[["unit_city", "unit_state", "state_from"]].apply(tuple, axis=1)
    assert place["10-RC-6"] == ("Rome", "GA", "nlrb.gov") and place["10-RC-10"] == ("Macon", "GA", "nlrb.gov")
    assert place["10-RC-8"] == ("Tampa", "FL", "nlrb.gov") and place["10-RC-7"] == ("Miami", "FL", "employer")
    assert place["10-RD-11"] == ("Alpha", "GA", "employer")                                              # context only: no page is read
    petition = p[p.case_type != "RD"]
    assert g1.without_a_state(petition) == ("without a state in the database, whole country: 5; state from nlrb.gov 3, from the "
                                            "employer's address 2, from neither 0 (left out); in the five states 3")
    assert "10-RC-8" not in pr.petitions(db, locations=found).case_number.tolist()
    assert g1.without_a_state(pr.petitions(db, everywhere=True)).endswith("address 4, from neither 1 (left out); in the five states 2")


def test_how_often_the_employer_address_is_right():
    """A21 (e): only petitions with a state in the database."""
    rows = [("GA", "Macon", "GA", "Macon"), ("GA", "Macon", "GA", "Rome"), ("GA", "Macon", "GA", ""), ("GA", "Macon", "IL", "Chicago"),
            ("GA", "Macon", "", "")]
    p = pd.DataFrame(rows, columns=["unit_state", "unit_city", "employer_state", "employer_city"]).assign(state_from="database")
    p.loc[len(p)] = ["GA", "Macon", "GA", "Macon", "employer"]
    assert g1.employer_right(p) == ("employer's address: of the 5 petitions with a state in the database it gives a state for 4, the same "
                                    "one for 3; it gives a city as well for 3, the same place for 1")


def test_how_often_the_location_is_right(tmp_path):
    rows = [("check", "RC", "2016-01-01", "match", ""), ("check", "RM", "2023-12-31", "mismatch", "unit_city"),
            ("check", "RC", "2015-01-01", "mismatch", "date_filed, unit_state"), ("check", "RC", "2014-12-31", "mismatch", "unit_state"),
            ("check", "RD", "2016-01-01", "mismatch", "unit_state"), ("test", "RC", "2016-01-01", "match", "")]
    d = pd.DataFrame(rows, columns=["step", "case_type", "date_filed", "result", "note"])
    d.to_csv(tmp_path / "s.csv", index=False)
    assert g1.location_right(tmp_path / "s.csv").endswith("of the 3 petitions among the cases of the spot check it has the same state "
                                                          "for 2, the same city for 2")
    d.assign(result="").to_csv(tmp_path / "s.csv", index=False)
    with pytest.raises(SystemExit, match="not finished"):
        g1.location_right(tmp_path / "s.csv")


def test_cases_of_all_states_only_with_a_state_and_only_up_to_2023(db):
    c = pr.located_cases(db, 2013, 2023, ("RC", "RM", "RD"))
    assert set(c.case_number) == {"10-RC-1", "10-RM-2", "10-RD-4", "12-RC-5"}
    assert list(c.columns) == ["case_number", "case_type", "date_filed", "unit_city", "unit_state"]
    with pytest.raises(ValueError, match="sealed"):
        pr.located_cases(db, 2013, 2024, ("RC",))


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


def test_the_number_of_employees_is_read_and_that_of_voters_is_not(tmp_path):
    """A24: empty, 0 and words are missing. The number of eligible voters shows that an election was held."""
    path = tmp_path / "y.db"
    con = sqlite3.connect(path)
    con.execute("create table filing (case_number, number_of_voters_on_petition_or_charge, number_of_eligible_voters)")
    con.executemany("insert into filing values (?,?,?)", [("1", 25, 9), ("2", "40", 9), ("3", 0, 9), ("4", None, 9), ("5", "", 9), ("6", "about 30", 9)])
    con.commit()
    con.close()
    assert pr.employees(path, ["1", "2", "3", "4", "5", "6", "7"]) == {"1": 25, "2": 40, "3": None, "4": None, "5": None, "6": None}
    assert pr.employees(path, []) == {}
    with pytest.raises(sqlite3.DatabaseError):
        pr.connect(path).execute("select number_of_eligible_voters from filing").fetchall()


def test_charges_are_read_like_petitions(db):
    """A24: the employer is the charged party; without a state its address decides, never the page on nlrb.gov."""
    con = sqlite3.connect(db)
    con.executemany("insert into filing values (?,?,?,?,?,?,?)", [(n, "CA", c, s, "2016-05-01", "Closed", "x") for n, c, s in [
        ("10-CA-1", "Alpha", "GA"), ("10-CA-2", None, None), ("10-CA-3", None, None), ("10-CA-4", "Miami", "FL")]])
    con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?,?)", [
        (n, "A", kind, sub, None, street, None, city, state, "30001", "1") for n, kind, sub, street, city, state in [
            ("10-CA-1", "Charging Party", "Union", "9 Hall", "Alpha", "GA"), ("10-CA-1", "Charged Party / Respondent", "Employer", "1 Mill Rd", "Alpha", "GA"),
            ("10-CA-2", "Charged Party / Respondent", "Employer", "2 Mill Rd", "Beta", "GA"), ("10-CA-3", "Charging Party", "Individual", "3 Elm St", "Beta", "GA"),
            ("10-CA-3", "Employer", "Employer", "4 Elm St", "Beta", "GA")]])     # a role that charges do not have
    con.commit()
    con.close()
    d = pr.petitions(db, case_types=("CA",), locations={"10-CA-2": ("Rome", "GA")}, everywhere=True).set_index("case_number")
    assert d.state_from.to_dict() == {"10-CA-1": "database", "10-CA-2": "employer", "10-CA-3": "none"}
    assert d.loc["10-CA-1", "facility_street"] == "1 Mill Rd" and d.loc["10-CA-2", ["unit_city", "unit_state"]].tolist() == ["Beta", "GA"]
    with pytest.raises(ValueError, match="read apart"):
        pr.petitions(db, case_types=("RC", "CA"))
    with pytest.raises(ValueError, match="sealed"):
        pr.petitions(db, 2015, 2025, ("CA",))
