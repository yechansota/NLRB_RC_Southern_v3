"""Stage 2 models on invented campaigns."""
import math

import numpy as np
import pandas as pd
import pytest

from src import stage1_model as stage1, stage2_model as m
from src.panel_predictors import qidx
from tests.test_stage1_hypotheses import spans
from tests.test_stage1_ladder import table

UNIONS = ["A", "B"]


def campaigns(seed=1, n=900, effect=0.0, open_late=0.0):
    """(campaigns of 2015-2025, county panel). `effect`: of ln(1 + diff_w) on losing."""
    rng, (panel, _) = np.random.default_rng(seed), table(seed)
    day = pd.Timestamp("2015-01-01") + pd.to_timedelta(np.sort(rng.integers(0, 4018, n)), unit="D")
    c = pd.DataFrame({"date_filed": day.strftime("%Y-%m-%d"), "county_fips": rng.choice(panel.fips.unique(), n), "case_type": rng.choice(["RC", "RM"], n, p=[0.9, 0.1]),
                      "manufacturing": rng.choice(["manufacturing", "non_manufacturing", "unknown"], n), "union": rng.choice(["A", "B", "C", ""], n),
                      "employees": np.round(np.exp(rng.normal(3.5, 1, n))) + 1, "diff_w": rng.gamma(1, 5, n)})
    eta = np.column_stack([np.zeros(n), -0.7 + effect * (np.log1p(c.diff_w) - 1.5), np.full(n, -0.3)])
    p = np.exp(eta) / np.exp(eta).sum(axis=1, keepdims=True)
    c["outcome"] = np.array(m.ORDER)[(rng.random(n)[:, None] > p.cumsum(axis=1)).sum(axis=1)]
    c.loc[(c.date_filed >= "2024") & (rng.random(n) < open_late), "outcome"] = "open"
    return c, panel


def test_settings_are_those_of_the_protocol():
    assert m.ORDER == ["certified", "lost", "withdrawn_dismissed"] and (m.PRIOR_SD, m.LEAST, m.MOST_OPEN) == (2.5, 50, 0.2)


def test_terms():
    c = pd.DataFrame({"date_filed": ["2016-05-01", "2023-07-01"], "county_fips": ["13121", "01073"], "case_type": ["RC", "RM"],
                      "manufacturing": ["unknown", "manufacturing"], "union": ["B", ""], "employees": [10, 1]})
    assert m.terms(c, UNIONS) == pytest.approx(np.array([[0, 1, 0, 0, 0, 1.25, 0, 0, 0, 0, 1, 0, 1, 0, math.log(10)],
                                                       [1, 0, 0, 0, 0, 8.5, 1, 1, 1, 0, 0, 0, 0, 1, 0]]))
    assert m.terms(c, UNIONS, use_size=False).shape == (2, 14)


def test_nearby_starts():
    s = spans([("a", "2016-01-01", "01001", "2016-01-01", ""), ("b", "2016-01-02", "01001", "2016-01-02", ""), ("c", "2016-12-31", "01001", "2016-12-31", ""),
               ("d", "2017-01-01", "01001", "2017-01-01", ""), ("e", "2016-06-01", "01001", "2016-06-01", "2017-01-01"), ("f", "2016-06-01", "01001", "2016-06-01", "2016-12-31"),
               ("g", "2016-06-01", "01003", "2016-06-01", ""), ("h", "2017-01-01", "01001", "2017-01-01", "")])
    c = pd.DataFrame({"date_filed": ["2017-01-01"] * 3, "county_fips": ["01003", "01001", None]})
    got = m.nearby_starts(c, s, np.array([[0, 0.5], [0.5, 0]]), ["01001", "01003"])
    # 2016-01-02 to 2016-12-31, as on the last day: b, c and e, which joined an older cluster one day later
    assert got[:2].tolist() == [1.5, 0.5] and np.isnan(got[2])


