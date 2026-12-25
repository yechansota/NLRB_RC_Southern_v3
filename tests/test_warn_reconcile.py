import os
import pandas as pd
import pytest

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "warn")
real = pytest.mark.skipif(not os.path.exists(os.path.join(RAW, "nc", "nc_parsed.csv")), reason="raw WARN files not present")


@real
def test_nc_parsed_sums_equal_report_totals():
    d = pd.read_csv(os.path.join(RAW, "nc", "nc_parsed.csv"))
    r = pd.read_csv(os.path.join(RAW, "nc", "nc_reconciliation.csv")).set_index("year")
    s = d.groupby("year_file").affected.sum()
    for y, row in r.iterrows():
        if y == 2020:
            continue  # report prints row count only
        assert s[y] == row.report_sum, y


@real
def test_nc_row_counts_where_printed():
    d = pd.read_csv(os.path.join(RAW, "nc", "nc_parsed.csv"))
    n = d.groupby("year_file").size()
    assert n[2014] == 57 and n[2016] == 77 and n[2018] == 110 and n[2020] == 372 and n[2025] == 89


@real
def test_sc_2022on_merge_equals_header_totals():
    d = pd.read_csv(os.path.join(RAW, "sc", "sc_2022on_rows.csv"))
    c = pd.read_csv(os.path.join(RAW, "sc", "sc_2022on_reconciliation.csv")).set_index("file")
    g = d.groupby("file").agg(n=("impacted", "size"), s=("impacted", "sum"))
    for f, row in c.iterrows():
        assert g.loc[f, "n"] == row.header_n, f
        target = row.header_sum if pd.notna(row.header_sum) else row.county_summary_sum
        assert g.loc[f, "s"] == target, f


@real
def test_ga_parsed_has_no_contact_fields():
    d = pd.read_csv(os.path.join(RAW, "ga", "ga_parsed.csv"))
    bad = [c for c in d.columns if any(k in c for k in ("Contact", "Phone", "Email", "Submitter"))]
    assert bad == []
