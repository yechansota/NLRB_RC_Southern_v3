"""Gates G2 to G5 and the charges, from an invented database and invented predictor files to the printed lines. The expected numbers
are counted from the list of invented cases, not with the functions of the scripts."""
import json, random, re, sqlite3
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from src import campaigns as cp
from src import case_check as cc
from src import census_geocoder as cg
from src import charges as ch
from src import g2_stage1_counts as g2
from src import g3_predictor_missing as g3
from src import g4_stage2_counts as g4
from src import g5_precision as g5
from src import missing_state as ms
from src import sealed, stage1_model
from src.look import sha256

REPO = Path(__file__).resolve().parents[1]
PLACES = {("Atlanta", "GA"): "13121", ("Decatur", "GA"): "13089", ("Birmingham", "AL"): "01073", ("Nowhereville", "GA"): None}
ZIPS = {"Atlanta": "30303", "Decatur": "30030", "Birmingham": "35203", "Nowhereville": ""}
UNIONS = {"Teamsters Local 5": "Teamsters", "International Brotherhood of Teamsters, Local 9": "Teamsters", "I.B.E.W. Local 2": "IBEW",
          "Demo Guild 7": "demo guild 7", "": ""}
FIPS = ["01073", "13089", "13121"]


def invented_cases():
    """(petitions, charges): lists of dicts."""
    draw, petitions, charges = random.Random(20261230), [], []
    day = lambda: (date(2013, 1, 1) + timedelta(days=draw.randrange(4748))).isoformat()
    for i in range(170):
        kind = draw.choice(["RC"] * 8 + ["RM", "RD"])
        city, state = draw.choices(list(PLACES), [6, 3, 3, 1])[0]
        petitions.append({"number": f"10-{kind}-{300000 + i}", "kind": kind, "day": day(), "city": city, "state": state,
                          "employer": f"Demo Plant {draw.randrange(9)} Inc", "union": draw.choices(list(UNIONS), [6, 4, 2, 2, 1])[0],
                          "employees": draw.choice([None, 0, 12, 40, 250]), "has_state": draw.random() > 0.08})
    texts = {"a1": ["8(a)(1) Coercive Rules"], "a3": ["8(a)(3) Discharge", "8(a)(1) Interrogation"], "a5": ["8(a)(5) Refusal to Bargain", "8(a)(1) x"],
             "a4": ["8(a)(4) Discharge"], "none": ["Other"], "empty": []}
    for i in range(260):
        city, state = draw.choices(list(PLACES), [6, 3, 3, 1])[0]
        charges.append({"number": f"10-CA-{500000 + i}", "kind": "CA", "day": day(), "city": city, "state": state, "employer": "Demo Plant",
                        "section": draw.choice(list(texts)), "has_state": draw.random() > 0.1})
        charges[-1]["texts"] = texts[charges[-1]["section"]]
    return petitions, charges


PETITIONS, CHARGES = invented_cases()


def write_database(path):
    con = sqlite3.connect(path)
    con.execute("create table filing (case_number, case_type, name, city, state, date_filed, status, reason_closed, "
                "number_of_voters_on_petition_or_charge, number_of_eligible_voters)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, city, state, zip)")
    con.execute("create table allegation (case_number, allegation)")
    con.execute("create table sought_unit (case_number, unit_sought)")
    for c in [*PETITIONS, *CHARGES]:
        place = (c["city"], c["state"]) if c["has_state"] else (None, None)
        con.execute("insert into filing values (?,?,?,?,?,?,?,?,?,?)", (c["number"], c["kind"], c["employer"], *place, c["day"], "Closed",
                                                                       "Dismissed", c.get("employees"), 99))
        role = "Charged Party / Respondent" if c["kind"] == "CA" else "Employer"
        street = "1 Mill Rd" if c["city"] != "Nowhereville" else None
        con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?)", (c["number"], c["employer"], role, "Employer", None, street, None,
                                                                            c["city"], c["state"], ZIPS[c["city"]]))
        if c["kind"] == "CA":       # the union that files the charge is not the employer
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?)", (c["number"], "Union", "Charging Party", "Union", None, "9 Hall",
                                                                                None, "Tampa", "FL", "33602"))
            con.executemany("insert into allegation values (?,?)", [(c["number"], t) for t in c["texts"]])
        elif c["union"]:
            con.execute("insert into participant values (?,?,?,?,?,?,?,?,?,?)", (c["number"], c["union"], "Petitioner", "Union", *[None] * 6))
    con.commit()
    con.close()


