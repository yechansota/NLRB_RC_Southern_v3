"""Outcomes of invented campaigns."""
import sqlite3

import numpy as np
import pandas as pd
import pytest

from src import stage2_outcomes as so
from src.campaigns import build
from src.panel_predictors import qidx
from tests.test_campaigns import NAMES, cases

WON, LOST, GONE = "Certific. of Representative", "Certification of Results", "Withdrawal Non-adjusted"


def closed(*rows):
    """Rows (case number, closing date, reason, election)."""
    return so.classified(pd.DataFrame([(*r, False)[:4] for r in rows], columns=["case_number", "date_closed", "reason_closed", "election"]))


@pytest.mark.parametrize("text, expected", [
    (WON, "certified"), ("CERTIFICATION OF REPRESENTATIVE", "certified"), ("Voluntary Recognition", "certified"), (LOST, "lost"), (GONE, "withdrawn_dismissed"),
    ("Dismissal Adjusted", "withdrawn_dismissed"), ("Bargaining Order Issued", "certified"), ("Certification", None), ("", None),
    ("Withdrawal after Certification of Results", None)])
def test_reason_class(text, expected):
    assert so.reason_class(text) == expected
    assert so.reason_class(text, {"Certification": "lost"}) == ("lost" if text == "Certification" else expected)


def test_unknown_reasons_stop_the_script_without_cases_or_counts():
    rows = [("10-RC-1", "2016-01-05", "Transferred"), ("10-RC-2", "2016-01-05", "Transferred"), ("10-RC-3", "2016-01-05", WON), ("10-RC-4", None, None)]
    with pytest.raises(SystemExit) as e:
        closed(*rows)
    assert str(e.value).endswith(": Transferred")
    assert closed(*rows[2:]).result.fillna("-").tolist() == ["certified", "-"]
    for bad in [("a", None, WON), ("a", "01/05/2016", WON)]:
        with pytest.raises(SystemExit, match="closing date"):
            closed(bad)


def test_closing_fields_are_refused_before_registration(tmp_path, monkeypatch):
    path = tmp_path / "x.db"
    con = sqlite3.connect(path)
    con.executescript("create table filing(case_number, date_closed, reason_closed, status); create table election(case_number, date);"
                      f"insert into filing values ('a', '2016-01-05', '{GONE}', 'Closed'), ('b', '', '', 'Open'), ('c', '', '', 'Open');"
                      "insert into election values ('a', '2016-01-04')")
    con.close()
    with pytest.raises(SystemExit, match="sealed"):
        so.closings(path, ["a", "b"])
    monkeypatch.setattr(so, "registered", lambda: True)
    found = so.closings(path, ["a", "b"])
    assert found.case_number.tolist() == ["a", "b"] and found.election.tolist() == [True, False] and found.result[0] == "withdrawn_dismissed"


def one(*petitions, rule="any_case"):
    """Outcome of one campaign from rows (day of filing, day of closing or None, reason)."""
    day = lambda d: (pd.Timestamp("2016-01-01") + pd.Timedelta(days=d)).date().isoformat()
    p = pd.DataFrame([("c", f"n{i}", day(f)) for i, (f, *_) in enumerate(petitions)], columns=["campaign", "case_number", "date_filed"])
    c = closed(*((f"n{i}", None if e is None else day(e), r, True) for i, (_, e, r) in enumerate(petitions)))
    return so.outcomes(p[::-1], c, rule).loc["c"]


@pytest.mark.parametrize("petitions, expected", [
    ([(0, 60, LOST), (100, None, None)], ("open", "open_with_closed_petition")), ([(0, 60, WON), (100, None, None)], ("certified",)),
    ([(0, 60, LOST), (300, 350, WON)], ("lost",)), ([(0, 60, GONE), (10, 70, LOST)], ("lost",)),
    ([(0, 60, GONE)], ("withdrawn_dismissed", "withdrawn_after_election")), ([(0, 365, WON)], ("certified",)), ([(0, 366, WON)], ("open",)),
    ([(0, 60, GONE), (180, 365, WON)], ("certified",)), ([(0, 60, LOST), (181, 200, WON)], ("lost",)), ([(0, None, None)], ("open",))])
def test_outcomes(petitions, expected):
    """The examples of the coding manual, section 3.4, and the edges of 180 and 365 days."""
    got = one(*petitions)
    flags = [k for k in ("open_with_closed_petition", "withdrawn_after_election") if got[k]]
    assert (got.outcome, *flags) == expected


