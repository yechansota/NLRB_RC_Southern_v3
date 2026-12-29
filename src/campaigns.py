"""Campaigns and campaign clusters (protocol section 3, docs/CODING_MANUAL_V3.md section 3), and the G0 check on them.

    python -m src.look <entry> src.campaigns data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64

Rules, on case-record fields only, never on outcomes. Employer and petitioner names are compared after `norm_name`.
1. Base episode (v2.3 `episode_id`): RC, RM and RD cases of one employer, unit city, state and petitioner, each filed at
   most 180 days after the one before.
2. Repeat petitions: RC and RM petitions of one employer, facility county and petitioner, each filed at most 365 days
   after the one before, join their episodes to one campaign, also when the unit cities differ (A14).
3. Multi-site: RC and RM petitions of one brand, state and petitioner at most 90 days after the one before join their
   campaigns to one cluster.
4. Installation: RC and RM petitions of different employers at one military installation, with one petitioner, at most 180
   days apart, join their campaigns to one cluster.

Every unit is named after its earliest case. The start of a cluster is its earliest filing. Rules 2 to 4 need a petitioner;
rule 2 needs a county. Case records of 2013-2025 are used, so the case table and the list of linked pairs go to sealed
files, and only totals over all years are printed. The answers file holds the geocoder answers for every address of the
snapshot; both G1 scripts read the same file, so that each address is sent once.

RC and RM petitions of 2026 are read for one purpose: those that the rules join to a campaign that started by 2025-12-31 are
written to a file of their own (A16). They change no campaign, cluster, start or count of 2013-2025. Their HUD step uses the
2025Q4 files. `sets_outcome` marks the RC and RM petitions filed at most 180 days after the first one of their campaign; only
these set its Stage 2 outcome (A16). No outcome is read here.
"""
import collections, re, sys

import pandas as pd
import yaml

from src import sealed
from src.g1_county_coding import codes_valid, petition_geocodes, with_counties
from src.look import ROOT
from src.petition_county import norm_city
from src.petition_records import petitions
from src.snapshot import pinned, problem

YEARS = (2013, 2025)
LATER = 2026            # petitions of this year only complete campaigns of YEARS
CASE_TYPES = ("RC", "RM", "RD")
OUTCOME_DAYS = 180      # prereg.yaml stage2.outcome_petition_days
DAYS = {"base": 180, "repeat": 365, "multisite": 90, "installation": 180}   # prereg.yaml campaigns
LEGAL = re.compile(r"\b(incorporated|inc|llc|l l c|lllp|llp|lp|l p|corp|corporation|co|company|companies|ltd|limited|pllc|"
                   r"plc|pc)\b")
ROAD = r"(?! (?:road|rd|street|st|avenue|ave|boulevard|blvd|highway|hwy|drive|dr|lane|ln|parkway|pkwy|way)\b)"
TABLE = ["case_number", "case_type", "date_filed", "unit_state", "county_fips", "episode", "campaign", "cluster",
         "cluster_start", "cluster_start_case", "cluster_start_county", "sets_outcome"]
LATER_TABLE = ["case_number", "case_type", "date_filed", "campaign", "sets_outcome"]


def norm_name(s):
    """Name as in v2.3 src/utils.py: lower case, no punctuation, no legal suffix."""
    if not isinstance(s, str):
        return ""
    s = LEGAL.sub(" ", re.sub(r"[^a-z0-9 ]", " ", s.lower().replace("&", " and ")))
    return " ".join(s.split())


def load_names(path=ROOT / "config" / "campaign_names.yaml"):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def alias(name, entries, label):
    """Label of the first entry whose pattern is found in the normalized name, else the name itself."""
    return next((e[label] for e in entries if re.search(e["pattern"], name)), name)


def installation(texts, state, entries):
    """Installation named in one of the texts, in a study state it belongs to; a street named after a base does not count."""
    for text in texts:
        text = " ".join(re.sub(r"[^a-z0-9 ]", " ", str(text or "").lower()).split())
        for e in entries:
            if state in e["states"] and re.search(f"(?:{e['pattern']}){ROAD}", text):
                return e["id"]
    return ""


