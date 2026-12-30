"""Industry codes: sheets, sample and agreement, on invented petitions and codes, without network (A23)."""
import contextlib, io, shutil, sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src import case_check as cc
from src import census_geocoder as cg
from src import missing_state as ms
from src.look import sha256

REPO = Path(__file__).resolve().parents[1]
PLAN = cc.settings()
STRATA, HOW = PLAN["cases"]["strata"], PLAN["intervals"]["kappa"]


# ------------------------------------------------------------------------------------------------ sample
def frame(rc, rm, flagged=()):
    kinds = ["RC"] * rc + ["RM"] * rm
    return pd.DataFrame({"case_number": [f"10-{t}-{i:06d}" for i, t in enumerate(kinds)], "case_type": kinds,
                         "boundary": [i in flagged for i in range(rc + rm)]})


@pytest.mark.parametrize("rc, rm, sizes", [
    (700, 15, (70, 15)), (701, 25, (71, 20)), (30, 0, (3, 0)), (9, 300, (1, 30)), (70, 20, (7, 20)), (1, 201, (1, 21)), (0, 1, (0, 1))])
def test_size_of_the_random_sample(rc, rm, sizes):
    """10% rounded up, at least 20 RM petitions or all of them."""
    d = cc.sample(frame(rc, rm), STRATA, 1)
    assert tuple(int((d.case_type == t).sum()) for t in ("RC", "RM")) == sizes
    assert set(zip(d.case_type, d.N, d.n)) == {(t, N, n) for t, N, n in zip(("RC", "RM"), (rc, rm), sizes) if n}


def test_a_share_that_floating_point_makes_a_little_larger():
    assert 0.07 * 100 > 7 and len(cc.sample(frame(100, 0), {"RC": {"share": 0.07, "at_least": 0}}, 1)) == 7


def test_boundary_cases_are_all_there_and_counted_apart():
    flagged = {3, 50, 120, 205}
    d = cc.sample(frame(200, 10, flagged), STRATA, PLAN["sample_seed"])
    number = d.case_number.str[-6:].astype(int)
    assert set(number[d.boundary]) == flagged and d.row.tolist() == list(range(1, len(d) + 1)) and not number.is_monotonic_increasing
    assert int((d.n > 0).sum()) == 30 and d[d.n == 0].boundary.all() and (d[d.n > 0].N / d[d.n > 0].n).sum() == pytest.approx(210)
    assert d.equals(cc.sample(frame(200, 10, flagged).iloc[::-1], STRATA, PLAN["sample_seed"]))        # the order of the sheet does not matter
    assert not d.equals(cc.sample(frame(200, 10, flagged), STRATA, 2))
    plain = cc.sample(frame(200, 10), STRATA, PLAN["sample_seed"])
    assert set(plain.case_number) == set(d.case_number[d.n > 0])                                       # the marks do not change the draw


# ------------------------------------------------------------------------------------------------ files and commands
def build(folder):
    """data/raw with the public geography files and a database: 40 RC and 3 RM petitions of 2013-2023, four later ones."""
    (folder / "nlrb").mkdir(parents=True)
    for name in ("geo", "hud"):
        (folder / name).symlink_to(REPO / "data" / "raw" / name, target_is_directory=True)
    con = sqlite3.connect(folder / "nlrb" / "nlrb.db")
    con.execute("create table filing (case_number, case_type, name, city, state, date_filed, status, reason_closed)")
    con.execute("create table participant (case_number, participant, type, subtype, address, address_1, address_2, city, state, zip)")
    con.execute("create table sought_unit (case_number, unit_sought, created_at)")
    con.execute("create table voting_unit (case_number, description)")
    for i in range(47):
        kind, day = "RM" if i in (0, 20, 42, 46) else "RC", f"{2013 + i % 11 if i < 43 else 2024 + i % 2}-03-01"
        number = f"10-{kind}-{400000 + i}"
        con.execute("insert into filing values (?,?,?,?,?,?,?,?)", (number, kind, "x", "Atlanta", "GA", day, "Closed", "Dismissed"))
        con.executemany("insert into participant values (?,?,?,?,?,?,?,?,?,?)", [
            (number, "=Demo Foods" if i == 1 else f"Demo {i}", "Employer", "Employer", None, "1 Mill Rd", None, "Atlanta", "GA", "30303"),
            (number, "Teamsters Local 1", "Petitioner", "Union", None, None, None, None, None, None)])
        if i:
            con.executemany("insert into sought_unit values (?,?,?)", [(number, f"All drivers\nof plant {i}", "x")] * (1 + (i == 2)))
        con.execute("insert into voting_unit values (?,?)", (number, "Voted unit"))
    con.commit()
    con.close()
    return folder


