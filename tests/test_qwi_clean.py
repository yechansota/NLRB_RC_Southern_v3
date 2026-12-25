import glob, os
import numpy as np
import pandas as pd
import pytest
from src import qwi_clean as q

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "qwi")
FILES = sorted(glob.glob(os.path.join(RAW, "qwi_*_gc_*_tot.csv")))
SCHEMA = os.path.join(RAW, "schema_V4.14.0", "label_flags.csv")


def _toy():
    return pd.DataFrame({
        "geo_level": ["S", "C", "C"], "geography": ["37", "37001", "37003"], "industry": ["00"] * 3,
        "year": [2025] * 3, "quarter": [1] * 3,
        "Emp": [100.0, 60.0, np.nan], "sEmp": [1, 1, 5],
        "Sep": [10.0, np.nan, np.nan], "sSep": [1, -1, -1],
        "Payroll": [np.nan] * 3, "sPayroll": [5] * 3})


def test_mask_suppressed_flags_without_imputing():
    out = q.mask_suppressed(_toy(), ["Emp", "Sep"])
    assert "Payroll" not in out
    assert out["qwi_suppressed_Emp"].tolist() == [False, False, True]
    assert np.isnan(out["Emp"].iloc[2])
    assert out["qwi_not_yet_available_Sep"].tolist() == [False, True, True]
    assert not out["qwi_suppressed_Sep"].any()


def test_county_state_gap_counts_suppressed():
    rep = q.county_state_gap(_toy())
    assert rep["n_suppressed_counties"].iloc[0] == 1
    assert rep["Emp_gap_pct"].iloc[0] == pytest.approx(-40.0)


def _flags(vals, **kw):
    d = pd.DataFrame({"sSepBegR": vals, "ownercode": "A05", "sex": 0, "agegrp": "A00"})
    return d.assign(**kw)


def test_known_flags_and_totals_pass():
    d = _flags([1, 6, 10, 5, -1, -2, 11, 7, 9, 12])
    assert q.check_totals(q.check_flags(d)) is d


def test_flag_10_is_used_not_missing_or_distorted():
    assert 10 in q.SEPBEGR_OK
    assert 10 not in q.SEPBEGR_MISSING and 10 not in q.SEPBEGR_DISTORTED


def test_flag_groups_do_not_overlap():
    groups = [set(q.SEPBEGR_OK), set(q.SEPBEGR_MISSING), set(q.SEPBEGR_DISTORTED)]
    assert sum(len(g) for g in groups) == len(set().union(*groups))


@pytest.mark.skipif(not os.path.exists(SCHEMA), reason="schema label file not present")
def test_flag_list_matches_schema():
    s = pd.read_csv(SCHEMA, skipinitialspace=True)
    assert set(s["flag"].astype(int)) == set(q.SEPBEGR_FLAGS)


@pytest.mark.parametrize("bad", [0, 2, 99, np.nan])
def test_unknown_flag_fails(bad):
    with pytest.raises(ValueError, match="sSepBegR"):
        q.check_flags(_flags([1, bad]))


@pytest.mark.parametrize("kw", [{"ownercode": "A00"}, {"sex": 1}, {"agegrp": "A01"}])
def test_non_total_rows_fail(kw):
    with pytest.raises(ValueError, match=next(iter(kw))):
        q.check_totals(_flags([1, 1], **kw))


def test_load_extract_applies_the_checks(tmp_path):
    f = tmp_path / "x.csv"
    _flags([1, 99]).to_csv(f, index=False)
    with pytest.raises(ValueError, match="sSepBegR"):
        q.load_extract(f)


def test_load_extract_accepts_flag_10(tmp_path):
    f = tmp_path / "y.csv"
    _flags([1, 10]).to_csv(f, index=False)
    assert len(q.load_extract(f)) == 2


real = pytest.mark.skipif(not FILES, reason="raw QWI files not present")


@real
def test_real_unique_keys_and_totals_only():
    for f in FILES:
        d = q.load_extract(f)
        assert not d.duplicated(["geography", "industry", "year", "quarter"]).any()
        assert set(d["sex"]) == {0} and set(d["agegrp"]) == {"A00"} and set(d["ownercode"]) == {"A05"}


@real
def test_real_all_industry_county_sum_matches_state():
    for f in FILES:
        d = q.mask_suppressed(q.load_extract(f))
        rep = q.county_state_gap(d[d.year <= 2025])
        ok = rep[rep["n_suppressed_counties"] == 0]
        assert len(ok) > 0 and ok["Emp_gap_pct"].abs().max() < 0.01


@real
def test_real_last_quarter_structural_missing_only():
    for f in FILES:
        d = q.mask_suppressed(q.load_extract(f))
        last = d[(d.year == 2026) & (d.quarter == 1) & (d.industry == "00")]
        assert last["qwi_not_yet_available_Sep"].all() and not last["qwi_not_yet_available_Emp"].any()
        prev = d[(d.year == 2025) & (d.industry == "00")]
        assert not prev["qwi_not_yet_available_Sep"].any()
