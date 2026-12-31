"""Industry codes of petitions: the author's sheet, the sample for the second coder, and how far the two agree (A20, A23).

    python -m src.look <entry> src.case_check sheet 1 data/raw data/raw/nlrb/nlrb.db
    python -m src.look <entry> src.case_check draw 1 data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64
    python -m src.look <entry> src.case_check score 1 data/raw

Session 1 holds the RC and RM petitions filed 2013-2023 and takes place before registration; no later petition is read. Session 2
holds those filed 2024-2025. It follows registration and the second build of the sealed files (A21), and is refused earlier.

`sheet` writes data/raw/nlrb/coding/author_<session>.xlsx, a workbook with all petitions of the session, in which the author
enters the codes. `draw` runs only when it is finished. It draws the sample and writes two files to data/raw/nlrb/second_coder/:
cases_<session>.xlsx for the coder, without case numbers, and cases_<session>_key.csv, which the coder does not get. The key holds
the strata, the codes that the author had given by then, and the county of the script. `score` compares the coder with the key, so
a code that the author changes later does not count. It prints totals and writes two tables to outputs/coding/. The one with a
row for each case has no case number, name or place, and its rows are sorted by what they hold, because the order of the sheet can
be worked out from the public seed. Nothing in data/raw/nlrb is ever committed.

Both workbooks show the unit that the petition asks for. The voting unit is left out, because the database has one only if votes
were counted.

The sample of a session is a random 10% of its RC petitions and of its RM petitions, rounded up, with at least 20 RM petitions,
or all if there are fewer. A petition stands for N / n petitions, N in its stratum and n drawn. To these come all boundary cases:
petitions with `decision:` in the author's notes. One that was drawn as well is coded once and counts in both parts.

Both coders enter a NAICS code of two to six digits and a tier. The script derives `manufacturing` (31 to 33; a code of tier Low
counts as unknown, A19) and the industry groups of v2.3. Agreement: share of equal codes and Cohen's kappa; for questions with two
answers also PABAK (Byrt et al. 1993) and Gwet's AC1 (2008). The 95% interval of kappa comes from a bootstrap that draws within
session and case type, also where all petitions of a stratum were used. The action rule looks at the weighted kappa of the random
sample for `manufacturing` against everything else (0, tier Low, unknown), in each session and in both together. One of these
numbers below the limit is enough.
"""
import math, re, sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src import sealed
from src.g1_county_coding import petition_geocodes, with_counties
from src.look import ROOT, sha256
from src.missing_state import added_answers, stored
from src.pair_check import address
from src.petition_county import PLACES, STATES
from src.petition_records import PETITIONS, petitions, units_sought
from src.snapshot import pinned, problem, registered

OUT = ROOT / "outputs" / "coding"
TIERS = ["High", "Medium", "Low", "Unclassified"]
SECTORS = {"11": "Agriculture, Forestry, Fishing and Hunting", "21": "Mining, Quarrying, and Oil and Gas Extraction",
           "22": "Utilities", "23": "Construction", "31": "Manufacturing", "32": "Manufacturing", "33": "Manufacturing",
           "42": "Wholesale Trade", "44": "Retail Trade", "45": "Retail Trade", "48": "Transportation and Warehousing",
           "49": "Transportation and Warehousing", "51": "Information", "52": "Finance and Insurance",
           "53": "Real Estate and Rental and Leasing", "54": "Professional, Scientific, and Technical Services",
           "55": "Management of Companies and Enterprises",
           "56": "Administrative and Support and Waste Management and Remediation Services", "61": "Educational Services",
           "62": "Health Care and Social Assistance", "71": "Arts, Entertainment, and Recreation",
           "72": "Accommodation and Food Services", "81": "Other Services (except Public Administration)",
           "92": "Public Administration"}      # NAICS 2022
GROUPS = {"3361": "3361", "3362": "3362", "3363": "3363", "3364": "3364", "333": "333", "3359": "3359", "3351": "335R",
          "3352": "335R", "3353": "335R"}      # first digits and group, v2.3 config/prereg.yaml `industries`
AUTHOR = ["naics", "naics_confidence", "naics_source", "naics_notes", "coder", "date"]
CODER = ["naics", "naics_confidence", "naics_source", "county_fips", "county_confidence", "naics_notes", "coder", "date"]
WIDTHS = {"row": 6, "employer": 34, "address": 40, "unit": 70, "naics_confidence": 18, "naics_source": 45, "county_confidence": 18,
          "naics_notes": 35, "sector": 75, "county": 28}