def pin(patch, folder):
    """The database of `folder` is the pinned one, the study is not registered, and the geocoder is an invented one."""
    pins = {"snapshot_date": "2027-01-03", "snapshot_date_min": "2027-01-01", "snapshot_sha256": "x", "location_sha256": None,
            "snapshot_db_sha256": sha256(folder / "nlrb" / "nlrb.db")}
    for module in (cc, ms):
        patch.setattr(module, "pinned", lambda: pins)
    patch.setattr(cc, "registered", lambda: False)
    patch.setattr(cc, "OUT", folder.parent / "coding")
    patch.setattr(cg, "_batch", lambda rows, v: [[str(r[0]), "a", "Match", "Exact", "M", "0,0", "1", "L", "13", "121", "1", "1"] for r in rows])
    return folder


@pytest.fixture
def raw(tmp_path, monkeypatch):
    return pin(monkeypatch, build(tmp_path / "raw"))


def main(raw, step, session=1):
    paths = [str(raw / "nlrb" / "nlrb.db"), str(raw / "nlrb" / "sealed" / "geocode_all.csv.b64")]
    cc.main(step, str(session), str(raw), *paths[:{"sheet": 1, "draw": 2, "score": 0}[step]])


def fill(path, **columns):
    """Write into a workbook as a person does. A value is a constant or a function of the row."""
    from openpyxl import load_workbook

    book = load_workbook(path)
    page = book["coding"]
    head = [c.value for c in page[1]]
    for line in page.iter_rows(min_row=2):
        row = dict(zip(head, (c.value for c in line)))
        for name, value in columns.items():
            line[head.index(name)].value = value(row) if callable(value) else value
    book.save(path)


SIGNED = {"coder": "AB", "date": pd.Timestamp("2027-01-20").to_pydatetime()}


def last(row):
    return int(row["employer"].split()[-1]) if row["employer"][-1].isdigit() else 1


@pytest.fixture(scope="module")
def first_draw(tmp_path_factory):
    """Session 1 after the draw: petitions with an even number are factories; number 7 is a boundary case, number 9 has no code."""
    with pytest.MonkeyPatch.context() as patch, contextlib.redirect_stdout(io.StringIO()) as out:
        raw = pin(patch, build(tmp_path_factory.mktemp("first") / "raw"))
        main(raw, "sheet")
        fill(cc.files(raw, 1)[0], naics=lambda r: None if last(r) == 9 else 336390 if last(r) % 2 == 0 else "62", **SIGNED,
             naics_confidence=lambda r: "Unclassified" if last(r) == 9 else "High",
             naics_notes=lambda r: "Decision: 811310" if last(r) == 7 else None)
        main(raw, "draw")
    return raw, out.getvalue()


@pytest.fixture
def drawn(first_draw, tmp_path, monkeypatch):
    """A copy of it for each test."""
    return pin(monkeypatch, Path(shutil.copytree(first_draw[0], tmp_path / "raw", symlinks=True))), first_draw[1]


def key(raw, session=1):
    return pd.read_csv(cc.files(raw, session)[2], dtype=str, keep_default_na=False)


def test_the_sheet_of_the_author(raw, capsys, monkeypatch):
    seen, original = [], cc.petitions
    monkeypatch.setattr(cc, "petitions", lambda *a, **k: seen.append((a[1:3], k["sealed_output"])) or original(*a, **k))
    main(raw, "sheet")
    text, path = capsys.readouterr().out, cc.files(raw, 1)[0]
    assert seen == [((2013, 2023), False)] and "Session 1: 43 RC and RM petitions filed 2013-2023, 1 of them without a description" in text
    assert sha256(path) in text and "Demo" not in text and "10-RC" not in text
    d = cc.read_book(path)
    assert list(d.columns) == ["case_number", "employer", "address", "filed", "unit", *cc.AUTHOR] and d.filed.is_monotonic_increasing
    row = d.set_index("case_number").loc["10-RC-400001"]
    assert row.tolist() == ["=Demo Foods", "1 Mill Rd, Atlanta, GA 30303", "2014-03-01", "All drivers of plant 1", *[""] * 6]
    assert d.unit[d.case_number == "10-RC-400002"].item() == "All drivers of plant 2"                  # the same text twice
    assert not d.map(lambda v: "Voted" in v or "Teamsters" in v).any(axis=None)                        # no vote and no union is shown
    with pytest.raises(SystemExit, match="is not overwritten"):
        main(raw, "sheet")


