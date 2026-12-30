"""Comparison of the drawn cases with invented case pages, without network (A19)."""
import re

import pandas as pd
import pytest

from src import spot_check as sc
from src.g0_nlrb import SHEET
from tests.test_case_pages import ROBOTS, SEALED, page, site    # noqa: F401 (fixture)


def case(**changes):
    row = {"case_number": "10-RC-123456", "case_type": "RC", "date_filed": "2016-02-01", "unit_city": "St. Marys", "unit_state": "GA"}
    return pd.Series(row | changes)


@pytest.mark.parametrize("changes, differ", [
    ({}, {}), ({"date_filed": "2016-02-01T00:00:00"}, {}), ({"unit_city": "SAINT MARYS"}, {}),
    ({"date_filed": "2016-02-02"}, {"date_filed": "2016-02-01"}), ({"unit_city": "Macon"}, {"unit_city": "Saint Marys"}),
    ({"unit_city": "", "unit_state": "AL"}, {"unit_city": "Saint Marys", "unit_state": "GA"}), ({"case_type": "RM"}, {"case_type": "RC"})])
def test_fields_that_differ(changes, differ):
    assert sc.fields(case(**changes), page()) == (differ, "")


def test_a_later_date_on_the_page_shows_no_place():
    differ, problem = sc.fields(case(), page(filed="03/01/2024", place="Macon, GA"))
    assert differ == {"date_filed": "a date in 2024 or later"} and not problem


def test_a_date_that_does_not_exist_is_a_parse_error():
    assert sc.fields(case(), page(filed="13/40/2016")) == ({}, "Date Filed is not a date")


@pytest.fixture
def sheet(tmp_path):
    """Two test cases from Florida and three cases of the study states."""
    rows = [(str(i), "test" if i < 3 else "check", f"10-RC-10000{i}", "RC", f"201{i + 2}-02-01", "Alpha", "FL" if i < 3 else "GA", "", "")
            for i in range(1, 6)]
    pd.DataFrame(rows, columns=SHEET).to_csv(tmp_path / "sheet.csv", index=False)
    return tmp_path / "sheet.csv"


@pytest.fixture
def right(site):                                         # noqa: F811
    """The site with the right page for every case of the sheet."""
    for i in range(1, 6):
        site[0][f"/case/10-RC-10000{i}"] = "", page(f"10-RC-10000{i}", f"02/01/201{i + 2}", f"Alpha, {'FL' if i < 3 else 'GA'}")
    return site


def results(sheet):
    d = pd.read_csv(sheet, dtype=str, keep_default_na=False)
    assert list(d.columns) == SHEET
    return list(zip(d.result, d.note))


def test_all_cases_match(right, sheet, capsys):
    sc.main(sheet)
    text = capsys.readouterr().out
    assert "cases filed 2013 to 2017" in text and results(sheet) == [("match", "")] * 5
    assert "test cases from other states: 2; match 2, mismatch 0, fetch error 0, parse error 0, not asked for 0" in text
    assert "cases of the five states: 3; match 3, mismatch 0" in text
    # every page is asked for once, the test cases first, and nothing sealed is printed or kept
    assert [p[-1] for p in right[1]] == ["t", "1", "2", "t", "3", "4", "5"]
    assert not any(word in text + sheet.read_text(encoding="utf-8") for word in (*SEALED, "Macon", "Atlanta"))
    right[1].clear()
    sc.main(sheet)                                        # a finished sheet asks for nothing and prints the same
    assert not right[1] and capsys.readouterr().out == text


def test_a_mismatch_is_named_by_its_field_and_shown_by_the_second_command(right, sheet, capsys):
    right[0]["/case/10-RC-100004"] = "", page("10-RC-100004", "02/01/2016", "Rome, GA")
    sc.main(sheet)
    text = capsys.readouterr().out
    assert results(sheet)[3] == ("mismatch", "unit_city") and "  row 4: mismatch, unit_city" in text
    assert "match 2, mismatch 1" in text and "Rome" not in text + sheet.read_text(encoding="utf-8") and "10-RC" not in text
    right[1].clear()
    sc.main(sheet, "4")
    assert capsys.readouterr().out == "row 4, unit_city: database Alpha, nlrb.gov Rome\n" and len(right[1]) == 2
    with pytest.raises(SystemExit, match="no mismatch; nothing was read"):
        sc.main(sheet, "3")
    assert len(right[1]) == 2


@pytest.mark.parametrize("answer, result, note", [
    (("", page("10-RC-100002", "02/01/2014", "Rome, FL")), "mismatch", "unit_city"),
    (("", page("10-RC-100002", "02/01/2014", None)), "parse error", "Location is missing")])
def test_without_five_right_test_cases_no_other_page_is_read(right, sheet, answer, result, note, capsys):
    right[0]["/case/10-RC-100002"] = answer
    sc.main(sheet)
    assert results(sheet) == [("match", ""), (result, note), *[("", "")] * 3]
    assert not any(f"/case/10-RC-10000{i}" in right[1] for i in (3, 4, 5))
    assert "cases of the five states: 3; match 0, mismatch 0, fetch error 0, parse error 0, not asked for 3" in capsys.readouterr().out


