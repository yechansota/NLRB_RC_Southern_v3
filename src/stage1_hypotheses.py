"""H1, H2, the lead placebo and the spatial permutation (PROTOCOL section 7). H3 uses `explain` and `difference` as well; its two
variables need results of campaigns and are built with the code of Stage 2.

The functions print nothing and write no file. All of them join petitions with predictors, so before registration they work with drawn
numbers of petitions only (A1). The lead placebo for 2023 needs starts of 2024 and therefore waits for unsealing as well (A27).
"""
from statistics import NormalDist

import numpy as np
import pandas as pd

from src import stage1_model as model
from src.stage1_ladder import CONFIG, TEST_YEARS, gains
from src.snapshot import registered
from src.stage1_panel import quarter, window_starts

LAST = int(CONFIG["evaluation"]["holdout"]["train"][1]) * 4 + 3        # last quarter of the explanatory model
POOL = "other unions"


# ---------------------------------------------------------------------------------------------- explanatory model
def explain(rows, y, names):
    """PPML with state and year-quarter effects, `own_lag` and the columns `names` as numbers, offset ln(establishments), on the rows up
    to 2023: (coefficients of `names`, their covariance clustered by county, converged). States and quarters without a petition are
    left out, because PPML has no estimate for them."""
    if not isinstance(y, model.Simulated) and not registered():
        raise SystemExit("refused: before registration no predictor meets observed numbers of petitions (A1)")
    keep = (rows.qidx <= LAST).to_numpy()
    rows, y = rows[keep], np.asarray(y)[keep]
    state, q = rows.fips.str[:2].to_numpy(), rows.qidx.to_numpy()
    some = np.isin(state, np.unique(state[y > 0])) & np.isin(q, np.unique(q[y > 0]))
    rows, y, state, q = rows[some], y[some], state[some], q[some]
    dummies = [*(state == s for s in np.unique(state)), *(q == t for t in np.unique(q)[1:])]
    X = np.column_stack([*dummies, rows.own_lag, rows[list(names)]]).astype(float)
    offset, last = np.log(rows.estab_lag1.to_numpy()), len(names)
    size = np.abs(X).max(axis=0)
    size[size == 0] = 1
    b, converged = poisson(y, X / size, offset)
    if not converged:
        return np.full(last, np.nan), np.full((last, last), np.nan), False
    mean = np.exp(model.product(X / size, b) + offset)
    county, counties = pd.factorize(rows.fips)
    scores = np.zeros((len(counties), X.shape[1]))
    np.add.at(scores, county, (X / size) * (y - mean)[:, None])
    bread = np.linalg.inv(model.product((X / size).T * mean, X / size))
    half = model.product(scores, bread)
    cov = model.product(half.T, half) * len(counties) / (len(counties) - 1) / np.outer(size, size)
    return (b / size)[-last:], cov[-last:, -last:], True


def poisson(y, X, offset, most=60):
    """(coefficients, converged) of a Poisson model with a logarithmic link, by Newton steps."""
    b = np.linalg.lstsq(X, np.full(len(y), np.log(y.sum() / np.exp(offset).sum())), rcond=None)[0]
    value = lambda b: model.log_probability(y, model.product(X, b) + offset, 0).sum()
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(most):
            mean, now = np.exp(model.product(X, b) + offset), value(b)
            try:
                step = np.linalg.solve(model.product(X.T * mean, X), model.product(X.T, y - mean))
            except np.linalg.LinAlgError:
                return b, False
            while not value(b + step) >= now - 1e-9 and np.abs(step).max() > model.CLOSE:
                step = step / 2
            b = b + step
            if np.abs(step).max() < model.CLOSE:
                return b, True
    return b, False


def difference(explained, two_sided):
    """First coefficient minus the second: (difference, standard error, p value of the Wald test). Not estimable: p = 1."""
    b, cov, converged = explained
    variance = cov[0, 0] + cov[1, 1] - 2 * cov[0, 1]
    if not converged or not variance > 0:
        return np.nan, np.nan, 1.0
    d, se = b[0] - b[1], np.sqrt(variance)
    return d, se, 2 * NormalDist().cdf(-abs(d / se)) if two_sided else NormalDist().cdf(-d / se)


