"""Stage 1 comparisons of each model with M0: holdout and rolling origins, log score and RPS (PROTOCOL section 8).

The two models of a comparison are fitted to the same rows and score the same rows: those in which every variable of the bundle has a
value. `diff_w` always has one, so M_D is compared with M0 on all rows. The functions print nothing and write no file. Before
registration `stage1_model.fit` refuses every model but M0, unless the numbers of petitions were drawn.
"""
import numpy as np
import yaml

from src import stage1_model as model
from src.look import ROOT
from src.panel_predictors import osha_complaint_refit

CONFIG = yaml.safe_load((ROOT / "config" / "prereg.yaml").read_text(encoding="utf-8"))
MODELS = {name: terms[1:] for name, terms in CONFIG["models"].items() if name != "M0"}     # the first term is the baseline
TEST_YEARS = {"rolling": [[y] for y in CONFIG["evaluation"]["rolling_origin"]["test_years"]],
              "holdout": [CONFIG["evaluation"]["holdout"]["test"]]}
STARTS = ("diff_w", "diff_same", "diff_other", "ring_0_50", "ring_50_150", "diff_win", "diff_loss")     # enter as ln(1 + number) (A26, A27)


def columns(rows, names, train):
    """The predictors `names` as a forecast uses them. The priors of `osha_complaint` rest on the rows `train` (A8)."""
    values = {n: np.log1p(rows[n]) if n in STARTS else osha_complaint_refit(rows, train)[0] if n == "osha_complaint" else rows[n]
              for n in names}
    return np.column_stack([np.asarray(v, float) for v in values.values()])


def rps(fitted, X, offset, y):
    """Ranked probability score of each row under NB2: sum over k of (P(Y <= k) - 1[y <= k])^2; missing without a forecast."""
    y, mean, a = np.asarray(y), np.exp(model.forecast(fitted, X, offset)), fitted[1]
    out, left = np.where(np.isnan(mean), np.nan, 0.0), np.flatnonzero(~np.isnan(mean))
    p = np.exp(model.log_probability(np.zeros(len(left), int), np.log(mean[left]), a))
    below, k = p.copy(), 0
    while len(left):
        out[left] += (below - (y[left] <= k)) ** 2
        p = p * (1 + a * k) / (k + 1) * mean[left] / (1 + a * mean[left])
        k += 1
        if k > 100000:
            raise FloatingPointError("the probabilities of a forecast do not add up to one")
        going = (1 - below > 1e-9) | (y[left] >= k)
        left, p, below = left[going], p[going], below[going] + p[going]
    return out


def gains(design, offset, y, year, usable, tests):
    """Gain of the second model over the first in the rows of the years `tests`, a list of lists that are forecast one after the other,
    each from all years before it. `design(train)` gives the two matrices. Returns ({score: gain in each row, missing where not
    tested}, number of fits that did not converge)."""
    found, failed = {"log_score": np.full(len(y), np.nan), "rps": np.full(len(y), np.nan)}, 0
    for years in tests:
        train = year < min(years)
        fits, test = [], np.isin(year, years) & usable
        for X in design(train):
            fitted = model.fit(X[train & usable], offset[train & usable], y[train & usable])
            fits.append([f(fitted, X[test], offset[test], y[test]) for f in (model.score, rps)])
            failed += not fitted[2]
        for name, first, second in zip(found, *fits):
            found[name][test] = first - second
    return found, failed


def compare(rows, y, name, over="M0", period="holdout"):
    """Gains of the model `name` over the model `over`: (as in `gains`, the rows that both use). `rows`: the table of
    `stage1_panel.predictors`, in one order with `y`."""
    year, offset, base = rows.qidx.to_numpy() // 4, np.log(rows.estab_lag1.to_numpy()), model.terms(rows)
    lists = [[] if m == "M0" else list(MODELS.get(m, m)) for m in (over, name)]           # a tuple of terms may stand for a name
    usable = np.isfinite(offset)
    for names in filter(None, lists):
        usable &= np.isfinite(columns(rows, names, year < min(TEST_YEARS["holdout"][0]))).all(axis=1)
    design = lambda train: [np.column_stack([base, columns(rows, names, train)]) if names else base for names in lists]
    return *gains(design, offset, y, year, usable, TEST_YEARS[period]), usable
