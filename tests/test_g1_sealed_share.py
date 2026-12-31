"""Gate G1: the 2024-2025 share shows one number and keeps counties in sealed files. Invented petitions, no network."""
import re, sqlite3
from pathlib import Path

import pandas as pd
import pytest

from src import census_geocoder as cg
from src import g1_county_coding as g1
from src import g1_sealed_share as g1s
from src import missing_state as ms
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
            "snapshot_db_sha256": sha256(raw / "nlrb" / "nlrb.db"), "location_sha256": None}
    for module in (g1s, ms):
        monkeypatch.setattr(module, "pinned", lambda: pins)
    return pins


def test_totals_and_nothing_else(raw, server, monkeypatch, capsys):
    accept(monkeypatch, raw)
    run(raw)
    text = capsys.readouterr().out
    assert "filed 2024-2025: 10, with a county: 9 = 90.0%" in text and "at least 90%): PASS" in text
    assert "tier recorded: PASS" in text
    assert "with a street address: 9 = 90.0%" in text and "geocoder 9 = 90.0%, hud_zip 0 = 0.0%" in text and "none 1 = 10.0%" in text   # A18
    assert "whole country: 0; state from nlrb.gov 0, from the employer's address 0, from neither 0 (left out)" in text              # A21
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


def add(raw, *cases):
    """Petitions without a state: (number, type, filing date, street, city, state of the employer)."""
    con = sqlite3.connect(raw / "nlrb" / "nlrb.db")
    for number, kind, day, street, city, state in cases:
        con.execute("insert into filing values (?,?,?,?,?,?,?)", (number, kind, None, None, day, "Closed", "Dismissed"))
        con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?)",
                    (number, "Demo", "Employer", "Employer", None, street, None, city, state, None))
    con.commit()
    con.close()


def test_the_build_after_registration(raw, server, monkeypatch, capsys):
    """A21: the first build uses the employer's address, the second one the Location; the first files stay as they are."""
    add(raw, ("10-RC-400020", "RC", "2024-06-01", "20 Mill Rd", "Atlanta", "GA"), ("10-RC-400021", "RC", "2024-06-01", "21 Elm St", "Chicago", "IL"),
        ("10-RM-400022", "RM", "2025-06-01", "22 Elm St", "Miami", "FL"), ("12-RC-400023", "RC", "2025-06-01", None, None, None))
    accept(monkeypatch, raw)
    run(raw)
    text, folder = capsys.readouterr().out, raw / "nlrb" / "sealed"
    assert "filed 2024-2025: 11, with a county: 10 = 90.9%" in text and "first build" not in text
    assert "whole country: 4; state from nlrb.gov 0, from the employer's address 3, from neither 1 (left out); in the five states 1" in text
    first = {p.name: p.read_bytes() for p in folder.iterdir()}
    # after registration: 20 lies in Alabama, 21 in Macon and not where its employer has its office, 22 has no Location
    ms.save(folder / "location_from_2024.csv.b64", {"10-RC-400020": "Mobile, AL", "10-RC-400021": "Macon, GA", "10-RM-400022": "", "12-RC-400023": "Reno, NV"})
    run(raw)
    text, second = capsys.readouterr().out, folder / "after_registration"
    assert "filed 2024-2025: 12, with a county: 11 = 91.7%" in text
    assert "whole country: 4; state from nlrb.gov 3, from the employer's address 1, from neither 0 (left out); in the five states 2" in text
    assert "against the first build: 2 cases with another row or in one build only, of these filed up to 2023 0" in text
    assert sorted(p.name for p in second.iterdir()) == ["county_2024_2025.csv.b64", "geocode_added.csv.b64"]
    assert all(sha256(p) in text for p in (*second.iterdir(), folder / "geocode_all.csv.b64", folder / "location_from_2024.csv.b64"))
    assert {name: (folder / name).read_bytes() for name in first} == first
    table = [r.split(",") for r in sealed.read(second / "county_2024_2025.csv.b64").splitlines()]
    assert {r[0]: r[3:6] for r in table if r[0] in ("10-RC-400020", "10-RC-400021", "10-RM-400022")} == {
        "10-RC-400020": ["AL", "nlrb.gov", "01097"], "10-RC-400021": ["GA", "nlrb.gov", "13021"]}
    for word in ("Mobile", "Atlanta", "Macon", "Chicago", "Alabama", FULTON, "01097", "13021", "10-RC"):
        assert word not in text.replace(str(raw), "")


