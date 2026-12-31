"""Pairs of petitions for the second coder, on invented petitions and answers, without network (A19)."""
import random, sqlite3
from pathlib import Path

import pandas as pd
import pytest

from src import campaigns
from src import census_geocoder as cg
from src import missing_state as ms
from src import pair_check as pc
from src.look import sha256

REPO = Path(__file__).resolve().parents[1]
NAMES = campaigns.load_names()


def case(number, day, employer, city="Macon", state="GA", county="13021", union="Teamsters Local 1", street="", zip="", kind="RC", start="2016-01-01"):
    filed = (pd.Timestamp(start) + pd.Timedelta(days=day)).strftime("%Y-%m-%d")
    return {"case_number": f"10-{kind}-{number:06d}", "case_type": kind, "date_filed": filed, "unit_city": city, "unit_state": state,
            "state_from": "database", "county_fips": county, "employer": employer, "petitioner": union, "facility_street": street,
            "facility_city": city, "facility_state": state, "facility_zip": zip}


ROWS = [case(1, 0, "Acme Foods Inc"), case(2, 60, "Acme Foods Inc"), case(3, 290, "ACME FOODS"), case(4, 400, "Acme Foods Inc"),   # 3-4: cut, 110 days apart
        case(5, 0, "Bolt Works", "Rome", county="13115"), case(6, 400, "Bolt Works", "Rome", county="13115"),                      # 366 to 545 days
        case(7, 0, "Carolina Paper Mills", "Aiken", "SC", "45003"), case(8, 90, "Carolina Paper Mill", "Aiken", "SC", "45003"),     # nearly equal
        case(9, 0, "Delta Cleaning", "Tampa Hall", "TN", "47037", street="5 Elm St", zip="37201"),
        case(10, 30, "Echo Staffing", "Tampa Hall", "TN", "47037", street="5 ELM ST", zip="37201"),                                 # same address
        case(11, 40, "Foxtrot Dairy", "Clinton", "TN", "47001", zip="37201"),                                                       # same ZIP code as 10
        case(12, 0, "Golf Linen", "Gadsden", "AL", "01055"), case(13, 200, "Golf Linen", "Attalla", "AL", None),                    # county missing
        case(14, 0, "Hotel Laundry", "Wilson", "NC", "37195"), case(15, 300, "Hotel Laundry", "Durham", "NC", "37063"),             # counties differ
        case(16, 0, "India Pallets", "Dothan", "AL", "01069"), case(17, 100, "India Pallets", "Dothan", "AL", "01069", "Bakers Local 2")]   # another union


def pairs(rows, session=1, later=()):
    c, d = pc.session_pairs(session, pd.DataFrame(rows), pd.DataFrame(later, columns=rows[0]), NAMES)
    number = c.case_number.str[-6:].astype(int)
    return {(int(number[i]), int(number[j])): (rule, stratum) for i, j, rule, stratum in zip(d.i, d.j, d.rule, d.stratum)}, d


def test_the_five_strata():
    found, d = pairs(ROWS)
    assert found == {(1, 2): (1, 0), (2, 3): (2, 0), (3, 4): (0, 3), (5, 6): (0, 4), (7, 8): (0, 1), (9, 10): (0, 2), (10, 11): (0, 2),
                     (12, 13): (0, 5), (14, 15): (0, 5)}
    assert d.in_one_campaign.tolist() == [rule > 0 for rule in d.rule] and d.days_apart.max() == 400


@pytest.mark.parametrize("second, stratum", [
    ({"employer": "Acme Food Inc", "zip": "31201"}, 1), ({"employer": "Bolt Works", "zip": "31201"}, 2),
    ({"employer": "Bolt Works", "zip": "31202"}, None), ({"employer": "Acme Food Inc", "county": "13115"}, None),
    ({"employer": "Acme Food Inc", "union": "Bakers Local 1"}, None), ({"employer": "Acme Food Inc", "kind": "RD"}, None),
    ({"employer": "Acme Foods Inc", "county": "13115", "zip": "31201"}, 5), ({"employer": "Acme Foods Inc", "union": ""}, None)])
def test_a_pair_belongs_to_the_first_stratum_that_fits(second, stratum):
    found, _ = pairs([case(1, 0, "Acme Foods Inc", zip="31201"), case(2, 200, **second)])
    assert found == ({} if stratum is None else {(1, 2): (0, stratum)})