def test_the_draw_gives_the_coder_no_case_number_and_no_code(drawn):
    raw, text = drawn
    k, d = key(raw), cc.read_book(cc.files(raw, 1)[1])
    assert "Session 1: " in text and "random sample: RC 4 of 40, RM 3 of 3" in text and "boundary cases: 1, of these" in text
    assert all(sha256(p) in text for p in cc.files(raw, 1)) and "Demo" not in text and "10-R" not in text
    assert list(d.columns) == ["row", "employer", "address", "filed", "unit", *cc.CODER] and d.row.tolist() == k.row.tolist()
    assert not d[cc.CODER].map(bool).any(axis=None) and not d.map(lambda v: "10-R" in v or "ecision" in v).any(axis=None)
    pages = pd.read_excel(cc.files(raw, 1)[1], sheet_name=None, dtype=str)
    assert list(pages) == ["coding", "NAICS sectors", "counties"] and len(pages["counties"]) == 467
    assert pages["counties"].iloc[0].tolist() == ["01001", "AL", "Autauga County"] and pages["NAICS sectors"].naics.tolist() == list(cc.SECTORS)
    assert list(k.columns) == cc.KEY and set(k.script_county) == {"13121"} and set(k.case_number[k.boundary == "True"]) == {"10-RC-400007"}
    assert [n.split("-")[2] for n in k.case_number] == [f"{400000 + last(r)}" for r in d.to_dict("records")]      # one row, one case
    with pytest.raises(SystemExit, match="is drawn already"):
        main(raw, "draw")


@pytest.mark.parametrize("change, message", [
    ({}, "no initials or no date in 43 lines: 2, 3, 4"), (SIGNED, "no tier for naics in 43 lines"),
    ({**SIGNED, "naics_confidence": "Low"}, "naics is no valid code, or stands next to Unclassified in 43 lines"),
    ({**SIGNED, "naics_confidence": "Unclassified", "naics": "62"}, "naics is no valid code, or stands next to Unclassified"),
    ({**SIGNED, "naics_confidence": "High", "naics": "35"}, "naics is no valid code"),
    ({**SIGNED, "naics_confidence": "High", "naics": "31-33"}, "naics is no valid code"),
    ({"case_number": "10-RC-1"}, "does not hold the petitions of this session")])
def test_the_draw_waits_for_a_finished_sheet(raw, change, message):
    main(raw, "sheet")
    fill(cc.files(raw, 1)[0], **change)
    with pytest.raises(SystemExit, match=message):
        main(raw, "draw")
    assert not any(p.exists() for p in cc.files(raw, 1)[1:])


def test_session_2_waits_for_registration_and_the_second_build(raw, capsys, monkeypatch):
    for step in ("sheet", "draw", "score"):
        with pytest.raises(SystemExit, match="refused: session 2 follows registration"):
            main(raw, step, 2)
    monkeypatch.setattr(cc, "registered", lambda: True)
    with pytest.raises(SystemExit, match="refused: session 2 follows registration"):
        main(raw, "sheet", 2)
    ms.save(raw / "nlrb" / "sealed" / "location_from_2024.csv.b64", {})
    main(raw, "sheet", 2)
    assert "Session 2: 4 RC and RM petitions filed 2024-2025, 0 of them" in capsys.readouterr().out
    fill(cc.files(raw, 2)[0], naics="722511", naics_confidence="Medium", **SIGNED)
    main(raw, "draw", 2)
    assert "random sample: RC 1 of 3, RM 1 of 1" in capsys.readouterr().out and set(key(raw, 2).script_county) == {"13121"}


def right(row):
    return {"naics": "3363" if last(row) % 2 == 0 else "622110", "naics_confidence": "Medium"}


