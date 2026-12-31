"""Invented studies: does the test of H1 stay silent when petitions do not follow earlier ones of the same union (A27)?

    python -m src.h1_simulation [studies for each condition, 200 if not given] [CSV file for the single results]

No study data are read. Counties, sizes and shares are those of src/baseline_simulation.py. Five invented unions and a group of small
ones file the petitions. Each union has counties of its own in which it files more often, and years in which it files more often
everywhere. Two ways to build the models are compared: `own_lag` and `region_lag` split into starts of the same union and of all
others, as in A27, or not split. The share of studies with p < 0.05 should be at most 5% unless petitions follow those of the same union. It takes about 6 minutes on
four processors.
"""
import os
import sys
from multiprocessing import get_context

import numpy as np
import pandas as pd

from src import baseline_simulation as base, stage1_model as model
from src.stage1_hypotheses import bootstrap_p, family_matrices

SEED, SHARES = 20270103, np.array([0.30, 0.20, 0.12, 0.10, 0.08, 0.20])       # of the unions; the last are the small ones together
SPREADS = {"none": "no spread", "any union": "petitions follow earlier ones nearby, whatever the union",
           "same union": "petitions follow earlier ones of the same union nearby"}
WAYS = ["split", "not split"]
POWER = 0.35                                    # exponent of 1 + nearby starts


def petitions(spread, share, rng):
    """Numbers of petitions: union, county, quarter. The expected total of a quarter does not depend on the spread."""
    n, quarters = base.N, len(base.QUARTERS)
    total = base.expected("even", rng)
    own = np.exp(0.5 * model.product(base.CLUSTERED, rng.normal(size=(n, len(SHARES)))).T + 0.5 * rng.normal(size=(len(SHARES), n)))
    shock = rng.normal(0, 0.4, (len(SHARES), quarters))
    for t in range(1, quarters):
        shock[:, t] = 0.8 * shock[:, t - 1] + 0.6 * shock[:, t]
    rate = own * share
    rate = SHARES[:, None] * rate / rate.sum(axis=1, keepdims=True)
    y = np.zeros((len(SHARES), n, quarters), int)
    for t in range(quarters):
        e = np.ones(rate.shape)
        if t >= base.START and spread != "none":
            before = y[:, :, t - 4:t].sum(axis=2)
            near = model.product(before, base.NEAR)
            if spread == "any union":
                near = np.broadcast_to(near.sum(axis=0), near.shape)
            else:
                near = np.concatenate([near[:-1], np.zeros((1, n))])           # small unions are different unions
            e = (1 + near) ** POWER
        now = rate * np.exp(shock[:, t])[:, None] * e
        y[:, :, t] = model.draw(rng, total[t] * now / now.sum(), base.DISPERSION)
    return y


def study(job):
    """One invented study: for each way, (p value of H1, mean gain, number of fits that did not converge)."""
    spread, i = job
    rng = np.random.default_rng([SEED, list(SPREADS).index(spread), i])
    size, share = base.world(i % base.WORLDS)
    y = petitions(spread, share, rng)
    quarters = base.QUARTERS[base.START:]
    starts = np.stack([y[:, :, t - 4:t].sum(axis=2) for t in range(base.START, y.shape[2])], axis=2).astype(float)
    rows, *split = family_matrices(starts, base.NEAR, base.FIPS, quarters)
    total = starts.sum(axis=0)
    k = model.POST + 1
    whole = [np.tile(np.log1p(v).ravel(), len(starts)) for v in (total, np.broadcast_to(total.sum(axis=0), total.shape))]
    plain = [np.column_stack([M[:, :k], *whole, M[:, k + 4:]]) for M in split]
    offset, county = np.tile(np.repeat(np.log(size), len(quarters)), len(starts)), np.tile(np.repeat(np.arange(base.N), len(quarters)), len(starts))
    y, late = y[:, :, base.START:].ravel().view(model.Simulated), rows.qidx.to_numpy() // 4 >= 2024
    samples, found = model.shares_of_counties(base.N, 999, rng), []
    for pair in (split, plain):
        fits = [model.fit(M[~late], offset[~late], y[~late]) for M in pair]
        first, second = (model.score(f, M[late], offset[late], y[late]) for f, M in zip(fits, pair))
        failed = sum(not f[2] for f in fits)
        found.append([1 if failed else bootstrap_p(first - second, county[late], samples), np.nanmean(first - second), failed])
    return found


def main(studies=200, path=None):
    jobs = [(s, i) for s in SPREADS for i in range(int(studies))]
    with get_context("spawn").Pool() as pool:
        found = np.array(pool.map(study, jobs, chunksize=5), dtype=float)
    if path:
        rows = pd.MultiIndex.from_tuples([(*j, w) for j in jobs for w in WAYS], names=["spread", "study", "way"])
        pd.DataFrame(found.reshape(len(rows), -1), rows, ["p", "gain", "failed fits"]).to_csv(path, lineterminator="\n")
    print(f"Invented studies: {studies} for each kind of spread; seed {SEED}\nShare of the studies with p < 0.05 in the test of H1\n")
    print(f"  {'':<62}" + "".join(f"{w:>12}" for w in WAYS) + f"{'failed fits':>14}")
    spread = np.array([j[0] for j in jobs])
    for s, text in SPREADS.items():
        part = found[spread == s]
        print(f"  {text:<62}" + "".join(f"{v:>12.1%}" for v in (part[:, :, 0] < 0.05).mean(axis=0)) + f"{part[:, :, 2].sum():>14.0f}")


if __name__ == "__main__":
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(name, "1")
    main(*sys.argv[1:])