def test_the_script_for_the_training_years(raw, server, monkeypatch, capsys, tmp_path):
    """A21 (e): both sources of the state are checked against petitions that have one."""
    add(raw, ("10-RC-400030", "RC", "2016-06-01", "30 Mill Rd", "Atlanta", "GA"), ("10-RC-400031", "RC", "2017-06-01", "31 Elm St", "Miami", "FL"),
        ("10-RM-400032", "RM", "2018-06-01", None, None, None), ("10-RC-400033", "RC", "2024-06-01", "33 Mill Rd", "Atlanta", "GA"))
    pins, sheet, answers = accept(monkeypatch, raw), tmp_path / "sheet.csv", raw / "nlrb" / "sealed" / "geocode_all.csv.b64"
    arguments = [str(p) for p in (raw, raw / "nlrb" / "nlrb.db", answers, sheet)]
    d = pd.DataFrame([("check", "RC", "2016-01-01", "match", ""), ("check", "RM", "2017-01-01", "", ""), ("test", "RC", "2016-01-01", "match", "")],
                     columns=["step", "case_type", "date_filed", "result", "note"])
    d.to_csv(sheet, index=False)
    with pytest.raises(SystemExit, match="not finished"):
        g1.main(*arguments)
    d.assign(result="match").to_csv(sheet, index=False)
    with pytest.raises(SystemExit, match="run src/missing_state.py first"):
        g1.main(*arguments)
    file = raw / "nlrb" / "location_until_2023.csv"
    ms.save(file, {"10-RC-400030": "", "10-RC-400031": "Macon, GA", "10-RM-400032": "Tampa, FL"})
    pins["location_sha256"] = sha256(file)
    g1.main(*arguments)
    text = capsys.readouterr().out
    assert "total 2015-2023: 3/3 = 100.0%" in text and f"Location file {file.as_posix()}: SHA-256 {sha256(file)}" in text
    assert "whole country: 3; state from nlrb.gov 2, from the employer's address 1, from neither 0 (left out); in the five states 2" in text
    assert "of the 2 petitions among the cases of the spot check it has the same state for 2, the same city for 2" in text
    assert "of the 1 petitions with a state in the database it gives a state for 1, the same one for 1; it gives a city as well for 1" in text
    assert not any(word in text.replace(str(raw), "") for word in ("Atlanta", "Macon", "Miami", "Tampa", "10-RC", "Mill", "2024", "2025", FULTON))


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


def test_only_three_scripts_read_sealed_years(raw):
    with pytest.raises(ValueError):
        pr.petitions(raw / "nlrb" / "nlrb.db", 2024, 2025)
    using = lambda pattern: sorted(p.name for p in (REPO / "src").glob("*.py") if re.search(pattern, p.read_text(encoding="utf-8")))
    # src/pair_check.py gets those years from src/campaigns.py
    assert using(r"petitions\(.*sealed_output=True") == ["campaigns.py", "charges.py", "g1_sealed_share.py"]
    # the sealed tables are read for gates G2 to G5 only, which print totals
    assert using(r"sealed_table\(raw") == ["campaigns.py", "g3_predictor_missing.py", "g5_precision.py", "missing_state.py"]
    assert using(r"training_cases\(raw") == ["campaigns.py", "g2_stage1_counts.py", "g4_stage2_counts.py", "g5_precision.py"]
    assert using(r"holdout_campaigns\(raw") == ["campaigns.py", "g4_stage2_counts.py"]


def test_codes_valid():
    d = pd.DataFrame({"county_fips": [FULTON, None], "unit_state": ["GA", "GA"], "county_confidence": ["High", "Unclassified"]})
    data = REPO / "data" / "raw"
    assert codes_valid(d, data)
    assert not codes_valid(d.assign(unit_state="AL"), data)            # county of another state
    assert not codes_valid(d.assign(county_fips=["13999", None]), data)   # no such county
    assert not codes_valid(d.assign(county_confidence=["High", None]), data)
