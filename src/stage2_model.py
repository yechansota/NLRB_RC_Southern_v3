"""Stage 2: how a campaign ends, forecast from what is known at its first petition (PROTOCOL sections 5 and 8).

Multinomial logit with `certified` as the reference. All models of Stage 2 have the same weak penalty: each coefficient but the
constants has a normal prior with mean 0 and SD 2.5, on columns scaled to SD 1 in the training rows (A28). Without it a union that
never won, or always, would have no finite coefficient. The rules for rows are those of Stage 1 (A27).

The functions print nothing and write no file. Fitting needs outcomes, which are sealed: before registration `fit` accepts simulated
outcomes only.
"""
import datetime

import numpy as np
import pandas as pd

from src import stage1_model as stage1
from src.campaigns import starts_between
from src.petition_county import STATE_FIPS
from src.snapshot import registered
from src.stage1_ladder import MODELS, TEST_YEARS, columns
from src.stage1_panel import quarter
from src.stage2_outcomes import ORDER, RULES

PRIOR_SD = RULES["penalty"]["sd"]
LEAST = 50              # PROTOCOL section 10: training campaigns in each class, and holdout campaigns for calibration bins
MOST_OPEN = 0.20        # PROTOCOL section 10
BINARY = ["certified", "not_certified"]


class Simulated(np.ndarray):
    """Outcomes that were drawn from a model, not observed."""


def nearby_starts(campaigns, spans, near, fips):
    """`diff_w` of Stage 2: weighted starts in other counties in the 365 days before the first petition, as they stood on the last of
    these days (A22). `campaigns`: date_filed and county_fips of the first petition; `near`: weights in the order of `fips`."""
    row, out = {f: i for i, f in enumerate(fips)}, np.full(len(campaigns), np.nan)
    day = lambda d, k: (datetime.date.fromisoformat(d[:10]) - datetime.timedelta(k)).isoformat()
    for i, (filed, county) in enumerate(zip(campaigns.date_filed, campaigns.county_fips)):
        if county in row:
            starts = starts_between(spans, day(filed, 365), day(filed, 1)).reindex(fips, fill_value=0)
            out[i] = stage1.product(near[row[county]], starts.to_numpy(float))
    return out


def terms(c, families, use_size=True):
    """Terms of M0 without the constant, one row for each campaign: states, trend in years, `PostCemex`, RM, `manufacturing` (three
    levels), union families, ln(number of employees). Each level has a column of its own, because the penalty settles what the constant
    leaves open."""
    q, state = quarter(c.date_filed), c.county_fips.str[:2]
    levels = [*(state == s for s in STATE_FIPS.values()), (q - stage1.FIRST) / 4, q >= stage1.POST_CEMEX, c.case_type == "RM",
              *(c.manufacturing == m for m in RULES["manufacturing_levels"]), *(c.union == u for u in families), ~c.union.isin(families)]
    return np.column_stack([*levels, *([np.log(c.employees)] if use_size else [])]).astype(float)


def probabilities(b, X):
    """Probability of each class, the reference first. `b`: classes but the first in the rows, the constant in the first column."""
    eta = np.column_stack([np.zeros(len(X)), b[:, 0] + stage1.product(X, b[:, 1:].T)])
    eta = eta - eta.max(axis=1, keepdims=True)
    return np.exp(eta) / np.exp(eta).sum(axis=1, keepdims=True)


def fit(X, y, classes, most=100):
    """(coefficients, middle, scale, converged): the penalized maximum likelihood, by Newton steps. `y`: number of the class. A column that
    does not vary in the training rows gets the coefficient 0."""
    if not isinstance(y, Simulated) and not registered():
        raise SystemExit("refused: outcomes of campaigns are sealed until the study is registered (PROTOCOL section 9)")
    y, middle, scale = np.asarray(y), X.mean(axis=0), X.std(axis=0)
    varies = scale > 1e-12
    scale = np.where(varies, scale, np.inf)
    Z = (X - middle) / scale
    D, k = np.column_stack([np.ones(len(X)), Z]), classes - 1
    n = D.shape[1]
    hit = (y[:, None] == np.arange(1, classes)).astype(float)
    weight = np.tile(np.r_[0.0, np.full(n - 1, 1 / PRIOR_SD ** 2)], k)
    value = lambda b: np.log(probabilities(b, Z)[np.arange(len(y)), y]).sum() - 0.5 * (weight * b.ravel() ** 2).sum()
    b = np.zeros((k, n))
    for _ in range(most):
        p = probabilities(b, Z)[:, 1:]
        slope = stage1.product((hit - p).T, D).ravel() - weight * b.ravel()
        bend = np.diag(weight)
        for i in range(k):
            for j in range(k):
                bend[i * n:(i + 1) * n, j * n:(j + 1) * n] += stage1.product(D.T * (p[:, i] * ((i == j) - p[:, j])), D)
        try:
            step = np.linalg.solve(bend, slope).reshape(k, n)
        except np.linalg.LinAlgError:
            return b, middle, scale, False
        now = value(b)
        while not value(b + step) >= now - 1e-9 and np.abs(step).max() > stage1.CLOSE:
            step = step / 2
        b = b + step
        if np.abs(step).max() < stage1.CLOSE:
            return b, middle, scale, True
    return b, middle, scale, False


def forecast(fitted, X):
    b, middle, scale, _ = fitted
    return probabilities(b, (X - middle) / scale)


def log_score(p, y):
    return -np.log(p[np.arange(len(y)), np.asarray(y)])