@pytest.mark.parametrize("day, stratum", [(365, None), (366, 4), (545, 4), (546, None)])
def test_limits_in_days(day, stratum):
    found, _ = pairs([case(1, 0, "Bolt Works"), case(2, day, "Bolt Works")])
    assert found == ({(1, 2): (2, 0)} if day == 365 else {} if stratum is None else {(1, 2): (0, stratum)})


def test_a_pair_can_be_joined_by_rule_3_and_belong_to_a_stratum():
    """Rule 3 joins two campaigns to one cluster, so the campaigns stay apart: here two petitions cut by the 365-day end, 70 days apart."""
    found, d = pairs([case(1, 0, "Acme Foods Inc"), case(2, 330, "Acme Foods Inc"), case(3, 400, "Acme Foods Inc")])
    assert found == {(1, 2): (2, 0), (2, 3): (3, 3)} and d.in_one_campaign.tolist() == [True, False] and d.in_one_cluster.all()


def test_only_neighbors_of_a_chain_are_listed():
    """60 stores of one brand in one state have 1,770 pairs within 365 days, but only 59 neighbors. Rule 3 joined them as well."""
    found, _ = pairs([case(i, 5 * i, "Starbucks Corporation", f"Town {i}", county=f"13{i:03d}", union="Workers United") for i in range(60)])
    assert found == {(i, i + 1): (3, 5) for i in range(59)}


def test_every_link_is_judged_in_one_of_the_two_sessions():
    """Session 1 reads petitions up to 2023 only, and still holds exactly the links that the build of all years makes there."""
    draw = random.Random(7)
    rows = [case(i, draw.randrange(2000), draw.choice(["Acme Foods Inc", "Bolt Works", "Starbucks Corporation", "Starbucks", "Delta Services"]),
                 draw.choice(["Macon", "Fort Stewart"]), county=draw.choice(["13021", "13179", None]), start="2021-06-01",
                 union=draw.choice(["Teamsters Local 1", "Teamsters Local 2", "Workers United", ""]), kind=draw.choice(["RC", "RC", "RC", "RM", "RD"]))
            for i in range(200)]
    period = lambda first, last: [r for r in rows if first <= r["date_filed"] < last]
    _, links = campaigns.build(pd.DataFrame(period("2021", "2026")), NAMES)
    links = {(int(a[-6:]), int(b[-6:])): rule for a, b, rule in zip(links.case_a, links.case_b, links.rule)}
    filed = {int(r["case_number"][-6:]): r["date_filed"] for r in rows}
    first, _ = pairs([r for r in period("2021", "2024") if r["case_type"] != "RD"])
    second, _ = pairs(period("2021", "2026"), 2, [r for r in period("2026", "2027") if r["case_type"] != "RD"])
    joined = lambda found: {pair: rule for pair, (rule, _) in found.items() if rule}
    assert joined(first) == {pair: rule for pair, rule in links.items() if filed[pair[1]] < "2024"} and len(joined(first)) > 20
    both = joined(second)
    assert {p: r for p, r in both.items() if filed[p[1]] < "2026"} == {p: r for p, r in links.items() if filed[p[1]] >= "2024"}
    with_2026 = [p for p in second if filed[p[1]] >= "2026"]
    assert any(p in both for p in with_2026) and all(filed[a] < "2026" and filed[b] >= "2024" for a, b in second)


def test_the_draw():
    d = pd.DataFrame({"i": range(130), "j": 0, "rule": [1] * 10 + [3] * 20 + [0] * 100, "stratum": [0] * 10 + [5] * 60 + [1] * 60})
    drawn = pc.draw(d, [30, 20, 20, 15, 15], 20261230)
    assert drawn.pair.tolist() == list(range(1, len(drawn) + 1)) and drawn.equals(pc.draw(d, [30, 20, 20, 15, 15], 20261230))
    assert not drawn.i.is_monotonic_increasing and not drawn.equals(pc.draw(d, [30, 20, 20, 15, 15], 1))
    assert set(range(30)) <= set(drawn.i) and drawn.stratum.value_counts()[[1, 5]].tolist() == [30, 15]        # every joined pair is there
    assert set(zip(drawn.stratum, drawn.N, drawn.n)) == {(0, 0, 0), (1, 60, 30), (5, 60, 15)}
    few = pc.draw(d[d.stratum == 5].iloc[-7:], [30, 20, 20, 15, 15], 20261230)
    assert set(zip(few.stratum, few.N, few.n)) == {(5, 7, 7)}                                                   # used in full