def test_the_score(drawn, capsys):
    raw, _ = drawn
    own, sheet, k = cc.files(raw, 1)
    fill(sheet, naics=lambda r: right(r)["naics"], naics_confidence="Medium", county_fips=lambda r: 13121 if last(r) else "13089",
         county_confidence="High", **SIGNED)
    fill(own, naics="11")                                        # a change of the author after the draw changes nothing
    main(raw, "score")
    text = capsys.readouterr().out
    assert "manufacturing vs not, random sample: n 7, equal 100.0%, kappa 1.00 [1.00, 1.00], PABAK 1.00, AC1 1.00" in text
    assert "manufacturing vs not, boundary cases: n 1, equal 100.0%, kappa not estimable" in text and text.count("at least 0.60") == 1
    assert text.rstrip().split("Action rule")[1].splitlines()[0].endswith("(the limit is the author's choice): met")
    assert "Demo" not in text and "10-R" not in text and sha256(sheet) in text and sha256(k) in text
    table, cases = (pd.read_csv(cc.OUT / f"second_coder_v3_{name}.csv", dtype=str, keep_default_na=False) for name in ("agreement", "cases"))
    assert sorted(set(table.part)) == ["boundary cases", "random sample", "random sample, RC", "random sample, RM"] and len(table) == 24
    # the published rows name no case, no employer and no place, and are enough to compute kappa again
    assert list(cases.columns) == ["session", "case_type", "N", "n", "boundary", "manufacturing_author", "manufacturing_coder", "group_author",
                                   "group_coder", "tier_author", "tier_coder", "same_county"] and len(cases) == len(key(raw))
    published = "".join((cc.OUT / f"second_coder_v3_{name}.csv").read_text(encoding="utf-8") for name in ("agreement", "cases"))
    assert not any(word in published for word in ("Demo", "10-R", "Atlanta", "13121", "13089", "Mill", "drivers"))
    assert cases.same_county.tolist().count("False") == int((key(raw).case_number == "10-RM-400000").sum())
    assert set(zip(cases.manufacturing_author, cases.group_author)) <= {("1", "3363"), ("0", "non-target"), ("unknown", "Unclassified")}


def test_kappa_can_be_computed_again_from_the_published_rows(drawn):
    """With its interval. The rows are sorted by what they hold, so their order does not tell which case a row is."""
    raw, _ = drawn
    other = key(raw).query("n != '0' and case_type == 'RC'").row.iloc[0]          # the coders differ in this case
    fill(cc.files(raw, 1)[1], naics=lambda r: right(r)["naics"] if str(r["row"]) != other else "62" if last(r) % 2 == 0 else "31",
         naics_confidence="High", county_fips="13121", county_confidence="High", **SIGNED)
    main(raw, "score")
    table, d = (pd.read_csv(cc.OUT / f"second_coder_v3_{name}.csv") for name in ("agreement", "cases"))
    assert d.sort_values(list(d.columns), ignore_index=True).equals(d)
    d = d[d.n > 0].assign(weight=lambda x: x.N / x.n, **{f"{cc.RULE}|{who}": np.where(d[d.n > 0][f"manufacturing_{who}"].astype(str) == "1", "yes", "no")
                                                         for who in ("author", "coder")})
    again = cc.compare(d, cc.RULE, True, PLAN["intervals"]["kappa"])
    published = table[(table.measure == cc.RULE) & (table.part == "random sample")].iloc[0]
    assert all(published[x] == pytest.approx(again[x], abs=1e-4) for x in ("n", "equal", "kappa", "kappa_low", "kappa_high"))
    assert 0 < again["kappa"] < 1 and again["kappa_low"] < again["kappa_high"]


@pytest.mark.parametrize("columns, message", [
    ({}, "no initials or no date"), (SIGNED, "no tier for naics"),
    ({**SIGNED, "naics": "62", "naics_confidence": "High"}, "no tier for county_fips"),
    ({**SIGNED, "naics": "62", "naics_confidence": "High", "county_confidence": "High", "county_fips": "13122"}, "county_fips is no valid code"),
    ({**SIGNED, "naics": "62", "naics_confidence": "High", "county_confidence": "Unclassified", "county_fips": "13121"}, "county_fips is no valid code"),
    ({**SIGNED, "row": "1"}, "the cases in the coder's sheet are not the drawn ones")])
def test_an_unfinished_sheet_of_the_coder_stops_the_score(drawn, columns, message):
    fill(cc.files(drawn[0], 1)[1], **columns)
    with pytest.raises(SystemExit, match=message):
        main(drawn[0], "score")
    assert not cc.OUT.exists()


