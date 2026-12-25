"""County x quarter predictor panel (no NLRB data). Lags are joined on an integer quarter index (qidx), never by
row shifts (protocol §10.1, v2.3 §3.2). Definitions follow config/prereg.yaml `bundles`:

- offset `ln_estab_lag1`: ln QCEW private establishments at t-1.
- `g_wage`: ln AWW(t-1) - ln AWW(t-5); QCEW private all-industry average weekly wage; suppressed cells stay missing.
- `d_unemp`: rate(t-1) - rate(t-5); LAUS quarterly rate = 100 * mean unemployed / mean labor force (laus_clean);
  `laus_n_months_min` keeps the smallest month count used.
- `qwi_sep`: QWI `SepBegR` (beginning-of-quarter separation rate, 2*SepBeg/(Emp+EmpEnd); QWI 101 p. 13) at t-1,
  private, all industries. Status flags 1, 6 and 10 are used (A5, A9); 5, -1, -2 and 11 are missing; 7, 9, 12 are
  kept with `qwi_sep_distorted` = True. Any other flag, or a row that is not the A05 / all sexes / all ages total, is
  an error.
- `osha_complaint` (A8): ln of the empirical Bayes (Gamma-Poisson) rate of complaint groups per 1,000 establishments.
  Count y = complaint groups (private, insp_type B, insp_scope != D; inspections linked directly or through a chain of
  shared complaints rel_act_nr count once, at the earliest open date) in quarters t-5..t-2; exposure e = private
  establishments at t-1. Shrunk rate = (y + a) / (e + b), with a state-specific Gamma(a, b) prior fitted by
  exposure-weighted moments (A10) on predictor data of the training rows only (`eb_prior`). `osha_complaint_raw` (1000 * y / e) and
  `osha_complaint_log1p` (ln(1 + raw)) are kept for checks and sensitivity. In rolling origins the prior is refitted on
  each origin's training years (`osha_complaint_refit`).
- County of a complaint inspection (A7): HUD ZIP-county crosswalk, county with the largest bus_ratio (tot_ratio when
  bus_ratio sums to 0), ties to the lowest county GEOID (data/raw/hud/osha_complaint_county_hud.csv). Sensitivity:
  2020 ZCTA area-dominant county, with groups that have no ZCTA county filled from HUD so that only the rule differs.
"""
import glob, json, os
import numpy as np
import pandas as pd

from src.qcew_clean import load_extract, mask_suppressed
from src import laus_clean, qwi_clean

START, END = (2013, 1), (2025, 4)
EB_TRAIN_YEARS = (2015, 2023)


def qidx(year, quarter):
    return np.asarray(year) * 4 + np.asarray(quarter) - 1


def lag(panel, col, k, name=None):
    """Value of `col` k quarters earlier, joined on (fips, qidx); a missing quarter gives NaN, not the previous row."""
    src = panel[["fips", "qidx", col]].copy()
    src["qidx"] = src["qidx"] + k
    return panel[["fips", "qidx"]].merge(src, on=["fips", "qidx"], how="left")[col].to_numpy()


def window_sum(events, panel, lo, hi, col="n"):
    """Sum of events in quarters t+lo..t+hi (lo <= hi < 0), joined on qidx."""
    out = np.zeros(len(panel))
    base = panel[["fips", "qidx"]]
    for k in range(lo, hi + 1):
        e = events[["fips", "qidx", col]].copy(); e["qidx"] = e["qidx"] - k
        out += base.merge(e, on=["fips", "qidx"], how="left")[col].fillna(0).to_numpy()
    return out


def eb_prior(y, e):
    """Exposure-weighted moment Gamma(a, b) prior for rates y/e under y ~ Poisson(e * lam), lam ~ Gamma(a, b) (A10).

    mu = sum(y) / sum(e); between-unit variance tau2 = sum(e * (y/e - mu)^2) / sum(e) - mu / mean(e) (Marshall, 1991).
    Weighting by e keeps units with small denominators from dominating tau2. Returns (a, b, mu, tau2).
    If tau2 <= 0 there is no extra-Poisson variation: a = b = inf and every rate shrinks fully to mu.
    A training set with no events raises ValueError, because the log rate would be undefined.
    """
    y, e = np.asarray(y, float), np.asarray(e, float)
    ok = np.isfinite(y) & np.isfinite(e) & (e > 0)
    y, e = y[ok], e[ok]
    if len(y) == 0:
        raise ValueError("no training rows with positive exposure")
    mu = y.sum() / e.sum()
    if mu <= 0:
        raise ValueError("no events in the training rows; the prior and its log rate are undefined")
    tau2 = np.sum(e * (y / e - mu) ** 2) / e.sum() - mu / e.mean()
    if tau2 <= 0:
        return np.inf, np.inf, mu, tau2
    return mu ** 2 / tau2, mu / tau2, mu, tau2


