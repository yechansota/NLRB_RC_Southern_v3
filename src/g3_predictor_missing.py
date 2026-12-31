"""Gate G3: how much of the predictors is missing, and how complete their sources are.

    python -m src.look <entry> src.g3_predictor_missing data/raw

A bundle of config/prereg.yaml is missing in a county and quarter if one of its variables is. Two shares are held against the
limit. For 2015-2023 it is the share of RC and RM petitions that were filed where the bundle is missing, for 2024-2025 the share of
counties and quarters in which it is. The numbers of petitions meet 0/1 indicators of missing values only, never a predictor (A1).

`diff_w` and `ca_a13` are made here from the sealed tables of src/campaigns.py and src/charges.py. Nothing of their values is
printed but whether each takes at least two values in 2015-2023, as every primary variable must.

The other lines describe the sources: suppressed QCEW cells, months in the LAUS quarters, OSHA complaint groups by state and year,
QWI status flags, WARN notices with a county (A4), and charges with a county and with a section of the law.

All predictors are pulled again within 14 days before registration (A3). A run on older files is a preview, and the run on the
files of registration decides (A24). The first line says when the files of each source were pulled.
"""
import glob, sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src import charges, qwi_clean, sealed
from src.look import ROOT, sha256
from src.missing_state import sealed_table
from src.panel_predictors import build, first_inspections, laus_part, qcew_part, qidx, unassigned_by_year
from src.petition_county import STATE_FIPS
from src.petition_records import PETITIONS
from src.snapshot import limits
from src.stage1_panel import by_cell, event_weighted, predictors

TRAINING, HOLDOUT = (2015, 2023), (2024, 2025)      # prereg.yaml scope
HISTORY = 2013
SOURCES = ("qcew", "laus", "osha", "qwi", "hud", "warn")
PERIODS = {f"{HISTORY}-{TRAINING[1]}": (HISTORY, TRAINING[1]), f"{HOLDOUT[0]}-{HOLDOUT[1]}": HOLDOUT}
QWI_COLUMNS = ["geo_level", "geography", "industry", "ownercode", "sex", "agegrp", "year", "quarter", "SepBegR", "sSepBegR"]
name_of = lambda q: f"{q // 4}Q{q % 4 + 1}"
share = lambda n, of: f"{n} of {of} = {n / of:.1%}" if of else "0 of 0"


def pulled(raw):
    """When the files of each source were pulled, by its MANIFEST.csv."""
    days = {s: pd.read_csv(Path(raw, s, "MANIFEST.csv"), dtype=str).retrieved_utc.str[:10] for s in SOURCES}
    return "Files pulled: " + ", ".join(f"{s} {d.min()}" + (f" to {d.max()}" if d.max() > d.min() else "") for s, d in days.items())


