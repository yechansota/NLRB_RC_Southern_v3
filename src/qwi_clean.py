"""QWI cleaning rules for v3 (LEHD schema V4.14.0; flag labels in data/raw/qwi/schema_V4.14.0/label_flags.csv).

Rule W1 (suppression): status flag 5 means "Value suppressed because it does not meet US Census Bureau
publication standards". `mask_suppressed` sets the value to missing, adds `qwi_suppressed_<var>`, never imputes.
Rule W2 (geography): the county file also carries state rows; `split_geo` separates them by `geo_level`.
Rule W3 (last quarter): measures that need the next quarter are flagged -1 in the latest quarter. They are marked
`qwi_not_yet_available_<var>` and kept distinct from suppression.
Rule W4: `Payroll` is flag 5 in every public cell and is dropped.
Rule W5 (closed code lists): `load_extract` fails if `sSepBegR` holds a flag outside `SEPBEGR_FLAGS` (the full
schema list: -2, -1, 1, 5, 6, 7, 9, 10, 11, 12) or if a row is not the private (A05), all-sex (0), all-age (A00)
total. Flag 10 ("Aggregate of cells - no significant distortion") is used like 1 and 6 (A9). A code outside the
schema list still needs a decision first.
"""
import numpy as np
import pandas as pd

VARS = ["Emp", "EmpEnd", "EmpS", "EmpTotal", "HirA", "HirN", "HirAS", "HirNS", "Sep", "SepS",
        "TurnOvrS", "FrmJbC", "EarnS"]
SUPPRESSED = 5
NOT_AVAILABLE = -1
SEPBEGR_OK = (1, 6, 10)
SEPBEGR_MISSING = (5, -1, -2, 11)
SEPBEGR_DISTORTED = (7, 9, 12)
SEPBEGR_FLAGS = SEPBEGR_OK + SEPBEGR_MISSING + SEPBEGR_DISTORTED
TOTALS = {"ownercode": "A05", "sex": "0", "agegrp": "A00"}


def check_flags(df):
    """Raise if any `sSepBegR` value (missing included) is outside the known flags."""
    bad = df.loc[~df["sSepBegR"].isin(SEPBEGR_FLAGS), "sSepBegR"]
    if len(bad):
        raise ValueError(f"unexpected sSepBegR flags: {bad.value_counts(dropna=False).to_dict()}")
    return df


def check_totals(df):
    """Raise if any row is not the expected ownercode / sex / agegrp total."""
    for col, want in TOTALS.items():
        bad = df.loc[df[col].astype(str) != want, col]
        if len(bad):
            raise ValueError(f"{col} must be {want}; found {bad.value_counts(dropna=False).to_dict()}")
    return df


def load_extract(path, usecols=None):
    df = pd.read_csv(path, usecols=usecols, dtype={"geography": str, "industry": str, "geo_level": str,
                                                   "ind_level": str, "ownercode": str, "agegrp": str})
    return check_totals(check_flags(df))


def mask_suppressed(df, vars_=VARS):
    out = df.drop(columns=[c for c in ("Payroll", "sPayroll") if c in df]).copy()
    for v in vars_:
        if v not in out:
            continue
        f = out["s" + v]
        out[v] = out[v].astype(float)
        out["qwi_suppressed_" + v] = f.eq(SUPPRESSED)
        out["qwi_not_yet_available_" + v] = f.eq(NOT_AVAILABLE)
        out.loc[f.isin([SUPPRESSED, NOT_AVAILABLE]), v] = np.nan
    return out


def split_geo(df):
    return df[df["geo_level"] == "C"].copy(), df[df["geo_level"] == "S"].copy()


def county_state_gap(df, var="Emp", industry="00"):
    """Percent gap of the county sum from the state row, by state and quarter, with suppressed-county counts."""
    d = df[df["industry"] == industry]
    cty, st = split_geo(d)
    cty = cty.assign(st=cty["geography"].str[:2])
    keys = ["st", "year", "quarter"]
    c = cty.groupby(keys)[var].sum(min_count=1)
    s = st.assign(st=st["geography"]).set_index(keys)[var]
    rep = (100 * (c - s) / s).rename(var + "_gap_pct").to_frame()
    rep["n_suppressed_counties"] = cty.groupby(keys)["s" + var].apply(lambda x: x.eq(SUPPRESSED).sum())
    return rep.reset_index()
