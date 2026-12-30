"""Stored geocoder answers, on invented addresses and without network."""
import hashlib

import pandas as pd
import pytest

from src import census_geocoder as cg
from src.g1_county_coding import petition_geocodes

A = pd.DataFrame({"street": ["1 Mill Rd", "2, Hall St", "1 Mill Rd", "9 None St"], "city": ["Alpha", "Beta", "Alpha", "NA"],
                  "state": ["GA"] * 4, "zip": ["30001", "", "30001", None]}, index=[7, 3, 5, 1])


@pytest.fixture
def server(monkeypatch):
    """Answers every address but "9 None St"; the county can be changed between calls."""
    state = {"calls": 0, "county": "121"}

    def batch(rows, version):
        state["calls"] += 1
        return [[str(r[0]), "asked", "No_Match", *[""] * 9] if r[1] == "9 None St" else
                [str(r[0]), "asked", "Match", "Exact", "M", "-84.1,33.1", "5", "L", "13", state["county"], "000100", "1001"]
                for r in rows]

    monkeypatch.setattr(cg, "_batch", batch)
    return state


def test_file_is_written_and_named_by_hash_and_benchmark(server, tmp_path):
    path = tmp_path / "new" / "a.csv"
    found, line = cg.geocode_stored(A, path)
    assert found.index.tolist() == [7, 3, 5, 1]
    assert found.geo_county.tolist() == ["13121", "13121", "13121", None]
    assert found.geo_match_type.tolist() == ["Exact", "Exact", "Exact", None]
    assert hashlib.sha256(path.read_bytes()).hexdigest() in line
    assert "Public_AR_Current" in line and "Current_Current" in line and "3 addresses" in line and "asked in this run" in line
    assert [p.name for p in path.parent.iterdir()] == ["a.csv"]
    assert cg.geocode(A).equals(found)


def test_second_run_reads_the_file_and_does_not_ask(server, tmp_path):
    first, line = cg.geocode_stored(A, tmp_path / "a.csv")
    calls, server["county"] = server["calls"], "089"      # the benchmark has changed in the meantime
    second, again = cg.geocode_stored(A, tmp_path / "a.csv")
    assert server["calls"] == calls and second.equals(first)
    assert again == line.replace("asked in this run", "stored before this run")


def test_other_benchmark_or_unknown_address_stops(server, tmp_path):
    cg.geocode_stored(A.iloc[:2], tmp_path / "a.csv")
    with pytest.raises(SystemExit, match="another benchmark"):
        cg.geocode_stored(A.iloc[:2], tmp_path / "a.csv", cg.CENSUS2020)
    with pytest.raises(SystemExit, match="1 addresses have no stored"):
        cg.geocode_stored(A, tmp_path / "a.csv")


def test_new_addresses_of_the_second_build_go_to_a_second_file(server, tmp_path):
    """A21: the first answers stay as they are, although the benchmark has changed in the meantime."""
    first, line = cg.geocode_stored(A.iloc[:2], tmp_path / "a.csv")
    data, server["county"] = (tmp_path / "a.csv").read_bytes(), "089"
    same, again = cg.geocode_stored(A.iloc[:2], tmp_path / "a.csv", added=tmp_path / "b.csv")
    assert same.equals(first) and "\n" not in again and not (tmp_path / "b.csv").exists()
    more = pd.concat([A, A.iloc[:1].assign(street="3 Elm St")])
    found, lines = cg.geocode_stored(more, tmp_path / "a.csv", added=tmp_path / "b.csv")
    assert found.geo_county.tolist() == ["13121", "13121", "13121", None, "13089"] and (tmp_path / "a.csv").read_bytes() == data
    assert [text.split("SHA-256 ")[1][:64] for text in lines.split("\n")] == [hashlib.sha256(p.read_bytes()).hexdigest()
                                                                             for p in (tmp_path / "a.csv", tmp_path / "b.csv")]
    calls = server["calls"]
    assert cg.geocode_stored(more, tmp_path / "a.csv", added=tmp_path / "b.csv")[0].equals(found) and server["calls"] == calls


def test_no_file_is_left_if_the_geocoder_fails(monkeypatch, tmp_path):
    def fail(rows, version):
        raise ValueError("no answer")

    monkeypatch.setattr(cg, "_batch", fail)
    with pytest.raises(ValueError):
        cg.geocode_stored(A, tmp_path / "a.csv")
    assert not (tmp_path / "a.csv").exists()


def test_petition_addresses_stay_in_the_ignored_folder(server, tmp_path):
    cases = A.set_axis(["facility_street", "facility_city", "facility_state", "facility_zip"], axis=1)
    with pytest.raises(SystemExit, match="only"):
        petition_geocodes(tmp_path, cases, tmp_path / "geo" / "a.csv")
    assert server["calls"] == 0
    found, _ = petition_geocodes(tmp_path, cases.assign(facility_street=["", "2 Hall St", "", ""]),
                                 tmp_path / "nlrb" / "geocode" / "a.csv")
    assert found.index.tolist() == [3]
