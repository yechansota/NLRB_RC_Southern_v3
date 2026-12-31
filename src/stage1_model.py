"""Stage 1 forecasting models: terms, NB2 fit, log score and the interval of a gain (PROTOCOL sections 4 and 8).

A model is M0 with or without predictors of config/prereg.yaml. Coefficients and dispersion are fitted together by maximum
likelihood, for each model on its own, to the training rows only. Numbers of recent starts enter as ln(1 + number) (A26).

A state without a petition in the training rows has no estimate. Its cells get no forecast from any model and are left out of the
gain; the scripts count them.

Before registration M0 is the only model that may be fitted to observed numbers of petitions (A1). `fit` refuses every other one,
unless the numbers were drawn by `draw`.
"""
import numpy as np

from src.panel_predictors import qidx
from src.petition_county import STATE_FIPS
from src.snapshot import registered

FIRST, POST_CEMEX = int(qidx(2015, 1)), int(qidx(2023, 3))      # prereg.yaml scope.training_years, stage1.post_cemex_start
STATES = list(STATE_FIPS.values())
POST = len(STATES) + 4                                          # column of `PostCemex` in `terms`
TERMS = POST + 3                                                # columns of `terms`
CLOSE = 1e-9                                                    # a fit ends when no step is longer


def product(a, b):
    """Matrix product. The library that NumPy uses on some Apple computers reports divisions by zero in correct products, so these
    reports are switched off, and a product of finite numbers that is not finite ends the script instead."""
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        c = np.matmul(a, b)
    if not np.isfinite(c).all() and np.isfinite(a).all() and np.isfinite(b).all():
        raise FloatingPointError("a matrix product of finite numbers is not finite")
    return c


class Simulated(np.ndarray):
    """Numbers of petitions that were drawn from a model, not observed."""


def draw(rng, mean, dispersion):
    """Simulated numbers of petitions with these means under NB2: variance = mean + dispersion * mean^2."""
    rate = rng.gamma(1 / dispersion, dispersion * mean) if dispersion > 0 else mean
    return rng.poisson(rate).view(Simulated)


def terms(rows):
    """Matrix of the terms of M0 without the offset, one row for each row of `rows` (fips, qidx, own_lag, region_lag): one constant for
    each state, trend in years, quarters 2 to 4, `PostCemex`, ln(1 + `own_lag`), ln(1 + `region_lag`) (A26)."""
    q, state = rows.qidx.to_numpy(), rows.fips.str[:2].to_numpy()
    return np.column_stack([*(state == s for s in STATES), (q - FIRST) / 4, q % 4 == 1, q % 4 == 2, q % 4 == 3, q >= POST_CEMEX,
                            np.log1p(rows.own_lag), np.log1p(rows.region_lag)]).astype(float)


@np.errstate(invalid="ignore")
def log_probability(y, log_mean, dispersion):
    """ln p(y) under NB2, for each cell; Poisson if the dispersion is 0. The log score is its negative."""
    y, j = np.asarray(y), np.arange(np.max(y, initial=0))
    ways = np.concatenate([[0.0], np.cumsum(np.log1p(dispersion * j) - np.log1p(j))])[y]     # sum of ln((1 + a j) / (1 + j)), j < y
    # ln(1 + a * mean) / a, or the mean itself, without an overflow for large means
    spread = np.logaddexp(0, log_mean + np.log(dispersion)) / dispersion if dispersion > 0 else np.exp(log_mean)
    return ways + y * log_mean - (dispersion * y + 1) * spread


def _dispersion(y, mean, a):
    """The dispersion that fits best for given means, by Newton steps in its logarithm from the value `a` > 0; 0 if it vanishes."""
    j = np.arange(np.max(y))
    part = lambda values: np.concatenate([[0.0], np.cumsum(values)])[y].sum()                  # sum over j < y, then over the cells
    for _ in range(50):
        x, log = 1 + a * mean, np.log1p(a * mean)
        first = part(j / (1 + a * j)) + np.sum(log / a ** 2 - (y + 1 / a) * mean / x)           # of the log likelihood in a
        second = -part((j / (1 + a * j)) ** 2) + np.sum(2 * mean / (a ** 2 * x) - 2 * log / a ** 3 + (y + 1 / a) * (mean / x) ** 2)
        bend = first + a * second                                                               # second derivative in ln a, over a
        step = np.clip(-first / bend if bend < 0 else np.sign(first), -1, 1)
        a = a * np.exp(step)
        if abs(step) < CLOSE or a < 1e-8:
            break
    return a if a >= 1e-8 else 0.0