def eb_rate(y, e, state, train):
    """Posterior mean rate (y + a) / (e + b) per 1,000 exposure units, with a separate prior per state.

    The prior of each state is fitted on rows where `train` is True; rows outside `train` are only scored.
    Returns (rates, priors) where priors maps state -> (a, b, mu, tau2). Rows with missing or zero exposure give NaN.
    """
    y, e = np.asarray(y, float), np.asarray(e, float)
    state, train = np.asarray(state), np.asarray(train, bool)
    out = np.full(len(y), np.nan)
    priors = {}
    for s in np.unique(state):
        k = state == s
        a, b, mu, tau2 = eb_prior(y[k & train], e[k & train])
        priors[s] = (a, b, mu, tau2)
        ok = k & np.isfinite(y) & np.isfinite(e) & (e > 0)
        out[ok] = mu if np.isinf(a) else (y[ok] + a) / (e[ok] + b)
    return 1000 * out, priors


def osha_complaint_refit(panel, train):
    """`osha_complaint` (ln EB rate) with the prior refitted on rows where `train` is True, e.g. year < origin."""
    rate, priors = eb_rate(panel["osha_complaint_n"], panel["estab_lag1"], panel["fips"].str[:2], train)
    return np.log(rate), priors


def skeleton(fips):
    q = np.arange(qidx(*START), qidx(*END) + 1)
    p = pd.MultiIndex.from_product([sorted(fips), q], names=["fips", "qidx"]).to_frame(index=False)
    p["year"], p["quarter"] = p.qidx // 4, p.qidx % 4 + 1
    return p


def qcew_part(raw):
    d = mask_suppressed(pd.concat([load_extract(f) for f in sorted(glob.glob(os.path.join(raw, "qcew", "qcew_i10_5states_*.csv")))]))
    d = d[(d.own_code == "5") & (d.agglvl_code == "71") & ~d.area_fips.str.endswith("999")]
    return pd.DataFrame({"fips": d.area_fips, "qidx": qidx(d.year, d.qtr), "estab": d.qtrly_estabs.astype(float),
                         "aww": d.avg_wkly_wage, "qcew_suppressed": d.qcew_suppressed})


def laus_part(raw):
    fs = sorted(glob.glob(os.path.join(raw, "laus", "laus_county_*.json")))
    q = pd.concat([laus_clean.quarterly(laus_clean.to_wide(laus_clean.load_api_json(f))) for f in fs]).drop_duplicates(["fips", "year", "qtr"])
    return pd.DataFrame({"fips": q.fips, "qidx": qidx(q.year, q.qtr), "unemp_rate_q": q.unemp_rate, "laus_n_months": q.n_months})


def qwi_part(raw):
    fs = glob.glob(os.path.join(raw, "qwi", "qwi_*_gc_*_tot.csv"))
    w = pd.concat([qwi_clean.load_extract(f, usecols=["geo_level", "geography", "industry", "ownercode", "sex", "agegrp",
                                                      "year", "quarter", "SepBegR", "sSepBegR"]) for f in fs])
    w = w[(w.geo_level == "C") & (w.industry == "00")]
    v = w.SepBegR.where(~w.sSepBegR.isin(qwi_clean.SEPBEGR_MISSING))
    return pd.DataFrame({"fips": w.geography, "qidx": qidx(w.year, w.quarter), "sepbegr": v,
                         "sepbegr_distorted": w.sSepBegR.isin(qwi_clean.SEPBEGR_DISTORTED)})


def complaint_groups(activity_nrs, links):
    """Group label per inspection: connected components of the inspection-complaint graph (union-find).

    `links` holds (activity_nr, rel_act_nr) pairs. A-{1,2} and B-{2,3} form one group; an inspection without a
    complaint link is its own group. The label is the smallest activity_nr in the component.
    """
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, c in links:
        ra, rc = find(("insp", a)), find(("complaint", c))
        if ra != rc:
            parent[rc] = ra
    roots = [find(("insp", a)) for a in activity_nrs]
    label = {}
    for a, root in zip(activity_nrs, roots):
        label[root] = min(a, label.get(root, a))
    return [label[root] for root in roots]


def zcta_dominant(raw):
    """2020 ZCTA -> county with the largest land area (ties: lowest county GEOID)."""
    z = pd.read_csv(os.path.join(raw, "geo", "tab20_zcta520_county20_natl.txt"), sep="|", dtype=str, encoding="utf-8-sig")
    z = z[z.GEOID_ZCTA5_20.fillna("") != ""].assign(land=lambda d: d.AREALAND_PART.astype(float))
    z = z.sort_values(["GEOID_ZCTA5_20", "land", "GEOID_COUNTY_20"], ascending=[True, False, True])
    return z.drop_duplicates("GEOID_ZCTA5_20").set_index("GEOID_ZCTA5_20").GEOID_COUNTY_20


