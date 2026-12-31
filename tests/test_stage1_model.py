"""Stage 1 models on invented counties and petitions: the NB2 fit, the terms, the score and the interval of a gain."""
import math

import numpy as np
import pandas as pd
import pytest

from src import stage1_model as m
from src.panel_predictors import qidx


def invented(seed=1, counties=60, effect=0.0, dispersion=1.5):
    """(rows of 2015-2023 in five states, offset, a predictor, petitions)."""
    draw = np.random.default_rng(seed)
    fips = [s + f"{2 * i + 1:03d}" for s in m.STATES for i in range(counties // 5)]
    rows = pd.DataFrame([(f, q) for f in fips for q in range(int(qidx(2015, 1)), int(qidx(2023, 4)) + 1)], columns=["fips", "qidx"])
    rows["own_lag"], x = draw.poisson(0.4, len(rows)), draw.normal(size=len(rows))
    rows["region_lag"] = rows.groupby("qidx").own_lag.transform("sum")
    offset = np.repeat(draw.normal(7, 1, len(fips)), 36)
    mean = np.exp(-9 + offset + 0.3 * rows.own_lag + 0.04 * (rows.qidx - rows.qidx.min()) / 4 + effect * x)
    return rows, offset, x, m.draw(draw, mean.to_numpy(), dispersion)


def direct(y, mean, a):
    """ln p(y) of one count by the usual formula with gamma functions."""
    r = 1 / a
    return math.lgamma(y + r) - math.lgamma(r) - math.lgamma(y + 1) + r * math.log(r / (r + mean)) + y * math.log(mean / (r + mean))


def test_log_probability():
    y, mean = np.array([0, 1, 2, 7, 0]), np.array([0.02, 0.5, 3.0, 2.0, 9.0])
    assert m.log_probability(y, np.log(mean), 1.7) == pytest.approx([direct(k, v, 1.7) for k, v in zip(y, mean)], rel=1e-12)
    poisson = [k * math.log(v) - v - math.lgamma(k + 1) for k, v in zip(y, mean)]
    assert m.log_probability(y, np.log(mean), 0) == pytest.approx(poisson, rel=1e-12)
    assert m.log_probability(y, np.log(mean), 1e-7) == pytest.approx(poisson, rel=1e-5)
    # a mean of e^900 is no number for the computer; ln p(3) = 3 ln(3!) terms - (3 + 1/2) (900 + ln 2) + 3 * 900 all the same
    assert m.log_probability([3], np.array([900.0]), 2.0)[0] == pytest.approx(math.log(1 * 3 * 5 / 6) + 2700 - 3.5 * (900 + math.log(2)), rel=1e-12)
    many = np.arange(4000)
    assert np.exp(m.log_probability(many, np.full(4000, math.log(3.0)), 1.7)).sum() == pytest.approx(1, abs=1e-9)


def test_terms():
    rows = pd.DataFrame({"fips": ["13121", "01073", "47157", "13121"], "qidx": [int(qidx(2015, 1)), int(qidx(2016, 2)), int(qidx(2023, 2)),
                                                                              int(qidx(2023, 3))], "own_lag": [0, 2, 1, 5],
                         "region_lag": [0, 70, 8, 99]})
    state, ln = {"01": 0, "13": 1, "37": 2, "45": 3, "47": 4}, math.log
    assert m.STATES == list(state) and m.POST == 9 and m.TERMS == 12
    expected = np.zeros((4, 12))
    for i, (s, rest) in enumerate([("13", [0, 0, 0, 0, 0, 0, 0]), ("01", [1.25, 1, 0, 0, 0, ln(3), ln(71)]), ("47", [8.25, 1, 0, 0, 0, ln(2), ln(9)]),
                                   ("13", [8.5, 0, 1, 0, 1, ln(6), ln(100)])]):
        expected[i, state[s]], expected[i, 5:] = 1, rest
    assert m.terms(rows) == pytest.approx(expected, abs=1e-14)


def test_draw_has_the_mean_and_variance_of_nb2():
    rng, mean = np.random.default_rng(3), np.full(400000, 0.5)
    y, poisson = m.draw(rng, mean, 2.0), m.draw(rng, mean, 0)
    assert isinstance(y, m.Simulated) and isinstance(y[:5], m.Simulated)
    assert y.mean() == pytest.approx(0.5, rel=0.02) and y.var() == pytest.approx(0.5 + 2 * 0.25, rel=0.03)
    assert poisson.var() == pytest.approx(0.5, rel=0.02)


@pytest.mark.parametrize("dispersion", [1.5, 0.3])
def test_the_fit_is_the_maximum(dispersion):
    """No small change of a coefficient or of the dispersion gives a higher likelihood, and the slope is 0 in every direction."""
    rows, offset, x, y = invented(effect=0.2, dispersion=dispersion)
    X = np.column_stack([m.terms(rows), x])
    b, a, converged = m.fit(X, offset, y)
    value = lambda b, a: math.fsum(m.log_probability(np.asarray(y), m.product(X, b) + offset, a))
    best = value(b, a)
    assert converged and a > 0
    for i, step in enumerate(np.diag(1e-3 / np.abs(X).max(axis=0))):
        up, down = value(b + step, a), value(b - step, a)
        assert max(up, down) < best and abs(up - down) < 1e-3 * (2 * best - up - down)
    up, down = value(b, a * 1.001), value(b, a / 1.001)
    assert max(up, down) < best and abs(up - down) < 1e-2 * (2 * best - up - down)


def test_counts_without_extra_variance_give_a_poisson_fit():
    rows, offset, _, _ = invented()
    y = np.full(len(rows), 1).view(m.Simulated)
    b, a, converged = m.fit(m.terms(rows), offset, y)
    assert converged and a == 0


def test_a_state_without_a_petition_gets_no_forecast():
    rows, offset, _, y = invented()
    X, south = m.terms(rows), rows.fips.str[:2] == "45"
    y = np.where(south, 0, y)
    fitted, without = m.fit(X, offset, y), m.fit(X[~south], offset[~south], y[~south])
    assert np.isnan(fitted[0][3]) and np.isfinite(np.delete(fitted[0], 3)).all()
    assert np.delete(fitted[0], 3) == pytest.approx(np.delete(without[0], 3), abs=1e-7) and fitted[1] == pytest.approx(without[1], abs=1e-7)
    lost = np.isnan(m.score(fitted, X, offset, y))
    assert (lost == south).all() and (np.isnan(m.forecast(fitted, X, offset)) == south).all()


def test_post_cemex_is_left_out_of_a_fit_that_ends_before_it():
    """A2: rolling origins with test years up to 2023 have no training quarter after the decision."""
    rows, offset, _, y = invented()
    X, train = m.terms(rows), (rows.qidx < qidx(2023, 1)).to_numpy()
    b, _, converged = m.fit(X[train], offset[train], y[train])
    assert converged and b[m.POST] == 0 and m.fit(X, offset, y)[0][m.POST] != 0
    late = (rows.qidx >= m.POST_CEMEX).to_numpy()
    other = X[late].copy()
    other[:, m.POST] = 0
    assert (m.forecast((b, 1.0, True), X[late], offset[late]) == m.forecast((b, 1.0, True), other, offset[late])).all()


def test_only_m0_is_fitted_to_observed_petitions(monkeypatch):
    """A1. The refusal does not depend on the kind of numbers: a plain array counts as observed."""
    rows, offset, x, y = invented()
    X, observed = m.terms(rows), np.asarray(y).copy()
    m.fit(X, offset, observed)
    for kind in (observed, observed.tolist(), pd.Series(observed), np.array(y)):
        with pytest.raises(SystemExit, match="only M0"):
            m.fit(np.column_stack([X, x]), offset, kind)
    m.fit(np.column_stack([X, x]), offset, y)
    monkeypatch.setattr(m, "registered", lambda: True)
    m.fit(np.column_stack([X, x]), offset, observed)


def test_interval_draws_whole_counties():
    rng = np.random.default_rng(5)
    county, gain = np.repeat(np.arange(12), 4), rng.normal(0.1, 1, 48)
    gain[[3, 20]] = np.nan
    samples = m.shares_of_counties(12, 999, rng)
    assert samples.shape == (999, 12) and (samples.sum(axis=1) == 12).all() and samples.std() > 0.8
    means = [np.nanmean(np.concatenate([gain[county == c] for c in range(12) for _ in range(int(s[c]))])) for s in samples]
    for level in (0.95, 0.975):
        assert m.interval(gain, county, samples, level) == pytest.approx(np.percentile(means, [50 - 50 * level, 50 + 50 * level]), abs=1e-12)


def test_the_fit_survives_a_step_that_is_far_too_long():
    """A few very large values of a predictor make the first steps overflow. The fit must shorten them, not take them."""
    rows, offset, _, y = invented()
    x = np.zeros(len(rows))
    x[np.flatnonzero(np.asarray(y) == 0)[:3]] = 400.0
    x[np.flatnonzero(np.asarray(y) > 0)[:40]] = 1.0
    X = np.column_stack([m.terms(rows), x])
    b, a, converged = m.fit(X, offset, y)
    assert converged and np.isfinite(b).all() and np.isfinite(m.score((b, a, True), X, offset, y)).all()


def test_an_infinite_loss_is_no_gain():
    samples = m.shares_of_counties(5, 99, np.random.default_rng(1))
    gain = np.array([1.0, 1.0, 1.0, 1.0, -np.inf])
    with np.errstate(invalid="ignore"):
        assert not m.interval(gain, np.arange(5), samples)[0] > 0
    assert m.interval(gain[:4], np.arange(4), samples[:, :4])[0] == pytest.approx(1.0)


def test_lower_scores_are_better():
    X, offset = np.zeros((2, m.TERMS)), np.log([0.5, 3.0])
    X[:, 0] = 1
    fitted = (np.zeros(m.TERMS), 1.7, True)
    assert m.score(fitted, X, offset, np.array([1, 2])) == pytest.approx([-direct(1, 0.5, 1.7), -direct(2, 3.0, 1.7)])


def test_a_coefficient_that_the_rows_do_not_determine():
    rows, offset, _, y = invented()
    b, a, converged = m.fit(np.column_stack([m.terms(rows), np.zeros(len(rows))]), offset, y)
    assert not converged


def test_product_ends_with_an_error_only_if_finite_numbers_give_none():
    assert m.product(np.array([[1.0, 2.0]]), np.array([3.0, 4.0])).tolist() == [11.0]
    assert np.isinf(m.product(np.array([[np.inf, 0.0]]), np.array([[1.0], [1.0]]))).all()
    with pytest.raises(FloatingPointError):
        m.product(np.array([[1e200]]), np.array([1e200]))