def test_outcomes_of_the_sensitivity_analyses():
    rows = [(0, 60, LOST), (300, 350, WON)]
    assert one(*rows, rule="all_petitions_to_day_365").outcome == "certified"
    assert one((0, 60, LOST), (10, 70, WON), rule="first_petition").outcome == "lost" and one((0, 60, LOST), (10, 70, WON)).outcome == "certified"


def test_a_petition_without_a_record_is_an_error():
    with pytest.raises(ValueError):
        so.outcomes(pd.DataFrame({"campaign": ["a"], "case_number": ["a"], "date_filed": ["2016-01-01"]}), closed(("b", None, None)))


FIPS, Q = ["13121", "13089"], [int(qidx(y, k)) for y, k in [(2016, 1), (2016, 2), (2016, 3), (2016, 4), (2017, 1), (2017, 2), (2017, 3)]]


def results(rows, ends):
    c = cases(*rows)
    done = closed(*((n, *e) for n, e in zip(c.case_number, ends)))
    got = so.wins_and_losses(c, NAMES, done, FIPS, Q)
    return got["win"].tolist(), got["loss"].tolist()


NONE = [[0] * 7, [0] * 7]


def test_a_win_counts_in_the_four_quarters_after_it():
    # filed on 2016-01-01, certified in the second quarter: known from the third one on, for four quarters
    assert results([(0, {})], [("2016-06-30", WON)]) == ([[0, 0, 1, 1, 1, 1, 0], [0] * 7], NONE)
    assert results([(0, {})], [("2016-07-01", WON)]) == ([[0, 0, 0, 1, 1, 1, 1], [0] * 7], NONE)
    assert results([(0, {})], [("2016-05-01", GONE)]) == (NONE, NONE)
    assert results([(0, {})], [("2017-02-01", WON)]) == (NONE, NONE)                 # after day 365


def test_a_loss_waits_for_the_last_case_and_can_become_a_win():
    # the second petition is filed in the second quarter; until then the first loss stands
    late = [(0, {}), (100, {})]
    assert results(late, [("2016-03-01", LOST), ("2016-08-01", LOST)]) == (NONE, [[0, 1, 0, 1, 1, 1, 1], [0] * 7])
    assert results(late, [("2016-03-01", LOST), ("2016-08-01", WON)]) == ([[0, 0, 0, 1, 1, 1, 1], [0] * 7], [[0, 1, 0, 0, 0, 0, 0], [0] * 7])
    # of two wins the first one sets the day
    assert results(late, [("2016-05-01", WON), ("2016-08-01", WON)]) == ([[0, 0, 1, 1, 1, 1, 0], [0] * 7], NONE)
    assert results(late, [("2016-03-01", LOST), ("2016-08-01", GONE)]) == (NONE, [[0, 1, 0, 1, 1, 1, 1], [0] * 7])


def test_counties_and_petitions_after_180_days():
    assert results([(0, {"county_fips": "13089"})], [("2016-02-01", LOST)]) == (NONE, [[0] * 7, [0, 1, 1, 1, 1, 0, 0]])
    assert results([(0, {"county_fips": None})], [("2016-02-01", LOST)]) == (NONE, NONE)
    assert results([(0, {}), (190, {})], [("2016-02-01", LOST), ("2016-08-01", WON)]) == (NONE, [[0, 1, 1, 1, 1, 0, 0], [0] * 7])


def cut(question, a, b):
    return frozenset([(question, frozenset((f"10-RC-{100000 + a}", f"10-RC-{100000 + b}")))])


@pytest.mark.parametrize("rows, links, expected", [
    ([(0, {}), (10, {})], cut("same_campaign", 0, 1), (2, 1)),                       # rule 3 still joins the clusters
    ([(0, {}), (10, {})], cut("same_cluster", 0, 1), (1, 1)),                        # one campaign is one cluster
    ([(0, {}), (10, {}), (20, {})], cut("same_campaign", 0, 1), (2, 1)), ([(0, {}), (10, {}), (20, {})], cut("same_campaign", 0, 2), (1, 1)),
    ([(0, {}), (60, {"unit_city": "Beta", "county_fips": "13089"})], cut("same_cluster", 0, 1), (2, 2)),
    ([(0, {}), (60, {"unit_city": "Beta", "county_fips": "13089"})], cut("same_campaign", 0, 1), (2, 1)),
    ([(0, {"facility_city": "Fort Stewart"}), (50, {"employer": "Delta LLC", "unit_city": "Beta", "facility_city": "Fort Stewart"})], cut("same_cluster", 0, 1), (2, 2))])
def test_rejected_links(rows, links, expected):
    table, pairs = build(cases(*rows), NAMES, cut=links)
    assert (table.campaign.nunique(), table.cluster.nunique()) == expected