def brier(p, y):
    """Sum over the classes of (probability - outcome)^2."""
    return ((p - np.eye(p.shape[1])[np.asarray(y)]) ** 2).sum(axis=1)


SCORES = {"log_score": log_score, "brier": brier}


def classes_of(outcome, training):
    """(names of the classes, number of the class of each campaign, -1 for `open`). `certified` against the rest if a class has fewer than 50 training
    campaigns (PROTOCOL section 10); the same classes then hold for every forecast."""
    names = ORDER if min((outcome[training] == name).sum() for name in ORDER) >= LEAST else BINARY
    number = {name: names.index(name) if name in names else 1 for name in ORDER} | {"open": -1}
    return names, outcome.map(number).to_numpy(int)


def holdout_years(c, late=tuple(TEST_YEARS["holdout"][0])):
    """Years of the holdout: only the first if more than 20% of the holdout campaigns are `open` (PROTOCOL section 10)."""
    share = (c.outcome[c.date_filed.str[:4].astype(int).isin(late)] == "open").mean()
    return list(late) if not share > MOST_OPEN else list(late[:1])


def predictors(c, panel, names, train_years_before):
    """The predictors `names` of each campaign: `diff_w` of its own (`nearby_starts`), the others from its county in the quarter of the first
    petition. The priors of `osha_complaint` rest on the county quarters before the year `train_years_before`."""
    county = [n for n in names if n != "diff_w"]
    out = {"diff_w": np.log1p(c.diff_w.to_numpy(float))}
    if county:
        values = columns(panel, county, (panel.qidx // 4 < train_years_before).to_numpy())
        table = pd.DataFrame(values, pd.MultiIndex.from_frame(panel[["fips", "qidx"]]), county)
        found = table.reindex(pd.MultiIndex.from_arrays([c.county_fips, quarter(c.date_filed)]))
        out |= {n: found[n].to_numpy() for n in county}
    return np.column_stack([out[n] for n in names])


def compare(c, panel, name, families, period="holdout", use_size=True, simulated=False, without_last_year=False):
    """Gains of the model `name` over M0. `c`: one row for each campaign, with its outcome and the variables of its first petition. Left out
    are campaigns that are `open`, without a county, without a number of employees if that is used, or without a value of the bundle.
    Returns {gains: {score: gain in each row}, classes, y, p: forecast of the model, failed fits, usable rows}.
    `without_last_year`: the last training year is left out of the fit, because part of its outcomes became known in the test year."""
    year, base = c.date_filed.str[:4].astype(int).to_numpy(), terms(c, families, use_size)
    known = np.isfinite(base).all(axis=1) & c.county_fips.notna().to_numpy() & (c.outcome != "open").to_numpy()
    names, y = classes_of(c.outcome, (year < min(TEST_YEARS["holdout"][0])) & known)
    y = y.view(Simulated) if simulated else y
    tests = TEST_YEARS[period] if period == "rolling" else [holdout_years(c)]
    usable = known & np.isfinite(predictors(c, panel, MODELS[name], min(TEST_YEARS["holdout"][0]))).all(axis=1)
    found, p, failed = {s: np.full(len(c), np.nan) for s in SCORES}, np.full((len(c), len(names)), np.nan), 0
    for years in tests:
        train, test = (year < min(years) - without_last_year) & usable, np.isin(year, years) & usable
        more = np.column_stack([base, predictors(c, panel, MODELS[name], min(years))])
        fits = [fit(X[train], y[train], len(names)) for X in (base, more)]
        first, second = (forecast(f, X[test]) for f, X in zip(fits, (base, more)))
        failed += sum(not f[3] for f in fits)
        p[test] = second
        for s, score in SCORES.items():
            found[s][test] = score(first, y[test]) - score(second, y[test])
    return {"gains": found, "classes": names, "y": y, "p": p, "failed": failed, "usable": usable}


def calibration(p, y, groups):
    """For one class: (slope, table of mean forecast, share and number of campaigns). `p`: forecast; `y`: 0 or 1. Ten bins of about equal size
    by forecast, or one row for each group (state and year) if fewer than 50 campaigns ended in this class. The slope is that of a
    logit of `y` on the logit of `p`: 1 if the forecasts are right, below 1 if they are too extreme; missing if there is no finite one."""
    p, y = np.asarray(p, float), np.asarray(y)
    by = np.asarray(groups) if y.sum() < LEAST else np.minimum(np.argsort(np.argsort(p, kind="stable"), kind="stable") * 10 // len(p), 9)
    table = pd.DataFrame({"forecast": p, "share": y, "campaigns": 1}).groupby(by).agg({"forecast": "mean", "share": "mean", "campaigns": "sum"})
    x = np.log(p) - np.log1p(-p)
    x0, x1 = x[y == 0], x[y == 1]
    if not len(x0) or not len(x1) or x0.max() <= x1.min() or x1.max() <= x0.min():
        return np.nan, table
    X, b = np.column_stack([np.ones(len(x)), x]), np.zeros(2)
    value = lambda b: -np.logaddexp(0, np.where(y == 1, -1, 1) * stage1.product(X, b)).sum()
    for _ in range(100):
        m = 1 / (1 + np.exp(-stage1.product(X, b)))
        step = np.linalg.solve(stage1.product(X.T * (m * (1 - m)), X), stage1.product(X.T, y - m))
        while not value(b + step) >= value(b) - 1e-9 and np.abs(step).max() > stage1.CLOSE:
            step = step / 2
        b = b + step
        if np.abs(step).max() < stage1.CLOSE:
            return b[1], table
    return np.nan, table
