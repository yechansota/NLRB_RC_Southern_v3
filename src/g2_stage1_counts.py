"""Gate G2: Stage 1 counts of the training years, from filing records only.

    python -m src.look <entry> src.g2_stage1_counts data/raw data/raw/nlrb/nlrb.db

Reads the sealed case table of src/campaigns.py and drops the cases filed from 2024 on before it counts anything. Printed, for
RC and RM petitions with a county, all industries: numbers by year and by state for 2015-2023, the number of 2015-2017 against
the limit, the largest share of one state, and the totals of the secondary outcomes. No county is printed, no predictor is read.

The line on `manufacturing` says PENDING until the author has coded the petitions filed up to 2023 (A20). It has no limit, so
the gate does not wait for it, and a second run under a new row gives the number (A24).
"""
import sys

from src import sealed
from src.campaigns import norm_name, training_cases
from src.case_check import manufacturing
from src.panel_predictors import qidx
from src.petition_county import SEALED_FROM, STATE_FIPS
from src.petition_records import PETITIONS
from src.snapshot import limits, pinned, problem
from src.stage1_panel import outcomes

FIRST, WINDOW = 2015, (2015, 2017)      # prereg.yaml scope.training_years; first window of the rolling origins


def run(raw, database):
    """Lines to print."""
    cases, files = training_cases(raw, database)
    limit, period = limits(), f"{FIRST}-{SEALED_FROM - 1}"
    y = outcomes(cases.assign(employer=cases.employer.map(norm_name)))
    y = y[y.index.get_level_values("qidx") >= qidx(FIRST, 1)]
    year, state = y.index.get_level_values("qidx") // 4, y.index.get_level_values("fips").str[:2]
    by_year = y.petitions.groupby(year).sum().reindex(range(FIRST, SEALED_FROM), fill_value=0)
    by_state = y.petitions.groupby(state).sum().reindex(STATE_FIPS.values(), fill_value=0).set_axis(list(STATE_FIPS))
    first, share = int(by_year.loc[slice(*WINDOW)].sum()), by_state / by_state.sum()
    used = cases[cases.case_type.isin(PETITIONS) & (cases.date_filed >= str(FIRST))]
    placed = used[used.county_fips.notna()]
    text = lambda numbers: ", ".join(f"{k} {n}" for k, n in numbers.items())
    least, most = limit["first_window_events_min"], limit["largest_state_share_warn"]
    return [f"RC and RM petitions with a county, {period}: {len(placed)}; without one, left out: {len(used) - len(placed)}",
            f"  by year: {text(by_year)}",
            f"  by state: {text(by_state)}",
            f"G2, petitions of {WINDOW[0]}-{WINDOW[1]} (at least {least}): {first}: {'PASS' if first >= least else 'FAIL'}",
            f"G2, largest share of one state (warning above {most:.0%}): {share.idxmax()} {share.max():.1%}: "
            f"{'WARNING' if share.max() > most else 'no warning'}",
            f"Outcomes, {period}: petitions {y.petitions.sum()}, RC only {y.rc_only.sum()}, cluster starts {y.cluster_starts.sum()}, "
            f"unique employers {y.unique_employers.sum()} (each counted once in a county and quarter)",
            f"Manufacturing, petitions with a county, {period}: {manufacturing(raw, placed.case_number)}", "", *files]


def main(raw, database):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    print("\n".join(sealed.quietly(run, raw, database)))


if __name__ == "__main__":
    main(*sys.argv[1:])