def write_predictors(raw):
    """Files of three counties and all quarters. Missing: wages of DeKalb from 2016Q1 to 2017Q4, QWI of Fulton from 2024Q4 on."""
    quarters, draw = [(y, q) for y in range(2013, 2026) for q in (1, 2, 3, 4)], random.Random(1)
    for source in g3.SOURCES:
        (raw / source).mkdir(exist_ok=True)
        (raw / source / "MANIFEST.csv").write_text("file,sha256,bytes,retrieved_utc,source\na,x,1,2026-12-16T01:00:00Z,x\nb,x,1,2026-12-18 (derived),x\n")
    pd.DataFrame([{"area_fips": f, "own_code": "5", "agglvl_code": "71", "industry_code": "10", "year": y, "qtr": q,
                   "disclosure_code": "N" if f == "13089" and y in (2016, 2017) else "", "qtrly_estabs": 1000 + 10 * i + 4 * y + q - 8052,
                   "avg_wkly_wage": draw.randrange(600, 1200)} for i, f in enumerate(FIPS) for y, q in quarters]
                 ).to_csv(raw / "qcew" / "qcew_i10_5states_x.csv", index=False)
    months = [(y, m) for y in range(2013, 2026) for m in range(1, 13)]
    laus = {}
    for f in FIPS:
        jobless = {k: draw.randrange(300, 900) for k in months}
        for code, value in (("04", jobless), ("05", {k: 10000 for k in months}), ("06", {k: 10000 + v for k, v in jobless.items()}),
                            ("03", {k: round(100 * v / (10000 + v), 1) for k, v in jobless.items()})):
            laus[f"LAUCN{f}00000000{code}"] = [{"year": str(y), "period": f"M{m:02d}", "footnotes": [{}],
                                                "value": "-" if (y, m) == (2025, 10) else str(value[y, m])} for y, m in months]
    (raw / "laus" / "laus_county_x.json").write_text(json.dumps(laus))
    for state, code in (("al", "01"), ("ga", "13")):
        rows = [{"geo_level": "C", "geography": f, "industry": "00", "ownercode": "A05", "sex": "0", "agegrp": "A00", "year": y, "quarter": q,
                 "SepBegR": 0.1 + draw.random() / 10, "sSepBegR": -1 if f == "13121" and (y, q) >= (2024, 4) else 9 if (y, q) == (2019, 1) else 1}
                for f in FIPS if f[:2] == code for y, q in quarters]
        pd.DataFrame(rows).to_csv(raw / "qwi" / f"qwi_{state}_sa_f_gc_ns_op_u_tot.csv", index=False)
    osha = [{"activity_nr": 100 + i, "owner_type": "A", "insp_type": "B", "insp_scope": "A", "site_zip": 1,
             "open_date": f"{2013 + i % 13}-0{i % 9 + 1}-15"} for i in range(200)]
    for state in ("AL", "GA", "NC", "SC", "TN"):
        (raw / "osha" / f"inspection_{state}.json").write_text(json.dumps(osha if state == "GA" else [dict(osha[0], insp_scope="D")]))
    (raw / "osha" / "related_activity_inspections.jsonl").write_text("")
    pd.DataFrame({"activity_nr": [r["activity_nr"] for r in osha], "county_hud": [[*FIPS, None][i % 4] for i in range(200)]}
                 ).to_csv(raw / "hud" / "osha_complaint_county_hud.csv", index=False)
    for state in ("nc", "sc"):
        (raw / "warn" / state).mkdir()
    pd.DataFrame({"year_file": [2014, 2014, 2018, 2018, 2025], "county": ["", "", "Wake", "N/A", "Wake"], "company": "SECRET"}
                 ).to_csv(raw / "warn" / "nc" / "nc_parsed.csv", index=False)
    report = "{0}_South_Carolina_WARN_Report_{1}.pdf"
    pd.DataFrame({"file": [report.format(2022, "12152022")] * 2 + [report.format(2025, "12292025")] * 3 + [report.format(2025, "01162026")] * 4
                  + [report.format(2026, "12112026_0")], "county": ["York"] * 9 + ["York"], "company": "SECRET"}
                 ).to_csv(raw / "warn" / "sc" / "sc_2022on_rows.csv", index=False)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    """data/raw with the sealed tables that the scripts for campaigns and charges make. No network."""
    raw = tmp_path_factory.mktemp("gates") / "raw"
    (raw / "nlrb").mkdir(parents=True)
    (raw / "hud").mkdir()
    (raw / "geo").symlink_to(REPO / "data" / "raw" / "geo", target_is_directory=True)
    for path in (REPO / "data" / "raw" / "hud").glob("hud_zip_county_*q4.json"):
        (raw / "hud" / path.name).symlink_to(path)
    write_predictors(raw)
    write_database(raw / "nlrb" / "nlrb.db")
    ms.save(raw / "nlrb" / "location_until_2023.csv", {})
    pins = {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": "x",
            "snapshot_db_sha256": sha256(raw / "nlrb" / "nlrb.db"), "location_sha256": sha256(raw / "nlrb" / "location_until_2023.csv")}
    with pytest.MonkeyPatch.context() as patch:
        for module in (cp, ms, ch, g2, g4, g5):
            patch.setattr(module, "pinned", lambda: pins)
        patch.setattr(cg, "_batch", lambda rows, version: [
            [str(r[0]), "a", "Match", "Exact", "M", "0,0", "1", "L", PLACES[r[2], r[3]][:2], PLACES[r[2], r[3]][2:], "1", "1"] for r in rows])
        database = str(raw / "nlrb" / "nlrb.db")
        cp.main(str(raw), database, str(raw / "nlrb" / "sealed" / "geocode_all.csv.b64"))
        yield raw, database


def run(capsys, module, *args):
    capsys.readouterr()
    module.main(*map(str, args))
    return capsys.readouterr().out


