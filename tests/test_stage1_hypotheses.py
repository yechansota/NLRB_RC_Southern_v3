"""H1, H2 and the placebo checks on invented counties, starts and petitions."""
import math

import numpy as np
import pandas as pd
import pytest

from src import stage1_hypotheses as h, stage1_model as model
from src.panel_predictors import qidx
from src.stage1_ladder import compare
from tests.test_stage1_ladder import table


def test_explanatory_model_solves_its_equations():
    rows, y = table(4)
    y[(rows.qidx == rows.qidx.min() + 5) | (rows.fips.str[:2] == "45")] = 0          # a quarter and a state without a petition
    rows["ring_0_50"], rows["ring_50_150"] = rows.diff_w, rows.ca_a13
    b, cov, converged = h.explain(rows, y, ["ring_0_50", "ring_50_150"])
    keep = ((rows.qidx <= int(qidx(2023, 4))) & (rows.qidx != rows.qidx.min() + 5) & (rows.fips.str[:2] != "45")).to_numpy()
    r, z = rows[keep], np.asarray(y)[keep]
    X = np.column_stack([pd.get_dummies(r.fips.str[:2]), pd.get_dummies(r.qidx).iloc[:, 1:], r.own_lag, r.ring_0_50, r.ring_50_150]).astype(float)
    full = h.poisson(z, X, np.log(r.estab_lag1.to_numpy()))[0]
    mean = np.exp(model.product(X, full)) * r.estab_lag1.to_numpy()
    assert converged and b == pytest.approx(full[-2:], abs=1e-8) and np.abs(model.product(X.T, z - mean)).max() < 1e-5
    bread, meat = np.linalg.inv(model.product(X.T * mean, X)), 0
    for f in r.fips.unique():
        s = ((X * (z - mean)[:, None])[(r.fips == f).to_numpy()]).sum(axis=0)
        meat = meat + np.outer(s, s)
    g = r.fips.nunique()
    assert cov == pytest.approx((model.product(model.product(bread, meat), bread) * g / (g - 1))[-2:, -2:], rel=1e-6)


def test_explanatory_model_ignores_the_holdout_and_refuses_observed_petitions():
    rows, y = table(5)
    z = y.copy()
    z[(rows.qidx >= int(qidx(2024, 1))).to_numpy()] += 50
    assert h.explain(rows, y, ["diff_w"])[0] == pytest.approx(h.explain(rows, z, ["diff_w"])[0], abs=1e-12)
    with pytest.raises(SystemExit, match="A1"):
        h.explain(rows, y.view(np.ndarray), ["diff_w"])


def test_difference_and_holm():
    fitted = (np.array([0.5, 0.2]), np.array([[0.04, 0.01], [0.01, 0.03]]), True)
    d, se, p = h.difference(fitted, two_sided=False)
    assert (d, se) == pytest.approx((0.3, math.sqrt(0.05))) and p == pytest.approx(0.5 * math.erfc(d / se / math.sqrt(2)))
    assert h.difference(fitted, two_sided=True)[2] == pytest.approx(2 * p)
    assert h.difference((fitted[0][::-1], fitted[1][::-1, ::-1], True), False)[2] == pytest.approx(1 - p)
    assert h.difference((fitted[0], fitted[1], False), True)[2] == 1 and h.difference((fitted[0], 0 * fitted[1], True), True)[2] == 1
    assert h.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06]) and h.holm([0.5, 1, 0.6]).tolist() == [1, 1, 1]


def test_rings():
    km = np.array([[0, 50, 50.1, 150], [50, 0, 150.1, 0], [50.1, 150.1, 0, 20], [150, 0, 20, 0]], float)
    own = np.array([[1, 0], [10, 1], [100, 2], [1000, 3]], float)
    got = h.rings(km, own)
    assert got["ring_0_50"].tolist() == [10, 1, 1001, 3, 1000, 3, 110, 3]
    assert got["ring_50_150"].tolist() == [1100, 5, 0, 0, 1, 0, 1, 0]


def spans(rows):
    return pd.DataFrame(rows, columns=["cluster_start_case", "cluster_start", "cluster_start_county", "known_from", "gone_on"])


def test_lead_is_diff_w_of_quarter_t_plus_5():
    s = spans([("a", "2016-02-01", "01001", "2016-02-01", ""), ("b", "2017-01-05", "01001", "2017-01-05", "2017-06-01"),
               ("c", "2017-12-30", "01001", "2017-12-30", "")])
    near, q = np.array([[0, 0.5], [0.5, 0]]), range(int(qidx(2015, 4)), int(qidx(2017, 1)) + 1)
    got = h.lead(near, s, ["01001", "01003"], q).reshape(2, -1)
    assert got[0].tolist() == [0] * 6 and got[1].tolist() == [0.5, 0.5, 0, 0, 0.5, 0.5]      # 2015Q4 to 2017Q1
    later = range(q[0] + 5, q[-1] + 6)
    assert got == pytest.approx(model.product(near, h.window_starts(s, ["01001", "01003"], later)))


