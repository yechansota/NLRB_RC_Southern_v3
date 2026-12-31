"""Stage 1 measures from NLRB records, against a second calculation in plain Python. Invented cases, public county centers."""
import io, math, random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from src import stage1_panel as sp
from src.campaigns import YEARS, start_spans, load_names
from src.panel_predictors import skeleton
from src.petition_county import SEALED_FROM

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
FIPS = ["01073", "13089", "13121", "47157"]          # Jefferson AL, DeKalb GA, Fulton GA, Shelby TN
CENTERS = {"01073": (33.5, -86.8), "13089": (33.8, -84.2), "13121": (33.8, -84.4), "47157": (35.1, -89.9)}


def day(n):
    return (date(YEARS[0], 1, 1) + timedelta(days=n)).isoformat()


def quarter_of(text):
    return int(text[:4]) * 4 + (int(text[5:7]) - 1) // 3


@pytest.fixture(scope="module")
def invented():
    """(panel, spans, charges) as they come from the sealed tables: text, empty cells missing."""
    draw, days = random.Random(20261230), (date(2025, 12, 31) - date(YEARS[0], 1, 1)).days + 1
    spans = []
    for i in range(400):
        known = draw.randrange(days)
        gone = known + draw.randrange(1, 900) if draw.random() < 0.3 else None
        spans.append({"cluster_start_case": f"10-RC-{i}", "cluster_start": day(max(known - draw.choice([0, 0, 0, 40]), 0)),
                      "cluster_start_county": draw.choice([*FIPS, None]), "known_from": day(known),
                      "gone_on": day(gone) if gone is not None and gone < days else np.nan})
    charges = [{"case_number": f"10-CA-{i}", "date_filed": day(draw.randrange(days)), "county_fips": draw.choice([*FIPS, None]),
                "a13": draw.random() < 0.6} for i in range(1500)]
    for c in charges:
        c["a13_incl_a5"] = c["a13"] or draw.random() < 0.5
    panel = skeleton(FIPS)
    panel["estab_lag1"] = [np.nan if q == panel.qidx.min() else 100.0 + 7 * (q % 13) + len(f) for f, q in zip(panel.fips, panel.qidx)]
    return panel, pd.DataFrame(spans, dtype=object), pd.DataFrame(charges)


@pytest.fixture(scope="module")
def made(invented):
    return sp.predictors(str(RAW), *invented).set_index(["fips", "qidx"])


def starts(spans, county, first, last, seen):
    """Starts of one county in a window, one after the other."""
    return sum(1 for s in spans.itertuples() if s.cluster_start_county == county and first <= s.cluster_start <= last
               and s.known_from <= seen and not (isinstance(s.gone_on, str) and s.gone_on <= seen))


