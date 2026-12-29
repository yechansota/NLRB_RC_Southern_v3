"""The 2024-2025 share shows one number and keeps counties in sealed files. Invented petitions, no network."""
import re, sqlite3
from pathlib import Path

import pandas as pd
import pytest

from src import census_geocoder as cg
from src import g1_sealed_share as g1s
from src import petition_records as pr
from src import sealed
from src.g1_county_coding import codes_valid, petition_geocodes, with_counties
from src.look import sha256

REPO = Path(__file__).resolve().parents[1]
FULTON = "13121"


@pytest.fixture
def raw(tmp_path):
    """data/raw with the public geography files and a database: 10 petitions of 2024-2025 and one of 2023."""
    folder = tmp_path / "raw"
    folder.mkdir()
    for name in ("geo", "hud"):
        (folder / name).symlink_to(REPO / "data" / "raw" / name, target_is_directory=True)
    (folder / "nlrb").mkdir()
    con = sqlite3.connect(folder / "nlrb" / "nlrb.db")
    con.execute("create table filing (case_number, case_type, city, state, date_filed, status, reason_closed)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, "
                "city, state, zip)")
    for i in range(11):
        # number 9 has no address and a city that is on no list; number 10 is filed in 2023
        city, year = "Nowhereville" if i == 9 else "Atlanta", 2023 if i == 10 else 2024 + i % 2
        con.execute("insert into filing values (?,?,?,?,?,?,?)",
                    (f"10-RC-4000{i:02d}", "RC", city, "GA", f"{year}-05-{i + 1:02d}", "Closed", "Dismissed"))
        if i != 9:
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?)",
                        (f"10-RC-4000{i:02d}", "Demo", "Employer", "Employer", None, f"{i} Mill Rd", None, city, "GA", "30303"))
    con.commit()
    con.close()
    return folder


@pytest.fixture
def server(monkeypatch):
    calls = []

    def batch(rows, version):
        calls.append(len(rows))
        return [[str(r[0]), "a", "Match", "Exact", "M", "0,0", "1", "L", "13", "121", "1", "1"] for r in rows]

    monkeypatch.setattr(cg, "_batch", batch)
    return calls


def run(raw, answers="nlrb/sealed/geocode_all.csv.b64"):
    g1s.main(str(raw), str(raw / "nlrb" / "nlrb.db"), str(raw / answers))


def accept(monkeypatch, raw):
    pins = {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": "x",
            "snapshot_db_sha256": sha256(raw / "nlrb" / "nlrb.db")}
    monkeypatch.setattr(g1s, "pinned", lambda: pins)
    return pins


def test_totals_and_nothing_else(raw, server, monkeypatch, capsys):
    accept(monkeypatch, raw)
    run(raw)
    text = capsys.readouterr().out
    assert "filed 2024-2025: 10, with a county: 9 = 90.0%" in text and "at least 90%): PASS" in text
    assert "tier recorded: PASS" in text
    assert "with a street address: 9 = 90.0%" in text and "geocoder 9 = 90.0%, hud_zip 0 = 0.0%" in text and "none 1 = 10.0%" in text   # A18
    assert len(re.findall(r"\d+(?:\.\d+)?%", text)) == 8
    for word in (FULTON, "Fulton", "Atlanta", "Nowhereville", "GA", "10-RC", "Mill", "Dismissed", "2023", "Demo"):
        assert word not in text.replace(str(raw), "")


def test_the_rule_without_street_addresses(raw, server):
    """A18: the same petitions without step 1 of the rule."""
    cases = pr.petitions(raw / "nlrb" / "nlrb.db", 2024, 2025, sealed_output=True)
    geocodes, _ = petition_geocodes(raw, cases, raw / "nlrb" / "a.csv")
    first, other = with_counties(raw, cases, geocodes), with_counties(raw, cases, geocodes, street=False)
    assert first.county_method.value_counts().to_dict() == {"geocoder": 9, "none": 1}
    assert other.county_method.value_counts().to_dict() == {"hud_zip": 9, "none": 1} and not (other.county_confidence == "High").any()


