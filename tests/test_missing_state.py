"""City and state of petitions without a state, from invented case pages and without network (A21)."""
import sqlite3

import pandas as pd
import pytest

from src import missing_state as ms
from src import sealed
from src.look import sha256
from tests.test_case_pages import SEALED, page, site    # noqa: F401 (fixture)

EARLY, LATE = ["10-RC-600001", "10-RC-600003", "12-RM-600002"], ["10-RC-600004", "10-RC-600005"]


@pytest.fixture
def raw(tmp_path, monkeypatch):
    """data/raw with a database: five petitions and an RD case without a state, and one petition with a state."""
    (tmp_path / "nlrb").mkdir()
    con = sqlite3.connect(tmp_path / "nlrb" / "nlrb.db")
    con.execute("create table filing (case_number, case_type, name, city, state, date_filed, status, reason_closed)")
    con.executemany("insert into filing values (?,?,'Acme',?,?,?,'Closed','x')", [
        ("10-RC-600001", "RC", None, None, "2016-02-01"), ("12-RM-600002", "RM", "", "", "2018-02-01"), ("10-RC-600003", "RC", None, None, "2022-02-21"),
        ("10-RC-600004", "RC", None, None, "2024-05-01"), ("10-RC-600005", "RC", None, "", "2026-02-01"),
        ("10-RD-600006", "RD", None, None, "2016-03-01"), ("10-RC-600007", "RC", "Macon", "GA", "2016-04-01")])
    con.commit()
    con.close()
    nlrb = {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": "x",
            "snapshot_db_sha256": sha256(tmp_path / "nlrb" / "nlrb.db"), "location_sha256": None}
    monkeypatch.setattr(ms, "pinned", lambda: nlrb)
    monkeypatch.setattr(ms, "registered", lambda: False)
    return tmp_path


@pytest.fixture
def pages(site):                                        # noqa: F811
    """The site: the first petition is in Georgia, the second in Florida, the third has no page, the later ones are in the south."""
    site[0].update({"/case/10-RC-600001": ("", page("10-RC-600001", "02/01/2016", "Saint Marys, GA 31558")),
                    "/case/12-RM-600002": ("", page("12-RM-600002", "02/01/2018", "Tampa, FL")),
                    "/case/10-RC-600003": ("HTTP status 404", ""),
                    "/case/10-RC-600004": ("", page("10-RC-600004", "05/01/2024", "Rome, GA")),
                    "/case/10-RC-600005": ("", page("10-RC-600005", "02/01/2026", None))})
    return site


def main(raw, period="until_2023"):
    ms.main(str(raw / "nlrb" / "nlrb.db"), period)


def stored(raw, **more):
    return ms.stored(raw / "nlrb" / "nlrb.db", **more)


def test_only_number_and_location_are_kept(raw, pages, capsys):
    main(raw)
    text, file = capsys.readouterr().out, raw / "nlrb" / "location_until_2023.csv"
    assert file.read_text(encoding="utf-8") == 'case_number,location\n10-RC-600001,"Saint Marys, GA"\n10-RC-600003,\n12-RM-600002,"Tampa, FL"\n'
    assert "whole country, filed 2013-2023: 3\n  Location on nlrb.gov: 2, without one: 1\n" in text and sha256(file) in text
    assert sorted(p.name for p in file.parent.iterdir()) == ["location_until_2023.csv", "nlrb.db"]
    assert not any(word in text + file.read_text(encoding="utf-8") for word in (*SEALED, "Atlanta", "Macon", "/2016"))
    assert not any(word in text for word in ("Marys", "Tampa", "GA", "10-RC"))
    # no page of a later petition, of an RD case or of a petition with a state was asked for; the missing page twice
    assert pages[1] == ["/robots.txt", *[f"/case/{n}" for n in (*EARLY, "10-RC-600003")]]
    with pytest.raises(SystemExit, match="is finished and is not changed"):
        main(raw)


def test_the_file_is_accepted_only_if_it_is_the_pinned_one(raw, pages, capsys):
    with pytest.raises(SystemExit, match="run src/missing_state.py first"):
        stored(raw)
    assert stored(raw, nlrb={"snapshot_date": None}) == ({}, [])     # a development copy
    main(raw)
    capsys.readouterr()
    with pytest.raises(SystemExit, match="location_sha256"):
        stored(raw)
    digest = sha256(raw / "nlrb" / "location_until_2023.csv")
    ms.pinned()["location_sha256"] = digest
    places, lines = stored(raw)
    assert places == {"10-RC-600001": ("Saint Marys", "GA"), "12-RM-600002": ("Tampa", "FL")}
    assert lines == [f"Location file {(raw / 'nlrb' / 'location_until_2023.csv').as_posix()}: SHA-256 {digest}"]