# ------------------------------------------------------------------------------------------------ files and commands
@pytest.fixture
def raw(tmp_path, monkeypatch):
    """data/raw with the public geography files and a pinned database: a chain of petitions 2013-2026 at two employers."""
    folder = tmp_path / "raw"
    (folder / "nlrb").mkdir(parents=True)
    for name in ("geo", "hud"):
        (folder / name).symlink_to(REPO / "data" / "raw" / name, target_is_directory=True)
    con = sqlite3.connect(folder / "nlrb" / "nlrb.db")
    con.execute("create table filing (case_number, case_type, name, city, state, date_filed, status, reason_closed)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, city, state, zip)")
    for n, day, employer in [(1, "2016-01-01", "Demo Foods"), (2, "2016-03-01", "Demo Foods"), (3, "2016-05-01", "Demo Food"), (4, "2023-12-01", "Demo Foods"),
                             (5, "2024-02-01", "Demo Foods"), (6, "2025-12-01", "Other Laundry"), (7, "2026-02-01", "Other Laundry"), (8, "2025-12-15", "Third Linen")]:
        con.execute("insert into filing values (?,?,?,?,?,?,?,?)", (f"10-RC-40000{n}", "RC", "x", "Atlanta", "GA", day, "Closed", "Dismissed"))
        con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?)", [
            (f"10-RC-40000{n}", employer, "Employer", "Employer", None, "1 Mill Rd", None, "Atlanta", "GA", "30303"),
            (f"10-RC-40000{n}", "Teamsters Local 1", "Petitioner", "Union", None, None, None, None, None, None)])
    con.commit()
    con.close()
    pins = {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": "x", "location_sha256": None,
            "snapshot_db_sha256": sha256(folder / "nlrb" / "nlrb.db")}
    for module in (pc, ms):
        monkeypatch.setattr(module, "pinned", lambda: pins)
    monkeypatch.setattr(pc, "registered", lambda: False)
    monkeypatch.setattr(cg, "_batch", lambda rows, v: [[str(r[0]), "a", "Match", "Exact", "M", "0,0", "1", "L", "13", "121", "1", "1"] for r in rows])
    return folder


def main(raw, step, session):
    more = [str(raw / "nlrb" / "nlrb.db"), str(raw / "nlrb" / "sealed" / "geocode_all.csv.b64")] if step == "draw" else []
    pc.main(step, str(session), str(raw), *more)


def read(raw, session):
    sheet, key = pc.files(raw, session)
    return pd.read_csv(sheet, encoding="utf-8-sig", dtype=str, keep_default_na=False), pd.read_csv(key)


def test_session_1(raw, capsys, monkeypatch):
    seen, original = [], pc.petitions
    monkeypatch.setattr(pc, "petitions", lambda *a, **k: seen.append(a[1:3]) or original(*a, **k))
    main(raw, "draw", 1)
    text, (sheet, key) = capsys.readouterr().out, read(raw, 1)
    assert seen == [(2013, 2023)]                                       # no later petition is read
    assert "Session 1: 2 pairs" in text and "joined pairs: rule 1 1, rule 2 0" in text and "1. near_names_same_county_0_365 1 and 1; 2." in text
    assert list(sheet.columns) == ["pair", "a_employer", "a_petitioner", "a_address", "a_filed", "b_employer", "b_petitioner", "b_address",
                                   "b_filed", "same_campaign", "same_cluster", "note"]
    assert set(sheet.a_address) == {"1 Mill Rd, Atlanta, GA 30303"} and set(sheet.b_filed) == {"2016-03-01", "2016-05-01"}
    # the coder's file says nothing about rule, stratum or case number; the key does
    content = pc.files(raw, 1)[0].read_text(encoding="utf-8-sig")
    assert not any(word in content for word in ("rule", "stratum", "10-RC", "weight", "days", "differ")) and list(key.columns) == pc.KEY
    assert set(zip(key.case_a, key.case_b, key.rule, key.stratum, key.N, key.n)) == {
        ("10-RC-400001", "10-RC-400002", 1, 0, 0, 0), ("10-RC-400002", "10-RC-400003", 0, 1, 1, 1)}
    assert all(sha256(p) in text for p in pc.files(raw, 1)) and not any(word in text for word in ("Demo", "Atlanta", "10-RC"))
    with pytest.raises(SystemExit, match="drawn already"):
        main(raw, "draw", 1)


