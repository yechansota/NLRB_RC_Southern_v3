"""Predictor-only checks of `osha_complaint` (no NLRB data). Usage: python -m src.osha_checks data/raw

1. Complaint groups (connected components): number, size and date span; groups without a county by year.
2. County assignment: HUD business ratio against 2020 ZCTA area-dominant county (HUD-filled), county-quarters
   2015-2023, on the raw rate per 1,000 establishments.
3. Distribution of the raw rate and of `osha_complaint` (ln empirical Bayes rate, A8), county-quarters 2015-2023,
   and the fitted state priors, also for each rolling-origin training window.
2024-2025 county values are not printed.
"""
import sys
import numpy as np
import pandas as pd

from src import panel_predictors as pp

YEARS = (2015, 2023)


def compare(h, z):
    """Share of county-quarters whose value differs, and correlations; h and z are aligned value arrays."""
    h, z = pd.Series(np.asarray(h, float)), pd.Series(np.asarray(z, float))
    changed = ~np.isclose(h, z, rtol=1e-12, atol=0, equal_nan=True)
    d = (h - z).abs()[changed]
    return {"n": len(h), "n_changed": int(changed.sum()), "share_changed": changed.mean(), "pearson": h.corr(z),
            "spearman": h.rank().corr(z.rank()), "median_abs_diff_changed": d.median(), "max_abs_diff": d.max()}


def distribution(x):
    x = pd.Series(np.asarray(x, float)).dropna()
    return {"n": len(x), "zero_share": (x == 0).mean(), "mean": x.mean(), "p50": x.quantile(.5), "p90": x.quantile(.9),
            "p99": x.quantile(.99), "max": x.max()}


def _show(title, d):
    print(title)
    for k, v in d.items():
        print(f"  {k}: {v:.4f}" if isinstance(v, float) else f"  {k}: {v}")


def main(raw):
    g = pp.osha_groups(raw)
    size = g.groupby("group").size()
    t = pd.to_datetime(g.open_date)
    span = t.groupby(g.group).agg(lambda s: (s.max() - s.min()).days)
    _show("complaint groups (2013-2025)", {"inspections": len(g), "groups": len(size), "groups_multi_inspection": int((size > 1).sum()),
          "largest_group": int(size.max()), "median_span_days_multi": float(span[size > 1].median()),
          "groups_span_over_365_days": int((span > 365).sum()), "max_span_days": int(span.max())})

    p = pp.build(raw)
    ev_z, _, n_grp = pp.osha_events(raw, "zcta")
    p["osha_zcta"] = 1000 * pp.window_sum(ev_z, p, -5, -2) / pp.lag(p, "estab", 1)
    ev_h, _, _ = pp.osha_events(raw, "hud")
    _show("groups without a county", {"hud": n_grp - int(ev_h.n.sum()), "zcta_hud_filled": n_grp - int(ev_z.n.sum())})
    _show("groups without a county by year (hud)", pp.unassigned_by_year(pp.first_inspections(raw)[0]))
    q = p[p.year.between(*YEARS)]
    _show("HUD vs ZCTA area-dominant county (HUD-filled), raw rate, 2015-2023", compare(q.osha_complaint_raw, q.osha_zcta))
    pos = (q.osha_complaint_raw > 0) | (q.osha_zcta > 0)
    _show("same, county-quarters with a nonzero value under either", compare(q.osha_complaint_raw[pos], q.osha_zcta[pos]))

    _show("raw rate distribution, 2015-2023 (per 1,000 establishments)", distribution(q.osha_complaint_raw))
    _show("osha_complaint = ln EB rate, 2015-2023", distribution(q.osha_complaint))
    for s, (a, b, mu, tau2) in sorted(p.attrs["osha_eb_priors"].items()):
        print(f"  prior state {s}: a {a:.4f} b {b:.2f} mean per 1,000 {1000 * mu:.4f} tau2 {tau2:.3e}")
    for origin in range(2018, YEARS[1] + 1):
        _, pri = pp.osha_complaint_refit(p, (p.year.between(YEARS[0], origin - 1)).to_numpy())
        print(f"  prior shape a, training {YEARS[0]}-{origin - 1}: " + ", ".join(f"{s} {v[0]:.2f}" for s, v in sorted(pri.items())))
    cut = q.osha_complaint_raw.quantile(.99)
    top = q[q.osha_complaint_raw > cut]
    tab = top.groupby("fips").agg(quarters=("qidx", "size"), max_value=("osha_complaint_raw", "max"), median_estab=("estab", "median"))
    print(f"top 1% of raw rate (> p99): {len(top)} county-quarters, {len(tab)} counties; median establishments "
          f"{top.estab.median():.0f} vs {q.estab.median():.0f} in all county-quarters")
    print(tab.sort_values(["quarters", "max_value"], ascending=False).round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1])