def test_a_county_of_alabama_keeps_its_first_zero(drawn):
    path = cc.files(drawn[0], 1)[1]
    fill(path, county_fips=1073)
    assert set(cc.read_book(path).county_fips) == {"01073"}


@pytest.mark.parametrize("arguments", [("read", "1"), ("draw", "3", "x", "y"), ("draw", "1", "x"), ("score", "1", "x"), ("sheet", "1")])
def test_other_commands_are_refused(raw, arguments):
    with pytest.raises(SystemExit, match="usage"):
        cc.main(*arguments[:2], str(raw), *arguments[2:])


def test_another_database_or_an_open_answer_file_is_refused(raw):
    with pytest.raises(SystemExit, match="sealed values"):
        cc.main("draw", "1", str(raw), str(raw / "nlrb" / "nlrb.db"), str(raw / "nlrb" / "a.csv"))
    cc.pinned()["snapshot_db_sha256"] = "0"
    with pytest.raises(SystemExit, match="refused: the database"):
        main(raw, "sheet")


# ------------------------------------------------------------------------------------------------ codes and agreement
@pytest.mark.parametrize("naics, tier, made, value, group", [
    ("336390", "High", "yes", "1", "3363"), ("31", "Medium", "yes", "1", "non-target"), ("33", "High", "yes", "1", "Unclassified"),
    ("336", "High", "yes", "1", "Unclassified"), ("336510", "High", "yes", "1", "non-target"), ("333", "High", "yes", "1", "333"),
    ("335312", "Medium", "yes", "1", "335R"), ("335910", "Medium", "yes", "1", "3359"), ("33", "Low", "no", "unknown", "Unclassified"),
    ("336411", "Low", "no", "unknown", "3364"), ("62", "Low", "no", "unknown", "non-target"), ("62", "High", "no", "0", "non-target"),
    ("", "Unclassified", "no", "unknown", "Unclassified")])
def test_codes_that_follow_from_naics_and_tier(naics, tier, made, value, group):
    """A code of tier Low counts as unknown for `manufacturing` (A19); the groups of v2.3 do not look at the tier."""
    out = cc.derived(pd.Series([naics]), pd.Series([tier]), pd.Series([""]), PLAN["subgroup"])
    assert [v[0] for v in out.values()][:3] == [made, value, group]
    assert out["one of the seven groups vs not"][0] == ("yes" if group not in ("non-target", "Unclassified") else "no")


def answers(*counts, n=0, N=0, kind="RC", session=1, boundary=False, measure=cc.RULE):
    """Coded cases: numbers of (yes, yes), (yes, no), (no, yes) and (no, no) of author and coder."""
    pairs = [p for p, k in zip([("yes", "yes"), ("yes", "no"), ("no", "yes"), ("no", "no")], counts) for _ in range(k)]
    d = pd.DataFrame(pairs, columns=[f"{measure}|author", f"{measure}|coder"])
    return d.assign(session=session, case_type=kind, N=N, n=n, weight=N / n if n else 0.0, boundary=boundary)


@pytest.mark.parametrize("counts, kappa, pabak, ac1", [((40, 9, 6, 45), 0.70, 0.70, 0.70), ((80, 10, 5, 5), 0.32, 0.70, 0.81)])
def test_the_same_agreement_can_have_two_kappas(counts, kappa, pabak, ac1):
    """Two tables with 85% equal answers (Feinstein and Cicchetti 1990); kappa falls if one answer is rare, the other two do not."""
    r = cc.compare(answers(*counts), cc.RULE, False, HOW)
    assert (round(r["kappa"], 2), round(r["pabak"], 2), round(r["ac1"], 2), r["equal"]) == (kappa, pabak, ac1, pytest.approx(0.85))
    assert r["kappa_low"] < r["kappa"] < r["kappa_high"] and r["draws_with_kappa"] == 999


def test_weights():
    """One of 10 RC petitions and every RM petition were coded: a weight of 10 has the same effect as ten equal cases."""
    d = pd.concat([answers(3, 1, 0, 6, n=10, N=100), answers(2, 2, 2, 4, n=10, N=10, kind="RM")], ignore_index=True)
    ten = pd.concat([answers(30, 10, 0, 60), answers(2, 2, 2, 4)], ignore_index=True)
    weighted, plain = cc.compare(d, cc.RULE, True, HOW), cc.compare(ten, cc.RULE, False, HOW)
    assert [weighted[x] for x in ("equal", "kappa", "pabak", "ac1")] == pytest.approx([plain[x] for x in ("equal", "kappa", "pabak", "ac1")])
    assert weighted["kappa"] != pytest.approx(cc.compare(d, cc.RULE, False, HOW)["kappa"], abs=0.01) and weighted["n"] == 20