def test_session_2_waits_for_registration_and_the_second_build(raw, capsys, monkeypatch):
    for step in ("draw", "score"):
        with pytest.raises(SystemExit, match="refused: session 2 follows registration"):
            main(raw, step, 2)
    monkeypatch.setattr(pc, "registered", lambda: True)
    with pytest.raises(SystemExit, match="refused: session 2 follows registration"):
        main(raw, "draw", 2)
    ms.save(raw / "nlrb" / "sealed" / "location_from_2024.csv.b64", {})
    main(raw, "draw", 2)
    key = read(raw, 2)[1]
    # 4-5 lies on both sides of the turn of the year 2024; 6-7 holds a petition of 2026; 8 has the address of 6 and 7
    assert {(int(a[-1]), int(b[-1])): (rule, stratum) for a, b, rule, stratum in zip(key.case_a, key.case_b, key.rule, key.stratum)} == {
        (4, 5): (1, 0), (6, 7): (1, 0), (6, 8): (0, 2), (8, 7): (0, 2)}
    assert "Session 2: 4 pairs" in capsys.readouterr().out


@pytest.mark.parametrize("change, message", [
    (lambda d: d, "pairs without yes, no or cannot tell for both questions: 1, 2"),
    (lambda d: d.assign(same_campaign="Yes ", same_cluster="no"), "yes to same_campaign but not to same_cluster: 1, 2"),
    (lambda d: d.iloc[1:], "the pairs in the sheet are not the drawn ones")])
def test_incomplete_answers_stop_the_score(raw, capsys, change, message):
    main(raw, "draw", 1)
    change(read(raw, 1)[0]).to_csv(pc.files(raw, 1)[0], index=False)
    with pytest.raises(SystemExit, match=message):
        main(raw, "score", 1)


def test_the_score_of_a_session(raw, capsys):
    main(raw, "draw", 1)
    read(raw, 1)[0].assign(same_campaign="Yes", same_cluster="yes ").to_csv(pc.files(raw, 1)[0], index=False, encoding="utf-8-sig")
    capsys.readouterr()
    main(raw, "score", 1)
    text = capsys.readouterr().out
    assert "joined by rules 1 and 2, same_campaign: yes 100.0% [2.5%, 100.0%]; yes 1, no 0, cannot tell 0" in text
    assert "joined by rules 3 and 4, same_cluster: yes no answers; yes 0, no 0, cannot tell 0" in text
    assert "other pairs, same_campaign: weighted yes 100.0% [2.5%, 100.0%]; answers 1, effective number 1.0, cannot tell 0" in text
    assert "session 1, stratum 1: N 1, judged 1, yes 1, no 0, cannot tell 0, share of yes 100.0%" in text
    assert "kappa of same_campaign: 0.00 [0.00, 0.00]" in text and "other pairs above 10% yes" in text and "strata 3 and 4" not in text
    assert "10-RC" not in text and "Demo" not in text and all(sha256(p) in text for p in pc.files(raw, 1))