def test_the_fit_is_the_penalized_maximum():
    rng = np.random.default_rng(2)
    X, y = np.column_stack([rng.normal(3, 5, 300), rng.random(300) < 0.3, np.ones(300)]).astype(float), rng.integers(0, 3, 300).view(m.Simulated)
    b, middle, scale, converged = m.fit(X, y, 3)
    Z = (X[:, :2] - X[:, :2].mean(axis=0)) / X[:, :2].std(axis=0)

    def value(b):
        total = 0
        for z, k in zip(Z, np.asarray(y)):
            eta = [0, *(r[0] + r[1] * z[0] + r[2] * z[1] for r in b)]
            total += eta[k] - math.log(sum(math.exp(e) for e in eta))
        return total - sum(v * v for r in b for v in r[1:3]) / (2 * 2.5 ** 2)
    best = value(b)
    assert converged and (b[:, 3] == 0).all()                                        # a column without variation
    for i in range(2):
        for j in range(3):
            for h in (1e-3, -1e-3):
                moved = b.copy()
                moved[i, j] += h
                assert value(moved) < best
    p = m.forecast((b, middle, scale, True), X)
    assert p.sum(axis=1) == pytest.approx(1) and p[:, 1:].sum(axis=0) == pytest.approx([(np.asarray(y) == k).sum() for k in (1, 2)])


def test_a_union_that_always_wins_has_a_finite_forecast():
    X, y = np.repeat([[1.0], [0.0]], [40, 200], axis=0), np.r_[np.zeros(40, int), np.tile([0, 1], 100)].view(m.Simulated)
    fitted = m.fit(X, y, 2)
    p = m.forecast(fitted, np.array([[1.0]]))
    assert fitted[3] and 0.9 < p[0, 0] < 1 and np.isfinite(fitted[0]).all()


def test_observed_outcomes_are_refused_before_registration():
    with pytest.raises(SystemExit, match="sealed"):
        m.fit(np.zeros((2, 1)), np.array([0, 1]), 2)
    c, panel = campaigns()
    with pytest.raises(SystemExit, match="sealed"):
        m.compare(c, panel, "M_D", UNIONS)


def test_scores():
    p, y = np.array([[0.5, 0.3, 0.2], [0.1, 0.1, 0.8]]), np.array([1, 2])
    assert m.log_score(p, y) == pytest.approx([-math.log(0.3), -math.log(0.8)]) and m.brier(p, y) == pytest.approx([0.25 + 0.49 + 0.04, 0.01 + 0.01 + 0.04])


def test_classes_and_holdout_years():
    outcome, training = pd.Series(["certified"] * 60 + ["lost"] * 50 + ["withdrawn_dismissed"] * 51 + ["open"]), np.r_[np.ones(160, bool), False, False]
    names, y = m.classes_of(outcome, training)
    assert names == m.ORDER and np.bincount(y + 1).tolist() == [1, 60, 50, 51]
    training[60] = False
    names, y = m.classes_of(outcome, training)
    assert names == m.BINARY and np.bincount(y + 1).tolist() == [1, 60, 101]
    c = pd.DataFrame({"date_filed": ["2023-01-01"] + ["2024-01-01"] * 5 + ["2025-01-01"] * 5, "outcome": ["open"] + ["open"] * 2 + ["lost"] * 8})
    assert m.holdout_years(c) == [2024, 2025]
    c.loc[5, "outcome"] = "open"
    assert m.holdout_years(c) == [2024]


