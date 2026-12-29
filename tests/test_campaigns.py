"""Campaign rules on invented cases, and the script on an invented database without network."""
import re, sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

from src import campaigns as cp
from src import census_geocoder as cg
from src import petition_records as pr
from src import sealed
from src.look import sha256

REPO = Path(__file__).resolve().parents[1]
NAMES = cp.load_names()


def cases(*rows):
    """Rows of (day, changes); every case is an RC petition of Acme Foods in Alpha, GA, unless changed."""
    out = []
    for i, (day, changes) in enumerate(rows):
        c = {"case_number": f"10-RC-{100000 + i}", "case_type": "RC", "unit_city": "Alpha", "unit_state": "GA",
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
    # rule 1: name after cleaning, city, petitioner, 180 days from the previous case
    ([(0, {}), (180, {"employer": "ACME FOODS LLC"})], (1, 1, 1)),
    ([(0, {}), (170, {}), (340, {})], (1, 1, 1)),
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


def test_rule_2_ends_after_365_days_and_chains():
    assert units((0, {}), (366, {"unit_city": "Beta"})) == (2, 2, 2)
    assert units((0, {}), (300, {"unit_city": "Beta"}), (600, {"unit_city": "Gamma"})) == (3, 1, 1)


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
    c = cases((0, {"case_type": "RD"}), (100, {}), (280, {"unit_city": "Beta"}), (281, {"unit_city": "Gamma"}), (600, {}))
    table, _ = cp.build(c, NAMES)
    assert table.campaign.nunique() == 1 and table.sets_outcome.tolist() == [False, True, True, False, False]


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
                         [(180, {"unit_city": "Beta"}), (300, {}), (700, {}), (20, {"employer": "New Shop"}), (30, {"employer": "New Shop"})])
    # day 700 is more than 365 days after day 300; the campaign of New Shop starts among the later petitions
    assert added.case_number.tolist() == ["10-RC-100002", "10-RC-100003"]
    assert added.campaign.tolist() == ["10-RC-100000"] * 2 and added.sets_outcome.tolist() == [True, False]
    assert len(table) == 2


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
    assert cp.DAYS == {"base": p["base_episode_days"], "repeat": p["repeat_facility_max_days"],
                       "multisite": p["multisite_cluster_days"], "installation": p["installation_cluster_days"]}


def test_mapping_errors_are_found():
    t = pd.DataFrame({"case_number": ["a", "b", "c"], "date_filed": ["2016-01-01", "2016-02-01", "2016-03-01"],
                      "campaign": ["a", "a", "c"], "cluster": ["a", "a", "a"], "cluster_start": ["2016-01-01"] * 3})
    assert not any(cp.mapping_errors(t).values())
    bad = pd.concat([t.assign(cluster=["a", "x", None]), t.iloc[:1].assign(cluster_start="2015-01-01")])
    assert all(cp.mapping_errors(bad).values())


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
    """data/raw with public geography files and a pinned database of four cases, one filed in 2025, and three of 2026."""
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
        con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?)", [
            (n, employer, "Employer", "Employer", None, "1 Mill Rd", None, "Atlanta", "GA", "30303"),
            (n, "Bakers Local 1", "Petitioner", "Union", None, None, None, None, None, None)])
    con.commit()
    con.close()
    monkeypatch.setattr(cp, "pinned", lambda: {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01",
                                               "snapshot_sha256": "x", "snapshot_db_sha256": sha256(db)})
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
    assert "start = earliest filing: PASS" in text and "tier recorded: PASS" in text
    assert "petitions of 2026: 2 read, 1 belong to a campaign started by 2025-12-31, 0 of these within 180 days" in text
    for word in ("Atlanta", "GA", "13121", "Demo", "Bakers", "10-R", "Dismissed", "2024", "2016"):
        assert word not in text.replace(str(raw), "")
    folder = raw / "nlrb" / "sealed"
    names = ["campaign_links_2013_2025.csv.b64", "campaign_petitions_2026.csv.b64", "campaigns_2013_2025.csv.b64",
             "geocode_all.csv.b64"]
    assert sorted(p.name for p in folder.iterdir()) == names
    assert all(sha256(folder / n) in text for n in names)
    table = sealed.read(folder / "campaigns_2013_2025.csv.b64")
    assert table.count("13121") >= 4 and "Demo" not in table and "Bakers" not in table and "2026" not in table
    assert sealed.read(folder / "campaign_petitions_2026.csv.b64").splitlines()[1:] == [
        "10-RC-400005,RC,2026-02-01,10-RM-400004,False"]
    run(raw)     # the same files come out again
    assert capsys.readouterr().out == text.replace("asked in this run", "stored before this run")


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
