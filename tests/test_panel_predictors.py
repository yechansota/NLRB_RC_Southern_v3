import json
import os
import numpy as np
import pandas as pd
import pytest
from src import osha_checks as oc
from src import panel_predictors as pp

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def _toy():
    p = pd.DataFrame({"fips": ["01001"] * 4 + ["01003"] * 4, "qidx": [8000, 8001, 8003, 8004] * 2, "x": [1., 2., 4., 5., 10., 20., 40., 50.]})
    return p.sample(frac=1, random_state=0).reset_index(drop=True)   # shuffled rows


def test_lag_uses_quarter_index_not_row_order():
    p = _toy()
    p["x_l1"] = pp.lag(p, "x", 1)
    got = p.set_index(["fips", "qidx"]).x_l1
    assert got[("01001", 8001)] == 1.0
    assert np.isnan(got[("01001", 8003)])          # 8002 is missing: NaN, not the previous row
    assert got[("01003", 8004)] == 40.0
    assert np.isnan(got[("01001", 8000)])


def test_window_sum_counts_only_the_window():
    p = pd.DataFrame({"fips": ["A"] * 8, "qidx": range(100, 108)})
    ev = pd.DataFrame({"fips": ["A", "A", "A"], "qidx": [101, 102, 106], "n": [1, 2, 5]})
    s = pd.Series(pp.window_sum(ev, p, -5, -2), index=p.qidx)
    assert s[106] == 3 and s[107] == 2 and s[103] == 1 and s[108 - 1] == 2


