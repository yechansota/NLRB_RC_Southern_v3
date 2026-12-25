"""QCEW cleaning rules for v3.

Rule Q1 (suppression): BLS publishes suppressed cells (disclosure_code "N") with 0 in the employment and wage
fields, while establishment counts stay published. Those zeros are not data. `mask_suppressed` sets them to
missing (NaN), adds `qcew_suppressed` = True, and never imputes a value.

Rule Q2 (additivity check): for a state and quarter with no suppressed county, the county rows (including the
"Unknown or Undefined" county 999) sum exactly to the statewide row. `additivity_report` returns the gap by state
and quarter so that a pipeline run fails loudly if a later vintage breaks this.
"""
import numpy as np
import pandas as pd

MASK_COLS = ["month1_emplvl", "month2_emplvl", "month3_emplvl", "total_qtrly_wages",
             "taxable_qtrly_wages", "qtrly_contributions", "avg_wkly_wage"]
SUM_COLS = ["qtrly_estabs", "month3_emplvl", "total_qtrly_wages"]


def load_extract(path):
    d = pd.read_csv(path, dtype={"area_fips": str, "own_code": str, "agglvl_code": str,
                                 "disclosure_code": str, "industry_code": str})
    # annual archive files (used for 2013) name the establishment count `qtrly_estabs_count`
    return d.rename(columns={"qtrly_estabs_count": "qtrly_estabs"})


def mask_suppressed(df):
    out = df.copy()
    sup = out["disclosure_code"].fillna("").str.strip().eq("N")
    out["qcew_suppressed"] = sup
    for c in MASK_COLS:
        if c in out:
            out[c] = out[c].astype(float)
            out.loc[sup, c] = np.nan
    return out


def additivity_report(df, own_code="5"):
    """Gap (county sum minus state) in percent, by state and quarter, with the number of suppressed counties."""
    d = df[df["own_code"] == own_code].copy()
    d["st"] = d["area_fips"].str[:2]
    state = d[d["area_fips"].str.endswith("000") & d["agglvl_code"].isin(["50", "51"])]
    cty = d[~d["area_fips"].str.endswith("000") & d["agglvl_code"].isin(["70", "71"])]
    keys = ["st", "year", "qtr"]
    s = state.groupby(keys)[SUM_COLS].sum(min_count=1)
    c = cty.groupby(keys)[SUM_COLS].sum(min_count=1)
    n_sup = cty.groupby(keys)["disclosure_code"].apply(lambda x: x.fillna("").str.strip().eq("N").sum())
    rep = (100 * (c - s) / s).add_suffix("_gap_pct")
    rep["n_suppressed_counties"] = n_sup
    return rep.reset_index()