def test_no_file_is_needed_if_every_petition_up_to_2023_has_a_state(raw):
    con = sqlite3.connect(raw / "nlrb" / "nlrb.db")
    con.execute("update filing set state = 'GA' where date_filed < '2024' and case_type <> 'RD'")
    con.commit()
    con.close()
    assert stored(raw) == ({}, [])


def test_pages_that_do_not_come_are_asked_for_again_later(raw, pages, capsys):
    answer = pages[0].pop("/case/12-RM-600002")
    with pytest.raises(SystemExit, match=r"pages that did not come: 1 \(HTTP status 403\); the others are kept"):
        main(raw)
    assert sorted(p.name for p in (raw / "nlrb").iterdir()) == ["nlrb.db", "unfinished_location_until_2023.csv"]
    pages[1].clear()
    pages[0]["/case/12-RM-600002"] = answer
    main(raw)
    assert pages[1] == ["/robots.txt", "/case/12-RM-600002"] and "without one: 1" in capsys.readouterr().out
    assert sorted(p.name for p in (raw / "nlrb").iterdir()) == ["location_until_2023.csv", "nlrb.db"]


@pytest.mark.parametrize("change, message", [
    ({"/case/10-RC-600001": ("", page("10-RC-600001", place=None)), "/case/12-RM-600002": ("", page("12-RM-600002", place="Region 12"))},
     "no page shows a Location, so the label may have changed"),
    ({"/case/10-RC-600001": ("", page("10-RC-600099"))}, "a page cannot be read: Case Number is that of another case"),
    ({"/case/10-RC-600001": ("", page("10-RC-600001", more="<b>Location: </b>Rome, GA"))}, "a page cannot be read: Location stands there 2 times")])
def test_a_page_of_another_form_stops_the_script(raw, pages, change, message):
    pages[0].update(change)
    with pytest.raises(SystemExit, match=message) as stop:
        main(raw)
    assert "Rome" not in str(stop.value) and not (raw / "nlrb" / "location_until_2023.csv").exists()


def test_later_petitions_wait_for_registration_and_are_sealed(raw, pages, monkeypatch, capsys):
    with pytest.raises(SystemExit, match="refused: the places of 2024 and later are sealed until registration"):
        main(raw, "from_2024")
    assert not pages[1] and ms.folder(raw) == raw / "nlrb" / "sealed" and ms.added_answers(raw) is None
    monkeypatch.setattr(ms, "registered", lambda: True)
    main(raw, "from_2024")
    text, file = capsys.readouterr().out, raw / "nlrb" / "sealed" / "location_from_2024.csv.b64"
    assert "filed 2024-2026: 2\n  Location on nlrb.gov: 1, without one: 1" in text and sha256(file) in text
    assert sealed.read(file) == 'case_number,location\n10-RC-600004,"Rome, GA"\n10-RC-600005,\n' and b"Rome" not in file.read_bytes()
    assert [p for p in pages[1] if p.startswith("/case/")] == [f"/case/{n}" for n in LATE]
    # from now on sealed output goes to a second folder, and only scripts with sealed output get these places
    assert ms.folder(raw) == raw / "nlrb" / "sealed" / "after_registration"
    monkeypatch.setattr(ms, "without_state", lambda *a: [])
    assert stored(raw) == ({}, []) and stored(raw, with_sealed=True)[0] == {"10-RC-600004": ("Rome", "GA")}


@pytest.mark.parametrize("key, value", [("snapshot_db_sha256", "0"), ("snapshot_date", "2026-12-25"), ("snapshot_date", None)])
def test_another_database_is_refused(raw, pages, key, value):
    ms.pinned()[key] = value
    with pytest.raises(SystemExit, match="refused"):
        main(raw)
    assert not pages[1]


def test_the_second_build_counts_the_cases_that_changed(raw):
    d = pd.DataFrame({"case_number": ["a", "b", "c"], "case_type": "RC", "date_filed": ["2016-01-01", "2024-01-01", "2025-01-01"], "county": ["1", "2", "3"]})
    links = pd.DataFrame({"case_a": ["a"], "case_b": ["b"], "rule": [1]})
    first = [*ms.write(raw, "t.csv.b64", d), *ms.write(raw, "l.csv.b64", links)]
    assert len(first) == 2 and all("sealed file" in line for line in first)
    ms.save(raw / "nlrb" / "sealed" / "location_from_2024.csv.b64", {"b": "Rome, GA"})
    more = pd.DataFrame({"case_number": ["d"], "case_type": "RC", "date_filed": ["2024-02-01"], "county": ["4"]})
    second = [*ms.write(raw, "t.csv.b64", pd.concat([d.assign(county=["9", "8", "3"]), more])), *ms.write(raw, "l.csv.b64", links.assign(rule=2))]
    assert len(second) == 3 and "after_registration/t.csv.b64" in second[0]
    assert second[1] == "  against the first build: 3 cases with another row or in one build only, of these filed up to 2023 1"
    assert sealed.read(raw / "nlrb" / "sealed" / "t.csv.b64").endswith("c,RC,2025-01-01,3\n")