def window(q):
    """First day of quarter q - 4 and last day of quarter q - 1."""
    return f"{q // 4 - 1}-{q % 4 * 3 + 1:02d}-01", (date(q // 4, q % 4 * 3 + 1, 1) - timedelta(1)).isoformat()


def test_panel_starts_in_2015_and_keeps_its_rows(invented, made):
    assert len(made) == len(FIPS) * 44 and made.index.is_unique
    assert set(made.index.get_level_values("qidx")) == set(range(2015 * 4, 2026 * 4))


@pytest.mark.parametrize("seen", [None, "2025-12-31"])
def test_own_lag_counts_starts_as_they_stood(invented, seen):
    """A22: at the end of quarter t-1; in the sensitivity analysis on the last day of the snapshot."""
    _, spans, _ = invented
    p = sp.predictors(str(RAW), *invented, seen=seen).set_index(["fips", "qidx"])
    expected = {(f, q): starts(spans, f, *window(q), seen or window(q)[1]) for f in FIPS for q in range(2015 * 4, 2026 * 4)}
    assert p.own_lag.to_dict() == expected and len(set(expected.values())) > 5


def test_the_two_ways_to_count_starts_differ(invented, made):
    assert (sp.predictors(str(RAW), *invented, seen="2025-12-31").set_index(["fips", "qidx"]).own_lag != made.own_lag).any()


def test_diff_w_sums_the_starts_of_the_other_counties(made):
    d = pd.DataFrame(sp.distances(str(RAW), FIPS), index=FIPS, columns=FIPS)
    for (f, q), value in made.diff_w.items():
        assert value == pytest.approx(sum(math.exp(-d.loc[f, g] / 100) * made.own_lag[g, q] for g in FIPS if g != f), abs=1e-12)


def test_region_lag_sums_the_starts_of_all_counties(made):
    for (_, q), value in made.region_lag.items():
        assert value == sum(made.own_lag[g, q] for g in FIPS)
    assert made.region_lag.nunique() > 5


@pytest.mark.parametrize("name, flag", [("ca_a13", "a13"), ("ca_a13_incl_a5", "a13_incl_a5")])
def test_ca_a13_is_a_rate_over_quarters_4_to_2_before(invented, made, name, flag):
    panel, _, charges = invented
    size = panel.set_index(["fips", "qidx"]).estab_lag1
    for (f, q), value in made[name].items():
        n = sum(1 for c in charges.to_dict("records") if c[flag] and c["county_fips"] == f and q - 4 <= quarter_of(c["date_filed"]) <= q - 2)
        assert value == pytest.approx(1000 * n / size[f, q])


def test_distances_are_great_circles():
    d = sp.distances(str(RAW), FIPS)
    assert np.allclose(d, d.T) and (np.diag(d) == 0).all()
    for i, f in enumerate(FIPS):
        for j, g in enumerate(FIPS[:i]):
            (a, x), (b, y) = (map(math.radians, CENTERS[k]) for k in (f, g))
            other = 6371.0088 * math.acos(math.sin(a) * math.sin(b) + math.cos(a) * math.cos(b) * math.cos(x - y))
            assert d[i, j] == pytest.approx(other, abs=12)            # centers rounded to 0.1 degrees
    w = sp.nearness(str(RAW), FIPS)
    assert (np.diag(w) == 0).all() and w[1, 2] == pytest.approx(math.exp(-d[1, 2] / 100))


def test_every_study_county_has_a_center():
    places = pd.read_csv(RAW / "geo" / "national_place_by_county2020.txt", sep="|", dtype=str)
    counties = sorted({s + c for s, c in zip(places.STATEFP, places.COUNTYFP) if s in ("01", "13", "37", "45", "47")})
    assert len(counties) == 467 and sp.distances(str(RAW), counties).max() < 1500


def test_quarters_and_their_days():
    assert sp.quarter(pd.Series(["2015-01-01", "2015-03-31", "2015-04-01", "2015-12-31"])).tolist() == [8060, 8060, 8061, 8063]
    assert [sp.first_day(8063), sp.last_day(8063), sp.last_day(8064)] == ["2015-10-01", "2015-12-31", "2016-03-31"]


def case(number, kind, filed, county, cluster, start, start_county, employer="a"):
    return {"case_number": number, "case_type": kind, "date_filed": filed, "county_fips": county, "cluster": cluster, "cluster_start": start,
            "cluster_start_county": start_county, "employer": employer}


def test_outcomes():
    d = pd.DataFrame([
        case("1", "RC", "2016-01-02", "13121", "1", "2016-01-02", "13121"),
        case("2", "RM", "2016-03-31", "13121", "2", "2016-03-31", "13121"),                  # same employer, other cluster
        case("3", "RC", "2016-03-31", "13121", "1", "2016-01-02", "13121", employer="b"),
        case("4", "RC", "2016-04-01", "13089", "1", "2016-01-02", "13121"),
        case("5", "RD", "2016-04-01", "13089", "5", "2016-04-01", "13089"),                  # RD cases do not count
        case("6", "RC", "2016-04-01", None, "6", "2016-04-01", None)])                       # no county
    for rows in (d, d[::-1]):                                                                # in any order
        assert sp.outcomes(rows).to_dict("index") == {
            ("13121", 8064): {"petitions": 3, "rc_only": 2, "cluster_starts": 2, "unique_employers": 2},
            ("13089", 8065): {"petitions": 1, "rc_only": 1, "cluster_starts": 0, "unique_employers": 1}}


def test_only_indicators_meet_the_counts():
    """A1: no predictor value together with an outcome before registration."""
    cells = pd.DataFrame({"fips": ["13121", "13121", "13089"], "qidx": [8060, 8061, 8060]})
    events = pd.Series([3, 1], index=pd.MultiIndex.from_tuples([("13121", 8060), ("13089", 8060)], names=["fips", "qidx"]))
    assert sp.event_weighted(pd.Series([True, True, False]), cells, events) == 0.75
    with pytest.raises(TypeError):
        sp.event_weighted(pd.Series([1.5, 0.0, 2.0]), cells, events)
    with pytest.raises(ValueError):
        sp.event_weighted(pd.Series([True]), cells[:1], events)


def test_spans_of_the_campaign_script_fit():
    """The table that src/campaigns.py seals has the columns that `window_starts` reads."""
    c = pd.DataFrame([{"case_number": "10-RC-1", "case_type": "RC", "date_filed": "2014-05-01", "unit_city": "Alpha", "unit_state": "GA",
                       "state_from": "database", "county_fips": "13121", "employer": "Acme", "petitioner": "Bakers Local 1",
                       "facility_street": "", "facility_city": ""}])
    spans = pd.read_csv(io.StringIO(start_spans(c, load_names()).to_csv(index=False)), dtype=str)     # as in `sealed_table`
    own = pd.DataFrame(sp.window_starts(spans, FIPS), index=FIPS, columns=list(sp.QUARTERS))
    assert own.loc["13121"].tolist() == [1.0, 1.0] + [0.0] * 42 and own.drop("13121").to_numpy().sum() == 0
    assert SEALED_FROM == 2024


def test_windows_and_distances_match_the_protocol_file():
    """The windows are those that the second calculations in this file use."""
    plan = yaml.safe_load((RAW.parents[1] / "config" / "prereg.yaml").read_text(encoding="utf-8"))
    spread, resistance = plan["bundles"]["diffusion"]["diff_w"], plan["bundles"]["resistance"]["ca_a13"]
    with_a5 = plan["sensitivity_predictors"]["ca_a13_incl_a5"]          # not in a bundle, so gate G3 does not judge it (A25)
    assert with_a5["window"] == resistance["window"] and "8(a)(1)/(3), with or without 8(a)(5), per 1000 private" in with_a5["definition"]
    assert plan["stage1"]["own_lag"]["window"] == spread["window"] == [-4, -1] and resistance["window"] == [-4, -2]
    assert spread["bandwidth_km"] == sp.BANDWIDTH_KM and spread["kernel"] == "exponential" and sp.CENTERS in spread["distance"]
    assert "8(a)(1)/(3) without 8(a)(5) per 1000 private establishments at t-1" in resistance["definition"]
    assert plan["scope"]["outcome_period"] == {"start": "2015Q1", "end": "2025Q4"} and (sp.QUARTERS[0], sp.QUARTERS[-1]) == (2015 * 4, 2025 * 4 + 3)