KEY = ["row", "case_number", "case_type", "N", "n", "boundary", "author_naics", "author_tier", "script_county"]
RULE, CODE, GROUP = "manufacturing vs not", "manufacturing (1, 0, unknown)", "industry group of v2.3"
MEASURES = {RULE: True, CODE: False, GROUP: False, "one of the seven groups vs not": True, "tier High or Medium vs other": True,
            "county, script vs coder": False}      # True: two answers
PUBLISHED = ["session", "case_type", "N", "n", "boundary", "manufacturing_author", "manufacturing_coder", "group_author",
             "group_coder", "tier_author", "tier_coder", "same_county"]


def settings(config=ROOT / "config" / "prereg.yaml"):
    """`second_coder` of config/prereg.yaml, with the definition of the subgroup."""
    config = yaml.safe_load(Path(config).read_text(encoding="utf-8"))
    return {**config["second_coder"], "subgroup": config["scope"]["subgroup"]}


def files(raw, session):
    """Workbook of the author, workbook of the coder and key of a session."""
    nlrb = Path(raw, "nlrb")
    return (nlrb / "coding" / f"author_{session}.xlsx", nlrb / "second_coder" / f"cases_{session}.xlsx",
            nlrb / "second_coder" / f"cases_{session}_key.csv")


def is_naics(codes):
    """True for a code of two to six digits that starts with a sector."""
    return codes.str.fullmatch(f"(?:{'|'.join(SECTORS)})" + r"\d{0,4}")


def counties(raw):
    """county_fips, state and name of the 467 counties (Census, 2020)."""
    p = pd.read_csv(Path(raw, PLACES), sep="|", dtype=str).rename(columns={"STATE": "state", "COUNTYNAME": "county"})
    p = p[p.state.isin(STATES)].assign(county_fips=lambda x: x.STATEFP + x.COUNTYFP)
    return p[["county_fips", "state", "county"]].drop_duplicates().sort_values("county_fips", ignore_index=True)


