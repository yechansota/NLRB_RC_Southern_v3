"""Checks of the county rule on invented data, and the stored outputs against the numbers quoted in the documents."""
import hashlib
from pathlib import Path

import pandas as pd
import yaml

from src import g1_county_coding as g1
from src.city_step_check import SPLIT_SEED
from src.city_step_detail import candidate_class, candidates, table
from src.g1_missing_check import shares
from src.hud_vintage_check import compare
from src.metro_status import area_type, metro_areas

ROOT = Path(__file__).resolve().parents[1]
HUD = pd.DataFrame([("30001", "13001", "ALPHA", "GA", 1.0, 1.0), ("30002", "13001", "ALPHA", "GA", 0.5, 0.5),
                    ("30002", "13003", "ALPHA", "GA", 0.5, 0.5), ("30002", "13005", "ALPHA", "GA", 0.0, 0.0)],
                   columns=["zip", "geoid", "city", "state", "bus_ratio", "tot_ratio"])


def test_candidates_have_positive_weight_and_sum_to_one():
    assert candidates(HUD) == {("GA", "alpha"): {"13001": 0.75, "13003": 0.25}}
    assert [candidate_class(n) for n in (0, 1, 2, 3, 9)] == ["no HUD city", "1", "2", "3 or more", "3 or more"]


def test_table_counts_unassigned_and_scores_only_assigned():
    x = pd.DataFrame({"key": ["a", "a", "b", "c"], "found": ["1", "1", "2", None], "known": ["1", "1", "1", "1"],
                      "share": [0.9, 0.9, 0.9, 0.0], "assigned": [True, True, True, False], "n_candidates": list("1123")})
    row = table(x, "n_candidates").loc["all"]
    assert (row.n, row.assigned, row.unassigned, row.right) == (4, 3, 1, 2)
    assert abs(row.accuracy - 2 / 3) < 1e-9


def test_random_county_shares():
    hud = {2021: candidates(HUD)}
    assert shares("GA", "alpha", 2016, hud, {}) == {"13001": 0.75, "13003": 0.25}
    assert shares("GA", "beta", 2016, hud, {("GA", "beta"): {"13001", "13003"}}) == {"13001": 0.5, "13003": 0.5}
    assert shares("GA", "gamma", 2016, hud, {}) == {}


def test_metro_status():
    metro = metro_areas(ROOT / "data/raw")
    assert metro["13121"].startswith("Atlanta")
    assert area_type(["13121"], metro) == "all metro"
    assert area_type(["13121", "99999"], metro) == "mixed"
    assert area_type(["99999"], metro) == "all nonmetro"
    assert area_type([], metro) == "no candidate"


def test_compare_counts_changes():
    assert compare({"a": 1, "b": 2, "c": 3}, {"a": 1, "b": 9, "d": 4}) == (2, 1, 1, 1)


def test_flag_needs_ten_petitions_and_does_not_fail_the_gate():
    index = pd.MultiIndex.from_tuples([(2015, "GA"), (2015, "SC"), (2016, "TN")], names=["year", "unit_state"])
    text = g1.report(pd.DataFrame({"cases": [27, 4, 200], "no_county": [8, 1, 0]}, index=index))
    assert text.endswith("GA 2015")
    assert "PASS" in text


def test_settings_match_prereg():
    p = yaml.safe_load((ROOT / "config/prereg.yaml").read_text(encoding="utf-8"))
    flag = p["feasibility"]["pre_registration"]["county_coding_flag"]
    assert (flag["share_below"], flag["min_petitions"]) == (g1.FLAG_BELOW, g1.FLAG_MIN_PETITIONS)
    assert f"split seed {SPLIT_SEED}" in p["stage1"]["county_assignment"]["share_min_rule"]


def test_logged_hashes_match_stored_outputs():
    log = (ROOT / "docs/DATA_ACCESS_LOG_v3.md").read_text(encoding="utf-8")
    rows = {r.split("|")[1].strip(): r for r in log.splitlines() if r.startswith("|")}
    for f in (ROOT / "outputs/looks").glob("entry_*.txt"):
        entry = f.stem.split("_")[1]
        assert hashlib.sha256(f.read_bytes()).hexdigest()[:16] in rows[entry], entry
