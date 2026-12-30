"""Campaign rules on invented cases, and the script on an invented database without network."""
import re, sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from src import campaigns as cp
from src import census_geocoder as cg
from src import missing_state as ms
from src import petition_records as pr
from src import sealed
from src.look import sha256

REPO = Path(__file__).resolve().parents[1]
NAMES = cp.load_names()


def cases(*rows):
    """Rows of (day, changes); every case is an RC petition of Acme Foods in Alpha, GA, unless changed."""
    out = []
    for i, (day, changes) in enumerate(rows):
        c = {"case_number": f"10-RC-{100000 + i}", "case_type": "RC", "unit_city": "Alpha", "unit_state": "GA", "state_from": "database",
             "county_fips": "13121", "employer": "Acme Foods, Inc.", "petitioner": "Bakers Local 1",
             "facility_street": "1 Mill Rd", "facility_city": "Alpha",
             "date_filed": (date(2016, 1, 1) + timedelta(days=day)).isoformat()}
        out.append(c | changes)
    return pd.DataFrame(out)


def units(*rows):
    """(episodes, campaigns, clusters) after the rules; checks the G0 conditions on the way."""
    table, _ = cp.build(cases(*rows), NAMES)
    assert not any(cp.mapping_errors(table).values())
    return table.episode.nunique(), table.campaign.nunique(), table.cluster.nunique()


OTHER = {"employer": "Delta Maintenance LLC", "unit_city": "Beta"}
SBUX = {"employer": "Starbucks Corporation", "petitioner": "Workers United"}


@pytest.mark.parametrize("rows, expected", [
    # rule 1: name after cleaning, city, petitioner, 180 days from the previous case. The first number counts the units of
    # v2.3, in which RD cases join and no limit runs from the first case
    ([(0, {}), (180, {"employer": "ACME FOODS LLC"})], (1, 1, 1)),
    ([(0, {}), (170, {}), (340, {})], (1, 1, 1)),
    ([(0, {}), (170, {}), (340, {}), (510, {})], (1, 2, 2)),
    ([(0, {}), (10, {"case_type": "RD"})], (1, 1, 1)),
    ([(0, {"petitioner": ""}), (10, {"petitioner": ""})], (1, 1, 1)),
    ([(0, {"employer": ""}), (10, {"employer": ""})], (2, 2, 2)),
    # rule 2: at most 365 days, same county, petitions only
    ([(0, {}), (181, {})], (2, 1, 1)),
    ([(0, {}), (365, {})], (2, 1, 1)),
    ([(0, {}), (366, {})], (2, 2, 2)),
    ([(0, {}), (200, {"unit_city": "Beta"})], (2, 1, 1)),
    ([(0, {}), (200, {"county_fips": "13089"})], (2, 2, 2)),
    ([(0, {"county_fips": None}), (200, {"county_fips": None})], (2, 2, 2)),
    ([(0, {}), (200, {"petitioner": "Bakers Local 2"})], (2, 2, 2)),
    ([(0, {}), (200, {"case_type": "RD"})], (2, 2, 2)),
    # rules 2 to 4 compare national unions, rule 1 the name as filed (A17)
    ([(0, {"petitioner": "Teamsters Local 1"}), (10, {"petitioner": "International Brotherhood of Teamsters, Local 2"})], (2, 1, 1)),
    ([(0, {"petitioner": "Teamsters Local 1"}), (10, {"petitioner": "I.B.E.W. Local 1"})], (2, 2, 2)),
    ([(0, {"petitioner": "Teamsters Local 1", "county_fips": None}), (10, {"petitioner": "Teamsters Local 2"})], (2, 2, 1)),
    # rule 3: same brand, union and state within 90 days
    ([(0, {}), (90, {"unit_city": "Beta", "county_fips": "13089"})], (2, 2, 1)),
    ([(0, {}), (91, {"unit_city": "Beta", "county_fips": "13089"})], (2, 2, 2)),
    ([(0, SBUX), (60, SBUX | {"unit_city": "Beta", "employer": "Starbucks Coffee Company",
                              "petitioner": "Workers United, SEIU"})], (2, 2, 1)),
    ([(0, SBUX), (60, SBUX | {"unit_state": "AL", "county_fips": "01073"})], (2, 2, 2)),
    # rule 4: different employers, one installation, one union, 180 days
    ([(0, {"facility_city": "Fort Stewart"}), (180, OTHER | {"facility_street": "Bldg 9, Ft. Stewart"})], (2, 2, 1)),
    ([(0, {"facility_city": "Fort Stewart"}), (181, OTHER | {"facility_city": "Fort Stewart"})], (2, 2, 2)),
    ([(0, {"facility_city": "Fort Moore"}), (50, OTHER | {"unit_city": "Fort Benning"})], (2, 2, 1)),
    ([(0, {"facility_city": "Fort Moore"}), (50, OTHER | {"facility_city": "Fort Gordon"})], (2, 2, 2)),
    ([(0, {"facility_city": "Fort Stewart"}), (50, OTHER | {"facility_city": "Fort Stewart", "petitioner": "X"})], (2, 2, 2)),
    ([(0, {"facility_street": "9 Fort Benning Road"}), (50, OTHER | {"facility_street": "8 Fort Benning Rd"})], (2, 2, 2)),
    # same place but no installation
    ([(0, {}), (50, OTHER)], (2, 2, 2)),
])
def test_rules(rows, expected):
    assert units(*rows) == expected