# ------------------------------------------------------------------------------------------------ workbooks
def write_book(path, table, entries, lists=()):
    """Workbook with the rows of `table` and the empty columns `entries`; further pages list the sectors of NAICS and `lists`,
    pairs of a title and a table."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    if path.exists():
        raise SystemExit(f"{path.as_posix()} is there already and is not overwritten")
    book = Workbook()
    pages = [("coding", table.assign(**dict.fromkeys(entries, ""))),
             ("NAICS sectors", pd.DataFrame(SECTORS.items(), columns=["naics", "sector"])), *lists]
    for title, rows in pages:
        page = book.active if title == "coding" else book.create_sheet()
        page.title, page.freeze_panes = title, "C2" if title == "coding" else "A2"
        for i, values in enumerate([rows.columns, *rows.itertuples(index=False)], 1):
            for j, value in enumerate(values, 1):
                cell = page.cell(i, j, re.sub(r"[\x00-\x1f]", " ", str(value)) or None)
                cell.number_format, cell.alignment = "@", Alignment(wrap_text=True, vertical="top")
                cell.font = Font(name="Calibri", size=11, bold=i == 1)
                if cell.data_type == "f":           # a name that starts with "=" is not a formula
                    cell.data_type = "s"
        for j, name in enumerate(rows.columns, 1):
            page.column_dimensions[get_column_letter(j)].width = WIDTHS.get(name, 14)
            if name.endswith("_confidence"):
                choice = DataValidation(type="list", formula1=f'"{",".join(TIERS)}"', allow_blank=True)
                page.add_data_validation(choice)
                choice.add(f"{get_column_letter(j)}2:{get_column_letter(j)}{len(rows) + 1}")
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def read_book(path):
    """The page `coding` of a workbook as text; a county code that lost its first zero gets it back."""
    if not path.exists():
        raise SystemExit(f"{path.as_posix()} is missing")
    d = pd.read_excel(path, sheet_name="coding", dtype=object, keep_default_na=False)
    d = d.map(lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip())
    return d.assign(county_fips=d.county_fips.where(d.county_fips == "", d.county_fips.str.zfill(5))) if "county_fips" in d else d


def check_finished(name, d, codes):
    """Stop if a row of the workbook lacks something. `codes`: {column with a code: test for valid codes}; the tier is in the
    column `..._confidence` of that name."""
    faults = {"no initials or no date": (d.coder == "") | (d.date == "")}
    for code, valid in codes.items():
        tier = d[code.split("_")[0] + "_confidence"]
        fits = np.where(tier == "Unclassified", d[code] == "", valid(d[code]))
        faults[f"no tier for {code}"] = ~tier.isin(TIERS)
        faults[f"{code} is no valid code, or stands next to Unclassified"] = tier.isin(TIERS) & ~fits.astype(bool)
    for fault, rows in faults.items():
        lines = [str(i + 2) for i in np.flatnonzero(rows)]
        if lines:
            raise SystemExit(f"{name}: {fault} in {len(lines)} lines: {', '.join(lines[:20])}{', ...' if len(lines) > 20 else ''}")


# ------------------------------------------------------------------------------------------------ sheet and draw
def session_cases(session, database, years):
    """(petitions of a session in filing order with address and unit, lines that name the input files)."""
    locations, inputs = stored(database, with_sealed=session == 2)
    c = petitions(database, *years, PETITIONS, sealed_output=session == 2, keep_date=True, parties=True, locations=locations)
    c = c.assign(filed=c.date_filed.str[:10], address=[address(r) for r in c.itertuples()],
                 unit=c.case_number.map(units_sought(database, c.case_number)).fillna(""))
    return c.sort_values(["filed", "case_number"], ignore_index=True), inputs


def write_sheet(session, raw, database):
    years, path = settings()["sessions"][session - 1]["cases_filed"], files(raw, session)[0]
    c, inputs = session_cases(session, database, years)
    write_book(path, c[["case_number", "employer", "address", "filed", "unit"]], AUTHOR)
    empty = int((c.unit == "").sum())
    return [f"Session {session}: {len(c)} RC and RM petitions filed {years[0]}-{years[1]}, {empty} of them without a description "
            "of the unit", f"  for the author {path.as_posix()}: SHA-256 {sha256(path)}", *inputs]


def sample(cases, strata, seed):
    """The drawn petitions and all boundary cases in random order, with N and n of the stratum (0 if not drawn) and a row
    number. `cases`: case_number, case_type, boundary."""
    rng, d = np.random.default_rng(seed), cases.sort_values("case_number", ignore_index=True).assign(N=0, n=0)
    for kind, rule in strata.items():
        rows = d.index[d.case_type == kind]
        n = min(len(rows), max(math.ceil(round(rule["share"] * len(rows), 6)), rule["at_least"]))
        d.loc[rng.choice(rows, n, replace=False), ["N", "n"]] = len(rows), n
    d = d[(d.n > 0) | d.boundary]
    d = d.loc[rng.permutation(d.index)].reset_index(drop=True)
    return d.assign(row=range(1, len(d) + 1))


def write_sample(session, raw, database, answers):
    plan, (own, sheet, key) = settings(), files(raw, session)
    if key.exists():
        raise SystemExit(f"session {session} is drawn already; {key.as_posix()} is not overwritten")
    c, inputs = session_cases(session, database, plan["sessions"][session - 1]["cases_filed"])
    codes = read_book(own)
    if sorted(codes.case_number) != sorted(c.case_number):
        raise SystemExit("the author's sheet does not hold the petitions of this session")
    check_finished("the author's sheet", codes, {"naics": is_naics})
    geocodes, source = petition_geocodes(raw, c, answers, added=added_answers(raw))
    by_script = with_counties(raw, c, geocodes)[["case_number", "county_fips"]].rename(columns={"county_fips": "script_county"})
    c = c.merge(by_script, on="case_number").merge(codes[["case_number", *AUTHOR[:4]]], on="case_number")
    c["boundary"] = c.naics_notes.str.contains("decision:", case=False, regex=False)
    d = sample(c, plan["cases"]["strata"], plan["sample_seed"])
    d = d.rename(columns={"naics": "author_naics", "naics_confidence": "author_tier"})
    write_book(sheet, d[["row", "employer", "address", "filed", "unit"]], CODER, [("counties", counties(raw))])
    d[KEY].to_csv(key, index=False)
    drawn, both = d[d.n > 0].groupby("case_type")[["n", "N"]].first(), int((d.boundary & (d.n > 0)).sum())
    return [f"Session {session}: {len(d)} cases for the second coder",
            "  random sample: " + ", ".join(f"{r.Index} {r.n} of {r.N}" for r in drawn.itertuples()),
            f"  boundary cases: {int(d.boundary.sum())}, of these in the random sample as well {both}",
            *(f"  {name} {p.as_posix()}: SHA-256 {sha256(p)}" for name, p in (("from the author", own), ("for the coder", sheet),
                                                                              ("not for the coder", key))), source, *inputs]


# ------------------------------------------------------------------------------------------------ score
def industry_group(naics):
    """Group of v2.3; Unclassified if there is no code or if it is too short to tell."""
    return next((g for first, g in GROUPS.items() if naics.startswith(first)),
                "Unclassified" if any(first.startswith(naics) for first in GROUPS) else "non-target")


def derived(naics, tier, county, subgroup):
    """{measure: codes} of one coder."""
    yes_no = lambda x: np.where(x, "yes", "no")
    firm, group = tier.isin(subgroup["tiers"]), naics.map(industry_group)
    made = naics.str[:2].isin(subgroup["naics_prefixes"])
    values = (yes_no(firm & made), np.where(~firm, "unknown", np.where(made, "1", "0")), group,
              yes_no(group.isin(GROUPS.values())), yes_no(tier.isin(["High", "Medium"])), county)
    return dict(zip(MEASURES, map(np.asarray, values)))


def manufacturing(raw, numbers):
    """Text for gates G2 and G4: `manufacturing` of the petitions `numbers`, filed up to 2023, by the author's finished sheet."""
    own = files(raw, 1)[0]
    try:
        codes = read_book(own)
        check_finished("the author's sheet", codes, {"naics": is_naics})
    except SystemExit:
        return "PENDING, the author's sheet of session 1 is not finished"
    value = dict(zip(codes.case_number, derived(codes.naics, codes.naics_confidence, None, settings()["subgroup"])[CODE]))
    count = pd.Series([value[n] for n in numbers], dtype=object).value_counts()
    return (f"yes {count.get('1', 0)}, no {count.get('0', 0)}, unknown {count.get('unknown', 0)} = "
            f"{count.get('unknown', 0) / len(numbers):.1%}; sheet SHA-256 {sha256(own)}")