def osha_groups(raw):
    """One row per counted inspection: activity_nr, open_date, site_zip, group."""
    insp = []
    for st in ["AL", "GA", "NC", "SC", "TN"]:
        with open(os.path.join(raw, "osha", f"inspection_{st}.json")) as f:
            d = pd.DataFrame(json.load(f))
        insp.append(d[(d.owner_type == "A") & (d.insp_type == "B") & (d.insp_scope != "D")][["activity_nr", "open_date", "site_zip"]])
    insp = pd.concat(insp, ignore_index=True)
    ids = set(insp.activity_nr)
    links = []
    sub = os.path.join(raw, "osha", "related_activity_inspections.jsonl")   # committed subset
    full = os.path.join(raw, "osha", "related_activity_range.jsonl")        # full extract, not in Git
    with open(sub if os.path.exists(sub) else full) as f:
        for line in f:
            r = json.loads(line)
            if r["rel_type"] == "C" and r["activity_nr"] in ids:
                links.append((r["activity_nr"], r["rel_act_nr"]))
    insp["group"] = complaint_groups(insp.activity_nr.tolist(), links)
    return insp


def first_inspections(raw, county="hud"):
    """Earliest inspection of each complaint group with its county (`fips`, missing if unassigned).

    `county` is "hud" (primary) or "zcta" (area-dominant sensitivity, with inspections that have no ZCTA county filled
    from HUD). Returns (one row per group, number of inspections).
    """
    insp = osha_groups(raw)
    if county not in ("hud", "zcta"):
        raise ValueError(f"county must be 'hud' or 'zcta', got {county!r}")
    cty = pd.read_csv(os.path.join(raw, "hud", "osha_complaint_county_hud.csv"), dtype={"county_hud": str})
    hud = insp.activity_nr.map(cty.set_index("activity_nr").county_hud)
    if county == "hud":
        insp["fips"] = hud
    else:
        insp["fips"] = insp.site_zip.astype(str).str[:5].map(zcta_dominant(raw)).fillna(hud)
    return insp.sort_values(["open_date", "activity_nr"]).drop_duplicates("group"), len(insp)


def unassigned_by_year(first):
    """Complaint groups without a county, by year of the earliest open date (A7); years without any show 0."""
    year = pd.to_datetime(first.open_date).dt.year
    return first.fips.isna().groupby(year).sum().astype(int).to_dict()


def osha_events(raw, county="hud"):
    """Complaint-group counts by county and quarter; `county` as in `first_inspections`.

    Returns (events, number of inspections, number of groups).
    """
    first, n_insp = first_inspections(raw, county)
    t = pd.to_datetime(first.open_date)
    ev = pd.DataFrame({"fips": first.fips, "qidx": qidx(t.dt.year, t.dt.quarter)}).dropna()
    return ev.groupby(["fips", "qidx"]).size().rename("n").reset_index(), n_insp, len(first)


def add_osha_complaint(p, ev, train_years=EB_TRAIN_YEARS):
    """Add osha_complaint_n, estab_lag1, osha_complaint_raw, osha_complaint_log1p and osha_complaint (ln EB rate)."""
    p["osha_complaint_n"] = window_sum(ev, p, -5, -2)
    p["estab_lag1"] = lag(p, "estab", 1)
    p["osha_complaint_raw"] = 1000 * p["osha_complaint_n"] / p["estab_lag1"]
    p["osha_complaint_log1p"] = np.log1p(p["osha_complaint_raw"])
    p["osha_complaint"], priors = osha_complaint_refit(p, p["year"].between(*train_years).to_numpy())
    p.attrs["osha_eb_priors"] = priors
    return p


def build(raw, osha_county="hud"):
    qc = qcew_part(raw)
    p = skeleton(qc.fips.unique())
    p = p.merge(qc, on=["fips", "qidx"], how="left").merge(laus_part(raw), on=["fips", "qidx"], how="left") \
         .merge(qwi_part(raw), on=["fips", "qidx"], how="left")
    p["ln_estab_lag1"] = np.log(lag(p, "estab", 1))
    p["g_wage"] = np.log(lag(p, "aww", 1)) - np.log(lag(p, "aww", 5))
    p["d_unemp"] = lag(p, "unemp_rate_q", 1) - lag(p, "unemp_rate_q", 5)
    p["laus_n_months_min"] = np.fmin(lag(p, "laus_n_months", 1), lag(p, "laus_n_months", 5))
    p["qwi_sep"] = lag(p, "sepbegr", 1)
    p["qwi_sep_distorted"] = lag(p, "sepbegr_distorted", 1)
    ev, n_insp, n_grp = osha_events(raw, osha_county)
    p = add_osha_complaint(p, ev)
    p.attrs["osha_inspections"], p.attrs["osha_groups"] = n_insp, n_grp
    return p