@pytest.mark.parametrize("day", [0, 1, 90, 91, 120, 180, 181, 365])
def test_rule_2_counts_from_day_0(day):
    # A14: one county, two cities
    assert units((0, {}), (day, {"unit_city": "Beta"})) == (2, 1, 1)


def last_digits(column):
    return "".join(column.str[-1])


def test_a_campaign_ends_365_days_after_its_first_petition():
    # A17: the next petition of the series starts a new campaign
    table, pairs = cp.build(cases((0, {}), (300, {"unit_city": "Beta"}), (365, {}), (366, {}), (600, {}), (731, {}), (732, {})), NAMES)
    assert last_digits(table.campaign) == "0003336" and table.series.nunique() == 1
    assert last_digits(table.cluster) == "0000000"       # rule 3 still joins campaigns less than 90 days apart
    both = pairs.merge(table, left_on="case_a", right_on="case_number").merge(table, left_on="case_b", right_on="case_number")
    assert ((both.campaign_x == both.campaign_y) == (both.rule < 3)).all()     # no pair of rules 1 and 2 across campaigns
    assert units((0, {}), (300, {"unit_city": "Beta"}), (600, {"unit_city": "Gamma"})) == (3, 2, 2)
    assert units((0, {}), (366, {"unit_city": "Beta"})) == (2, 2, 2)
    assert units(*[(60 * n, {}) for n in range(18)]) == (1, 3, 1)      # a petition every two months: days 0, 420 and 840


def test_an_rd_case_is_placed_but_joins_nothing():
    # A17; without a county only rule 1 can join. v2.3 has one unit in each example
    there = {"county_fips": None}
    rd = there | {"case_type": "RD"}
    table, pairs = cp.build(cases((0, there), (150, rd), (300, there)), NAMES)
    assert last_digits(table.campaign) == "002" and table.episode.nunique() == 1 and pairs.empty      # same distance: earlier one
    table, _ = cp.build(cases((0, there), (160, rd), (300, there)), NAMES)
    assert last_digits(table.campaign) == "022"
    # the start is the first petition, also if the RD case is older
    table, _ = cp.build(cases((0, {"case_type": "RD", "county_fips": "13089"}), (100, {})), NAMES)
    assert last_digits(table.campaign) == last_digits(table.cluster_start_case) == "11"
    assert set(table.cluster_start) == {"2016-04-10"} and set(table.cluster_start_county) == {"13121"}
    # RD cases alone are a unit of their own
    table, _ = cp.build(cases((0, {"case_type": "RD"}), (100, {"case_type": "RD"}), (300, {})), NAMES)
    assert last_digits(table.campaign) == last_digits(table.cluster) == "002" and table.sets_outcome.tolist() == [False, False, True]


def test_rule_2_does_not_join_rd_cases_other_unions_or_counties():
    for other in ({"case_type": "RD"}, {"petitioner": "Bakers Local 2"}, {"county_fips": "13089"}):
        assert units((0, {}), (120, {"unit_city": "Beta"} | other)) == (2, 2, 2)