def test_counties_are_only_in_files_named_by_hash(raw, server, monkeypatch, capsys):
    accept(monkeypatch, raw)
    run(raw)
    text, folder = capsys.readouterr().out, raw / "nlrb" / "sealed"
    assert sorted(p.name for p in folder.iterdir()) == ["county_2024_2025.csv.b64", "geocode_all.csv.b64"]
    for p in folder.iterdir():
        assert sha256(p) in text
        assert b"Atlanta" not in p.read_bytes() and FULTON.encode() not in p.read_bytes()
    rows = sealed.read(folder / "county_2024_2025.csv.b64").splitlines()
    assert len(rows) == 11 and sum(FULTON in r for r in rows) == 9
    assert not any(",2023," in r for r in rows)


def test_second_run_is_the_same_and_does_not_ask(raw, server, monkeypatch, capsys):
    accept(monkeypatch, raw)
    run(raw)
    first, asked = capsys.readouterr().out, len(server)
    run(raw)
    assert len(server) == asked
    assert capsys.readouterr().out == first.replace("asked in this run", "stored before this run")


@pytest.mark.parametrize("key, value", [("snapshot_db_sha256", "0"), ("snapshot_db_sha256", None), ("snapshot_date", "2026-12-25")])
def test_other_database_is_refused_before_it_is_read(raw, server, monkeypatch, key, value):
    accept(monkeypatch, raw)[key] = value
    monkeypatch.setattr(g1s, "petitions", lambda *a, **k: pytest.fail("database was read"))
    with pytest.raises(SystemExit, match="refused"):
        run(raw)


def test_answers_only_in_the_sealed_folder(raw, server, monkeypatch):
    accept(monkeypatch, raw)
    for path in ("nlrb/geocode/a.csv", "nlrb/sealed/a.csv", "nlrb/a.csv.b64"):
        with pytest.raises(SystemExit, match="sealed values"):
            run(raw, path)
    assert not server


def test_error_text_is_withheld(raw, monkeypatch, capfd):
    accept(monkeypatch, raw)

    def fail(*a, **k):
        raise KeyError("Atlanta 10-RC-400000")

    monkeypatch.setattr(g1s, "with_counties", fail)
    monkeypatch.setattr(cg, "_batch", lambda rows, v: [[str(r[0]), "a", "No_Match", *[""] * 9] for r in rows])
    with pytest.raises(SystemExit) as e:
        run(raw)
    assert "KeyError" in str(e.value) and "Atlanta" not in str(e.value) and e.value.__suppress_context__


def test_sealed_file_is_not_overwritten(tmp_path):
    p = tmp_path / "a.csv.b64"
    assert sealed.write(p, "x,1\n") == sealed.write(p, "x,1\n") == sha256(p)
    assert sealed.read(p) == "x,1\n"
    with pytest.raises(SystemExit, match="not overwritten"):
        sealed.write(p, "x,2\n")
    with pytest.raises(SystemExit, match="end in"):
        sealed.write(tmp_path / "a.csv", "x")


def test_only_two_scripts_read_sealed_years(raw):
    with pytest.raises(ValueError):
        pr.petitions(raw / "nlrb" / "nlrb.db", 2024, 2025)
    users = [p.name for p in (REPO / "src").glob("*.py") if re.search(r"petitions\(.*sealed_output=True",  p.read_text(encoding="utf-8"))]
    assert sorted(users) == ["campaigns.py", "g1_sealed_share.py"]


def test_codes_valid():
    d = pd.DataFrame({"county_fips": [FULTON, None], "unit_state": ["GA", "GA"], "county_confidence": ["High", "Unclassified"]})
    data = REPO / "data" / "raw"
    assert codes_valid(d, data)
    assert not codes_valid(d.assign(unit_state="AL"), data)            # county of another state
    assert not codes_valid(d.assign(county_fips=["13999", None]), data)   # no such county
    assert not codes_valid(d.assign(county_confidence=["High", None]), data)
