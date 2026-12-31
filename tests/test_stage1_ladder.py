"""Comparisons of the Stage 1 models on invented counties and petitions."""
import math

import numpy as np
import pandas as pd
import pytest

from src import stage1_ladder as ladder, stage1_model as model
from src.panel_predictors import osha_complaint_refit
from tests.test_stage1_model import invented


def table(seed=1, effect=0.0):
    """(rows of 2015-2025 with invented predictors, petitions)."""
    draw = np.random.default_rng(seed)
    first = invented(seed)[0]
    late = [first[first.qidx < first.qidx.min() + 8].assign(qidx=lambda r: r.qidx + 36)]
    rows = pd.concat([first, *late]).sort_values(["fips", "qidx"], ignore_index=True)
    n = len(rows)
    rows["own_lag"] = draw.poisson(0.4, n)
    rows["region_lag"] = rows.groupby("qidx").own_lag.transform("sum")
    rows["estab_lag1"] = np.repeat(np.round(np.exp(draw.normal(7, 1, rows.fips.nunique()))), 44)
    rows["osha_complaint_n"] = draw.poisson(0.004 * rows.estab_lag1)
    for name in ("g_wage", "d_unemp", "qwi_sep", "ca_a13"):
        rows[name] = draw.normal(size=n)
    rows["diff_w"] = draw.gamma(1, 5, n)
    mean = rows.estab_lag1 * np.exp(-9 + effect * np.log1p(rows.diff_w))
    return rows, model.draw(draw, mean.to_numpy(), 1.0)


def test_models_are_those_of_the_protocol():
    assert ladder.MODELS == {"M_E": ["g_wage", "d_unemp"], "M_W": ["osha_complaint"], "M_X": ["qwi_sep"], "M_R": ["ca_a13"], "M_D": ["diff_w"],
                             "M_full": ["g_wage", "d_unemp", "osha_complaint", "qwi_sep", "ca_a13", "diff_w"]}
    assert ladder.TEST_YEARS == {"rolling": [[2018], [2019], [2020], [2021], [2022], [2023]], "holdout": [[2024, 2025]]}


def test_columns():
    rows, _ = table()
    train = (rows.qidx // 4 < 2020).to_numpy()
    X = ladder.columns(rows, ["diff_w", "ca_a13", "osha_complaint"], train)
    assert X[:, 0] == pytest.approx([math.log(1 + v) for v in rows.diff_w]) and X[:, 1] == pytest.approx(rows.ca_a13)
    assert X[:, 2] == pytest.approx(osha_complaint_refit(rows, train)[0])
    assert np.abs(X[:, 2] - ladder.columns(rows, ["osha_complaint"], ~train)[:, 0]).max() > 1e-4


def test_both_models_use_the_rows_in_which_the_bundle_has_values():
    rows, y = table()
    gap = np.random.default_rng(2).random(len(rows)) < 0.2
    rows.loc[gap, "d_unemp"] = np.nan
    found, failed, usable = ladder.compare(rows, y, "M_E")
    year, offset, X = (rows.qidx // 4).to_numpy(), np.log(rows.estab_lag1.to_numpy()), model.terms(rows)
    assert not failed and (usable == ~gap).all()
    late, train = (year >= 2024) & ~gap, (year < 2024) & ~gap
    assert (np.isnan(found["log_score"]) == ~late).all()
    more = np.column_stack([X, rows.g_wage, rows.d_unemp])
    scores = [model.score(model.fit(M[train], offset[train], y[train]), M[late], offset[late], y[late]) for M in (X, more)]
    assert found["log_score"][late] == pytest.approx(scores[0] - scores[1], abs=1e-12)
    assert ladder.compare(rows, y, "M_D")[2].all()


def test_rolling_origins_use_earlier_years_only():
    rows, y = table()
    before = ladder.compare(rows, y, "M_W", period="rolling")[0]["log_score"]
    year = (rows.qidx // 4).to_numpy()
    assert (np.isnan(before) == ((year < 2018) | (year > 2023))).all()
    changed, z = rows.copy(), y.copy()
    changed.loc[year > 2020, "osha_complaint_n"] += 9
    z[year > 2020] += 3
    after = ladder.compare(changed, z, "M_W", period="rolling")[0]["log_score"]
    old = (year >= 2018) & (year <= 2020)
    assert after[old] == pytest.approx(before[old], abs=1e-12) and not np.allclose(after[year == 2021], before[year == 2021])


def test_a_real_effect_gives_a_gain():
    rows, y = table(3, effect=1.0)
    found = ladder.compare(rows, y, "M_D")[0]
    assert np.nanmean(found["log_score"]) > 0.01 and np.nanmean(found["rps"]) > 0


@pytest.mark.parametrize("dispersion", [0.0, 1.7])
def test_rps(dispersion):
    mean, y = np.array([0.02, 0.5, 6.0, 1.0]), np.array([0, 3, 2, 40])
    X = np.eye(4)
    got = ladder.rps((np.log(mean), dispersion, True), X, np.zeros(4), y)
    for i in range(4):
        p = np.exp(model.log_probability(np.arange(400), np.full(400, math.log(mean[i])), dispersion))
        assert got[i] == pytest.approx(math.fsum((np.cumsum(p) - (np.arange(400) >= y[i])) ** 2), abs=1e-8)
    b = np.log(mean)
    b[1] = np.nan
    assert np.isnan(ladder.rps((b, dispersion, True), X, np.zeros(4), y)).tolist() == [False, True, False, False]


def test_rps_ends_for_a_mean_beyond_the_numbers_of_the_computer():
    with pytest.raises(FloatingPointError):
        ladder.rps((np.array([math.log(2000)]), 0.0, True), np.eye(1), np.zeros(1), np.array([0]))


def test_observed_petitions_are_refused_before_registration():
    rows, y = table()
    with pytest.raises(SystemExit, match="A1"):
        ladder.compare(rows, np.asarray(y).view(np.ndarray), "M_X")
