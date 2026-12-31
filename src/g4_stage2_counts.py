"""Gate G4: Stage 2 counts of the training years, from filing records only.

    python -m src.look <entry> src.g4_stage2_counts data/raw data/raw/nlrb/nlrb.db

A campaign belongs to the year of its first RC or RM petition, and that petition gives its county and its variables (A24). Reads
the sealed case table of src/campaigns.py and counts the campaigns of 2015-2023. Against the limit goes the number that Stage 2 can
use: campaigns with a county and, if `log_unit_size` is used, with a number of employees. The variable is not used if more than 35%
of the campaigns with a county lack it, in 2015-2023 or in 2024-2025. For 2024-2025 this share is the only thing that is printed.

Also printed: RC and RM petitions by national union, because a union with fewer than 30 has no level of its own in H1 and in
`union_family`, and campaigns per cluster. No county, employer or case is printed, and unions only if they are on the list in
config/campaign_names.yaml. No outcome is read.

The line on `manufacturing` says PENDING until the author has coded the petitions filed up to 2023 (A20), as in gate G2.
"""
import sys
from pathlib import Path

import pandas as pd
import yaml

from src import sealed
from src.campaigns import alias, holdout_campaigns, load_names, norm_name, training_cases
from src.case_check import manufacturing
from src.look import ROOT
from src.petition_county import SEALED_FROM
from src.petition_records import PETITIONS, employees
from src.snapshot import limits, pinned, problem

FIRST, LAST = 2015, 2025                # prereg.yaml scope.training_years, scope.holdout_years


def unions(petitioners, names):
    """National union of each petitioner, or its name after `norm_name` if the list has none; empty without a petitioner."""
    return petitioners.map(lambda p: alias(norm_name(p), names["petitioners"], "petitioner"))


def lack_employees(database, numbers):
    """For each petition in `numbers`, whether it has no number of employees."""
    return numbers.map(employees(database, numbers)).isna()


def run(raw, database):
    """Lines to print."""
    cases, files = training_cases(raw, database)
    config = yaml.safe_load(Path(ROOT, "config", "prereg.yaml").read_text(encoding="utf-8"))
    need = config["diffusion_hypotheses"]["H1"]["union_family_min_training_petitions"]
    names, limit, period = load_names(), limits(), f"{FIRST}-{SEALED_FROM - 1}"
    petition = cases[cases.case_type.isin(PETITIONS)]
    petition = petition.assign(union=unions(petition.petitioner, names))

    training = petition[(petition.date_filed >= str(FIRST)) & petition.county_fips.notna()]
    listed = training.union.isin({e["petitioner"] for e in names["petitioners"]})
    by_union = training.union[listed].value_counts()
    own, others = by_union[by_union >= need], by_union[by_union < need]
    unlisted = training.union[~listed & (training.union != "")].value_counts()

    first = petition[(petition.case_number == petition.campaign) & (petition.date_filed >= str(FIRST))]
    placed = first[first.county_fips.notna()]
    lacking, late = lack_employees(database, placed.case_number), lack_employees(database, holdout_campaigns(raw)).mean()
    no_state, least, most = lacking & (placed.state_from != "database"), limit["stage2_campaigns_min"], limit["missing_share_max"]
    size_used = max(lacking.mean(), late) <= most
    left = placed[~lacking] if size_used else placed
    own_level = int(left.union.isin(own.index).sum())
    clusters = petition[petition.cluster_start >= str(FIRST)].groupby("cluster").campaign.nunique()
    sizes = pd.cut(clusters, [0, 1, 2, 5, 10, float("inf")], labels=["1", "2", "3-5", "6-10", "over 10"]).value_counts(sort=False)
    return [f"Campaigns that started {period}: {len(first)}; without a county, left out: {len(first) - len(placed)}",
            f"  with a county but without a number of employees: {int(lacking.sum())} of {len(placed)} = {lacking.mean():.1%}, of these "
            f"without a state in the database {int(no_state.sum())}",
            f"  `log_unit_size` (at most {most:.0%} missing in each period): {period} {lacking.mean():.1%}, campaigns that started "
            f"{SEALED_FROM}-{LAST} {late:.1%}: " + ("used, so campaigns without it are left out as well" if size_used else "not used"),
            f"G4, campaigns left for Stage 2 (at least {least}): {len(left)}: {'PASS' if len(left) >= least else 'FAIL'}",
            "  first petition: " + ", ".join(f"{kind} {int((left.case_type == kind).sum())}" for kind in PETITIONS),
            f"  `union_family`: own level {own_level}, other {len(left) - own_level}",
            f"  `manufacturing`: {manufacturing(raw, left.case_number)}",
            f"RC and RM petitions with a county, {period}: {len(training)}",
            f"  unions with at least {need}: " + (", ".join(f"{u} {n}" for u, n in own.items()) or "none"),
            f"  other unions on the list: {len(others)}, petitions {int(others.sum())}; names that are not on the list: "
            f"{len(unlisted)}, petitions {int(unlisted.sum())}, at most {int(unlisted.max()) if len(unlisted) else 0} each; without a "
            f"petitioner {int((training.union == '').sum())}",
            f"Campaigns per cluster, clusters that started {period} with their campaigns up to {SEALED_FROM - 1}: "
            + ", ".join(f"{size}: {n}" for size, n in sizes.items()), "", *files]


def main(raw, database):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    print("\n".join(sealed.quietly(run, raw, database)))


if __name__ == "__main__":
    main(*sys.argv[1:])
