"""Invented studies: which baseline lets the comparison of M_D with M0 find spread between counties, and only spread (A26).

    python -m src.baseline_simulation [studies for each condition, 200 if not given] [CSV file for the single results]

No study data are read. The 467 counties and the distances between them are real, everything else is invented: numbers of
establishments, a rate for each county, and petitions drawn quarter by quarter from 2013 to 2025. Each invented study is analysed
like the real one: fit to 2015-2023, forecast of 2024-2025, and the rolling origins 2018 to 2023. It takes about 10 minutes on four
processors.

Conditions: four kinds of spread (`SPREADS`) times three ways in which the petitions of all counties change together (`LEVELS`). Three
baselines are compared (`BASELINES`). Without spread, the interval of the gain should lie above zero in at most 2.5% of the studies;
with spread, as often as possible. The size of the spread, 1.25 for each SD of `diff_w`, is the one that decides gate G5.
"""
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

from src import stage1_model as model
from src.look import ROOT
from src.panel_predictors import qidx
from src.petition_county import STATE_FIPS
from src.stage1_panel import CENTERS, nearness

RAW, SEED, WORLDS = ROOT / "data" / "raw", 20270102, 20
QUARTERS = np.arange(qidx(2013, 1), qidx(2025, 4) + 1)
START = 8                                       # columns before 2015Q1; spread begins there
PETITIONS, DISPERSION, RATIO = 600, 1.5, 1.25   # petitions expected 2015-2023 without spread; dispersion of NB2; rate ratio
SPREADS = {"none": "no spread",
           "factor": "the same factor for each SD of `diff_w`, up to 4 SD",
           "levels off": "a power of 1 + `diff_w`, so each further start adds less",
           "shares": "the same factor for each SD without a limit; the total of a quarter does not change"}
LEVELS = {"even": "3% more in each year",
          "steps": "1.5 times as many from 2021Q3, 1.9 times in 2024, 1.5 times in 2025, like the national numbers of 2022-2025",
          "random": "3% more in each year, and shocks of about 30% that fade over some quarters"}
BASELINES = ["counts", "logarithms", "logarithms and region_lag"]
RESULTS = ["holdout", "rolling", "either (Holm)", "all years"]


def places():
    """(codes of the counties, weights of `diff_w`)."""
    c = pd.read_csv(RAW / CENTERS, dtype=str, encoding="utf-8-sig")
    fips = sorted((c.STATEFP + c.COUNTYFP)[c.STATEFP.isin(STATE_FIPS.values())])
    return fips, nearness(RAW, fips)


FIPS, NEAR = places()
N = len(FIPS)
CLUSTERED = np.linalg.cholesky(NEAR + np.eye(N))      # gives numbers with the correlation exp(-km / 100)


def world(seed):
    """(establishments, share of the petitions) of each county. Large counties lie near each other, and so do counties with many
    petitions for their size."""
    rng = np.random.default_rng([SEED, seed])
    normal = lambda: rng.normal(size=N)
    size = np.exp(6.6 + 1.25 * (0.75 * normal() + 0.66 * model.product(CLUSTERED, normal())))
    share = size * np.exp(0.4 * model.product(CLUSTERED, normal()) + 0.3 * normal())
    return size, share / share.sum()


def expected(level, rng):
    """Expected number of petitions in all counties together, for each quarter, without spread."""
    year = QUARTERS / 4 - 2015
    log = 0.03 * year
    if level == "steps":
        log = np.log(np.select([year < 6.5, year < 9, year < 10], [1, 1.5, 1.9], 1.5))
    if level == "random":
        shock = rng.normal(0, 0.3, len(year))
        for t in range(1, len(year)):
            shock[t] = 0.9 * shock[t - 1] + np.sqrt(1 - 0.9 ** 2) * shock[t]
        log = log + shock
    return PETITIONS / 41 * np.exp(log)               # 41: sum of exp(0.03 * year) over the 36 quarters of 2015-2023


def petitions(spread, total, share, rng):
    """Numbers of petitions, counties in the rows and quarters in the columns."""
    yearly = 4 * total[START:START + 36].mean() * share
    usual = model.product(NEAR, yearly)
    middle, sd = usual.mean(), np.sqrt(usual.var() + model.product(NEAR ** 2, yearly).mean())      # of `diff_w` without spread
    power = np.log(RATIO) * (1 + middle) / sd
    effect = {"none": lambda d: np.ones(N), "factor": lambda d: RATIO ** np.minimum((d - middle) / sd, 4),
              "levels off": lambda d: ((1 + d) / (1 + middle)) ** power, "shares": lambda d: RATIO ** ((d - middle) / sd)}[spread]
    y = np.zeros((N, len(QUARTERS)), int)
    for t in range(len(QUARTERS)):
        e = np.ones(N)
        if t >= START:
            e = effect(model.product(NEAR, y[:, t - 4:t].sum(axis=1)))
            e = e / (model.product(share, e if spread == "shares" else effect(usual)))
        y[:, t] = model.draw(rng, total[t] * share * e, DISPERSION)
    return y


