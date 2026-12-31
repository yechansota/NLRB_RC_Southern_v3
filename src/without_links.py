"""Campaigns, clusters and starts without the links that the second coder rejected (A19, A28).

    python -m src.look <entry> src.without_links data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64

Runs after session 2 of the second coder, if less than 90% of the joined pairs were confirmed in a session or in both together
(docs/SECOND_CODER_PLAN.md section 6). The rules stay as they are, but no rule makes a rejected link: "no" to `same_campaign` cuts what
rules 1 and 2 join, "no" to `same_cluster` what rules 3 and 4 join. Petitions that other links hold together stay together. The new
tables are sealed next to those of the primary analysis, and only totals are printed.
"""
import sys

from src import sealed
from src.campaigns import LATER, build, later_petitions, load_names, start_spans, study_cases, units
from src.missing_state import write
from src.pair_check import QUESTIONS, rejected
from src.snapshot import pinned, problem, registered


def run(raw, database, answers):
    """Lines to print."""
    cut = rejected(raw)
    done, later, files = study_cases(raw, database, answers)
    names = load_names()
    before, after = build(done, names), build(done, names, cut=cut)
    lines = ["Links the second coder rejected: " + ", ".join(f"{q} {sum(c[0] == q for c in cut)}" for q in QUESTIONS),
             f"  with all links: {units(before[0])}", f"  without the rejected links: {units(after[0])}", ""]
    for name, d in (("campaigns_2013_2025", after[0]), ("campaign_links_2013_2025", after[1]),
                    ("cluster_starts_2013_2025", start_spans(done, names, cut=cut)),
                    (f"campaign_petitions_{LATER}", later_petitions(done, later, after[0], names, cut=cut))):
        lines += write(raw, f"{name}_without_links.csv.b64", d)
    return [*lines, *files]


def main(raw, database, answers):
    reason = problem(pinned(), database) or (None if registered() else "session 2 of the second coder comes after registration")
    if reason:
        raise SystemExit(f"refused: {reason}")
    sealed.check_path(raw, answers)
    print("\n".join(sealed.quietly(run, raw, database, answers)))


if __name__ == "__main__":
    main(*sys.argv[1:])
