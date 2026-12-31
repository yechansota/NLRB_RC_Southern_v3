"""Gate G5: how often the confirmatory comparison finds an effect of a given size (PROTOCOL section 10).

    python -m src.look <entry> src.g5_precision data/raw data/raw/nlrb/nlrb.db

M0 is fitted to the RC and RM petitions of 2015-2023, which the protocol allows. No model with a predictor meets them (A1). All other
petitions here are simulated: the means of M0, times the assumed rate ratio for each standard deviation of ln(1 + `diff_w`), scaled so
that the expected total is the observed one. The numbers of recent starts and of establishments stay as they were.

In each replication M0 and M_D are fitted to simulated petitions of 2015-2023. They score a simulated holdout, the counties and
quarters of 2022-2023 once more with new petitions, and in the rolling origins the simulated years 2018 to 2023. Power is the share
of replications in which the interval of the gain lies above zero. A rate ratio of 1.00 shows how often this happens by chance.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src import sealed, stage1_model as model
from src.campaigns import training_cases
from src.look import ROOT
from src.missing_state import sealed_table
from src.pair_check import exact
from src.panel_predictors import lag, qcew_part, skeleton
from src.petition_county import SEALED_FROM
from src.snapshot import pinned, problem
from src.stage1_panel import CELL, outcomes, recent_starts

QUARTERS = range(model.FIRST, SEALED_FROM * 4)      # 2015Q1 to 2023Q4
LEVELS = (0.95, 0.975)


def cells(raw, database):
    """(counties and quarters of 2015-2023 with the offset, the recent starts and the observed petitions, lines that name the files)."""
    cases, files = training_cases(raw, database)
    spans, spans_file = sealed_table(raw, "cluster_starts_2013_2025.csv.b64")
    spans = spans[spans.cluster_start < str(SEALED_FROM)]
    qcew = qcew_part(raw)
    fips = sorted(qcew.fips.unique())
    p = skeleton(fips).merge(qcew[[*CELL, "estab"]], on=CELL, how="left", validate="one_to_one")
    p["offset"], p["county"] = np.log(lag(p, "estab", 1)), p.fips.factorize()[0]
    p = p[p.qidx.isin(QUARTERS)].merge(recent_starts(raw, spans, fips, QUARTERS), on=CELL, validate="one_to_one")
    y = outcomes(cases.assign(employer="")).petitions
    y = y[y.index.get_level_values("qidx") >= QUARTERS[0]]
    p["petitions"] = y.reindex(pd.MultiIndex.from_frame(p[CELL]), fill_value=0).to_numpy()
    if p.petitions.sum() != y.sum() or not np.isfinite(p.offset).all():
        raise ValueError("petitions outside the panel, or a county without a number of establishments")
    return p, [*files, spans_file]


def scaled(log_mean, total):
    """Means with the given sum."""
    mean = np.exp(log_mean)
    return mean * total / mean.sum()


def gains(X, offset, train, test, y, scored):
    """Log-score gain of M_D over M0 in the cells `test` with the petitions `scored`, both fitted to the petitions `y` of the cells
    `train`; and how many of the two fits did not converge. The last column of `X` belongs to `diff_w`."""
    fits = [model.fit(X[train][:, :-1], offset[train], y), model.fit(X[train], offset[train], y)]
    gain = model.score(fits[0], X[test][:, :-1], offset[test], scored) - model.score(fits[1], X[test], offset[test], scored)
    return gain, sum(not converged for _, _, converged in fits)


def study(p, X, log_mean, dispersion, plan, rng):
    """One simulated study: {"holdout" and "rolling": [the interval of the gain lies above zero, for each level]}, the number of fits
    that did not converge, the number of cells without a forecast. An interval with such a fit does not count as above zero."""
    year, county, offset, late = p.year.to_numpy(), p.county.to_numpy(), p.offset.to_numpy(), p.year.isin(plan["holdout"]).to_numpy()
    y = model.draw(rng, scaled(log_mean, p.petitions.sum()), dispersion)
    new = model.draw(rng, scaled(log_mean[late], p.petitions[late].sum()), dispersion)
    samples = model.shares_of_counties(county.max() + 1, plan["draws"], rng)
    above = lambda gain, where, failed: [not failed and model.interval(gain, county[where], samples, v)[0] > 0 for v in LEVELS]
    held, failed = gains(X, offset, year < SEALED_FROM, late, y, new)
    rolled, tested, broken = np.full(len(p), np.nan), np.isin(year, plan["origins"]), 0
    for t in plan["origins"]:
        rolled[year == t], more = gains(X, offset, year < t, year == t, y[year < t], y[year == t])
        broken += more
    return ({"holdout": above(held, late, failed), "rolling": above(rolled[tested], tested, broken)}, failed + broken,
            int(np.isnan(held).sum() + np.isnan(rolled[tested]).sum()))


def settings(config=ROOT / "config" / "prereg.yaml"):
    """What prereg.yaml fixes for the simulation."""
    config = yaml.safe_load(Path(config).read_text(encoding="utf-8"))
    own = config["feasibility"]["precision_simulation"]
    return {"effects": own["irr_per_sd"], "chance": own["irr_false_alarms"], "studies": own["replications"], "seed": own["seed"],
            "holdout": own["holdout_size_proxy_years"], "least": own["power_threshold"], "decides": own["irr_decides"],
            "origins": config["evaluation"]["rolling_origin"]["test_years"], "draws": config["evaluation"]["bootstrap"]["draws"]}


def together(holdout, rolling):
    """Which of the two results lies above zero if both are judged by the rule of Holm: the 97.5% intervals first, and if one of them
    lies above zero, the 95% interval of the other."""
    return holdout[1] or (rolling[1] and holdout[0]), rolling[1] or (holdout[1] and rolling[0])


def run(raw, database):
    """Lines to print."""
    p, files = cells(raw, database)
    plan, X, y = settings(), model.terms(p), p.petitions.to_numpy()
    m0 = model.fit(X, p.offset.to_numpy(), y)
    log_mean = model.forecast(m0, X, p.offset.to_numpy())
    if not m0[2] or np.isnan(log_mean).any():
        raise SystemExit("M0 did not converge, or a state has no petition")
    z = np.log1p(p.diff_w.to_numpy())
    z = (z - z.mean()) / z.std()
    X, n, late = np.column_stack([X, z]), plan["studies"], p.year.isin(plan["holdout"])
    lines = [f"M0, fitted to {y.sum()} petitions of {p.year.min()}-{p.year.max()} in {len(p)} counties and quarters: dispersion "
             f"{m0[1]:.2f}",
             f"Simulated studies: {n} for each rate ratio; in each, {plan['draws']} samples of the {p.county.nunique()} counties; "
             f"petitions expected in the training years {y.sum()}, in the holdout {y[late].sum()} (as in {plan['holdout'][0]}-"
             f"{plan['holdout'][-1]})",
             "Share of the studies whose interval lies above zero, with the 95% interval of this share"]
    text = lambda k: f"{k / n:.1%} [{exact(k / n, n)[0]:.1%}, {exact(k / n, n)[1]:.1%}]"
    power, failed, blank = {}, 0, 0
    for ratio in [plan["chance"], *plan["effects"]]:
        found = [study(p, X, log_mean + np.log(ratio) * z, m0[1], plan, np.random.default_rng([plan["seed"], round(100 * ratio), i]))
                 for i in range(n)]
        failed, blank = failed + sum(f[1] for f in found), blank + sum(f[2] for f in found)
        alone = {k: sum(f[0][k][0] for f in found) for k in ("holdout", "rolling")}
        both = np.array([together(f[0]["holdout"], f[0]["rolling"]) for f in found])
        power[ratio] = alone["holdout"] / n
        lines.append(f"  rate ratio {ratio:.2f}: holdout {text(alone['holdout'])}; rolling origins {text(alone['rolling'])}; judged "
                     f"together: holdout {both[:, 0].mean():.1%}, rolling origins {both[:, 1].mean():.1%}, at least one "
                     f"{text(int(both.any(axis=1).sum()))}")
    reached = power[plan["decides"]]
    return [*lines, f"G5, power in the holdout at a rate ratio of {plan['decides']} (limit {plan['least']:.0%}): {reached:.1%}: "
            + ("enough, the holdout stays the only primary comparison" if reached >= plan["least"] else
               "too low, the pooled gain of the rolling origins becomes the second primary result"),
            f"  fits that did not converge: {failed} of {(len(plan['effects']) + 1) * n * 2 * (len(plan['origins']) + 1)}; counties and "
            f"quarters without a forecast, because their state had no petition in the training years: {blank}", "", *files]


def main(raw, database):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    print("\n".join(sealed.quietly(run, raw, database)))


if __name__ == "__main__":
    main(*sys.argv[1:])