@np.errstate(over="ignore", invalid="ignore")
def nb2(y, X, offset, most=60):
    """(coefficients, dispersion, converged) by maximum likelihood. Newton steps for the coefficients with the dispersion held fixed,
    and the best dispersion for these coefficients, in turn until neither moves. The dispersion is 0 if the counts vary no more than
    Poisson counts."""
    y, a = np.asarray(y), 0.0
    b = np.linalg.lstsq(X, np.full(len(y), np.log(y.sum() / np.exp(offset).sum())), rcond=None)[0]
    value = lambda b, a: log_probability(y, product(X, b) + offset, a).sum()
    for _ in range(most):
        mean, now = np.exp(product(X, b) + offset), value(b, a)
        x = 1 + a * mean
        try:
            step = np.linalg.solve(product(X.T * (mean * (1 + a * y) / x ** 2), X), product(X.T, (y - mean) / x))
        except np.linalg.LinAlgError:        # a coefficient that the rows do not determine
            break
        while not value(b + step, a) >= now - 1e-9 and np.abs(step).max() > CLOSE:
            step = step / 2                  # the log likelihood is concave in the coefficients, so a shorter step gains
        b, moved = b + step, np.abs(step).max()
        if moved > 1e-3:
            continue
        before, mean = a, np.exp(product(X, b) + offset)
        excess = np.sum((y - mean) ** 2 - y)                                                    # above 0 if the dispersion is
        if a > 0 or excess > 0:
            a = _dispersion(y, mean, a or max(excess / np.sum(mean ** 2), 1e-3))
        if moved < CLOSE and abs(a - before) <= CLOSE * max(a, 1):
            return b, a, True
    return b, a, False


def fit(X, offset, y):
    """The model with the columns `X`, those of M0 first: (coefficients, dispersion, converged). Without a training row after *Cemex*
    its term is left out, with the coefficient 0 (A2)."""
    if X.shape[1] != TERMS and not isinstance(y, Simulated) and not registered():
        raise SystemExit("refused: before registration only M0 is fitted to observed numbers of petitions (A1)")
    y = np.asarray(y)
    lost = [s for s in range(len(STATES)) if not y[X[:, s] == 1].sum()]
    rows = ~X[:, lost].any(axis=1)
    used = np.array([c for c in range(X.shape[1]) if c not in lost and (c != POST or X[rows, c].any())])
    b = np.zeros(X.shape[1])
    b[used], a, converged = nb2(y[rows], X[np.ix_(rows, used)], offset[rows])
    b[lost] = np.nan
    return b, a, converged


def forecast(fitted, X, offset):
    """Logarithm of the expected number of petitions in each row; missing for a state without an estimate."""
    known = np.isfinite(fitted[0])
    return np.where(X[:, ~known].any(axis=1), np.nan, product(X[:, known], fitted[0][known]) + offset)


def score(fitted, X, offset, y):
    """Log score of each row, lower is better; missing for a state without an estimate."""
    return -log_probability(np.asarray(y), forecast(fitted, X, offset), fitted[1])


def shares_of_counties(counties, draws, rng):
    """`draws` samples of the counties with replacement: how often each county is in each sample."""
    return rng.multinomial(counties, np.full(counties, 1 / counties), size=draws).astype(float)


def interval(gain, county, samples, level=0.95):
    """Percentile interval of the mean of `gain`. `county`: number of the county of each cell; `samples`: from `shares_of_counties`. A
    county is drawn with all its cells. Missing gains are left out."""
    there = ~np.isnan(gain)
    total = np.bincount(county[there], gain[there], minlength=samples.shape[1])
    cells = np.bincount(county[there], minlength=samples.shape[1])
    return np.percentile(product(samples, total) / product(samples, cells), [50 * (1 - level), 50 * (1 + level)])
