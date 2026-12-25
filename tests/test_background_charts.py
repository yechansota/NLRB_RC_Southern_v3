"""Checks on the background charts: only allowed columns and years are read, and the recorded hashes hold."""
import hashlib
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "figures" / "background"
spec = importlib.util.spec_from_file_location("make_charts", FOLDER / "make_charts.py")
charts = importlib.util.module_from_spec(spec)
spec.loader.exec_module(charts)


def test_year_counts_skip_sealed_years_other_states_and_other_columns(tmp_path):
    path = tmp_path / "panel.csv"
    path.write_text("state,quarter,year,rc_count,rc_certified\n"
                    "GA,2015Q1,2015,3,x\nTN,2015Q2,2015,2,x\nFL,2015Q1,2015,9,x\nGA,2024Q1,2024,x,x\n")
    counts = charts.petitions_by_year(path)
    assert counts[2015] == 5 and sum(counts.values()) == 5
    assert list(counts) == list(range(2015, 2024))


def test_size_groups_add_up(tmp_path):
    path = tmp_path / "t1.csv"
    path.write_text("dimension,category,petitions,sites,workers,worker_share\n"
                    "Unit size (workers on petition),<50,2,2,60,0\nUnit size (workers on petition),50-199,1,1,100,0\n"
                    "Unit size (workers on petition),1000+,1,1,1500,0\nUnit size (workers on petition),unknown,1,1,0,0\n"
                    "Period,2015-2019,5,5,1660,0\n")
    assert [(p, w) for _, p, w in charts.petitions_by_size(path)] == [(3, 160), (0, 0), (1, 1500), (1, 0)]


def test_recorded_hashes_match_files_and_log():
    readme = (FOLDER / "README.md").read_text(encoding="utf-8")
    log = (ROOT / "docs" / "DATA_ACCESS_LOG_v3.md").read_text(encoding="utf-8")
    for name in charts.CHARTS:
        digest = hashlib.sha256((FOLDER / name).read_bytes()).hexdigest()
        assert re.search(rf"`{re.escape(name)}` \| `{digest}`", readme)
        assert digest[:16] in log
    for _, digest in charts.INPUTS.values():
        assert digest in log


def test_stored_charts_hold_only_standard_png_chunks():
    for name in charts.CHARTS:
        data, position, kinds = (FOLDER / name).read_bytes(), 8, set()
        while position < len(data):
            length = int.from_bytes(data[position:position + 4], "big")
            kinds.add(data[position + 4:position + 8])
            position += 12 + length
        assert kinds <= {b"IHDR", b"tEXt", b"pHYs", b"IDAT", b"IEND"}
