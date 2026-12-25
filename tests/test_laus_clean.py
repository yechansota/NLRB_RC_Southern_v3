import json
import os
import numpy as np
import pytest
from src.laus_clean import load_api_json, to_wide, quarterly, identity_violations, county_state_gap

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "laus")
COUNTY = os.path.join(RAW, "laus_county_2014_2025.json")
STATE = os.path.join(RAW, "laus_state_nsa_2014_2025.json")


def toy(tmp_path):
    def s(m, vals):
        return [dict(year="2025", period=f"M{i:02d}", value=v, footnotes=[{"code": "X"}] if v == "-" else [{}])
                for i, v in zip((10, 11, 12), vals)]
    d = {"LAUCN450010000000006": s(10, ["-", "100", "102"]), "LAUCN450010000000005": s(9, ["-", "95", "96"]),
         "LAUCN450010000000004": s(8, ["-", "5", "6"]), "LAUCN450010000000003": s(7, ["-", "5.0", "5.9"])}
    p = tmp_path / "toy.json"; p.write_text(json.dumps(d)); return str(p)


def test_dash_becomes_missing_and_flagged(tmp_path):
    w = to_wide(load_api_json(toy(tmp_path)))
    oct_ = w[w["month"] == 10].iloc[0]
    assert np.isnan(oct_["labor_force"]) and oct_["laus_missing"]
    assert not w[w["month"] == 11].iloc[0]["laus_missing"]


def test_quarter_records_month_count_no_imputation(tmp_path):
    q = quarterly(to_wide(load_api_json(toy(tmp_path))))
    r = q.iloc[0]
    assert r["n_months"] == 2 and r["labor_force"] == 101          # mean of Nov and Dec only


def test_identities_on_toy(tmp_path):
    lf, rate = identity_violations(to_wide(load_api_json(toy(tmp_path))))
    assert len(lf) == 0 and len(rate) == 0


@pytest.mark.skipif(not os.path.exists(COUNTY), reason="raw LAUS not present")
def test_real_completeness_and_only_oct_2025_missing():
    long = load_api_json(COUNTY)
    assert not long.duplicated(["series_id", "year", "month"]).any()
    assert long.groupby("series_id").size().eq(144).all()
    miss = long[long["laus_missing"]]
    assert set(zip(miss["year"], miss["month"])) == {(2025, 10)}
    assert miss["footnote_codes"].eq("X").all()


@pytest.mark.skipif(not os.path.exists(COUNTY), reason="raw LAUS not present")
def test_real_identities_and_county_state_additivity():
    cw = to_wide(load_api_json(COUNTY))
    lf, rate = identity_violations(cw)
    assert len(lf) == 0 and len(rate) == 0
    sw = to_wide(load_api_json(STATE))
    for col, tol in (("labor_force", 0.01), ("unemployed", 0.05)):
        gap = county_state_gap(cw, sw, col).dropna()
        assert gap[f"{col}_gap_pct"].abs().max() < tol