def test_names_start_and_order_do_not_depend_on_row_order():
    c = cases((0, {"county_fips": None}), (60, {"unit_city": "Beta"}), (300, {}), (300, {"unit_city": "Gamma"}))
    a, links = cp.build(c, NAMES)
    b, _ = cp.build(c.sample(frac=1, random_state=3), NAMES)
    pd.testing.assert_frame_equal(a, b)
    assert a.cluster.unique().tolist() == ["10-RC-100000"]
    assert a.cluster_start.unique().tolist() == ["2016-01-01"]
    assert a.cluster_start_county.isna().all()       # the first case has no county, and none is borrowed
    assert set(links.rule) <= {1, 2, 3, 4} and not links.names_differ.any()


def test_links_say_when_names_differ_as_written():
    _, links = cp.build(cases((0, {}), (10, {"employer": "ACME FOODS LLC"}), (20, {"employer": "acme  foods llc"})), NAMES)
    assert links.names_differ.tolist() == [True, False] and links.days_apart.tolist() == [10, 10]


def test_shorter_and_longer_limits():
    c = cases((0, {}), (100, {}))
    half = {k: v // 2 for k, v in cp.DAYS.items()}
    assert cp.build(c, NAMES)[0].episode.nunique() == 1 and cp.build(c, NAMES, half)[0].episode.nunique() == 2


def test_which_petitions_set_the_outcome():
    # A16: RC and RM petitions at most 180 days after the first one; an earlier RD case does not start the clock
    c = cases((0, {"case_type": "RD"}), (100, {}), (280, {"unit_city": "Beta"}), (281, {"unit_city": "Gamma"}), (465, {}), (466, {}))
    table, _ = cp.build(c, NAMES)
    assert last_digits(table.campaign) == "111115"
    assert table.sets_outcome.tolist() == [False, True, True, False, False, True]      # day 466 starts a new campaign


def test_every_campaign_with_a_petition_has_one_that_sets_the_outcome():
    table, _ = cp.build(cases((0, {}), (170, {}), (340, {}), (700, {}), (5, OTHER), (9, OTHER | {"case_type": "RD"})), NAMES)
    assert table[table.case_type != "RD"].groupby("campaign").sets_outcome.any().all()


def later(first, second):
    """Table of the first cases, and the petitions among the second ones that belong to its campaigns."""
    c = cases(*first, *second)
    old, new = c.iloc[:len(first)], c.iloc[len(first):]
    table, _ = cp.build(old, NAMES)
    return table, cp.later_petitions(old, new, table, NAMES)


def test_later_petitions_join_campaigns_of_the_study_years_only():
    table, added = later([(0, {}), (10, OTHER | {"county_fips": "13089"})],
                         [(180, {"unit_city": "Beta"}), (300, {}), (365, {}), (366, {}), (20, {"employer": "New Shop"}),
                          (30, {"employer": "New Shop"})])
    # the campaign ends on day 365; the campaign of New Shop starts among the later petitions
    assert added.case_number.tolist() == ["10-RC-100002", "10-RC-100003", "10-RC-100004"]
    assert added.campaign.tolist() == ["10-RC-100000"] * 3 and added.sets_outcome.tolist() == [True, False, False]
    assert len(table) == 2


def test_later_petitions_go_to_the_last_campaign_of_a_series():
    # campaigns start on days 0 and 400; day 766 is outside both
    table, added = later([(0, {}), (300, {}), (400, {})], [(500, {}), (765, {}), (766, {})])
    assert last_digits(table.campaign) == "002"
    assert last_digits(added.case_number) == "34" and last_digits(added.campaign) == "22"
    assert added.sets_outcome.tolist() == [True, False]


def test_a_later_petition_does_not_merge_two_campaigns():
    # the first case has no county, so only a later petition in the same city ties it to the second one
    table, added = later([(0, {"county_fips": None}), (50, {"unit_city": "Beta"})], [(100, {})])
    assert table.campaign.nunique() == 2 and added.campaign.tolist() == ["10-RC-100000"]


def test_no_later_petitions():
    c = cases((0, {}), (10, OTHER))
    table, _ = cp.build(c, NAMES)
    assert cp.later_petitions(c, c.iloc[:0], table, NAMES).empty


def test_limits_match_prereg():
    whole = cp.yaml.safe_load((REPO / "config/prereg.yaml").read_text(encoding="utf-8"))
    p = whole["campaigns"]
    assert cp.OUTCOME_DAYS == whole["stage2"]["outcome_petition_days"] and cp.LATER == p["later_petitions"]["year"]
    assert p["repeat_facility_min_days"] == 0
    assert cp.DAYS == {"base": p["base_episode_days"], "repeat": p["repeat_facility_max_days"], "campaign": p["campaign_max_days"],
                       "multisite": p["multisite_cluster_days"], "installation": p["installation_cluster_days"]}
    assert cp.NEAR_RATIO == p["near_names"]["ratio_min"] and p["near_names"]["use"] == "sensitivity"
    assert p["starts_as_predictors"]["clusters_from"] == "petitions_filed_by_the_last_day_of_the_window"
    for predictor in (whole["stage1"]["own_lag"], whole["bundles"]["diffusion"]["diff_w"], whole["diffusion_hypotheses"]["placebos"]["lead"]):
        assert predictor["starts"] == "campaigns.starts_as_predictors"


def test_mapping_errors_are_found():
    t = pd.DataFrame({"case_number": ["a", "b", "c", "d"], "case_type": ["RD", "RC", "RC", "RD"],
                      "date_filed": ["2016-01-01", "2016-02-01", "2016-03-01", "2016-04-01"],
                      "campaign": ["b", "b", "c", "d"], "cluster": ["b", "b", "b", "d"],
                      "cluster_start": ["2016-02-01"] * 3 + ["2016-04-01"]})
    assert not any(cp.mapping_errors(t).values())
    late = t.assign(date_filed=["2016-01-01", "2016-02-01", "2016-03-01", "2017-02-01"], case_type="RC", campaign="b", cluster="b")
    assert cp.mapping_errors(late)["petitions after the end of their campaign"] == 1
    bad = pd.concat([t.assign(cluster=["b", "x", None, "d"]), t.iloc[:1].assign(cluster_start="2015-01-01"),
                     t.iloc[1:2].assign(case_number="e", date_filed="2018-01-01")])
    assert all(cp.mapping_errors(bad).values())


def test_national_unions():
    union = lambda name: cp.alias(cp.norm_name(name), NAMES["petitioners"], "petitioner")
    for label, written in {
        "SEIU": ["Service Employees International Union, Local 1", "1199SEIU", "Workers United", "Workers United, SEIU"],
        "UFCW": ["United Food & Commercial Workers Int'l Union", "Retail, Wholesale and Department Store Union", "RWDSU-UFCW",
                 "International Chemical Workers Union Council"],
        "CWA": ["Communications Workers of America", "IUE-CWA Local 83", "NABET-CWA", "The NewsGuild",
                "International Union of Electronic, Electrical, Salaried, Machine and Furniture Workers"],
        "IBEW": ["I.B.E.W., Local 613", "International Brotherhood of Electrical Workers"],
        "UE": ["United Electrical, Radio and Machine Workers of America"],
        "Teamsters": ["Teamsters Local 728", "Truck Drivers and Helpers Local 728, International Brotherhood of Teamsters"],
        "USW": ["United Steel, Paper and Forestry, Rubber, Manufacturing, Energy, Allied Industrial and Service Workers "
                "International Union", "United Steelworkers", "United Steel Workers of America"],
        "UAW": ["International Union, UAW", "United Automobile, Aerospace and Agricultural Implement Workers of America"],
        "IAM": ["International Association of Machinists and Aerospace Workers", "IAM District 160"],
        "Iron Workers": ["International Association of Bridge, Structural, Ornamental and Reinforcing Iron Workers"],
        "Boilermakers": ["International Brotherhood of Boilermakers, Iron Ship Builders, Blacksmiths, Forgers and Helpers"],
        "SMART": ["International Association of Sheet Metal, Air, Rail and Transportation Workers", "SMART Local 85"],
        "UA": ["United Association of Journeymen and Apprentices of the Plumbing and Pipe Fitting Industry", "Plumbers Local 72"],
        "BCTGM": ["Bakery, Confectionery, Tobacco Workers and Grain Millers International Union"],
        "ILWU": ["International Longshoremen's and Warehousemen's Union"], "ILA": ["International Longshoremen's Association"],
        "SPFPA": ["International Union, Security, Police and Fire Professionals of America (S.P.F.P.A.)"],
        "UGSOA": ["United Government Security Officers of America, Local 80"],
    }.items():
        assert [union(w) for w in written] == [label] * len(written)
    # no list entry: the name as filed, with the number of the local; people named Smart, Siu or Ila are not unions
    assert union("Bakers Local 1") == "bakers local 1" and union("") == ""
    assert [union(n) for n in ("Ila Smart", "Mary Carpenter", "John Siu")] == ["ila smart", "mary carpenter", "john siu"]
    assert len({e["petitioner"] for e in NAMES["petitioners"]}) == len(NAMES["petitioners"])


@pytest.mark.parametrize("a, b, near", [
    ("Piedmont Foods, Inc.", "Piedmnot Foods", True), ("The Carolina Mills", "Carolina Mills Co.", True),
    ("Delta Waste Services", "Delta Waste Services of Georgia, LLC", True), ("Delta", "Delta Waste Services", False),
    ("Plant 12 Logistics", "Plant 13 Logistics", False), ("Georgia Paper", "Georgia Power", False),
    ("Acme Foods", "Zenith Foods", False),
    ("Southern Tire", "Southern Wire", True),       # a known cost: look-alike names of different firms are joined too
])
def test_nearly_equal_names(a, b, near):
    label = cp.near_names([cp.norm_name(a), cp.norm_name(b), ""])
    assert (label[cp.norm_name(a)] == label[cp.norm_name(b)]) is near and "" not in label
    c = cases((0, {"employer": a}), (100, {"employer": b}))
    assert [cp.build(c, NAMES, near=n)[0].campaign.nunique() for n in (False, True)] == [2, 1 if near else 2]


def test_nearly_equal_names_stay_apart_between_states_and_keep_the_brand():
    c = cases((0, {"employer": "Piedmont Foods"}), (10, {"employer": "Piedmnot Foods", "unit_state": "AL", "county_fips": "01073"}))
    assert cp.build(c, NAMES, near=True)[0].cluster.nunique() == 2
    c = cp.prepared(cases((0, SBUX), (10, {"employer": "Starbucks Corporation of Alpha"}), (20, {"employer": "Alpha Shop"})), NAMES, near=True)
    assert c.k_brand.tolist() == ["starbucks", "starbucks", "alpha shop"]


@pytest.mark.parametrize("near", [False, True])
def test_random_cases(near):
    # RD cases change nothing for petitions, the row order does not matter, and each campaign after the first one of a
    # series starts more than 365 days after the one before
    import random
    draw = random.Random(20261229)
    rows = [(draw.randrange(1500), {"case_type": draw.choice(["RC", "RC", "RM", "RD"]), "unit_city": draw.choice(["Alpha", "Beta"]),
                                    "county_fips": draw.choice(["13121", "13121", "13089", None]),
                                    "employer": draw.choice(["Piedmont Foods", "Piedmnot Foods", "Delta Waste LLC", "Delta Waste of Georgia", ""]),
                                    "petitioner": draw.choice(["Teamsters Local 1", "Teamsters Local 2", "Bakers Local 1", ""]),
                                    "facility_city": draw.choice(["Fort Stewart", "Alpha"])}) for _ in range(150)]
    c = cases(*rows)
    table, pairs = cp.build(c, NAMES, near=near)
    assert not any(cp.mapping_errors(table).values()) and len(table) == 150
    again, _ = cp.build(c.sample(frac=1, random_state=1), NAMES, near=near)
    pd.testing.assert_frame_equal(table, again)
    alone, alone_pairs = cp.build(c[c.case_type != "RD"], NAMES, near=near)
    petition = table[table.case_type != "RD"].reset_index(drop=True)
    pd.testing.assert_frame_equal(petition.drop(columns="episode"), alone.drop(columns="episode"))
    pd.testing.assert_frame_equal(pairs, alone_pairs)
    start = pd.to_datetime(petition.groupby(["series", "campaign"]).date_filed.min().sort_values()).reset_index()
    assert start.groupby("series").date_filed.diff().dropna().dt.days.gt(365).all()
    assert petition.campaign.nunique() > petition.series.nunique() and petition.cluster.nunique() < petition.campaign.nunique()


def contractor(name, at_the_base):
    place = {"facility_street": "Bldg 1, Fort Benning"} if at_the_base else {}
    return {"employer": name, "petitioner": "IUOE Local 9", "county_fips": "13215", "unit_city": "Columbus", "facility_city": "Columbus"} | place


def test_starts_of_a_window_stand_as_on_its_last_day():
    # Beta works outside the base, then Acme at the base; the third petition, Beta at the base, joins the two (rules 2 and 4)
    c = cases((100, contractor("Beta Works", False)), (150, contractor("Acme Dining", True)), (250, contractor("Beta Works", True)))
    spans = cp.start_spans(c, NAMES)
    assert spans.drop(columns="cluster_start_case").values.tolist() == [["2016-04-10", "13215", "2016-04-10", ""],
                                                                       ["2016-05-30", "13215", "2016-05-30", "2016-09-07"]]
    count = lambda *window, **seen: cp.starts_between(spans, *window, **seen).to_dict()
    assert count("2015-07-01", "2016-06-30") == {"13215": 2} and count("2015-10-01", "2016-09-30") == {"13215": 1}
    assert count("2015-09-07", "2016-09-06") == {"13215": 2} and count("2015-09-08", "2016-09-07") == {"13215": 1}
    assert count("2015-07-01", "2016-06-30", seen="2025-12-31") == {"13215": 1}               # clusters of the whole snapshot
    assert count("2016-04-11", "2016-09-30") == {} and count("2015-04-01", "2016-03-31") == {}
    table, _ = cp.build(c, NAMES)
    assert spans.cluster_start_case[spans.gone_on == ""].tolist() == table.cluster_start_case.unique().tolist()


def test_a_later_petition_can_also_make_an_earlier_one_a_start():
    beta = {"unit_city": "Beta", "county_fips": "13089"}
    c = cases((0, {}), (200, {}), (300, beta), (500, beta), (510, {"unit_city": "Beta"}))     # the last one joins the two series
    spans = cp.start_spans(c, NAMES).assign(case=lambda d: d.cluster_start_case.map(c.case_number.tolist().index))
    assert spans[["case", "known_from", "gone_on"]].values.tolist() == [
        [0, "2016-01-01", ""], [2, "2016-10-27", "2017-05-25"], [3, "2017-05-25", ""]]


@pytest.mark.parametrize("near", [False, True])
def test_petitions_filed_after_a_window_do_not_change_its_starts(near):
    import random
    shop, gone = SBUX | {"employer": "Starbucks Corporation"}, 0
    for seed in (3, 5, 6):
        draw = random.Random(seed)
        c = cases(*((day, {"case_type": draw.choice(["RC", "RC", "RM", "RD"])} | draw.choice([
            contractor(f"Contractor {draw.randrange(4)}", draw.random() < .6), shop, shop | {"unit_city": "Beta", "county_fips": "13089"},
            {"employer": f"Plain {draw.randrange(9)} Foods"}])) for day in sorted(draw.randrange(731) for _ in range(70))))
        spans = cp.start_spans(c, NAMES, near=near)
        gone += int((spans.gone_on != "").sum())
        for first, last in (("2015-07-01", "2016-06-30"), ("2016-01-01", "2016-12-31"), ("2016-05-18", "2017-05-17")):
            table = cp.build(c[c.date_filed <= last], NAMES, near=near)[0].query("case_type != 'RD'").drop_duplicates("cluster")
            value = cp.starts_between(spans, first, last)
            assert value.sum() and value.equals(table[table.cluster_start >= first].groupby("cluster_start_county").size())
        assert value.equals(cp.starts_between(cp.start_spans(c[c.date_filed <= last], NAMES, near=near), first, last))
    assert gone


def test_petitioner_follows_v23():
    row = lambda t, s, n: {"type": t, "subtype": s, "participant": n}
    union, involved, listed = row("Petitioner", "Union", "U1"), row("Involved Party", "Union", "U2"), row("Union", "Union", "U3")
    assert pr.petitioner([listed, involved, union], "RC") == "U1"
    assert pr.petitioner([listed, involved], "RM") == "U2"
    assert pr.petitioner([listed], "RM") == "U3" and pr.petitioner([listed], "RD") == ""
    assert pr.petitioner([union, union, row("Petitioner", "Union", "U4")], "RC") == "U1 ; U4"
    assert pr.petitioner([row("Employer", "Employer", "E")], "RC") == ""


@pytest.fixture
def raw(tmp_path, monkeypatch):
    """data/raw with public geography files and a pinned database of four cases, one filed in 2025, and three of 2026. Names
    of the first case are stored twice, as the program behind the database did for a time (V3-24)."""
    folder = tmp_path / "raw"
    (folder / "nlrb").mkdir(parents=True)
    for name in ("geo", "hud"):
        (folder / name).symlink_to(REPO / "data" / "raw" / name, target_is_directory=True)
    db = folder / "nlrb" / "nlrb.db"
    con = sqlite3.connect(db)
    con.execute("create table filing (case_number, case_type, name, city, state, date_filed, status, reason_closed)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, "
                "city, state, zip)")
    for n, kind, day, employer in [("10-RC-400001", "RC", "2013-02-01", "Demo Foods Inc"), ("10-RC-400002", "RC", "2013-05-01", None),
                                   ("10-RD-400003", "RD", "2016-05-01", "Demo Foods Inc"), ("10-RM-400004", "RM", "2025-05-01", "Demo Foods Inc"),
                                   ("10-RC-400005", "RC", "2026-02-01", "Demo Foods Inc"), ("10-RC-400006", "RC", "2026-02-01", "Other Demo LLC"),
                                   ("10-RD-400007", "RD", "2026-02-01", "Demo Foods Inc")]:
        con.execute("insert into filing values (?,?,?,?,?,?,?,?)", (n, kind, "Demo Foods", "Atlanta", "GA", day, "Closed", "Dismissed"))
        twice = lambda name: f"{name}\n{name}" if n == "10-RC-400001" else name
        con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?)", [
            (n, twice(employer), "Employer", "Employer", None, "1 Mill Rd", None, "Atlanta", "GA", "30303"),
            (n, twice("Bakers Local 1"), "Petitioner", "Union", None, None, None, None, None, None)])
    con.commit()
    con.close()
    pins = {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": "x", "snapshot_db_sha256": sha256(db),
            "location_sha256": None}
    for module in (cp, ms):
        monkeypatch.setattr(module, "pinned", lambda: pins)
    monkeypatch.setattr(cg, "_batch", lambda rows, v: [
        [str(r[0]), "a", "Match", "Exact", "M", "0,0", "1", "L", "13", "121", "1", "1"] for r in rows])
    return folder