def test_predictors_come_from_the_quarter_of_the_first_petition():
    c, panel = campaigns(n=50)
    got = m.predictors(c, panel, ["ca_a13", "osha_complaint", "diff_w"], 2020)
    from src.panel_predictors import osha_complaint_refit
    rate = osha_complaint_refit(panel, (panel.qidx // 4 < 2020).to_numpy())[0]
    for i in range(50):
        year, month = int(c.date_filed[i][:4]), int(c.date_filed[i][5:7])
        k = ((panel.fips == c.county_fips[i]) & (panel.qidx == int(qidx(year, (month + 2) // 3)))).to_numpy()
        assert got[i] == pytest.approx([panel.ca_a13[k].item(), np.asarray(rate)[k].item(), math.log(1 + c.diff_w[i])])


def test_compare_uses_the_same_rows_and_earlier_years_only():
    c, panel = campaigns(3)
    c.loc[5, "county_fips"], c.loc[6, "employees"], c.loc[7, "outcome"] = None, np.nan, "open"
    panel.loc[(panel.fips == panel.fips[0]), "qwi_sep"] = np.nan
    r = m.compare(c, panel, "M_X", UNIONS, simulated=True)
    year = c.date_filed.str[:4].astype(int).to_numpy()
    usable = (c.county_fips != panel.fips[0]).to_numpy() & ~np.isin(np.arange(len(c)), [5, 6, 7])
    assert (r["usable"] == usable).all() and not r["failed"] and r["classes"] == m.ORDER
    assert (np.isfinite(r["gains"]["log_score"]) == (usable & (year >= 2024))).all()
    X, y = m.terms(c, UNIONS), r["y"]
    more = np.column_stack([X, m.predictors(c, panel, ["qwi_sep"], 2024)])
    train, test = usable & (year < 2024), usable & (year >= 2024)
    scores = [m.log_score(m.forecast(m.fit(M[train], y[train], 3), M[test]), y[test]) for M in (X, more)]
    assert r["gains"]["log_score"][test] == pytest.approx(scores[0] - scores[1], abs=1e-10)
    short = usable & (year < 2023)
    scores = [m.brier(m.forecast(m.fit(M[short], y[short], 3), M[test]), y[test]) for M in (X, more)]
    assert m.compare(c, panel, "M_X", UNIONS, simulated=True, without_last_year=True)["gains"]["brier"][test] == pytest.approx(scores[0] - scores[1], abs=1e-10)
    rolled = m.compare(c, panel, "M_X", UNIONS, period="rolling", simulated=True)["gains"]["log_score"]
    assert (np.isfinite(rolled) == (usable & (year >= 2018) & (year <= 2023))).all()
    assert m.compare(c, panel, "M_X", UNIONS, simulated=True, use_size=False)["usable"][6]


def test_rolling_forecasts_use_priors_and_classes_of_the_training_years():
    c, panel = campaigns(6, n=1500)
    late = (c.date_filed >= "2024").to_numpy()
    rare = np.flatnonzero((c.outcome == "withdrawn_dismissed") & ~late)[49:]
    c.loc[rare, "outcome"] = "lost"
    assert (c.outcome == "withdrawn_dismissed").sum() >= 60
    name = next(k for k, v in m.MODELS.items() if "osha_complaint" in v)
    r = m.compare(c, panel, name, UNIONS, period="rolling", simulated=True)
    assert r["classes"] == m.BINARY
    year, X, y, usable = c.date_filed.str[:4].astype(int).to_numpy(), m.terms(c, UNIONS), r["y"], r["usable"]
    train, test = usable & (year < 2018), usable & (year == 2018)
    more = np.column_stack([X, m.predictors(c, panel, m.MODELS[name], 2018)])
    scores = [m.log_score(m.forecast(m.fit(M[train], y[train], 2), M[test]), y[test]) for M in (X, more)]
    assert r["gains"]["log_score"][test] == pytest.approx(scores[0] - scores[1], abs=1e-10)


def test_a_real_effect_gives_a_gain_and_many_open_campaigns_end_the_holdout_in_2024():
    c, panel = campaigns(4, n=2500, effect=1.0, open_late=0.4)
    r = m.compare(c, panel, "M_D", UNIONS, simulated=True)
    tested = np.isfinite(r["gains"]["log_score"])
    assert np.nanmean(r["gains"]["log_score"]) > 0.03 and np.nanmean(r["gains"]["brier"]) > 0
    assert set(c.date_filed[tested].str[:4]) == {"2024"} and r["p"][tested].sum(axis=1) == pytest.approx(1)


def test_calibration():
    rng = np.random.default_rng(5)
    x = rng.normal(size=20000)
    p, groups = 1 / (1 + np.exp(-x)), np.repeat(["a", "b"], 10000)
    y = (rng.random(20000) < p).astype(int)
    slope, bins = m.calibration(p, y, groups)
    assert slope == pytest.approx(1, abs=0.05) and bins.campaigns.tolist() == [2000] * 10 and np.abs(bins.forecast - bins.share).max() < 0.04
    assert m.calibration(1 / (1 + np.exp(-2 * x)), y, groups)[0] == pytest.approx(0.5, abs=0.03)
    y[np.flatnonzero(y)[49:]] = 0
    slope, table = m.calibration(p, y, groups)
    assert table.index.tolist() == ["a", "b"] and table.campaigns.tolist() == [10000, 10000]
    assert np.isnan(m.calibration([0.1, 0.2, 0.8, 0.9], [0, 0, 1, 1], list("aabb"))[0]) and np.isnan(m.calibration([0.1, 0.2], [0, 0], list("ab"))[0])