class Groups:
    """Union-find over row positions; the lowest position, that is the earliest case, names the group."""

    def __init__(self, n):
        self.up = list(range(n))

    def find(self, i):
        while self.up[i] != i:
            self.up[i] = self.up[self.up[i]]
            i = self.up[i]
        return i

    def join(self, i, j):
        i, j = sorted((self.find(i), self.find(j)))
        self.up[j] = i
        return i != j

    def copy(self):
        new = Groups(0)
        new.up = list(self.up)
        return new


def sets_outcome(table):
    """True for the RC and RM petitions filed at most OUTCOME_DAYS after the first RC or RM petition of their campaign."""
    filed = pd.to_datetime(table.date_filed).where(table.case_type.isin(["RC", "RM"]))
    return (filed - filed.groupby(table.campaign).transform("min")).dt.days <= OUTCOME_DAYS


def build(cases, names, days=DAYS):
    """(case table, linked pairs). `cases`: case_number, case_type, date_filed, unit_city, unit_state, county_fips,
    employer, petitioner, facility_street, facility_city."""
    c = cases.assign(date_filed=cases.date_filed.str[:10]).sort_values(["date_filed", "case_number"]).reset_index(drop=True)
    when = [d.toordinal() for d in pd.to_datetime(c.date_filed)]
    employer, petitioner = c.employer.map(norm_name), c.petitioner.map(norm_name)
    brand = [alias(e, names["brands"], "brand") for e in employer]
    union = [alias(p, names["petitioners"], "petitioner") for p in petitioner]
    base = [installation(t, s, names["installations"]) for *t, s in
            zip(c.facility_street, c.facility_city, c.unit_city, c.employer, c.unit_state)]
    county = c.county_fips.where(c.county_fips.notna(), "")
    petition = c.case_type.isin(["RC", "RM"])
    raw = lambda i: tuple(" ".join(str(v or "").lower().split()) for v in (c.employer[i], c.petitioner[i]))
    pairs = []

    def rows(keys, needed, only_petitions=True):
        """Row positions by key, in filing order; rows with an empty part among the first `needed` parts are left out."""
        out = collections.defaultdict(list)
        for i, k in enumerate(keys):
            if all(k[:needed]) and (petition[i] or not only_petitions):
                out[k].append(i)
        return out.values()

    def link(groups, i, j, rule):
        if groups.find(i) != groups.find(j):
            pairs.append((c.case_number[i], c.case_number[j], rule, when[j] - when[i], raw(i) != raw(j)))
        return groups.join(i, j)

    episodes = Groups(len(c))
    for g in rows(zip(employer, c.unit_state, c.unit_city.map(norm_city), petitioner), 1, only_petitions=False):
        for i, j in zip(g, g[1:]):
            if when[j] - when[i] <= days["base"]:
                link(episodes, i, j, 1)

    campaigns = episodes.copy()
    for g in rows(zip(employer, county, petitioner), 3):
        for i, j in zip(g, g[1:]):
            if when[j] - when[i] <= days["repeat"]:
                link(campaigns, i, j, 2)

    clusters = campaigns.copy()
    for g in rows(zip(brand, union, c.unit_state), 3):
        for i, j in zip(g, g[1:]):
            if when[j] - when[i] <= days["multisite"]:
                link(clusters, i, j, 3)
    for g in rows(zip(base, union), 2):
        for n, j in enumerate(g):
            for i in g[:n]:
                if when[j] - when[i] <= days["installation"] and brand[i] != brand[j]:
                    link(clusters, i, j, 4)

    for name, groups in (("episode", episodes), ("campaign", campaigns), ("cluster", clusters)):
        c[name] = [c.case_number[groups.find(i)] for i in range(len(c))]
    first = [clusters.find(i) for i in range(len(c))]
    c["cluster_start"] = [c.date_filed[i] for i in first]
    c["cluster_start_case"] = c.cluster
    c["cluster_start_county"] = [c.county_fips[i] for i in first]
    c["sets_outcome"] = sets_outcome(c)
    return c[TABLE], pd.DataFrame(pairs, columns=["case_a", "case_b", "rule", "days_apart", "names_differ"])


def later_petitions(cases, later, table, names, days=DAYS):
    """Petitions in `later` that belong to a campaign of `table`, the result of `build` on `cases`. If one belongs to two
    campaigns, it goes to the one that started first; the campaigns stay apart."""
    whole, _ = build(pd.concat([cases, later], ignore_index=True), names, days)
    new = whole[whole.case_number.isin(later.case_number)]
    new = new.assign(campaign=new.campaign.map(table.set_index("case_number").campaign)).dropna(subset=["campaign"])
    done = pd.concat([table, new], ignore_index=True)
    done["sets_outcome"] = sets_outcome(done)
    return done.loc[done.case_number.isin(new.case_number), LATER_TABLE].reset_index(drop=True)