def run(raw):
    cp.main(str(raw), str(raw / "nlrb" / "nlrb.db"), str(raw / "nlrb" / "sealed" / "geocode_all.csv.b64"))


def test_script_prints_totals_and_seals_the_rest(raw, capsys):
    run(raw)
    text = capsys.readouterr().out
    assert "2013-2025: 4, of these RC + RM 3" in text
    assert "episodes 2, campaigns 2, clusters 2" in text and "Units with RD cases only: campaigns 1, clusters 1" in text
    assert "start = first RC or RM petition: PASS" in text and "tier recorded: PASS" in text
    assert "with a series after 365 days: 0" in text and "joined as well: campaigns 2, clusters 2" in text
    assert "without a listed national union: 3, of these without a petitioner 0" in text
    assert "petitions of 2026: 2 read, 1 belong to a campaign started by 2025-12-31, 0 of these within 180 days" in text
    assert "source of their state: database 4, nlrb.gov 0, employer's address 0" in text
    assert "starts seen day by day (A22): 2, of these gone after a later petition joined two clusters: 0" in text
    for word in ("Atlanta", "GA", "13121", "Demo", "Bakers", "10-R", "Dismissed", "2024", "2016"):
        assert word not in text.replace(str(raw), "")
    folder = raw / "nlrb" / "sealed"
    names = ["campaign_links_2013_2025.csv.b64", "campaign_petitions_2026.csv.b64", "campaigns_2013_2025.csv.b64",
             "cluster_starts_2013_2025.csv.b64", "geocode_all.csv.b64"]
    assert sorted(p.name for p in folder.iterdir()) == names
    assert all(sha256(folder / n) in text for n in names)
    table = sealed.read(folder / "campaigns_2013_2025.csv.b64")
    assert table.count("13121") >= 4 and "Demo" not in table and "Bakers" not in table and "2026" not in table
    assert sealed.read(folder / "cluster_starts_2013_2025.csv.b64").splitlines()[1:] == [
        "10-RC-400001,2013-02-01,13121,2013-02-01,", "10-RM-400004,2025-05-01,13121,2025-05-01,"]
    assert sealed.read(folder / "campaign_petitions_2026.csv.b64").splitlines()[1:] == [
        "10-RC-400005,RC,2026-02-01,database,10-RM-400004,False"]
    run(raw)     # the same files come out again
    assert capsys.readouterr().out == text.replace("asked in this run", "stored before this run")