def test_a_parse_error_stops_the_run(right, sheet, capsys):
    right[0]["/case/10-RC-100003"] = "", page("10-RC-100003", "02/01/2015", "Alpha, GA", more="<b>Location: </b>Rome, GA")
    sc.main(sheet)
    assert results(sheet)[2:] == [("parse error", "Location stands there 2 times"), ("", ""), ("", "")]
    assert "row 3: parse error, Location stands there 2 times" in capsys.readouterr().out
    right[0]["/case/10-RC-100003"] = "", page("10-RC-100003", "02/01/2015", "Alpha, GA")      # after the script was corrected
    sc.main(sheet)
    assert results(sheet) == [("match", "")] * 5


def test_a_page_that_does_not_come_is_asked_for_again_later(right, sheet):
    """The run ends with an error, so src/look.py stores nothing and the same row of the access log can be used again."""
    page_4 = right[0].pop("/case/10-RC-100004")
    with pytest.raises(SystemExit, match=r"pages that did not come: 1 \(HTTP status 403\); the other results are kept"):
        sc.main(sheet)
    assert results(sheet)[2:] == [("match", ""), ("fetch error", "HTTP status 403"), ("match", "")]
    right[1].clear()
    right[0]["/case/10-RC-100004"] = page_4
    sc.main(sheet)
    assert results(sheet) == [("match", "")] * 5 and right[1] == ["/robots.txt", "/case/10-RC-100004"]


CAN, CANNOT = "a script can read case pages", "a script cannot read case pages"


@pytest.mark.parametrize("robots, answer, result, lines", [
    (ROBOTS, ("", page(sc.TEST_PAGE, "02/01/2024", "Dayton, OH")), CAN, [
        "robots.txt: allows case pages, at least 3 seconds", "page: it came; blocks of lines: 2, only the first is read",
        "Case Number: found\n", "Date Filed: found\n", "Location: found\n"]),
    (ROBOTS + "Crawl-delay: 10\n", ("", page(sc.TEST_PAGE, "02/01/2024", "Dayton, OH")), CAN, ["at least 10 seconds"]),
    (ROBOTS, ("HTTP status 403", ""), CANNOT, ["allows case pages", "page: HTTP status 403\nResult"]),
    (ROBOTS, ("", page(sc.TEST_PAGE, None, "Ohio")), "the page came, but Date Filed is missing; src/case_pages.py has to be corrected",
     ["page: it came", "Case Number: found\n", "Date Filed: is missing\n", "Location: has another form\n"]),
    (ROBOTS, ("", page("10-RC-123456", "02/01/2024", "Dayton, OH")), "the page came, but Case Number is that of another case; src/case_pages.py has "
     "to be corrected", ["Case Number: found\n"]),
    (ROBOTS, ("", "<html>Welcome</html>"), "the page came, but Case Number is missing; src/case_pages.py has to be corrected",
     ["blocks of lines: 0", "Case Number: is missing\n", "Date Filed: is missing\n", "Location: is missing\n"]),
    ("User-agent: *\nDisallow: /case/", None, CANNOT, ["robots.txt: it does not allow case pages\nResult"])])
def test_access(site, capsys, robots, answer, result, lines):     # noqa: F811
    """A23: one page is asked for (again only if it did not come), no value of it is printed, and a refusal is a result, not an error.
    V3-31: a page that came but cannot be read is told apart from a refusal, with the state of each line."""
    site[0].update({"/robots.txt": ("", robots)} | ({f"/case/{sc.TEST_PAGE}": answer} if answer else {}))
    sc.main("access")
    text = capsys.readouterr().out
    assert text.endswith(f"Result: {result}\n") and all(line in text for line in lines)
    assert re.match(r"Access test of nlrb.gov, 20\d\d-\d\d-\d\d \d\d:\d\d UTC, with the page of one case, 09-RM-348668 \(Ohio\)", text)
    assert set(site[1]) - {"/robots.txt"} == ({f"/case/{sc.TEST_PAGE}"} if answer else set())
    assert not any(word in text for word in (*SEALED, "Dayton", "OH\n", "02/01/2024", "10-RC", "Macon"))


def test_another_sheet_and_sealed_years_are_refused(right, sheet, monkeypatch):
    d = pd.read_csv(sheet, dtype=str, keep_default_na=False)
    d.assign(date_filed="2024-01-02").to_csv(sheet, index=False)
    monkeypatch.setattr(sc, "registered", lambda: False)
    with pytest.raises(SystemExit, match="not compared before registration"):
        sc.main(sheet)
    d.drop(columns="note").to_csv(sheet, index=False)
    with pytest.raises(SystemExit, match="not a sheet"):
        sc.main(sheet)
    assert right[1] == []