def mapping_errors(table):
    """Errors against protocol section 10.1: one row per case, every case in one campaign and one cluster, every campaign
    in one cluster, cluster start equal to the earliest filing in the cluster."""
    first = table.groupby("cluster").date_filed.transform("min")
    return {"cases with several rows": int(table.case_number.duplicated().sum()),
            "cases without a unit": int(table[["campaign", "cluster"]].isna().any(axis=1).sum()),
            "campaigns in several clusters": int((table.groupby("campaign").cluster.nunique() > 1).sum()),
            "wrong cluster start": int((table.cluster_start != first).sum())}


def summary(table, pairs, expected_cases):
    """Totals over all years."""
    petition = table[table.case_type.isin(["RC", "RM"])]
    size = table.groupby("cluster").campaign.nunique()
    bins = pd.cut(size, [0, 1, 2, 5, 10, float("inf")], labels=["1", "2", "3-5", "6-10", "over 10"]).value_counts(sort=False)
    links = pairs.rule.value_counts()
    errors = mapping_errors(table)
    errors["cases lost or added"] = abs(len(table) - expected_cases)
    return [f"Cases (RC, RM, RD), {YEARS[0]}-{YEARS[1]}: {len(table)}, of these RC + RM {len(petition)}",
            f"Units with an RC or RM petition: episodes {petition.episode.nunique()}, campaigns {petition.campaign.nunique()}, "
            f"clusters {petition.cluster.nunique()}",
            f"Units with RD cases only: campaigns {table.campaign.nunique() - petition.campaign.nunique()}, "
            f"clusters {table.cluster.nunique() - petition.cluster.nunique()}",
            "Links made: " + ", ".join(f"rule {r} {links.get(r, 0)}" for r in (1, 2, 3, 4)),
            f"Links between names that differ as written: {int(pairs.names_differ.sum())}",
            "Campaigns per cluster: " + ", ".join(f"{k}: {n}" for k, n in bins.items()), "",
            "G0 every case in one campaign and one cluster, start = earliest filing: "
            + ("PASS" if not any(errors.values()) else "FAIL (" + ", ".join(f"{k} {n}" for k, n in errors.items() if n) + ")")]


def run(raw, database, answers):
    """Lines to print."""
    cases = petitions(database, *YEARS, CASE_TYPES, sealed_output=True, keep_date=True, parties=True)
    later = petitions(database, LATER, LATER, ("RC", "RM"), sealed_output=True, keep_date=True, parties=True)
    both = pd.concat([cases, later.assign(year=YEARS[1])], ignore_index=True)     # HUD files of 2025Q4 for 2026
    geocodes, source = petition_geocodes(raw, both, answers)
    both = with_counties(raw, both, geocodes)
    done, later = both.iloc[:len(cases)], both.iloc[len(cases):]
    names = load_names()
    table, pairs = build(done, names)
    added = later_petitions(done, later, table, names)
    out = f"{raw}/nlrb/sealed"
    lines = summary(table, pairs, len(cases))
    lines.append(f"G0 county codes valid and in the case state, tier recorded: {'PASS' if codes_valid(done, raw) else 'FAIL'}")
    lines.append(f"RC and RM petitions of {LATER}: {len(later)} read, {len(added)} belong to a campaign started by {YEARS[1]}-12-31, "
                 f"{int(added.sets_outcome.sum())} of these within {OUTCOME_DAYS} days of its first petition")
    lines.append("")
    for name, d in (("campaigns_2013_2025", table), ("campaign_links_2013_2025", pairs), (f"campaign_petitions_{LATER}", added)):
        path = f"{out}/{name}.csv.b64"
        lines.append(f"sealed file {path}: SHA-256 {sealed.write(path, d.to_csv(index=False, lineterminator=chr(10)))}")
    return [*lines, source]


def main(raw, database, answers):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    sealed.check_path(raw, answers)
    print("\n".join(sealed.quietly(run, raw, database, answers)))


if __name__ == "__main__":
    main(*sys.argv[1:])