def _write_osha_fixture(raw, zip_102=36002):
    """A-{1,2}, B-{2,3}, C-{3}: one chain. D-{9}: alone. E: no link. F is scope D and must not enter or bridge."""
    for d in ("osha", "hud", "geo"):
        (raw / d).mkdir()
    base = {"owner_type": "A", "insp_type": "B", "insp_scope": "A"}
    al = [dict(base, activity_nr=101, open_date="2020-05-01", site_zip=36001),
          dict(base, activity_nr=102, open_date="2020-02-10", site_zip=zip_102),
          dict(base, activity_nr=103, open_date="2020-08-20", site_zip=36001),
          dict(base, activity_nr=104, open_date="2020-08-21", site_zip=36001),
          dict(base, activity_nr=105, open_date="2020-08-22", site_zip=36001),
          dict(base, activity_nr=106, open_date="2020-01-01", site_zip=36001, insp_scope="D")]
    for st in ["AL", "GA", "NC", "SC", "TN"]:
        (raw / "osha" / f"inspection_{st}.json").write_text(json.dumps(al if st == "AL" else [dict(al[-1], activity_nr=900)]))
    links = [(101, 2), (101, 1), (102, 3), (102, 2), (103, 3), (104, 9), (106, 9), (106, 1)]
    rows = [{"activity_nr": a, "rel_type": "C", "rel_act_nr": c} for a, c in links]
    rows.append({"activity_nr": 105, "rel_type": "I", "rel_act_nr": 9})      # not a complaint link
    (raw / "osha" / "related_activity_inspections.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    pd.DataFrame({"activity_nr": [101, 102, 103, 104, 105], "county_hud": ["01001", "01003", "01001", "01001", "01001"]}) \
        .to_csv(raw / "hud" / "osha_complaint_county_hud.csv", index=False)
    (raw / "geo" / "tab20_zcta520_county20_natl.txt").write_text(
        "GEOID_ZCTA5_20|GEOID_COUNTY_20|AREALAND_PART\n36001|01005|10\n36001|01001|10\n36002|01007|9\n36002|01003|1\n|01001|5\n")


def test_chained_complaints_form_one_group():
    assert pp.complaint_groups([11, 12, 13, 14], [(11, 1), (11, 2), (12, 2), (12, 3), (13, 3)]) == [11, 11, 11, 14]
    # inspection and complaint numbers are separate id spaces
    assert pp.complaint_groups([1, 2], [(1, 2), (2, 5)]) == [1, 2]


def test_osha_events_chain_counts_once_at_earliest_date(tmp_path):
    _write_osha_fixture(tmp_path)
    ev, n_insp, n_grp = pp.osha_events(str(tmp_path))
    assert (n_insp, n_grp) == (5, 3)
    got = ev.set_index(["fips", "qidx"]).n.to_dict()
    assert got == {("01003", 2020 * 4): 1, ("01001", 2020 * 4 + 2): 2}      # chain: 102 opened first, in 2020Q1


def test_osha_events_zcta_county_uses_land_area_then_lowest_geoid(tmp_path):
    _write_osha_fixture(tmp_path)
    ev, _, _ = pp.osha_events(str(tmp_path), "zcta")
    assert ev.set_index(["fips", "qidx"]).n.to_dict() == {("01007", 2020 * 4): 1, ("01001", 2020 * 4 + 2): 2}
    with pytest.raises(ValueError):
        pp.osha_events(str(tmp_path), "other")


def test_osha_events_zcta_fills_missing_county_from_hud(tmp_path):
    _write_osha_fixture(tmp_path, zip_102=99999)                           # 99999 has no ZCTA county
    ev, _, _ = pp.osha_events(str(tmp_path), "zcta")
    assert ev.set_index(["fips", "qidx"]).n.to_dict() == {("01003", 2020 * 4): 1, ("01001", 2020 * 4 + 2): 2}


def test_unassigned_groups_counted_by_year(tmp_path):
    _write_osha_fixture(tmp_path)
    f = tmp_path / "hud" / "osha_complaint_county_hud.csv"
    d = pd.read_csv(f, dtype=str)
    d[d.activity_nr != "104"].to_csv(f, index=False)
    first, n = pp.first_inspections(str(tmp_path))
    assert n == 5 and pp.unassigned_by_year(first) == {2020: 1}


def test_compare_and_distribution():
    c = oc.compare([0, 1, 2, 3], [0, 1, 2, 5])
    assert c["n_changed"] == 1 and c["share_changed"] == 0.25 and c["max_abs_diff"] == 2
    d = oc.distribution([0, 0, 1, 3, np.nan])
    assert d["n"] == 4 and d["zero_share"] == 0.5 and d["max"] == 3


# empirical Bayes rate (A8)

def _eb_toy():
    rng = np.random.default_rng(20261223)
    e = rng.integers(10, 5000, 400).astype(float)
    lam = rng.gamma(2.0, 0.002 / 2.0, 400)            # mean 0.002 per establishment, extra-Poisson variation
    y = rng.poisson(e * lam).astype(float)
    return y, e


def test_eb_prior_recovers_mean_and_gives_finite_shape():
    y, e = _eb_toy()
    a, b, mu, tau2 = pp.eb_prior(y, e)
    assert mu == pytest.approx(y.sum() / e.sum())
    assert np.isfinite(a) and a > 0 and b > 0 and a / b == pytest.approx(mu)


def test_eb_prior_uses_exposure_weighted_variance():
    y, e = np.array([1.0, 2.0, 30.0]), np.array([100.0, 1000.0, 5000.0])
    mu = 33 / 6100
    tau2 = (100 * (.01 - mu) ** 2 + 1000 * (.002 - mu) ** 2 + 5000 * (.006 - mu) ** 2) / 6100 - mu / (6100 / 3)
    assert pp.eb_prior(y, e)[3] == pytest.approx(tau2)


def test_eb_prior_keeps_variation_of_large_units_despite_small_ones():
    """Large units differ clearly; many tiny units with zero counts must not hide it (A10)."""
    e = np.array([5000.0] * 100 + [20.0] * 100)
    y = np.array([5.0, 15.0] * 50 + [0.0] * 100)
    a, b, mu, tau2 = pp.eb_prior(y, e)
    assert np.mean((y / e - mu) ** 2) - mu * np.mean(1 / e) < 0             # unweighted moments find no variation
    assert tau2 > 0 and np.isfinite(a)


def test_eb_rate_zero_count_is_positive_and_below_mean():
    y, e = _eb_toy()
    y, e = np.append(y, 0.0), np.append(e, 16.0)
    r, pri = pp.eb_rate(y, e, np.array(["01"] * len(y)), np.ones(len(y), bool))
    mu = pri["01"][2]
    assert 0 < r[-1] < 1000 * mu


def test_eb_rate_shrinks_small_denominators_more():
    y, e = _eb_toy()
    y, e = np.append(y, [1.0, 10.0]), np.append(e, [14.0, 140.0])         # same raw rate, 71.43 per 1,000
    r, pri = pp.eb_rate(y, e, np.array(["01"] * len(y)), np.ones(len(y), bool))
    mu = 1000 * pri["01"][2]
    raw = 1000 / 14
    assert abs(r[-2] - mu) < abs(r[-1] - mu) < abs(raw - mu)


def test_eb_prior_ignores_rows_outside_train():
    y, e = _eb_toy()
    train = np.arange(len(y)) < 300
    r1, _ = pp.eb_rate(y, e, np.array(["01"] * len(y)), train)
    y2 = y.copy(); y2[~train] *= 50                                         # change only non-training rows
    r2, _ = pp.eb_rate(y2, e, np.array(["01"] * len(y)), train)
    assert np.allclose(r1[train], r2[train])


def test_eb_rate_uses_separate_state_priors():
    y, e = _eb_toy()
    st = np.array(["01"] * 200 + ["13"] * 200)
    y[200:] *= 5
    _, pri = pp.eb_rate(y, e, st, np.ones(len(y), bool))
    assert pri["13"][2] > 3 * pri["01"][2]


def test_eb_rate_no_extra_variation_shrinks_to_mean_and_missing_exposure_is_nan():
    e = np.array([1000.0] * 4 + [np.nan])
    y = np.array([2.0, 2.0, 2.0, 2.0, 1.0])
    r, pri = pp.eb_rate(y, e, np.array(["01"] * 5), np.ones(5, bool))
    assert np.isinf(pri["01"][0])
    assert np.allclose(r[:4], 2.0) and np.isnan(r[4])


def test_eb_rate_is_reproducible():
    y, e = _eb_toy()
    st, tr = np.array(["01"] * len(y)), np.ones(len(y), bool)
    assert np.array_equal(pp.eb_rate(y, e, st, tr)[0], pp.eb_rate(y, e, st, tr)[0])


def test_add_osha_complaint_columns_and_refit():
    p = pd.DataFrame({"fips": ["01001"] * 12 + ["13001"] * 12, "qidx": list(range(8060, 8072)) * 2})
    p["year"] = p.qidx // 4
    p["estab"] = [100.0] * 12 + [2000.0] * 12
    ev = pd.DataFrame({"fips": ["01001", "13001", "13001"], "qidx": [8061, 8062, 8063], "n": [1, 3, 4]})
    out = pp.add_osha_complaint(p.copy(), ev, train_years=(2015, 2016))
    for c in ["osha_complaint_n", "estab_lag1", "osha_complaint_raw", "osha_complaint_log1p", "osha_complaint"]:
        assert c in out
    ok = out.estab_lag1.notna()
    assert np.allclose(out.osha_complaint_log1p[ok], np.log1p(out.osha_complaint_raw[ok]))
    assert set(out.attrs["osha_eb_priors"]) == {"01", "13"}
    refit, pri = pp.osha_complaint_refit(out, (out.year <= 2016).to_numpy())
    assert len(refit) == len(out) and set(pri) == {"01", "13"} and np.isfinite(refit[ok]).all()
    with pytest.raises(ValueError, match="no events"):
        pp.osha_complaint_refit(out, (out.year == 2015).to_numpy())          # state 13 has no 2015 events


real = pytest.mark.skipif(not os.path.exists(os.path.join(RAW, "hud", "osha_complaint_county_hud.csv")), reason="raw files not present")


@real
def test_real_panel_shape_and_unique_keys():
    p = pp.build(RAW)
    assert p.duplicated(["fips", "qidx"]).sum() == 0
    assert len(p) == 467 * 52
    assert p.attrs["osha_groups"] <= p.attrs["osha_inspections"]
    q = p[p.year.between(2015, 2023)]
    assert (q.groupby(q.fips.str[:2]).osha_complaint.nunique() > 1).all()  # no state collapses to one value (A10)
    assert np.isfinite(q.osha_complaint[q.estab_lag1 > 0]).all()           # no zeros after shrinkage, so ln is finite
