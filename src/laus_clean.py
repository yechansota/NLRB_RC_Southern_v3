"""LAUS cleaning rules for v3.

Input: BLS API v2 JSON ({series_id: [ {year, period, value, footnotes}, ...]}).
Rule L1 (missing): a value of "-" (BLS: data unavailable; footnote X marks the 2025 lapse in appropriations) is set
to missing with `laus_missing` = True. Nothing is imputed.
Rule L2 (quarterly mean): the quarterly value is the mean of the available months, with `n_months` recorded, so a
quarter built from fewer than 3 months (2025Q4) is visible and can be flagged or dropped by the protocol.
Rule L3 (checks): labor force = employment + unemployment exactly; rate = 100 * unemployment / labor force within
rounding; county sums equal the not-seasonally-adjusted state series within rounding.
"""
import json
import numpy as np
import pandas as pd

MEASURES = {"03": "unemp_rate", "04": "unemployed", "05": "employed", "06": "labor_force"}


def load_api_json(path):
    raw = json.load(open(path))
    rows = []
    for sid, data in raw.items():
        area = sid[3:18]
        for r in data:
            if not r["period"].startswith("M") or r["period"] == "M13":
                continue
            v = r["value"]
            missing = v in ("-", "")
            codes = ",".join(sorted({f.get("code", "") for f in r.get("footnotes", []) if f and f.get("code")}))
            rows.append(dict(series_id=sid, area_code=area, fips=area[2:7] if area.startswith("CN") else area[2:4] + "000",
                             measure=MEASURES[sid[-2:]], year=int(r["year"]), month=int(r["period"][1:]),
                             value=np.nan if missing else float(v), laus_missing=missing, footnote_codes=codes))
    return pd.DataFrame(rows)


def to_wide(long):
    w = long.pivot(index=["fips", "year", "month"], columns="measure", values="value")  # keeps all-missing months
    miss = long.groupby(["fips", "year", "month"])["laus_missing"].any().rename("laus_missing")
    return w.join(miss).reset_index()


def quarterly(wide):
    w = wide.copy()
    w["qtr"] = (w["month"] - 1) // 3 + 1
    g = w.groupby(["fips", "year", "qtr"])
    q = g[["labor_force", "employed", "unemployed"]].mean()
    q["n_months"] = g["labor_force"].count()
    q["unemp_rate"] = 100 * q["unemployed"] / q["labor_force"]
    return q.reset_index()


def identity_violations(wide, rate_tol=0.05 + 1e-9):
    ok = wide.dropna(subset=["labor_force", "employed", "unemployed", "unemp_rate"])
    lf = ok[(ok["employed"] + ok["unemployed"]) != ok["labor_force"]]
    rate = ok[(100 * ok["unemployed"] / ok["labor_force"]).sub(ok["unemp_rate"]).abs() > rate_tol]  # published rate is rounded to 0.1
    return lf, rate


def county_state_gap(county_wide, state_wide, col="labor_force"):
    c = county_wide.assign(st=county_wide["fips"].str[:2]).groupby(["st", "year", "month"])[col].sum(min_count=1)
    s = state_wide.assign(st=state_wide["fips"].str[:2]).set_index(["st", "year", "month"])[col]
    return (100 * (c - s) / s).rename(f"{col}_gap_pct").reset_index()
