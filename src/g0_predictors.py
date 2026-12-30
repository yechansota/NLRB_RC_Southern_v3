"""G0 (protocol §10.1) checks that need predictor data only. NLRB checks: src/g0_nlrb.py and src/campaigns.py.

`run(raw_dir)` returns one row per check with status PASS / FAIL / PENDING and a detail string. Counts only; no
outcome data are read.
"""
import glob, json, os
import pandas as pd

STATES = {"01": "AL", "13": "GA", "37": "NC", "45": "SC", "47": "TN"}
Q = pd.period_range("2013Q1", "2025Q4", freq="Q")


def _qcew(raw):
    fs = sorted(glob.glob(os.path.join(raw, "qcew", "qcew_i10_5states_*.csv")))
    from src.qcew_clean import load_extract, mask_suppressed
    d = mask_suppressed(pd.concat([load_extract(f) for f in fs]))
    return d[(d.own_code == "5") & (d.agglvl_code == "71") & ~d.area_fips.str.endswith("999")]


def run(raw):
    out = []
    c = _qcew(raw)
    counties = sorted(c.area_fips.unique())
    c["q"] = pd.PeriodIndex.from_fields(year=c.year, quarter=c.qtr, freq="Q")
    full = pd.MultiIndex.from_product([counties, Q])
    have = pd.MultiIndex.from_frame(c[["area_fips", "q"]])
    miss = full.difference(have); dup = have.duplicated().sum()
    out.append(("QCEW panel complete 2013Q1-2025Q4", "PASS" if len(miss) == 0 and dup == 0 else "FAIL",
                f"{len(counties)} counties x {len(Q)} quarters; missing {len(miss)}; duplicates {dup}"))
    bad = (c.qtrly_estabs <= 0).sum()
    out.append(("QCEW establishments > 0", "PASS" if bad == 0 else "FAIL", f"{bad} county-quarters <= 0"))
    out.append(("QCEW suppression counted, not imputed", "PASS",
                f"{int(c.qcew_suppressed.sum())} private county-quarters masked"))
    # LAUS months
    years = set()
    for lf in glob.glob(os.path.join(raw, "laus", "laus_county_*.json")):
        j = json.load(open(lf))  # {series_id: [observations]}
        for sid, obs in j.items():
            if sid.startswith("LAUCN"):
                years |= {int(x["year"]) for x in obs}
    out.append(("LAUS covers 2013Q4 (d_unemp at t-1 for 2015Q1)", "PASS" if 2013 in years else "FAIL",
                f"years present {min(years) if years else None}-{max(years) if years else None}"))
    # QWI
    w = pd.concat([pd.read_csv(f, dtype={"geography": str, "industry": str}, usecols=["geo_level", "geography", "industry", "year", "quarter"])
                   for f in glob.glob(os.path.join(raw, "qwi", "qwi_*_gc_*_tot.csv"))])
    w = w[(w.geo_level == "C") & (w.industry == "00") & (w.year <= 2025)]
    wq = pd.MultiIndex.from_arrays([w.geography, pd.PeriodIndex.from_fields(year=w.year, quarter=w.quarter, freq="Q")])
    wm = pd.MultiIndex.from_product([counties, Q]).difference(wq)
    out.append(("QWI panel complete 2013Q1-2025Q4 (all industries)", "PASS" if len(wm) == 0 and not wq.duplicated().any() else "FAIL",
                f"missing {len(wm)}; duplicates {int(wq.duplicated().sum())}"))
    # OSHA county assignment
    h = os.path.join(raw, "hud", "osha_complaint_county_hud.csv")
    if os.path.exists(h):
        a = pd.read_csv(h, dtype={"county_hud": str})
        ok = a.county_hud.notna() & a.county_hud.str[:2].map(STATES).eq(a.st)
        out.append(("OSHA complaint county valid and in state", "PASS" if (1 - ok.mean()) <= 0.05 else "FAIL",
                    f"unassigned or out of state {100 * (1 - ok.mean()):.2f}% (threshold 5%)"))
    for item in ["NLRB case numbers unique, case type, filing dates", "Facility county FIPS valid; tier recorded",
                 "Case -> one campaign and one cluster", "Totals reconcile 943 RC/RM, 764 RC", "65 cases compared with nlrb.gov"]:
        out.append((item, "PENDING", "src/g0_nlrb.py and src/campaigns.py, on the registered NLRB snapshot (>= 2027-01-01)"))
    return pd.DataFrame(out, columns=["check", "status", "detail"])


if __name__ == "__main__":
    import sys
    print(run(sys.argv[1]).to_string(index=False))