def coded(raw, session, subgroup):
    """One row per case of a session: key, weight, the published columns, and for each measure the codes of author and coder."""
    _, sheet, key = files(raw, session)
    k, d = pd.read_csv(key, dtype=str, keep_default_na=False), read_book(sheet)
    if sorted(d.row) != sorted(k.row):
        raise SystemExit(f"session {session}: the cases in the coder's sheet are not the drawn ones")
    check_finished("the coder's sheet", d, {"naics": is_naics, "county_fips": lambda x: x.isin(counties(raw).county_fips)})
    d = k.merge(d, on="row").assign(session=session, boundary=lambda x: x.boundary == "True")
    d[["N", "n"]] = d[["N", "n"]].astype(int)
    d["weight"] = d.N / d.n.where(d.n > 0, 1)
    both = {"author": derived(d.author_naics, d.author_tier, d.script_county, subgroup),
            "coder": derived(d.naics, d.naics_confidence, d.county_fips, subgroup)}
    for who, codes in both.items():
        d = d.assign(**{f"{m}|{who}": codes[m] for m in MEASURES})
        d = d.assign(**{f"manufacturing_{who}": codes[CODE], f"group_{who}": codes[GROUP]})
    d = d.assign(tier_author=d.author_tier, tier_coder=d.naics_confidence, same_county=d.script_county == d.county_fips)
    return d.sort_values(PUBLISHED, ignore_index=True)


def agreement(a, b, w, size):
    """(shares of equal codes, Cohen's kappas), one for each row. `a`, `b`: codes as whole numbers below `size`, `w`: weights, with
    the cases in the columns. Kappa is NaN if both coders gave all cases one and the same code."""
    first, total = np.arange(len(a))[:, None] * size, w.sum(1)
    one, two = (np.bincount((first + x).ravel(), w.ravel(), len(a) * size).reshape(-1, size) for x in (a, b))
    same, chance = (w * (a == b)).sum(1) / total, (one * two).sum(1) / total ** 2
    chance = np.where(chance > 1 - 1e-12, np.nan, chance)
    return same, (same - chance) / (1 - chance)