@pytest.fixture(scope="module")
def charged(folder):
    raw, database = folder
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()) as out:
        ch.main(str(raw), database, str(raw / "nlrb" / "sealed" / "geocode_charges.csv.b64"))
    return out.getvalue()


def used(first=2015, last=2023, kinds=("RC", "RM")):
    return [p for p in PETITIONS if p["kind"] in kinds and first <= int(p["day"][:4]) <= last]


county = lambda c: PLACES[c["city"], c["state"]]
NOT_PRINTED = re.compile(r"Atlanta|Decatur|Birmingham|Nowhere|Demo|Mill|Dismissed|10-R|10-CA|\b13\d{3}\b|\b01073\b|SECRET|Teamsters Local")


def test_charges(folder, charged):
    """The county comes from the charged employer, also without a state (A24); the sections decide on ca_a13."""
    raw, _ = folder
    for period, first, last in (("2013-2023", 2013, 2023), ("2024-2025", 2024, 2025)):
        d = [c for c in CHARGES if first <= int(c["day"][:4]) <= last]
        n = Counter(c["section"] for c in d)
        a13 = [c for c in d if c["section"] in ("a1", "a3")]
        placed, named = sum(county(c) is not None for c in d), len(d) - n["none"] - n["empty"]
        assert (f"Charges filed {period}: {len(d)}; with a county {placed} = {placed / len(d):.1%}; naming a section 8(a)(n) {named} = "
                f"{named / len(d):.1%}; for ca_a13 {len(a13)} = {len(a13) / len(d):.1%}, of these with a county "
                f"{sum(county(c) is not None for c in a13)}; left out because they name 8(a)(5) as well {n['a5']} = "
                f"{n['a5'] / len(d):.1%}\n") in charged
    lacking = sum(not c["has_state"] for c in CHARGES)
    assert f"whole country: {lacking}; state from the employer's address {lacking}, none 0 (left out); in the five states {lacking}\n" in charged
    assert lacking > 10 and "tier recorded: PASS" in charged and not NOT_PRINTED.search(charged.replace(str(raw), ""))
    table, _ = ms.sealed_table(raw, ch.NAME, flags=ch.FLAGS)
    assert dict(zip(table.case_number, table.county_fips.fillna(""))) == {c["number"]: county(c) or "" for c in CHARGES}
    assert table.a13.sum() == sum(c["section"] in ("a1", "a3") for c in CHARGES) and table.a13.dtype == bool
    assert set(table.case_number[table.a13_incl_a5]) == {c["number"] for c in CHARGES if c["section"] in ("a1", "a3", "a5")}


@pytest.mark.parametrize("texts, named, a13, incl_a5", [
    (["8(a)(1) Coercive Statements"], True, True, True), (["8(a)(3) Discharge"], True, True, True),
    (["8(a)(3) x", "8(a)(5) y"], True, False, True), (["8(a)(1) x 8(a)(5) y"], True, False, True), (["8(a)(5) y"], True, False, False),
    (["8(a)(4) x"], True, False, False), (["8(b)(1)(A) x"], False, False, False), (["8(a)(1"], False, False, False),
    ([None], False, False, False), ([], False, False, False)])
def test_sections_of_a_charge(texts, named, a13, incl_a5):
    d = ch.sorted_by_section(pd.DataFrame({"case_number": ["1"]}), {"1": texts})
    assert (d.section_named[0], d.a13[0], d.a13_incl_a5[0]) == (named, a13, incl_a5)