def study(job):
    """One invented study: for each baseline, whether the interval of the gain lies above zero, in the order of `RESULTS`, and the number
    of fits that did not converge. With such a fit no interval counts as above zero."""
    spread, level, i = job
    rng = np.random.default_rng([SEED, list(SPREADS).index(spread), list(LEVELS).index(level), i])
    size, share = world(i % WORLDS)
    y = petitions(spread, expected(level, rng), share, rng)
    own = np.stack([y[:, t - 4:t].sum(axis=1) for t in range(START, len(QUARTERS))], axis=1)
    rows = pd.DataFrame({"fips": np.repeat(FIPS, own.shape[1]), "qidx": np.tile(QUARTERS[START:], N), "own_lag": own.ravel(),
                         "region_lag": np.tile(own.sum(axis=0), N)})
    X, near, offset = model.terms(rows), model.product(NEAR, own).ravel(), np.repeat(np.log(size), own.shape[1])
    y, year, county = y[:, START:].ravel().view(model.Simulated), rows.qidx.to_numpy() // 4, np.repeat(np.arange(N), own.shape[1])
    logs = np.log1p(near)
    columns = {"counts": [X[:, :-2], rows.own_lag, near], "logarithms": [X[:, :-1], logs], "logarithms and region_lag": [X, logs]}
    samples, found = model.shares_of_counties(N, 999, rng), []
    for name in BASELINES:
        X = np.column_stack(columns[name])
        X[:, -1] = (X[:, -1] - X[year < 2024, -1].mean()) / X[year < 2024, -1].std()
        gain, failed, late, tested = np.full(len(y), np.nan), 0, year >= 2024, year >= 2018
        for t in [*range(2018, 2024), 2024]:
            train, test, scores = year < t, year == t if t < 2024 else late, []
            for M in (X[:, :-1], X):
                fitted = model.fit(M[train], offset[train], y[train])
                scores.append(model.score(fitted, M[test], offset[test], y[test]))
                failed += not fitted[2]
            gain[test] = scores[0] - scores[1]
        above = lambda where, level=0.95: not failed and model.interval(gain[where], county[where], samples, level)[0] > 0
        rolling = tested & ~late
        found.append([above(late), above(rolling), above(late, 0.975) or above(rolling, 0.975), above(tested), failed])
    return found


def main(studies=200, path=None):
    jobs = [(s, k, i) for s in SPREADS for k in LEVELS for i in range(int(studies))]
    with get_context("spawn").Pool() as pool:
        found = np.array(pool.map(study, jobs, chunksize=5), dtype=float)
    spread, level = np.array([j[0] for j in jobs]), np.array([j[1] for j in jobs])
    if path:
        rows = pd.MultiIndex.from_tuples([(*j, b) for j in jobs for b in BASELINES], names=["spread", "level", "study", "baseline"])
        pd.DataFrame(found.reshape(len(rows), -1).astype(int), rows, [*RESULTS, "failed fits"]).to_csv(path, lineterminator="\n")
    print(f"Invented studies: {studies} for each of {len(SPREADS)} kinds of spread times {len(LEVELS)} ways in which all counties change "
          f"together; seed {SEED}\nShare of the studies whose interval of the gain lies above zero. holdout: 2024-2025 alone; rolling: "
          "2018-2023 alone;\neither (Holm): at least one of these two, judged by the rule of Holm; all years: one gain for 2018-2025")
    groups = [("No spread, all", spread == "none"), ("No spread, all counties change together at random", (spread == "none") & (level == "random")),
              ("Spread, all", spread != "none")]
    groups += [(f"  {s} / {k}", (spread == s) & (level == k)) for s in SPREADS for k in LEVELS]
    for name, chosen in groups:
        print(f"\n{name} ({chosen.sum()} studies)\n  {'baseline':<26}" + "".join(f"{r:>15}" for r in [*RESULTS, "failed fits"]))
        for b, baseline in enumerate(BASELINES):
            shares = "".join(f"{v:>15.1%}" for v in found[chosen, b, :-1].mean(axis=0))
            print(f"  {baseline:<26}{shares}{found[chosen, b, -1].sum():>15.0f}")


if __name__ == "__main__":
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(name, "1")
    main(*sys.argv[1:])