def test_campaigns_without_the_rejected_links(raw, capsys, monkeypatch):
    from src import campaigns as cp, sealed, without_links as wl
    for module in (cp, wl):
        monkeypatch.setattr(module, "pinned", pc.pinned)
    arguments = [str(raw), str(raw / "nlrb" / "nlrb.db"), str(raw / "nlrb" / "sealed" / "geocode_all.csv.b64")]
    with pytest.raises(SystemExit, match="refused: session 2"):
        wl.main(*arguments)
    main(raw, "draw", 1)
    monkeypatch.setattr(pc, "registered", lambda: True)
    monkeypatch.setattr(wl, "registered", lambda: True)
    ms.save(raw / "nlrb" / "sealed" / "location_from_2024.csv.b64", {})
    main(raw, "draw", 2)
    for session, no in ((1, {("1", "2"): "same_campaign"}), (2, {("6", "7"): "same_campaign", ("4", "5"): "same_cluster"})):
        sheet, key = read(raw, session)
        sheet[["same_campaign", "same_cluster"]] = "cannot tell"
        for i, (a, b) in enumerate(zip(key.case_a, key.case_b)):
            question = no.get(tuple(sorted((a[-1], b[-1]))))
            if question:
                sheet.loc[sheet.pair.astype(int) == key.pair[i], question] = "no"
        sheet.to_csv(pc.files(raw, session)[0], index=False, encoding="utf-8-sig")
    capsys.readouterr()
    cp.main(*arguments)
    folder = raw / "nlrb" / "sealed" / "after_registration"
    before = {p.name: sha256(p) for p in folder.iterdir()}
    capsys.readouterr()
    wl.main(*arguments)
    text = capsys.readouterr().out
    assert "rejected: same_campaign 2, same_cluster 1" in text and "10-RC" not in text and "Atlanta" not in text
    # 1 and 2 are two campaigns now; "no" to same_cluster does not cut the campaign of 4 and 5; 7 is of 2026 and leaves the campaign of 6
    count = lambda line: [int(n) for n in __import__("re").findall(r"campaigns (\d+)", line)][0]
    all_links, fewer = (next(count(l) for l in text.splitlines() if l.startswith(start)) for start in ("  with all links", "  without the rejected"))
    assert fewer == all_links + 1
    table = {n: sealed.read(folder / f"campaign_petitions_2026{n}.csv.b64") for n in ("", "_without_links")}
    assert table[""] != table["_without_links"] and "10-RC-400006" in table[""] and "10-RC-400006" not in table["_without_links"]
    assert all(sha256(folder / n) == h for n, h in before.items()) and len(list(folder.iterdir())) == len(before) + 4


@pytest.mark.parametrize("arguments, message", [(("read", "1"), "usage"), (("draw", "3"), "usage")])
def test_other_commands_are_refused(raw, arguments, message):
    with pytest.raises(SystemExit, match=message):
        pc.main(*arguments, str(raw))


def test_another_database_or_an_open_answer_file_is_refused(raw):
    with pytest.raises(SystemExit, match="sealed values"):
        pc.main("draw", "1", str(raw), str(raw / "nlrb" / "nlrb.db"), str(raw / "nlrb" / "a.csv"))
    pc.pinned()["snapshot_db_sha256"] = "0"
    with pytest.raises(SystemExit, match="refused: the database"):
        main(raw, "draw", 1)


@pytest.mark.parametrize("changes, text", [
    ({}, "1 Mill Rd, Macon, GA 31201"), ({"facility_street": ""}, "Macon, GA 31201"),
    ({"unit_city": "Rome"}, "1 Mill Rd, Macon, GA 31201; place of the case: Rome, GA"),
    ({"facility_street": "", "facility_city": "", "facility_state": "", "facility_zip": ""}, "place of the case: Macon, GA"),
    ({"facility_street": "", "facility_city": "", "facility_state": "", "facility_zip": "", "unit_city": ""}, "place of the case: city not known, GA")])
def test_the_address_that_the_coder_sees(changes, text):
    row = {**case(1, 0, "Acme", zip="31201", street="1 Mill Rd"), **changes}
    assert pc.address(pd.Series(row)) == text


# ------------------------------------------------------------------------------------------------ shares and intervals
@pytest.mark.parametrize("yes, n, low, high", [(108, 120, 0.8318, 0.9473), (0, 65, 0, 0.0552), (65, 65, 0.9448, 1), (1, 1, 0.0250, 1), (5, 15, 0.1182, 0.6162)])
def test_exact_intervals(yes, n, low, high):
    """Reference values: scipy.stats.beta."""
    assert pc.exact(yes / n, n) == pytest.approx((low, high), abs=5e-5)