def test_gate_g2(folder, capsys):
    text = run(capsys, g2, *folder)
    placed = [p for p in used() if county(p)]
    by_year, by_state = Counter(int(p["day"][:4]) for p in placed), Counter(p["state"] for p in placed)
    assert f"with a county, 2015-2023: {len(placed)}; without one, left out: {len(used()) - len(placed)}\n" in text
    assert "by year: " + ", ".join(f"{y} {by_year[y]}" for y in range(2015, 2024)) + "\n" in text
    assert "by state: " + ", ".join(f"{s} {by_state[s]}" for s in ("AL", "GA", "NC", "SC", "TN")) + "\n" in text
    early = by_year[2015] + by_year[2016] + by_year[2017]
    assert f"(at least 50): {early}: {'PASS' if early >= 50 else 'FAIL'}\n" in text
    assert f"(warning above 60%): GA {by_state['GA'] / len(placed):.1%}: WARNING\n" in text
    cell = lambda p: (county(p), p["day"][:4], (int(p["day"][5:7]) - 1) // 3)
    assert (f"petitions {len(placed)}, RC only {sum(p['kind'] == 'RC' for p in placed)}, " in text
            and f"unique employers {len({(cell(p), p['employer']) for p in placed})} (each" in text)
    assert "2015-2023: PENDING, the author's sheet of session 1 is not finished\n" in text
    assert not NOT_PRINTED.search(text.replace(str(folder[0]), "")) and "2024" not in text and "2025" not in text.split("\ninput")[0]


def test_g2_passes_at_the_limit_and_fails_below_it(folder, capsys, monkeypatch):
    placed = [p for p in used() if county(p)]
    early, state = sum(int(p["day"][:4]) <= 2017 for p in placed), max(Counter(p["state"] for p in placed).values()) / len(placed)
    for least, most, result, warning in ((early, state, "PASS", "no warning"), (early + 1, state - 1e-9, "FAIL", "WARNING")):
        monkeypatch.setattr(g2, "limits", lambda: {"first_window_events_min": least, "largest_state_share_warn": most})
        text = run(capsys, g2, *folder)
        assert f"petitions of 2015-2017 (at least {least}): {early}: {result}\n" in text and f" {state:.1%}: {warning}\n" in text
    assert early > 10


def test_g2_counts_the_starts_of_the_campaign_table(folder, capsys):
    table, _ = ms.sealed_table(folder[0], "campaigns_2013_2025.csv.b64")
    first = table[table.case_type != "RD"].drop_duplicates("cluster")
    n = int((first.cluster_start.str[:4].astype(int).between(2015, 2023) & first.cluster_start_county.notna()).sum())
    assert f"cluster starts {n}, " in run(capsys, g2, *folder) and n > 20


def campaigns():
    """{first petition: petitions of the campaign}, from the rules on the invented list."""
    rows = [{"case_number": p["number"], "case_type": p["kind"], "date_filed": p["day"], "unit_city": p["city"], "unit_state": p["state"],
             "state_from": "database", "county_fips": county(p), "employer": p["employer"], "petitioner": p["union"],
             "facility_street": "1 Mill Rd", "facility_city": p["city"]} for p in PETITIONS]
    table, _ = cp.build(pd.DataFrame(rows), cp.load_names())
    return table


def holdout():
    """First petitions with a county of the campaigns of 2024 and 2025."""
    first = set(campaigns().query("case_type != 'RD'").campaign)
    return [p for p in PETITIONS if p["number"] in first and p["day"] >= "2024" and county(p)]


def test_gate_g4(folder, capsys):
    text, table, by_number = run(capsys, g4, *folder), campaigns(), {p["number"]: p for p in PETITIONS}
    first = [by_number[n] for n in table.campaign[table.case_type != "RD"].unique() if 2015 <= int(by_number[n]["day"][:4]) <= 2023]
    placed = [p for p in first if county(p)]
    assert f"Campaigns that started 2015-2023: {len(first)}; without a county, left out: {len(first) - len(placed)}\n" in text
    lacking = [p for p in placed if not p["employees"]]
    late = holdout()
    assert (f"without a number of employees: {len(lacking)} of {len(placed)} = {len(lacking) / len(placed):.1%}, of these without a state "
            f"in the database {sum(not p['has_state'] for p in lacking)}\n  `log_unit_size` (at most 35% missing in each period): 2015-2023 "
            f"{len(lacking) / len(placed):.1%}, campaigns that started 2024-2025 {sum(not p['employees'] for p in late) / len(late):.1%}: "
            "not used\n") in text
    assert f"left for Stage 2 (at least 300): {len(placed)}: FAIL\n" in text         # too many lack it, so nobody is left out for it
    kinds = Counter(p["kind"] for p in placed)
    assert f"first petition: RC {kinds['RC']}, RM {kinds['RM']}\n" in text and kinds["RM"]
    families = Counter(UNIONS[p["union"]] for p in used() if county(p))
    assert families["Teamsters"] >= 30 > families["IBEW"] and families[""]
    assert f"unions with at least 30: Teamsters {families['Teamsters']}\n" in text
    assert (f"other unions on the list: 1, petitions {families['IBEW']}; names that are not on the list: 1, petitions {families['demo guild 7']}, "
            f"at most {families['demo guild 7']} each; without a petitioner {families['']}\n") in text
    own = sum(UNIONS[p["union"]] == "Teamsters" for p in placed)
    assert f"`union_family`: own level {own}, other {len(placed) - own}\n" in text
    assert "`manufacturing`: PENDING" in text and not NOT_PRINTED.search(text.replace(str(folder[0]), "")) and "demo guild" not in text


def test_g4_uses_log_unit_size_up_to_the_limit(folder, capsys, monkeypatch):
    first = campaigns().query("case_type != 'RD'").campaign.unique()
    placed = [p for p in PETITIONS if p["number"] in first and 2015 <= int(p["day"][:4]) <= 2023 and county(p)]
    left = [p for p in placed if p["employees"]]
    for least, share, result in ((len(left), 0.99, "PASS"), (len(left) + 1, 0.99, "FAIL"), (len(left) + 1, 0.0, "PASS")):
        monkeypatch.setattr(g4, "limits", lambda: {"stage2_campaigns_min": least, "missing_share_max": share})
        text = run(capsys, g4, *folder)
        assert f"left for Stage 2 (at least {least}): {len(left if share else placed)}: {result}\n" in text
        assert (": used, so campaigns without it are left out as well\n" in text) == bool(share)
    assert 10 < len(left) < len(placed)


def test_g4_looks_at_log_unit_size_in_both_periods(folder, capsys, monkeypatch):
    """The variable is dropped if one of the two periods lacks it too often, also if it is the later one."""
    def those_without(lacking):
        monkeypatch.setattr(g4, "employees", lambda database, numbers: {n: None if lacking(n) else 5 for n in numbers})
        return run(capsys, g4, *folder)
    late = {p["number"] for p in holdout()}
    assert len(late) > 5
    text = those_without(lambda number: number in late)
    assert "2015-2023 0.0%, campaigns that started 2024-2025 100.0%: not used\n" in text
    text = those_without(lambda number: number not in late)
    assert "2015-2023 100.0%, campaigns that started 2024-2025 0.0%: not used\n" in text
    text = those_without(lambda number: False)
    assert "2015-2023 0.0%, campaigns that started 2024-2025 0.0%: used" in text and "2024" not in text.split("log_unit_size")[0]


def test_manufacturing_is_counted_when_the_sheet_is_finished(folder, capsys):
    """Codes of tier Low and cases without a code are unknown (A19)."""
    raw, _ = folder
    own, petitions = cc.files(raw, 1)[0], used(2013, 2023)
    codes = [("332", "High"), ("31", "Medium"), ("44", "High"), ("33", "Low"), ("", "Unclassified")]
    rows = [{"case_number": p["number"], "naics": codes[i % 5][0], "naics_confidence": codes[i % 5][1], "coder": "x", "date": "x"}
            for i, p in enumerate(petitions)]
    unfinished = [dict(rows[0], date="")] + rows[1:]
    placed = [r for r, p in zip(rows, petitions) if p["day"] >= "2015" and county(p)]
    kind = Counter(codes.index((r["naics"], r["naics_confidence"])) for r in placed)
    try:
        cc.write_book(own, pd.DataFrame(unfinished), [])
        assert "2015-2023: PENDING" in run(capsys, g2, *folder)
        own.unlink()
        cc.write_book(own, pd.DataFrame(rows), [])
        unknown = kind[3] + kind[4]
        line = f"2015-2023: yes {kind[0] + kind[1]}, no {kind[2]}, unknown {unknown} = {unknown / len(placed):.1%}; sheet SHA-256 {sha256(own)}\n"
        assert line in run(capsys, g2, *folder) and "`manufacturing`: yes" in run(capsys, g4, *folder)
    finally:
        own.unlink(missing_ok=True)


def test_gate_g3(folder, charged, capsys):
    raw, _ = folder
    text = run(capsys, g3, raw)
    placed = [p for p in used() if county(p)]
    quarter = lambda p: int(p["day"][:4]) * 4 + (int(p["day"][5:7]) - 1) // 3
    # wages of DeKalb are missing 2016Q1-2017Q4, so the growth from t-5 to t-1 is missing where t-1 or t-5 falls into these quarters
    gone = set(range(2016 * 4, 2018 * 4))
    wage = sum(county(p) == "13089" and bool({quarter(p) - 1, quarter(p) - 5} & gone) for p in placed) / len(placed)
    cells = 3 * 8
    assert "limit" not in text and f"(at most 35%): share of the petitions filed 2015-2023, share of the counties and quarters of 2024-2025\n" in text
    assert f"economic (g_wage, d_unemp): {wage:.1%} of the petitions, 0.0% of the counties and quarters: PASS\n" in text and 0 < wage < 0.35
    assert f"    g_wage: {wage:.1%} of the petitions, 0.0%" in text and "    d_unemp: 0.0% of the petitions, 0.0%" in text
    # QWI of Fulton is missing from 2024Q4 on, so t = 2025Q1 to 2025Q4 lack it
    assert f"exit (qwi_sep): 0.0% of the petitions, {4 / cells:.1%} of the counties and quarters: PASS\n" in text
    for bundle in ("workplace (osha_complaint)", "resistance (ca_a13)", "diffusion (diff_w)"):
        assert f"{bundle}: 0.0% of the petitions, 0.0% of the counties and quarters: PASS\n" in text
    assert "at least two values of every primary variable in 2015-2023: PASS\n  offset missing: 0\n" in text
    assert "Files pulled: qcew 2026-12-16 to 2026-12-18, laus" in text
    assert "suppressed wages: 2013-2023 8 of 132 = 6.1%, 2024-2025 0 of 24 = 0.0%; counties concerned 1 of 3\n" in text
    assert "fewer than 3 months: 2025Q4 3 counties with 2\n" in text
    assert "(200 inspections, 200 groups)" in text and "without a county, by year: 2013 4, 2014 4" in text
    assert "2024-2025: used 19 of 24 = 79.2%; distorted 0 of 24 = 0.0%; missing 5 of 24 = 20.8%; by flag -1: 5, 1: 19\n" in text
    assert "distorted 3 of 132" in text and "last quarter with a value: GA 2025Q4, AL 2025Q4" in text.replace("AL 2025Q4, GA 2025Q4", "GA 2025Q4, AL 2025Q4")
    assert "  NC: 2014 2/0, 2018 2/1, 2025 1/1\n  SC: 2022 2/2, 2025 4/4\n" in text
    assert charged.splitlines()[0] in text and charged.splitlines()[1] in text
    assert not NOT_PRINTED.search(text.replace(str(raw), "")) and text.count("SHA-256") == 9


def test_g3_fails_a_bundle_above_the_limit():
    """The limit holds for each period by itself, and a variable with one value is named."""
    cells = pd.MultiIndex.from_product([["a", "b"], [2016 * 4, 2024 * 4]], names=["fips", "qidx"]).to_frame(index=False)
    p = cells.assign(x=[1.0, 2.0, None, 3.0], y=[1.0, None, 1.0, None], z=[1.0, 1.0, 2.0, 1.0], ln_estab_lag1=0.0)
    events = pd.Series([3, 1], index=pd.MultiIndex.from_tuples([("a", 2016 * 4), ("b", 2016 * 4)], names=["fips", "qidx"]))
    lines = g3.bundle_lines(p, events, {"one": ["x", "z"], "two": ["y"], "three": ["z"]}, 0.35)
    assert lines[1] == "  one (x, z): 25.0% of the petitions, 0.0% of the counties and quarters: PASS"
    assert lines[4] == "  two (y): 0.0% of the petitions, 100.0% of the counties and quarters: FAIL, the bundle becomes secondary"
    assert "PASS" in lines[5] and lines[6].endswith("FAIL (x, y)")
    assert g3.bundle_lines(p, events, {"one": ["x"]}, 0.2)[1].endswith("FAIL, the bundle becomes secondary")


# ------------------------------------------------------------------------------------------------ G5
def small(**changes):
    return {**g5.settings(), "studies": 4, "draws": 39, **changes}


def test_gate_g5(folder, capsys, monkeypatch):
    monkeypatch.setattr(g5, "settings", lambda plan=small(): plan)
    text = run(capsys, g5, *folder)
    lines, placed = text.splitlines(), [p for p in used() if county(p)]
    late = sum(p["day"] >= "2022" for p in placed)
    assert re.fullmatch(rf"M0, fitted to {len(placed)} petitions of 2015-2023 in {len(FIPS) * 36} counties and quarters: dispersion \d+\.\d\d",
                        lines[0])
    assert lines[1] == (f"Simulated studies: 4 for each rate ratio; in each, 39 samples of the 3 counties; petitions expected in the training "
                        f"years {len(placed)}, in the holdout {late} (as in 2022-2023)")
    share = r"(\d+\.\d)% \[\d+\.\d%, \d+\.\d%\]"
    rows = [re.fullmatch(rf"  rate ratio (\d\.\d\d): holdout {share}; rolling origins {share}; judged together: holdout (\d+\.\d)%, rolling "
                         rf"origins (\d+\.\d)%, at least one {share}", line).groups() for line in lines[3:7]]
    assert [r[0] for r in rows] == ["1.00", "1.10", "1.25", "1.50"] and all(float(v) % 25 == 0 for r in rows for v in r[1:])
    assert lines[7].startswith(f"G5, power in the holdout at a rate ratio of 1.25 (limit 50%): {rows[2][1]}%: "
                               + ("enough" if float(rows[2][1]) >= 50 else "too low"))
    assert re.match(rf"  fits that did not converge: \d+ of {4 * 4 * 7 * 2}; counties and quarters without a forecast", lines[8])
    assert not NOT_PRINTED.search(text.replace(str(folder[0]), "")) and "2024" not in text and text.count("SHA-256") == len(lines) - 10
    assert text == run(capsys, g5, *folder)                 # the seed fixes every number


def test_cells_of_g5(folder):
    p, _ = g5.cells(*folder)
    counted = Counter((county(c), int(c["day"][:4]), (int(c["day"][5:7]) + 2) // 3) for c in used() if county(c))
    assert len(p) == len(FIPS) * 36 and (p.year.min(), p.year.max()) == (2015, 2023)
    assert p.petitions.tolist() == [counted[f, y, q] for f, y, q in zip(p.fips, p.year, p.quarter)]
    # establishments of the quarter before; they grow by one in each quarter from 2013Q1 on
    assert np.exp(p.offset).round(6).tolist() == [1000 + 10 * FIPS.index(f) + 4 * y + q - 8053 for f, y, q in zip(p.fips, p.year, p.quarter)]
    assert (p.region_lag == p.groupby("qidx").own_lag.transform("sum")).all() and p.own_lag.sum() > 0
    assert p.county.tolist() == [FIPS.index(f) for f in p.fips]


def test_g5_drops_the_starts_of_the_sealed_years_at_once(folder, monkeypatch):
    given, count = [], g5.recent_starts
    monkeypatch.setattr(g5, "recent_starts", lambda raw, spans, *more: given.append(spans) or count(raw, spans, *more))
    g5.cells(*folder)
    everything = ms.sealed_table(folder[0], "cluster_starts_2013_2025.csv.b64")[0].cluster_start
    assert (everything >= "2024").any() and sorted(given[0].cluster_start) == sorted(d for d in everything if d < "2024")


@pytest.mark.parametrize("above, needed, words", [(0.5, 0.5, "enough, the holdout stays the only primary comparison"),
                                                 (0.49, 0.5, "too low, the pooled gain of the rolling origins becomes the second primary")])
def test_g5_decides_with_the_holdout_at_1_25(folder, capsys, monkeypatch, above, needed, words):
    """Studies with results that are fixed beforehand: 100 for each rate ratio, the same share above zero in each."""
    count = {"n": 0}

    def study(p, X, log_mean, dispersion, plan, rng):
        ratio, i = divmod(count["n"], 100)
        count["n"] += 1
        holdout, rolling = i < (100 * above if ratio == 2 else 7), i >= 60
        return {"holdout": [holdout, i < 5], "rolling": [rolling, i >= 90]}, 1 if i == 0 else 0, 3 if i == 1 else 0
    monkeypatch.setattr(g5, "settings", lambda plan=small(studies=100): plan)
    monkeypatch.setattr(g5, "study", study)
    lines = run(capsys, g5, *folder).splitlines()
    n = round(100 * above)
    low, high = (f"{v:.1%}" for v in g5.exact(n / 100, 100))
    # judged together: holdout if its 97.5% interval is above zero, or the 95% interval and the 97.5% interval of the rolling origins
    assert lines[5] == (f"  rate ratio 1.25: holdout {n}.0% [{low}, {high}]; rolling origins 40.0% [30.3%, 50.3%]; judged together: holdout "
                        "5.0%, rolling origins 10.0%, at least one 15.0% [8.6%, 23.5%]")
    assert lines[3].startswith("  rate ratio 1.00: holdout 7.0% [2.9%, 13.9%];")
    assert lines[7] == f"G5, power in the holdout at a rate ratio of 1.25 (limit {needed:.0%}): {n}.0%: {words}" + " result" * (above < needed)
    assert lines[8] == ("  fits that did not converge: 4 of 5600; counties and quarters without a forecast, because their state had no petition "
                        "in the training years: 12")


def test_the_effect_that_g5_puts_in(folder, capsys, monkeypatch):
    """The logarithm of the rate ratio for each SD of ln(1 + `diff_w`), on top of the means of M0; other random numbers in each study."""
    means, first = {}, []

    def study(p, X, log_mean, dispersion, plan, rng):
        means.setdefault(len(first) // 4, (log_mean, X[:, -1], p))
        first.append(rng.random())
        return {"holdout": [False, False], "rolling": [False, False]}, 0, 0
    monkeypatch.setattr(g5, "settings", lambda plan=small(): plan)
    monkeypatch.setattr(g5, "study", study)
    run(capsys, g5, *folder)
    (none, z, p), x = means[0], np.log(1 + means[0][2].diff_w)
    assert z == pytest.approx(((x - x.mean()) / x.std(ddof=0)).to_numpy()) and len(set(first)) == 16
    for i, ratio in enumerate((1.10, 1.25, 1.50), 1):
        assert means[i][0] - none == pytest.approx(np.log(ratio) * z, abs=1e-12)
    assert np.exp(none).sum() == pytest.approx(p.petitions.sum(), rel=0.2)


def test_two_results_judged_together():
    """Holm: the smaller p value against 2.5%, and only then the other one against 5%. [95% interval above zero, 97.5% interval above
    zero] of the holdout and of the rolling origins."""
    no, some, clear = [False, False], [True, False], [True, True]
    for holdout, rolling, expected in ((no, no, (False, False)), (some, no, (False, False)), (some, some, (False, False)),
                                       (clear, no, (True, False)), (no, clear, (False, True)), (clear, some, (True, True)),
                                       (some, clear, (True, True)), (clear, clear, (True, True))):
        assert g5.together(holdout, rolling) == expected


def invented_panel(seed=3):
    """60 counties and the quarters of 2015-2023, 12 counties in each state."""
    draw = np.random.default_rng(seed)
    fips = [s + f"{2 * i + 1:03d}" for s in stage1_model.STATES for i in range(12)]
    p = pd.DataFrame([(f, q // 4, q % 4 + 1, q) for f in fips for q in g5.QUARTERS], columns=["fips", "year", "quarter", "qidx"])
    p["county"], p["offset"], p["own_lag"] = p.fips.factorize()[0], np.repeat(draw.normal(6, 1, 60), 36), draw.poisson(0.5, len(p))
    p["region_lag"], z = p.groupby("qidx").own_lag.transform("sum"), draw.normal(size=len(p))
    p["petitions"] = draw.poisson(0.4, len(p))
    return p, np.column_stack([stage1_model.terms(p), z]), np.log(p.petitions.sum() * np.exp(p.offset) / np.exp(p.offset).sum()).to_numpy(), z


def test_a_simulated_study(monkeypatch):
    """Both models meet the same petitions, each origin only the years before it, and the holdout new petitions."""
    p, X, log_mean, _ = invented_panel()
    calls, real = [], g5.gains
    monkeypatch.setattr(g5, "gains", lambda *a: calls.append(a) or real(*a))
    g5.study(p, X, log_mean, 1.0, small(), np.random.default_rng(1))
    year = p.year.to_numpy()
    (_, _, train, test, y, scored), origins = calls[0], calls[1:]
    late = np.isin(year, [2022, 2023])
    assert train.all() and (test == late).all() and len(y) == len(p) and (np.asarray(scored) != np.asarray(y)[late]).any()
    assert abs(y.sum() / p.petitions.sum() - 1) < 0.2 and abs(scored.sum() / p.petitions[late].sum() - 1) < 0.3
    assert isinstance(y, stage1_model.Simulated) and isinstance(scored, stage1_model.Simulated)
    assert len(origins) == 6
    for t, (_, _, train, test, before, new) in zip(range(2018, 2024), origins):
        assert (train == (year < t)).all() and (test == (year == t)).all()
        assert (np.asarray(before) == np.asarray(y)[year < t]).all() and (np.asarray(new) == np.asarray(y)[year == t]).all()


def test_the_total_of_petitions_does_not_depend_on_the_effect():
    _, _, log_mean, z = invented_panel()
    for ratio in (1.0, 1.5):
        assert g5.scaled(log_mean + np.log(ratio) * z, 321).sum() == pytest.approx(321)
    assert g5.scaled(log_mean, 321)[:2] == pytest.approx(np.exp(log_mean[:2]) * 321 / np.exp(log_mean).sum())


def test_an_effect_is_found_and_none_is_not():
    p, X, log_mean, z = invented_panel()
    above = {}
    for ratio in (1.0, 2.5):
        found = [g5.study(p, X, log_mean + np.log(ratio) * z, 1.0, small(draws=199), np.random.default_rng([int(ratio), i]))
                 for i in range(12)]
        above[ratio] = [sum(f[0][k][0] for f in found) for k in ("holdout", "rolling")]
        assert all(f[0][k][1] <= f[0][k][0] for f in found for k in f[0]) and sum(f[1] + f[2] for f in found) == 0
    assert max(above[1.0]) <= 2 and min(above[2.5]) >= 10


def test_a_fit_that_did_not_converge_counts_as_not_above_zero(monkeypatch):
    p, X, log_mean, z = invented_panel()
    args = (p, X, log_mean + np.log(3) * z, 1.0, small())
    assert g5.study(*args, np.random.default_rng(1))[0] == {"holdout": [True, True], "rolling": [True, True]}
    real, calls = stage1_model.fit, []

    def fit(X, offset, y, broken=9):                      # the ninth fit is one of the fourth origin
        calls.append(1)
        b, a, converged = real(X, offset, y)
        return b, a, converged and len(calls) != broken
    monkeypatch.setattr(stage1_model, "fit", fit)
    assert g5.study(*args, np.random.default_rng(1))[:2] == ({"holdout": [True, True], "rolling": [False, False]}, 1)


def test_settings_of_g5():
    """PROTOCOL section 10 and A26."""
    assert g5.settings() == {"effects": [1.10, 1.25, 1.50], "chance": 1.00, "studies": 200, "seed": 20270101, "holdout": [2022, 2023],
                             "least": 0.50, "decides": 1.25, "origins": [2018, 2019, 2020, 2021, 2022, 2023], "draws": 999}


def test_scripts_refuse_another_database(folder, monkeypatch):
    raw, database = folder
    for module, args in ((g2, [raw, database]), (g4, [raw, database]), (g5, [raw, database]),
                         (ch, [raw, database, raw / "nlrb" / "sealed" / "geocode_charges.csv.b64"])):
        monkeypatch.setattr(module, "pinned", lambda: {"snapshot_date": None, "snapshot_sha256": None, "snapshot_db_sha256": None})
        with pytest.raises(SystemExit, match="refused"):
            module.main(*map(str, args))
    with pytest.raises(SystemExit, match="sealed"):
        monkeypatch.setattr(ch, "pinned", ms.pinned)
        ch.main(str(raw), database, str(raw / "nlrb" / "geocode.csv"))


def test_gates_stop_without_the_sealed_tables(folder, tmp_path):
    with pytest.raises(SystemExit, match="campaigns_2013_2025.csv.b64 is missing"):
        g3.main(str(tmp_path))


def test_a_case_table_of_another_database_is_refused(folder, monkeypatch):
    raw, database = folder
    table, _ = ms.sealed_table(raw, "campaigns_2013_2025.csv.b64")
    monkeypatch.setattr(cp, "sealed_table", lambda *a, **k: (table[table.date_filed >= "2014"], "x"))
    with pytest.raises(SystemExit, match="not made from this database"):
        g2.main(str(raw), database)


def test_sealed_table_reads_what_write_sealed(tmp_path):
    ms.write(tmp_path, "x.csv.b64", pd.DataFrame({"case_number": ["1", "2"], "county": ["01073", None], "n": [1, 2], "ok": [True, False]}))
    d, line = ms.sealed_table(tmp_path, "x.csv.b64", flags=["ok"])
    assert d.county.tolist()[0] == "01073" and pd.isna(d.county[1]) and d.n.tolist() == ["1", "2"] and d.ok.tolist() == [True, False]
    assert line.endswith(sha256(tmp_path / "nlrb" / "sealed" / "x.csv.b64")) and sealed.read(tmp_path / "nlrb" / "sealed" / "x.csv.b64")


def test_years_of_the_gates_match_the_protocol_file():
    plan = yaml.safe_load((REPO / "config" / "prereg.yaml").read_text(encoding="utf-8"))
    scope, first_test = plan["scope"], plan["evaluation"]["rolling_origin"]["test_years"][0]
    assert list(g3.TRAINING) == scope["training_years"] == [g2.FIRST, g2.SEALED_FROM - 1] and list(g3.HOLDOUT) == scope["holdout_years"]
    assert (g4.FIRST, g4.LAST, g3.HISTORY) == (scope["training_years"][0], scope["holdout_years"][1], int(scope["history_start"][:4]))
    assert g2.WINDOW == (scope["training_years"][0], first_test - 1) and ch.YEARS == (g3.HISTORY, g4.LAST)
    assert set(plan["bundles"]["resistance"]) == {"ca_a13"} and plan["stage2"]["campaign_predictors"][0] == "log_unit_size"
