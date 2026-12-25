import os
import numpy as np
import pandas as pd
import pytest
from src.qcew_clean import mask_suppressed, additivity_report, load_extract

EXTRACT = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "qcew", "qcew_i10_5states_2014q1_2025q4.csv")


def toy():
    rows = [
        # state 45, private statewide
        dict(area_fips="45000", own_code="5", agglvl_code="51", year=2020, qtr=1, disclosure_code="", qtrly_estabs=30, month3_emplvl=300, total_qtrly_wages=3000),
        dict(area_fips="45001", own_code="5", agglvl_code="71", year=2020, qtr=1, disclosure_code="", qtrly_estabs=10, month3_emplvl=200, total_qtrly_wages=2000),
        dict(area_fips="45003", own_code="5", agglvl_code="71", year=2020, qtr=1, disclosure_code="N", qtrly_estabs=15, month3_emplvl=0, total_qtrly_wages=0),
        dict(area_fips="45999", own_code="5", agglvl_code="71", year=2020, qtr=1, disclosure_code="N", qtrly_estabs=5, month3_emplvl=0, total_qtrly_wages=0),
    ]
    df = pd.DataFrame(rows)
    for c in ["month1_emplvl", "month2_emplvl", "taxable_qtrly_wages", "qtrly_contributions", "avg_wkly_wage"]:
        df[c] = 0.0
    return df


def test_suppressed_zero_becomes_missing():
    out = mask_suppressed(toy())
    sup = out[out["qcew_suppressed"]]
    assert len(sup) == 2
    assert sup["month3_emplvl"].isna().all() and sup["total_qtrly_wages"].isna().all()
    assert (sup["qtrly_estabs"] == [15, 5]).all()          # establishments stay published
    assert out.loc[~out["qcew_suppressed"], "month3_emplvl"].notna().all()


def test_no_imputation():
    out = mask_suppressed(toy())
    assert out["month3_emplvl"].sum() == 500                # 300 state + 200 disclosed county, nothing added


def test_additivity_flags_suppressed_quarter():
    rep = additivity_report(toy())
    r = rep.iloc[0]
    assert r["n_suppressed_counties"] == 2
    assert r["qtrly_estabs_gap_pct"] == 0                   # establishments add up even when suppressed


@pytest.mark.skipif(not os.path.exists(EXTRACT), reason="raw extract not present")
def test_real_extract_additive_when_no_suppression():
    rep = additivity_report(load_extract(EXTRACT))
    clean = rep[rep["n_suppressed_counties"] == 0]
    assert len(clean) > 0
    for c in ["qtrly_estabs_gap_pct", "month3_emplvl_gap_pct", "total_qtrly_wages_gap_pct"]:
        assert clean[c].abs().max() < 1e-9
    assert rep["qtrly_estabs_gap_pct"].abs().max() < 1e-9


@pytest.mark.skipif(not os.path.exists(EXTRACT), reason="raw extract not present")
def test_real_extract_unique_keys_and_suppressed_are_zero():
    df = load_extract(EXTRACT)
    key = ["area_fips", "own_code", "agglvl_code", "year", "qtr"]
    assert not df.duplicated(key).any()
    sup = df["disclosure_code"].fillna("").str.strip().eq("N")
    assert (df.loc[sup, "month3_emplvl"] == 0).all()        # documents the published convention behind rule Q1