def test_the_weighted_share():
    """One chain fills stratum 5: 5 of 15 yes there stand for 300 pairs. Reference: the formula of Korn and Graubard with scipy."""
    share, effective, answers = pc.weighted([(60, 30, 6, 24), (25, 20, 1, 19), (20, 20, 4, 16), (18, 15, 1, 14), (300, 15, 5, 10)])
    assert (round(share, 3), round(effective, 1), answers) == (0.280, 24.8, 100)
    assert pc.exact(share, effective) == pytest.approx((0.1201, 0.4950), abs=5e-5)
    # nobody says yes: the variance is 0, and (sum of weights)^2 / (sum of squared weights) takes its place
    share, effective, answers = pc.weighted([(60, 30, 0, 30), (25, 20, 0, 20), (20, 20, 0, 20), (18, 15, 0, 15), (300, 15, 0, 15)])
    assert share == 0 and effective == pytest.approx(28.89, abs=0.005) and pc.exact(share, effective)[1] == pytest.approx(0.1199, abs=5e-5)
    # equal weights in one stratum give the plain share; a pair without an answer does not count
    assert pc.weighted([(40, 40, 10, 30)]) == (0.25, pytest.approx(39.0), 40) and pc.weighted([(40, 40, 0, 0)]) == (None, 0.0, 0)
    # few answers: the degrees of freedom matter, pairs with `cannot tell` stay in the sample, and a single pair adds to the variance
    assert pc.weighted([(95, 30, 5, 2), (1, 1, 1, 0)]) == (pytest.approx(0.7266, abs=5e-5), pytest.approx(6.6808, abs=5e-4), 8)
    assert [round(pc.t_squared(df) ** 0.5, 4) for df in (1, 5, 95)] == [12.7062, 2.5706, 1.9853]


def answers(joined=(), others=()):
    """Answered pairs: `joined` as (rule, answer, number), `others` as (stratum, N, answer, number)."""
    rows = [{"session": 1, "rule": rule, "stratum": 0, "N": 0, "n": 0, "a": a} for rule, a, k in joined for _ in range(k)]
    size = {s: sum(k for t, _, _, k in others if t == s) for s, *_ in others}
    rows += [{"session": 1, "rule": 0, "stratum": s, "N": N, "n": size[s], "a": a} for s, N, a, k in others for _ in range(k)]
    d = pd.DataFrame(rows)
    return d.assign(same_campaign=d.a, same_cluster=d.a, in_one_campaign=d.rule.isin([1, 2]), in_one_cluster=d.rule > 0)


SETTINGS = pc.plan()


@pytest.mark.parametrize("joined, others, rules", [
    ([(1, "yes", 9), (2, "no", 1)], [(1, 10, "no", 10)], []),                                                  # 90% and 0%: none
    ([(1, "yes", 8), (2, "no", 1), (2, "cannot tell", 5)], [(1, 10, "no", 10)], ["below 90%"]),                # 8 of 9
    ([(1, "yes", 9), (3, "no", 1), (4, "yes", 8)], [(1, 10, "no", 10)], ["below 90%"]),                        # rules 3 and 4: 8 of 9
    ([(1, "yes", 9)], [(1, 10, "yes", 1), (1, 10, "no", 9)], []),                                              # 10% is not above 10%
    ([(1, "yes", 9)], [(1, 10, "yes", 2), (1, 10, "no", 8), (4, 10, "no", 10)], []),                           # 20% of one of two strata
    ([(1, "yes", 9)], [(1, 90, "yes", 2), (1, 90, "no", 8), (4, 10, "no", 10)], ["above 10%"]),                # the same answers, other weights
    ([(1, "yes", 9)], [(1, 10, "yes", 2), (1, 10, "no", 8), (4, 90, "yes", 2), (4, 90, "no", 8)], ["above 10%", "strata 3 and 4"])])
def test_action_rules(joined, others, rules):
    lines, called = pc.report("Session 1", answers(joined, others), SETTINGS)
    assert len(called) == len(rules) and all(any(rule in c for c in called) for rule in rules)


def test_kappa_of_joined_pairs_only_says_nothing():
    """Why shares take its place: the rules say yes to every pair, so kappa is 0 or cannot be computed (A19)."""
    text = lambda d: pc.kappa_text(d, "same_campaign", "in_one_campaign", 99, 1)
    assert text(answers([(1, "yes", 30)])) == "not estimable" and text(answers([(1, "yes", 27), (1, "no", 3)])) == "0.00 [0.00, 0.00]"
    assert text(answers([(1, "cannot tell", 3)])) == "not estimable"
    mixed = text(answers([(1, "yes", 27), (1, "no", 3)], [(1, 60, "yes", 3), (1, 60, "no", 27)]))
    assert mixed.startswith("0.80 [") and pc.kappa(pd.Series([1, 1, 0, 0]), pd.Series([1, 0, 0, 0])) == pytest.approx(0.5)