def test_permuted_places_stay_in_their_state():
    fips = ["01001", "01003", "01005", "13001", "13003"]
    near = np.arange(25.0).reshape(5, 5)
    near = near + near.T
    seen = set()
    for seed in range(40):
        got = h.permuted(near, fips, np.random.default_rng(seed))
        place = [int(np.flatnonzero(np.diag(near) == v)[0]) for v in np.diag(got)]
        assert sorted(place[:3]) == [0, 1, 2] and sorted(place[3:]) == [3, 4] and (got == near[np.ix_(place, place)]).all()
        seen.add(tuple(place))
    assert len(seen) == 12


def test_permutation_starts_from_the_gain_of_m_d():
    rows, y = table(6)
    rows["own_lag"] = rows.own_lag.astype(float)
    near = np.random.default_rng(1).random((60, 60))
    np.fill_diagonal(near, 0)
    rows["diff_w"] = model.product(near, rows.own_lag.to_numpy().reshape(60, -1)).ravel()
    observed, drawn = h.permutation(rows, y, near, 2, 20261224)
    assert observed == pytest.approx(np.nanmean(compare(rows, y, "M_D", period="rolling")[0]["log_score"]), abs=1e-12)
    assert len(set(drawn) | {observed}) == 3 and (drawn == h.permutation(rows, y, near, 2, 20261224)[1]).all()


def test_families():
    row = lambda u, day="2016-05-01", county="01001": (u, day, county)
    p = pd.DataFrame([row("A")] * 3 + [row("B")] * 2 + [row("B", "2024-01-01"), row("B", "2014-12-31"), row("B", county=None)] + [row("")] * 5
                     + [row("C", "2023-12-31")] * 3, columns=["union", "date_filed", "county_fips"])
    assert h.families(p, 3) == ["A", "C"]


def test_family_starts_and_matrices():
    s = spans([("a1", "2016-02-01", "01001", "2016-02-01", ""), ("a2", "2016-02-01", "01003", "2016-02-01", ""),
               ("x1", "2016-02-01", "01001", "2016-02-01", ""), ("y1", "2016-02-01", "13001", "2016-02-01", ""), ("n", "2016-02-01", "13001", "2016-02-01", "")])
    union, fips, q = pd.Series({"a1": "A", "a2": "A", "x1": "X", "y1": "Y"}), ["01001", "01003", "13001"], [int(qidx(2016, 2)), int(qidx(2017, 2))]
    starts = h.family_starts(s, union, ["A"], fips, q)
    assert starts.tolist() == [[[1, 0], [1, 0], [0, 0]], [[1, 0], [0, 0], [2, 0]]]
    near = np.array([[0, 0.5, 0.1], [0.5, 0, 0.2], [0.1, 0.2, 0]])
    rows, M_D, H1 = h.family_matrices(starts, near, fips, q)
    first = rows.qidx == q[0]
    assert rows.fips[first].tolist() == fips * 2
    k = model.POST + 1
    e = lambda M, c: np.expm1(M[first.to_numpy(), c])
    # own_lag same and other, region_lag same and other; the pool has no start of the same union
    assert e(H1, k) == pytest.approx([1, 1, 0, 0, 0, 0]) and e(H1, k + 1) == pytest.approx([1, 0, 2, 2, 1, 2])
    assert e(H1, k + 2) == pytest.approx([2, 2, 2, 0, 0, 0]) and e(H1, k + 3) == pytest.approx([3, 3, 3, 5, 5, 5])
    assert H1[first, k + 4].tolist() == [1, 1, 1, 0, 0, 0] and (M_D[:, :-1] == H1[:, :-2]).all()
    total = model.product(near, [2, 1, 2])
    assert e(M_D, -1) == pytest.approx([*total, *total])
    assert e(H1, -2) == pytest.approx([*model.product(near, [1, 1, 0]), 0, 0, 0]) and e(H1, -1) == pytest.approx([*model.product(near, [1, 0, 2]), *total])
    assert (H1[~first.to_numpy(), k:k + 4] == 0).all()


def test_bootstrap_p():
    gain, county = np.array([1.0, 3.0, np.nan, -1.0]), np.array([0, 0, 1, 1])
    samples = np.array([[1, 1], [2, 0], [0, 2], [2, 0]], float)      # means 1, 2, -1, 2; observed 1
    assert h.bootstrap_p(gain, county, samples) == pytest.approx(3 / 5)


def test_h3_uses_the_code_of_the_other_hypotheses():
    rows, y = table(7)
    draw = np.random.default_rng(1)
    rows["diff_win"], rows["diff_loss"] = draw.gamma(1, 2, len(rows)), draw.gamma(1, 2, len(rows))
    d, se, p = h.difference(h.explain(rows, y, ["diff_win", "diff_loss"]), two_sided=True)
    found, failed, _ = compare(rows, y, ("diff_win", "diff_loss"), over="M_D")
    year, offset, X = (rows.qidx // 4).to_numpy(), np.log(rows.estab_lag1.to_numpy()), model.terms(rows)
    late, scores = year >= 2024, []
    for names in (["diff_w"], ["diff_win", "diff_loss"]):
        M = np.column_stack([X, np.log1p(rows[names])])
        scores.append(model.score(model.fit(M[~late], offset[~late], y[~late]), M[late], offset[late], y[late]))
    assert se > 0 and 0 < p <= 1 and not failed and found["log_score"][late] == pytest.approx(scores[0] - scores[1], abs=1e-12)