def test_petitions_without_a_state(raw, capsys):
    """A21: the state comes from the employer, after registration from nlrb.gov; the analysis without such petitions is printed."""
    con = sqlite3.connect(raw / "nlrb" / "nlrb.db")
    con.execute("update filing set state = null where case_number in ('10-RC-400002', '10-RM-400004')")
    con.commit()
    con.close()
    cp.pinned()["snapshot_db_sha256"] = sha256(raw / "nlrb" / "nlrb.db")
    ms.save(raw / "nlrb" / "location_until_2023.csv", {"10-RC-400002": ""})
    cp.pinned()["location_sha256"] = sha256(raw / "nlrb" / "location_until_2023.csv")
    run(raw)
    text, folder = capsys.readouterr().out, raw / "nlrb" / "sealed"
    assert "source of their state: database 2, nlrb.gov 0, employer's address 2" in text and "episodes 2, campaigns 2, clusters 2" in text
    assert "without the cases that have no state in the database: campaigns 1, clusters 1" in text
    ms.save(folder / "location_from_2024.csv.b64", {"10-RM-400004": "Tampa, FL"})       # not in the five states after all
    run(raw)
    text = capsys.readouterr().out
    assert "2013-2025: 3, of these RC + RM 2" in text and "nlrb.gov 0, employer's address 1" in text
    assert text.count("against the first build:") == 2 and "1 cases with another row or in one build only, of these filed up to 2023 0" in text
    assert sorted(p.name for p in (folder / "after_registration").iterdir()) == [
        "campaign_links_2013_2025.csv.b64", "campaign_petitions_2026.csv.b64", "campaigns_2013_2025.csv.b64",
        "cluster_starts_2013_2025.csv.b64"]


