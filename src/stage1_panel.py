"""Stage 1 measures from NLRB records, by county and quarter: outcomes, `own_lag`, `region_lag`, `diff_w`, `ca_a13` (PROTOCOL
sections 4, 6, 7).

The inputs are the sealed tables of src/campaigns.py and src/charges.py (`missing_state.read`) and the public predictor panel. The
module prints nothing and writes no file.

Outcomes and predictors come from separate functions. Before registration no script joins the two, except with 0/1 indicators of
missing values (`event_weighted`, A1) and in the baseline model M0 (PROTOCOL section 10).
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.campaigns import starts_between
from src.panel_predictors import qidx, window_sum
from src.petition_county import STATE_FIPS
from src.petition_records import PETITIONS
from src.stage1_model import product

CENTERS = "geo/CenPop2020_Mean_CO.txt"      # 2020 Census centers of population by county
EARTH_KM = 6371.0088                        # mean radius
BANDWIDTH_KM = 100                          # prereg.yaml bundles.diffusion.diff_w
QUARTERS = range(int(qidx(2015, 1)), int(qidx(2025, 4)) + 1)
CELL = ["fips", "qidx"]


def quarter(dates):
    """Quarter number (`qidx`) of dates written YYYY-MM-DD."""
    return qidx(dates.str[:4].astype(int), (dates.str[5:7].astype(int) + 2) // 3)


def first_day(q):
    return f"{q // 4}-{q % 4 * 3 + 1:02d}-01"


def last_day(q):
    return (date.fromisoformat(first_day(q + 1)) - timedelta(1)).isoformat()


def by_cell(rows, county="county_fips", day="date_filed"):
    """`rows` grouped by county and quarter, with the index (fips, qidx); rows without a county do not count."""
    rows = rows[rows[county].notna()]
    return rows.groupby([rows[county].rename("fips"), pd.Series(quarter(rows[day]), rows.index, name="qidx")])


# ------------------------------------------------------------------------------------------------ predictors
def distances(raw, fips):
    """Great-circle distances in km between the centers of population of the counties `fips`, in that order."""
    c = pd.read_csv(f"{raw}/{CENTERS}", dtype={"STATEFP": str, "COUNTYFP": str}, encoding="utf-8-sig")
    c = np.radians(c.set_index(c.STATEFP + c.COUNTYFP).loc[list(fips), ["LATITUDE", "LONGITUDE"]].to_numpy(dtype=float))
    lat, lon = c[:, :1], c[:, 1:]
    a = np.sin((lat - lat.T) / 2) ** 2 + np.cos(lat) * np.cos(lat.T) * np.sin((lon - lon.T) / 2) ** 2
    return 2 * EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def nearness(raw, fips, bandwidth=BANDWIDTH_KM):
    """Weights of `diff_w`: exp(-distance / bandwidth), and 0 for a county with itself."""
    w = np.exp(-distances(raw, fips) / bandwidth)
    np.fill_diagonal(w, 0)
    return w


def window_starts(spans, fips, quarters=QUARTERS, window=(-4, -1), seen=None):
    """Cluster starts in the quarters t + window, counties in the rows and t in the columns, as they stood on the last day of the
    window (A22); with a day in `seen`, as they stood then."""
    spans = spans.assign(gone_on=spans.gone_on.fillna(""))
    starts = {t: starts_between(spans, first_day(t + window[0]), last_day(t + window[1]), seen) for t in quarters}
    return pd.DataFrame(starts).reindex(index=fips, columns=list(quarters)).fillna(0).to_numpy(dtype=float)


def recent_starts(raw, spans, fips, quarters=QUARTERS, seen=None):
    """`own_lag`, `region_lag` (A26: the sum of `own_lag` over the counties) and `diff_w` of the counties `fips` in `quarters`, one
    row for each county and quarter."""
    own = window_starts(spans, fips, quarters, seen=seen)
    values = {"own_lag": own, "region_lag": np.tile(own.sum(axis=0), (len(fips), 1)), "diff_w": product(nearness(raw, fips), own)}
    cells = pd.MultiIndex.from_product([fips, quarters], names=CELL)
    return pd.DataFrame({name: v.ravel() for name, v in values.items()}, index=cells).reset_index()


def predictors(raw, panel, spans, charges, seen=None):
    """The rows of `panel` (src/panel_predictors.py) from 2015Q1 on, with `own_lag`, `region_lag`, `diff_w` and `ca_a13`. `ca_a13` is
    per 1,000 private establishments at t-1, like `osha_complaint` (A24). `ca_a13_incl_a5` also counts charges that name 8(a)(5) as
    well; it serves a sensitivity analysis (A25)."""
    lags = recent_starts(raw, spans, sorted(panel.fips.unique()), seen=seen)
    p = panel[panel.qidx >= QUARTERS[0]].merge(lags, on=CELL, how="left", validate="one_to_one")
    for name, counted in {"ca_a13": charges.a13, "ca_a13_incl_a5": charges.a13_incl_a5}.items():
        p[name] = 1000 * window_sum(by_cell(charges[counted]).size().rename("n").reset_index(), p, -4, -2) / p.estab_lag1
    return p


# ------------------------------------------------------------------------------------------------ outcomes
def outcomes(cases):
    """Stage 1 outcomes with the index (fips, qidx); cells without a petition are left out. `cases`: rows of src/campaigns.py with
    the column `employer`. RD cases and petitions without a county do not count, and an employer counts once in a cell."""
    petition = cases[cases.case_type.isin(PETITIONS)]
    own = by_cell(petition)
    starts = by_cell(petition.drop_duplicates("cluster"), "cluster_start_county", "cluster_start")
    return pd.DataFrame({"petitions": own.size(), "rc_only": by_cell(petition[petition.case_type == "RC"]).size(),
                         "cluster_starts": starts.size(), "unique_employers": own.employer.nunique()}).fillna(0).astype(int)


def event_weighted(missing, cells, events):
    """Share of the events that fall on a missing value. `missing`: 0/1 indicators for the rows of `cells` (fips, qidx), never
    values; `events`: counts with the index (fips, qidx)."""
    if missing.dtype != bool:
        raise TypeError("only 0/1 indicators may meet the counts of petitions before registration (A1)")
    n = events.reindex(pd.MultiIndex.from_frame(cells[CELL]), fill_value=0).to_numpy()
    if n.sum() != events.sum():
        raise ValueError("events outside the panel")
    return float(n[missing.to_numpy()].sum() / n.sum())