def compare(d, measure, weighted, how):
    """{number: value} for one measure and the cases in `d`."""
    names, codes = np.unique([*d[f"{measure}|author"], *d[f"{measure}|coder"]], return_inverse=True)
    a, b, w = codes[:len(d)], codes[len(d):], d.weight.to_numpy() if weighted else np.ones(len(d))
    (same,), (kappa,) = agreement(a[None], b[None], w[None], len(names))
    groups, rng = list(d.groupby(["session", "case_type"]).indices.values()), np.random.default_rng(how["seed"])
    draws = np.hstack([rng.choice(g, (how["draws"], len(g))) for g in groups])
    again = agreement(a[draws], b[draws], w[draws], len(names))[1]
    again = again[~np.isnan(again)]
    low, high = np.percentile(again, [2.5, 97.5]) if len(again) and kappa == kappa else (np.nan, np.nan)
    out = {"n": len(d), "equal": same, "kappa": kappa, "kappa_low": low, "kappa_high": high, "draws_with_kappa": len(again)}
    if MEASURES[measure]:
        yes = (w @ (names[a] == "yes") + w @ (names[b] == "yes")) / (2 * w.sum())
        chance = 2 * yes * (1 - yes)
        out |= {"pabak": 2 * same - 1, "ac1": (same - chance) / (1 - chance)}
    return out


def results(d, name, how):
    """Table for one list of coded cases. In the random sample every case has its weight, in the boundary part each counts once."""
    drawn = d[d.n > 0]
    parts = {"random sample": drawn, **{f"random sample, {t}": drawn[drawn.case_type == t] for t in PETITIONS},
             "boundary cases": d[d.boundary]}
    return pd.DataFrame([{"cases_of": name, "part": part, "measure": m, **compare(rows, m, part != "boundary cases", how)}
                         for m in MEASURES for part, rows in parts.items() if len(rows)])


def report(table, limit):
    """Lines to print for the table of results."""
    kappa = lambda r: "not estimable" if r.kappa != r.kappa else f"{r.kappa:.2f} [{r.kappa_low:.2f}, {r.kappa_high:.2f}]"
    lines, below = [], []
    for name, t in table.groupby("cases_of", sort=False):
        lines.append(name)
        for r in t[(t.measure == RULE) | (t.part == "random sample")].itertuples():
            two = f", PABAK {r.pabak:.2f}, AC1 {r.ac1:.2f}" if MEASURES[r.measure] else ""
            lines.append(f"  {r.measure}, {r.part}: n {r.n}, equal {r.equal:.1%}, kappa {kappa(r)}{two}")
            if (r.measure, r.part) == (RULE, "random sample") and not r.kappa >= limit:
                below.append(name)
    return [*lines, f"Action rule, kappa of `{RULE}` in the random sample at least {limit:.2f} (the limit is the author's choice): "
            + ("not met by " + ", ".join(below) + "; main measurement limitation in the README, and after session 2 the analyses "
               "that use `manufacturing` are repeated without the cases on which the coders differ" if below else "met")]


def score(session, raw):
    """Write the two tables and return the lines to print; after session 2 also for both sessions together."""
    plan = settings()
    lists = {f"session {s}": coded(raw, s, plan["subgroup"]) for s in range(1, session + 1)}
    every = pd.concat(lists.values(), ignore_index=True)
    lists |= {"both sessions": every} if session == 2 else {}
    table = pd.concat([results(d, name, plan["intervals"]["kappa"]) for name, d in lists.items()], ignore_index=True)
    lines = report(table, plan["action_rules"]["manufacturing"]["kappa_min"])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, d in (("agreement", table.round(4)), ("cases", every[PUBLISHED])):
        path = OUT / f"second_coder_v3_{name}.csv"
        d.to_csv(path, index=False, lineterminator="\n")
        lines.append(f"file outputs/coding/{path.name}: SHA-256 {sha256(path)}")
    return lines + [f"file {p.as_posix()}: SHA-256 {sha256(p)}" for s in range(1, session + 1) for p in files(raw, s)[1:]]


def main(step, session, raw, *inputs):
    if (step, len(inputs)) not in {("sheet", 1), ("draw", 2), ("score", 0)} or session not in ("1", "2"):
        raise SystemExit("usage: sheet, draw or score, then session 1 or 2, then the paths as at the top of this script")
    session = int(session)
    if session == 2 and not (registered() and added_answers(raw)):
        raise SystemExit("refused: session 2 follows registration and the second build of the sealed files")
    if step == "score":
        print("\n".join(score(session, raw)))
        return
    reason = problem(pinned(), inputs[0])
    if reason:
        raise SystemExit(f"refused: {reason}")
    if step == "draw":
        sealed.check_path(raw, inputs[1])
    print("\n".join(sealed.quietly(write_sheet if step == "sheet" else write_sample, session, raw, *inputs)))


if __name__ == "__main__":
    main(*sys.argv[1:])