def in_years(d, years):
    return d[(d.qidx // 4).between(*years)]


def qcew_lines(raw):
    d = qcew_part(raw)
    parts = [f"{period} {share(int(part.qcew_suppressed.sum()), len(part))}"
             for period, part in ((period, in_years(d, years)) for period, years in PERIODS.items())]
    return [f"QCEW, private, all industries: counties and quarters with suppressed wages: {', '.join(parts)}; counties concerned "
            f"{d.fips[d.qcew_suppressed].nunique()} of {d.fips.nunique()}"]


def laus_lines(raw):
    d = laus_part(raw)
    short = d[d.laus_n_months < 3].groupby(["qidx", "laus_n_months"]).size()
    return ["LAUS, quarters with fewer than 3 months: "
            + (", ".join(f"{name_of(q)} {n} counties with {months}" for (q, months), n in short.items()) or "none")]


def osha_lines(raw):
    first, inspections = first_inspections(raw)
    year = pd.to_datetime(first.open_date).dt.year
    table = pd.crosstab(first.fips.str[:2].map({v: k for k, v in STATE_FIPS.items()}), year)
    return [f"OSHA complaint groups by state and year of the first inspection ({inspections} inspections, {len(first)} groups)",
            table.rename_axis(index=None, columns=None).to_string(),
            "  without a county, by year: " + ", ".join(f"{y} {n}" for y, n in unassigned_by_year(first).items())]


def qwi_lines(raw):
    files = sorted(glob.glob(f"{raw}/qwi/qwi_*_gc_*_tot.csv"))
    d = pd.concat([qwi_clean.load_extract(f, usecols=QWI_COLUMNS) for f in files], ignore_index=True)
    d = d[(d.geo_level == "C") & (d.industry == "00")]
    d = d.assign(qidx=qidx(d.year, d.quarter))
    kinds = {"used": qwi_clean.SEPBEGR_OK, "distorted": qwi_clean.SEPBEGR_DISTORTED, "missing": qwi_clean.SEPBEGR_MISSING}
    lines = ["QWI, status flags of `SepBegR` in counties and quarters"]
    for period, years in PERIODS.items():
        flag = in_years(d, years).sSepBegR
        by_kind = [f"{kind} {share(int(flag.isin(flags).sum()), len(flag))}" for kind, flags in kinds.items()]
        by_flag = [f"{f}: {n}" for f, n in flag.value_counts().sort_index().items()]
        lines.append(f"  {period}: {'; '.join(by_kind)}; by flag {', '.join(by_flag)}")
    last = d[~d.sSepBegR.isin(qwi_clean.SEPBEGR_MISSING)].groupby(d.geography.str[:2]).qidx.max()
    return [*lines, "  last quarter with a value: " + ", ".join(f"{s} {name_of(last[f])}" for s, f in STATE_FIPS.items() if f in last)]


def warn_lines(raw, states_years):
    """Rows of the reports by year, and rows with a county. Of several reports on one year only the latest counts."""
    text = dict(dtype=str, keep_default_na=False)
    nc = pd.read_csv(Path(raw, "warn", "nc", "nc_parsed.csv"), usecols=["year_file", "county"], **text)
    nc = nc.rename(columns={"year_file": "year"})
    sc = pd.read_csv(Path(raw, "warn", "sc", "sc_2022on_rows.csv"), usecols=["file", "county"], **text)
    day = sc.file.str.extract(r"_(\d{4})(\d{4})(?:_\d+)?\.pdf$")            # month and day, year of the report
    sc = sc.assign(year=sc.file.str[:4], report=day[1] + day[0])
    sc = sc[sc.report == sc.groupby("year").report.transform("max")]
    lines = ["WARN, rows of the reports by year and rows with a county (sensitivity analysis only, A4)"]
    for state, d in (("NC", nc), ("SC", sc)):
        d = d[d.year.astype(int).between(*states_years[state])]
        given = (~d.county.isin(["", "N/A"])).groupby(d.year).agg(["size", "sum"])
        lines.append(f"  {state}: " + ", ".join(f"{y} {r['size']}/{r['sum']}" for y, r in given.iterrows()))
    return lines


def bundle_lines(p, events, bundles, most):
    """One line for each bundle and, if it has two variables, for each of them; then the variables that take one value only."""
    year = p.qidx // 4
    training, holdout = year.between(*TRAINING), year.between(*HOLDOUT)
    lacks = {v: ~np.isfinite(p[v].astype(float)) for variables in bundles.values() for v in variables}
    shares = lambda m: (event_weighted(m[training], p[training], events), float(m[holdout].mean()))
    text = lambda s: f"{s[0]:.1%} of the petitions, {s[1]:.1%} of the counties and quarters"
    lines = [f"G3, missing values by bundle (at most {most:.0%}): share of the petitions filed {TRAINING[0]}-{TRAINING[1]}, share "
             f"of the counties and quarters of {HOLDOUT[0]}-{HOLDOUT[1]}"]
    for bundle, variables in bundles.items():
        found = shares(pd.concat([lacks[v] for v in variables], axis=1).any(axis=1))
        lines.append(f"  {bundle} ({', '.join(variables)}): {text(found)}: "
                     + ("PASS" if max(found) <= most else "FAIL, the bundle becomes secondary"))
        lines += [f"    {v}: {text(shares(lacks[v]))}" for v in variables if len(variables) > 1]
    single = [v for v, m in lacks.items() if p[v][training & ~m].nunique() < 2]
    return [*lines, f"G3, at least two values of every primary variable in {TRAINING[0]}-{TRAINING[1]}: "
            + (f"FAIL ({', '.join(single)})" if single else "PASS"), f"  offset missing: {int((~np.isfinite(p.ln_estab_lag1)).sum())}"]


def run(raw):
    """Lines to print."""
    config = yaml.safe_load(Path(ROOT, "config", "prereg.yaml").read_text(encoding="utf-8"))
    cases, cases_file = sealed_table(raw, "campaigns_2013_2025.csv.b64")
    spans, spans_file = sealed_table(raw, "cluster_starts_2013_2025.csv.b64")
    charge, charge_file = sealed_table(raw, charges.NAME, flags=charges.FLAGS)
    petition = cases[cases.case_type.isin(PETITIONS) & cases.date_filed.str[:4].astype(int).between(*TRAINING)]
    p = predictors(raw, build(raw), spans, charge)
    return [pulled(raw), "", *bundle_lines(p, by_cell(petition).size(), config["bundles"], limits()["missing_share_max"]), "",
            *qcew_lines(raw), *laus_lines(raw), *osha_lines(raw), *qwi_lines(raw),
            *warn_lines(raw, config["sensitivity_predictors"]["warn"]["states_years"]), *charges.shares(charge), "",
            cases_file, spans_file, charge_file,
            *(f"input {p.as_posix()}: SHA-256 {sha256(p)}" for p in (Path(raw, s, "MANIFEST.csv") for s in SOURCES))]


def main(raw):
    print("\n".join(sealed.quietly(run, raw)))


if __name__ == "__main__":
    main(*sys.argv[1:])