def holm(p):
    """Holm-adjusted p values, in the order of `p`."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    adjusted = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adjusted[np.argsort(order)]


# ---------------------------------------------------------------------------------------------- H2 and the placebos
def rings(km, own):
    """`ring_0_50` and `ring_50_150`: starts in counties at most 50 km away, and more than 50 but at most 150 km away. `own`: starts,
    counties in the rows. The county itself is in no ring, and the starts have no weights (A27)."""
    other = ~np.eye(len(km), dtype=bool)
    near, far = other & (km <= 50), (km > 50) & (km <= 150)
    return {"ring_0_50": model.product(near.astype(float), own).ravel(), "ring_50_150": model.product(far.astype(float), own).ravel()}


def lead(near, spans, fips, quarters):
    """`diff_lead`: `diff_w` with the starts of the quarters t+1 to t+4, as they stood at the end of t+4 (A22)."""
    return model.product(near, window_starts(spans, fips, quarters, window=(1, 4))).ravel()


def permuted(near, fips, rng):
    """`near` after the counties of each state have changed places at random."""
    state, place = np.array([f[:2] for f in fips]), np.arange(len(fips))
    for s in np.unique(state):
        place[state == s] = rng.permutation(place[state == s])
    return near[np.ix_(place, place)]


def permutation(rows, y, near, draws, seed):
    """Pooled rolling-origin gain of M_D over M0 with the real places, and with permuted places (`draws` values; missing if a fit did not
    converge). `rows`: counties one after the other, each with all quarters, in the order of `near`."""
    fips = rows.fips.unique()
    own = rows.own_lag.to_numpy(float).reshape(len(fips), -1)
    year, offset, base = rows.qidx.to_numpy() // 4, np.log(rows.estab_lag1.to_numpy()), model.terms(rows)

    def gain(weights):
        X = np.column_stack([base, np.log1p(model.product(weights, own).ravel())])
        found, failed = gains(lambda train: [base, X], offset, y, year, np.isfinite(offset), TEST_YEARS["rolling"])
        return np.nan if failed else np.nanmean(found["log_score"])
    rng = np.random.default_rng(seed)
    return gain(near), np.array([gain(permuted(near, fips, rng)) for _ in range(draws)])


# ---------------------------------------------------------------------------------------------- H1
def families(petitions, need):
    """Unions with a family of their own: at least `need` petitions with a county in 2015-2023."""
    quarters = quarter(petitions.date_filed)
    counted = petitions[petitions.county_fips.notna() & (petitions.union != "") & (quarters >= model.FIRST) & (quarters <= LAST)]
    size = counted.union.value_counts()
    return sorted(size.index[size >= need])


def family_starts(spans, union, own, fips, quarters):
    """Starts in the last four quarters: array of family, county, quarter; the family of the pooled unions is the last. `union`:
    national union of each case number; a cluster belongs to the union of the petition that starts it."""
    of = spans.cluster_start_case.map(union)
    parts = [window_starts(spans[of == u], fips, quarters) for u in own]
    return np.stack([*parts, window_starts(spans[~of.isin(own)], fips, quarters)])


def family_matrices(starts, near, fips, quarters):
    """The matrices of M_D and of the model of H1 for the rows family, county, quarter (A27). Both have the terms of M0 with `own_lag` and
    `region_lag` split into starts of the same union and of all others, and a constant for each union. Different unions are pooled in
    the last family, so none of its starts counts as one of the same union."""
    n, total = len(starts), starts.sum(axis=0)
    same = starts.copy()
    same[-1] = 0
    split = [same, total - same]
    logs = lambda v: np.log1p(v).ravel()
    region = [np.broadcast_to(v.sum(axis=1, keepdims=True), v.shape) for v in split]
    spread = [np.stack([model.product(near, part) for part in v]) for v in split]
    rows = pd.DataFrame({"fips": np.tile(np.repeat(fips, len(quarters)), n), "qidx": np.tile(np.asarray(quarters), n * len(fips)),
                         "own_lag": 0, "region_lag": 0})
    family = np.repeat(np.arange(n), len(fips) * len(quarters))
    base = np.column_stack([model.terms(rows)[:, :model.POST + 1], *(logs(v) for v in split + region),
                            *(family == f for f in range(n - 1))])
    both = np.broadcast_to(model.product(near, total), starts.shape)
    return rows, np.column_stack([base, logs(both)]), np.column_stack([base, *(logs(v) for v in spread)])


def bootstrap_p(gain, county, samples):
    """p value of H1: (1 + number of draws with gain_b - gain >= gain) / (draws + 1)."""
    there = ~np.isnan(gain)
    total = np.bincount(county[there], gain[there], minlength=samples.shape[1])
    cells = np.bincount(county[there], minlength=samples.shape[1])
    observed = total.sum() / cells.sum()
    drawn = model.product(samples, total) / model.product(samples, cells)
    return (1 + np.sum(drawn - observed >= observed)) / (len(samples) + 1)