def test_script_refuses_another_database(raw, monkeypatch):
    monkeypatch.setattr(cp, "pinned", lambda: {"snapshot_date": None, "snapshot_sha256": None, "snapshot_db_sha256": None})
    with pytest.raises(SystemExit, match="refused"):
        run(raw)


def test_installation_patterns_use_the_cleaned_text():
    for e in NAMES["installations"]:
        assert re.compile(e["pattern"]) and set(e["states"]) <= {"AL", "GA", "NC", "SC", "TN"}
    find = lambda text, state: cp.installation([text], state, NAMES["installations"])
    assert find("Bldg. 4, Ft. Bragg", "NC") == find("FORT LIBERTY", "NC") == "bragg_pope"
    assert find("Fort Jackson Blvd", "SC") == "" and find("Fort Jackson", "GA") == ""
    assert find("NSA Mid-South", "TN") == "mid_south" and find("Moody Street", "GA") == ""


def test_every_site_of_the_official_lists_is_settled():
    # V3-23: each site has an entry that finds it, or a reason why it has none
    sites = pd.read_csv(REPO / "config" / "installation_sites.csv", keep_default_na=False)
    entries = {e["id"]: e for e in NAMES["installations"]}
    assert set(sites.installation_id) - {""} == set(entries) and len(entries) == len(NAMES["installations"])
    assert sites[sites.source == "MIRTA"].state.value_counts().to_dict() == {"AL": 30, "GA": 20, "TN": 15, "NC": 13, "SC": 9}
    assert not sites.duplicated(["state", "site"]).any() and (sites.installation_id + sites.note != "").all()
    for s in sites.itertuples():
        airport = s.note.startswith("civil airport name")
        assert cp.installation([s.site], s.state, NAMES["installations"]) == ("" if airport else s.installation_id), s.site
        assert s.installation_id == "" or s.state in entries[s.installation_id]["states"]


@pytest.mark.parametrize("text, state, expected", [
    ("Joint Base Lindsey Graham", "SC", "charleston"), ("JB Charleston", "SC", "charleston"),
    ("Dobbins Air Reserve Base", "GA", "dobbins"), ("Dobbins", "GA", ""),
    ("Birmingham ANGB", "AL", "birmingham_angb"), ("Birmingham Airport", "AL", ""),
    ("Berry Field Air National Guard Base", "TN", "nashville_angb"), ("Nashville International Airport", "TN", ""),
    ("Gillem Enclave", "GA", "gillem"), ("Fort Gillem Logistics Center", "GA", ""),
    ("Kings Bay", "GA", "kings_bay"), ("100 Kings Bay Road", "GA", ""), ("Kings Bay Shopping Center", "GA", ""),
    ("Holston AAP", "TN", "holston"), ("Holston Valley Medical Center", "TN", ""), ("Milan", "TN", ""),
    ("Naval Hospital Beaufort", "SC", "beaufort_nsf"), ("Beaufort Memorial Hospital", "SC", ""),
])
def test_installations_added_from_the_official_lists(text, state, expected):
    assert cp.installation([text], state, NAMES["installations"]) == expected
