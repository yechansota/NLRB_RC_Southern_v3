import os
import pytest
from src import g0_predictors as g0

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
real = pytest.mark.skipif(not os.path.exists(os.path.join(RAW, "qcew")), reason="raw files not present")


@real
def test_g0_predictor_checks_run_and_known_passes():
    r = g0.run(RAW).set_index("check")
    assert r.loc["QCEW panel complete 2013Q1-2025Q4", "status"] == "PASS"
    assert r.loc["QCEW establishments > 0", "status"] == "PASS"
    assert r.loc["QWI panel complete 2013Q1-2025Q4 (all industries)", "status"] == "PASS"
    assert (r.status == "PENDING").sum() == 5