def test_the_bootstrap_draws_within_session_and_case_type(monkeypatch):
    d = pd.concat([answers(5, 0, 0, 5, n=10, N=100), answers(0, 3, 0, 0, n=3, N=3, kind="RM"), answers(4, 0, 0, 0, n=4, N=40, session=2)], ignore_index=True)
    seen, original = [], cc.agreement
    monkeypatch.setattr(cc, "agreement", lambda a, b, w, size: seen.extend(np.sort(w).tolist()) or original(a, b, w, size))
    first = cc.compare(d, cc.RULE, True, {"draws": 50, "seed": 3})
    assert all(w == [1.0] * 3 + [10.0] * 14 for w in seen) and len(seen) == 51
    assert first == cc.compare(d, cc.RULE, True, {"draws": 50, "seed": 3}) and first != cc.compare(d, cc.RULE, True, {"draws": 50, "seed": 4})


def test_a_kappa_that_cannot_be_computed():
    r = cc.compare(answers(0, 0, 0, 12), cc.RULE, False, HOW)
    assert np.isnan([r["kappa"], r["kappa_low"], r["kappa_high"]]).all() and r["equal"] == r["pabak"] == r["ac1"] == 1


def full(d):
    """The same codes for every measure."""
    return d.assign(**{f"{m}|{who}": d[f"{cc.RULE}|{who}"] for m in cc.MEASURES for who in ("author", "coder")})


@pytest.mark.parametrize("random, rm, boundary, below", [
    ((30, 5, 5, 60), (5, 0, 0, 5), (10, 0, 0, 10), False),                 # kappa of the random sample 0.76
    ((30, 5, 5, 60), (2, 3, 3, 2), (5, 5, 5, 5), False),                   # a low kappa in RM or among the boundary cases calls for nothing
    ((20, 12, 12, 56), (5, 0, 0, 5), (10, 0, 0, 10), True),                # 0.46, although the other parts agree
    ((0, 0, 0, 100), (0, 0, 0, 10), (10, 0, 0, 10), True)])                # not estimable is not a pass
def test_only_the_weighted_kappa_of_the_random_sample_calls_for_action(random, rm, boundary, below):
    d = full(pd.concat([answers(*random, n=100, N=1000), answers(*rm, n=10, N=10, kind="RM"), answers(*boundary, boundary=True)], ignore_index=True))
    table = cc.results(d, "session 1", {"draws": 20, "seed": 1})
    lines = cc.report(table, PLAN["action_rules"]["manufacturing"]["kappa_min"])
    assert ("not met by session 1; main measurement limitation" in lines[-1]) == below and lines[-1].endswith("met") != below
    assert table.set_index(["measure", "part"]).loc[(cc.RULE, "random sample"), "n"] == 110


def test_both_sessions_are_reported_apart_and_together(drawn, capsys, monkeypatch):
    raw, _ = drawn
    monkeypatch.setattr(cc, "registered", lambda: True)
    ms.save(raw / "nlrb" / "sealed" / "location_from_2024.csv.b64", {})
    main(raw, "sheet", 2)
    fill(cc.files(raw, 2)[0], naics="336390", naics_confidence="High", **SIGNED)
    main(raw, "draw", 2)
    for session in (1, 2):
        fill(cc.files(raw, session)[1], naics=lambda r: "3363" if last(r) % 2 == 0 else "62", naics_confidence="High", county_fips="13121",
             county_confidence="High", **SIGNED)
    capsys.readouterr()
    main(raw, "score", 2)
    text, table = capsys.readouterr().out, pd.read_csv(cc.OUT / "second_coder_v3_agreement.csv")
    assert set(table.cases_of) == {"session 1", "session 2", "both sessions"} and all(sha256(p) in text for s in (1, 2) for p in cc.files(raw, s)[1:])
    n = table[(table.measure == cc.RULE) & (table.part == "random sample")].set_index("cases_of").n
    assert n["session 1"] == 7 and n["session 2"] == 2 and n["both sessions"] == 9
