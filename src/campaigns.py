"""Campaigns and campaign clusters (protocol section 3, docs/CODING_MANUAL_V3.md section 3), and the G0 check on them.

    python -m src.look <entry> src.campaigns data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64

Rules, on case-record fields only, never on outcomes. Employer and petitioner names are compared after `norm_name`. Only RC
and RM petitions join anything (A17).
1. Base episode: petitions of one employer, unit city, state and petitioner, each filed at most 180 days after the one before.
2. Repeat petitions: petitions of one employer, facility county and national union, each filed at most 365 days after the
   one before, also when the unit cities differ (A14, A17).
   Petitions joined by rules 1 and 2 are a series. A campaign holds the petitions of a series that were filed at most 365
   days after its first one; the next petition starts a new campaign (A17).
3. Multi-site: petitions of one brand, state and national union, each at most 90 days after the one before, join their
   campaigns to one cluster.
4. Installation: petitions of different employers at one military installation, with one national union, at most 180 days
   apart, join their campaigns to one cluster.

Series, campaigns and clusters are named after their first petition. The start of a cluster is the date and county of that
petition. An RD case is placed, for context, in the campaign of the petition of its v2.3 episode that was filed closest to it;
without such a petition it is a unit of its own. The column `episode` is the v2.3 `episode_id`, in which RD cases do join,
and serves only to compare with v2.3. Rules 2 to 4 need a petitioner; rule 2 needs a county.

A later petition can join two clusters, and the start of the younger one is then gone. `own_lag` and `diff_w` must not use
this before it happened, because the later petition can be one that the model has to forecast. `start_spans` therefore lists on
which days a petition was a start, and `starts_between` counts the starts of a window as they stood on its last day (A22).

Case records of 2013-2025 are used, so the case table, the list of linked pairs and the list of starts go to sealed files, and
only totals over all years are printed. The answers file holds the geocoder answers for every address of the snapshot; both G1
scripts read the same file, so that each address is sent once. src/pair_check.py shows the linked pairs, and pairs that these
rules may have missed, to the second coder (A19). After registration, once src/missing_state.py has read the pages of 2024 and
later, a second run writes the second build to data/raw/nlrb/sealed/after_registration/ and counts the cases that changed (A21).

`near=True` also joins employer names that are nearly equal (`near_names`). It is a sensitivity analysis (A17); this script
prints its totals and stores nothing of it. The same holds for the campaigns without the cases that had no state in the
database (A21).

RC and RM petitions of 2026 are read for one purpose: those that belong to a campaign that started by 2025-12-31 are written
to a file of their own (A16). They change no campaign, cluster, start or count of 2013-2025. Their HUD step uses the 2025Q4
files. `sets_outcome` marks the petitions filed at most 180 days after the first one of their campaign; only these set its
Stage 2 outcome (A16). No outcome is read here.
"""
import collections, itertools, re, sys
from difflib import SequenceMatcher

import pandas as pd
import yaml

from src import sealed
from src.g1_county_coding import codes_valid, petition_geocodes, with_counties
from src.look import ROOT
from src.missing_state import added_answers, sealed_table, stored, write
from src.petition_county import SEALED_FROM, norm_city
from src.petition_records import PETITIONS, petitions
from src.snapshot import pinned, problem

YEARS = (2013, 2025)
LATER = 2026            # petitions of this year only complete campaigns of YEARS
CASE_TYPES = ("RC", "RM", "RD")
OUTCOME_DAYS = 180      # prereg.yaml stage2.outcome_petition_days
DAYS = {"base": 180, "repeat": 365, "campaign": 365, "multisite": 90, "installation": 180}   # prereg.yaml campaigns
NEAR_RATIO = 0.90       # prereg.yaml campaigns.near_names
LEGAL = re.compile(r"\b(incorporated|inc|llc|l l c|lllp|llp|lp|l p|corp|corporation|co|company|companies|ltd|limited|pllc|"
                   r"plc|pc)\b")
ROAD = r"(?! (?:road|rd|street|st|avenue|ave|boulevard|blvd|highway|hwy|drive|dr|lane|ln|parkway|pkwy|way)\b)"
RULE_1 = ["k_employer", "k_city", "unit_state", "k_petitioner"]
RULE_2 = ["k_employer", "k_county", "k_union"]
RULE_3 = ["k_brand", "k_union", "unit_state"]
RULE_4 = ["k_base", "k_union"]
TABLE = ["case_number", "case_type", "date_filed", "unit_state", "state_from", "county_fips", "episode", "series", "campaign",
         "cluster", "cluster_start", "cluster_start_case", "cluster_start_county", "sets_outcome"]
LATER_TABLE = ["case_number", "case_type", "date_filed", "state_from", "campaign", "sets_outcome"]
START = ["cluster_start_case", "cluster_start", "cluster_start_county"]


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


def near_names(names):
    """{normalized name: label shared by all names that are nearly equal}. Two names are nearly equal if they hold the same
    numbers and either difflib's ratio is at least NEAR_RATIO or all words of the shorter name, at least two, are in the
    longer one; "the" is ignored. The relation chains. The label is the first name in alphabetical order."""
    names = sorted({n for n in names if n})
    words = [[w for w in n.split() if w != "the"] for n in names]
    numbers = [sorted(re.findall(r"\d+", n)) for n in names]
    groups = Groups(len(names))
    for i, j in itertools.combinations(range(len(names)), 2):
        short, long = sorted((set(words[i]), set(words[j])), key=len)
        match = SequenceMatcher(None, " ".join(words[i]), " ".join(words[j]), autojunk=False)
        if numbers[i] == numbers[j] and (len(short) > 1 and short <= long
                                         or match.quick_ratio() >= NEAR_RATIO and match.ratio() >= NEAR_RATIO):
            groups.join(i, j)
    return {n: names[groups.find(i)] for i, n in enumerate(names)}


def prepared(cases, names, near=False):
    """Cases in filing order, on the same day by case number, with the fields that the rules compare (k_...)."""
    c = cases.assign(date_filed=cases.date_filed.str[:10]).sort_values(["date_filed", "case_number"], ignore_index=True)
    c["day"] = [d.toordinal() for d in pd.to_datetime(c.date_filed)]
    c["petition"] = c.case_type.isin(PETITIONS)
    c["k_employer"], c["k_petitioner"] = c.employer.map(norm_name), c.petitioner.map(norm_name)
    c["k_city"] = c.unit_city.map(norm_city)
    c["k_county"] = c.county_fips.where(c.county_fips.notna(), "")
    c["k_brand"] = [alias(e, names["brands"], "brand") for e in c.k_employer]
    c["k_union"] = [alias(p, names["petitioners"], "petitioner") for p in c.k_petitioner]
    c["k_base"] = [installation(t, s, names["installations"]) for *t, s in
                   zip(c.facility_street, c.facility_city, c.unit_city, c.employer, c.unit_state)]
    if near:                    # among the petitions of one state; an employer with a brand keeps the brand
        no_brand = c.k_brand == c.k_employer
        for _, g in c.groupby("unit_state"):
            label = near_names(g.k_employer[g.petition])
            c.loc[g.index, "k_employer"] = [label.get(e, e) for e in g.k_employer]
        c["k_brand"] = c.k_employer.where(no_brand, c.k_brand)
    return c


def steps(c, keys, needed, limit, rd_cases=False, cut=frozenset()):
    """Neighbors in filing order, as row positions, that agree on `keys` and are at most `limit` days apart. A case with an
    empty field among the first `needed` keys is left out, and so is a pair of case numbers in `cut`."""
    day, groups = c.day.tolist(), {}
    for i, *key in c.loc[(c.petition | rd_cases) & (c[keys[:needed]] != "").all(axis=1), keys].itertuples(name=None):
        groups.setdefault(tuple(key), []).append(i)
    for g in groups.values():
        for i, j in zip(g, g[1:]):
            if day[j] - day[i] <= limit and not (cut and frozenset((c.case_number[i], c.case_number[j])) in cut):
                yield i, j


def joined(c, days, cut=frozenset()):
    """(series of petitions joined by rules 1 and 2, pairs that joined them)."""
    series, pairs = Groups(len(c)), []
    for rule, keys, needed, limit in ((1, RULE_1, 1, days["base"]), (2, RULE_2, 3, days["repeat"])):
        pairs += [(i, j, rule) for i, j in steps(c, keys, needed, limit, cut=campaign_links(cut)) if series.join(i, j)]
    return series, pairs


def campaign_links(cut):
    """Pairs that rules 1 and 2 may not join, from pairs (question, two case numbers)."""
    return frozenset(pair for question, pair in cut if question == "same_campaign")


def cluster_links(cut):
    """Pairs that rules 3 and 4 may not join."""
    return frozenset(pair for question, pair in cut if question == "same_cluster")


def names_differ(c, i, j):
    """Whether employer or petitioner of two rows differ as written, apart from case and spaces."""
    written = [[" ".join(str(v or "").lower().split()) for v in (c.employer[k], c.petitioner[k])] for k in (i, j)]
    return written[0] != written[1]


def build(cases, names, days=DAYS, near=False, cut=frozenset()):
    """(case table, linked pairs). `cases`: case_number, case_type, date_filed, unit_city, unit_state, state_from, county_fips,
    employer, petitioner, facility_street, facility_city. `cut`: links that the second coder rejected, which no rule makes (A28);
    see `pair_check.rejected`."""
    c, apart = prepared(cases, names, near), cluster_links(cut)
    n, day = len(c), c.day.tolist()
    filed = c.index[c.petition].tolist()                # positions of the petitions
    series, pairs = joined(c, days, cut)

    campaign, current = [None] * n, {}                  # position of the first petition of the campaign; same, by series
    for i in filed:
        s = series.find(i)
        if s not in current or day[i] - day[current[s]] > days["campaign"]:
            current[s] = i
        campaign[i] = current[s]
    pairs = [(i, j, rule) for i, j, rule in pairs if campaign[i] == campaign[j]]

    episodes, petitions_of = Groups(n), collections.defaultdict(list)
    for i, j in steps(c, RULE_1, 1, days["base"], rd_cases=True):
        episodes.join(i, j)
    for i in filed:
        petitions_of[episodes.find(i)].append(i)
    for i in c.index[~c.petition]:                      # an RD case joins nothing, it is only placed
        episode = episodes.find(i)
        closest = min(petitions_of[episode], key=lambda j: (abs(day[j] - day[i]), j), default=None)
        campaign[i] = episode if closest is None else campaign[closest]

    clusters = Groups(n)
    for i in filed:
        clusters.join(campaign[i], i)
    pairs += [(i, j, 3) for i, j in steps(c, RULE_3, 3, days["multisite"], cut=apart) if clusters.join(i, j)]
    for _, g in c[c.petition & (c[RULE_4] != "").all(axis=1)].groupby(RULE_4, sort=False):
        pairs += [(i, j, 4) for i, j in itertools.combinations(g.index, 2)
                  if day[j] - day[i] <= days["installation"] and c.k_brand[i] != c.k_brand[j]
                  and frozenset((c.case_number[i], c.case_number[j])) not in apart and clusters.join(i, j)]

    first = [clusters.find(k) for k in campaign]

    def at(column, rows):
        values = c[column].tolist()
        return [values[k] for k in rows]

    table = c.assign(episode=at("case_number", map(episodes.find, range(n))),
                     series=at("case_number", map(series.find, campaign)),
                     campaign=at("case_number", campaign), cluster=at("case_number", first),
                     cluster_start=at("date_filed", first), cluster_start_case=at("case_number", first),
                     cluster_start_county=at("county_fips", first),
                     sets_outcome=c.petition & (c.day - pd.Series(at("day", campaign), dtype=int) <= OUTCOME_DAYS))
    pairs = [(c.case_number[i], c.case_number[j], rule, day[j] - day[i], names_differ(c, i, j)) for i, j, rule in pairs]
    return table[TABLE], pd.DataFrame(pairs, columns=["case_a", "case_b", "rule", "days_apart", "names_differ"])


def start_spans(cases, names, days=DAYS, near=False, cut=frozenset()):
    """Every cluster start with the time in which it was one (A22): from the end of the day `known_from` until, on the day
    `gone_on`, a later petition joined its cluster to an older one; empty if none did. One build for each day with a petition,
    from the petitions filed by then."""
    cases = cases[cases.case_type.isin(PETITIONS)]                       # RD cases start nothing
    filed, spans, now = cases.date_filed.str[:10], [], {}
    for day in sorted(filed.unique()):
        known = build(cases[filed <= day], names, days, near, cut)[0].drop_duplicates("cluster").set_index("cluster_start_case")
        for case in [k for k in now if k not in known.index]:
            now.pop(case)["gone_on"] = day
        for case in [k for k in known.index if k not in now]:
            now[case] = {"cluster_start_case": case, **known.loc[case, START[1:]], "known_from": day, "gone_on": ""}
            spans.append(now[case])
    return pd.DataFrame(spans, columns=[*START, "known_from", "gone_on"])


def starts_between(spans, first, last, seen=None):
    """Cluster starts by county from the day `first` to the day `last`, as they stood at the end of `last` (A22). With a later
    day in `seen`, as they stood then; the last day of the data gives the clusters of the whole snapshot (section 11)."""
    seen = seen or last
    return spans[spans.cluster_start.between(first, last) & (spans.known_from <= seen)
                 & ((spans.gone_on == "") | (spans.gone_on > seen))].groupby("cluster_start_county").size()


def later_petitions(cases, later, table, names, days=DAYS, near=False, cut=frozenset()):
    """Petitions in `later` that belong to a campaign of `table`, the result of `build` on `cases`: joined to it by rules 1
    and 2, and filed at most 365 days after its first petition. One that belongs to two campaigns goes to the one that
    started first; the campaigns stay apart."""
    c = prepared(pd.concat([cases, later], ignore_index=True), names, near)
    series, _ = joined(c, days, cut)
    c["series"] = [series.find(i) for i in range(len(c))]
    first = c.loc[c.petition & c.case_number.isin(table.campaign), ["case_number", "day", "series"]]
    first = first.rename(columns={"case_number": "campaign", "day": "start"})
    new = c[c.case_number.isin(later.case_number)].merge(first, on="series")
    new = new[(new.day - new.start).between(0, days["campaign"])]
    new = new.sort_values(["day", "case_number", "start", "campaign"]).drop_duplicates("case_number")
    return new.assign(sets_outcome=new.day - new.start <= OUTCOME_DAYS)[LATER_TABLE].reset_index(drop=True)


def mapping_errors(table, days=DAYS):
    """Errors against protocol section 10.1: one row per case; every case in one campaign and one cluster; every campaign in
    one cluster; no petition more than 365 days after the first one of its campaign; cluster start equal to the filing of
    its first petition, or of its first RD case if it has no petition."""
    filed = pd.to_datetime(table.date_filed)
    petition = filed.where(table.case_type.isin(PETITIONS))
    start = petition.groupby(table.cluster).transform("min").fillna(filed.groupby(table.cluster).transform("min"))
    since = (petition - petition.groupby(table.campaign).transform("min")).dt.days
    return {"cases with several rows": int(table.case_number.duplicated().sum()),
            "cases without a unit": int(table[["campaign", "cluster"]].isna().any(axis=1).sum()),
            "campaigns in several clusters": int((table.groupby("campaign").cluster.nunique() > 1).sum()),
            "petitions after the end of their campaign": int((since > days["campaign"]).sum()),
            "wrong cluster start": int((pd.to_datetime(table.cluster_start) != start).sum())}


def units(table):
    """Text with the number of campaigns and clusters that hold an RC or RM petition."""
    petition = table[table.case_type.isin(PETITIONS)]
    return f"campaigns {petition.campaign.nunique()}, clusters {petition.cluster.nunique()}"


def summary(table, pairs, expected_cases):
    """Totals over all years."""
    petition = table[table.case_type.isin(PETITIONS)]
    size = table.groupby("cluster").campaign.nunique()
    bins = pd.cut(size, [0, 1, 2, 5, 10, float("inf")], labels=["1", "2", "3-5", "6-10", "over 10"]).value_counts(sort=False)
    links = pairs.rule.value_counts()
    errors = mapping_errors(table)
    errors["cases lost or added"] = abs(len(table) - expected_cases)
    return [f"Cases (RC, RM, RD), {YEARS[0]}-{YEARS[1]}: {len(table)}, of these RC + RM {len(petition)}",
            f"Units with an RC or RM petition: v2.3 episodes {petition.episode.nunique()}, {units(table)}",
            f"Campaigns that go on with a series after {DAYS['campaign']} days: "
            f"{petition.campaign.nunique() - petition.series.nunique()}",
            f"Units with RD cases only: campaigns {table.campaign.nunique() - petition.campaign.nunique()}, "
            f"clusters {table.cluster.nunique() - petition.cluster.nunique()}",
            "Links made: " + ", ".join(f"rule {r} {links.get(r, 0)}" for r in (1, 2, 3, 4)),
            f"Links between names that differ as written: {int(pairs.names_differ.sum())}",
            "Campaigns per cluster: " + ", ".join(f"{k}: {n}" for k, n in bins.items()), "",
            "G0 every case in one campaign and one cluster, campaigns within 365 days, start = first RC or RM petition: "
            + ("PASS" if not any(errors.values()) else "FAIL (" + ", ".join(f"{k} {n}" for k, n in errors.items() if n) + ")")]


def study_cases(raw, database, answers):
    """(cases of 2013-2025, petitions of 2026, lines that name the input files), all with place and county."""
    locations, files = stored(database, with_sealed=True)
    read = lambda *period: petitions(database, *period, sealed_output=True, keep_date=True, parties=True, locations=locations)
    cases, later = read(*YEARS, CASE_TYPES), read(LATER, LATER, PETITIONS)
    both = pd.concat([cases, later.assign(year=YEARS[1])], ignore_index=True)     # HUD files of 2025Q4 for 2026
    geocodes, source = petition_geocodes(raw, both, answers, added=added_answers(raw))
    both = with_counties(raw, both, geocodes)
    return both.iloc[:len(cases)], both.iloc[len(cases):], [source, *files]


def training_cases(raw, database):
    """(rows of the sealed case table for the cases filed up to 2023, with employer and petitioner from the database, lines that
    name the input files). For gates G2 and G4; rows of later cases are dropped before anything is counted."""
    table, source = sealed_table(raw, "campaigns_2013_2025.csv.b64", flags=["sets_outcome"])
    table = table[table.date_filed < str(SEALED_FROM)]
    locations, files = stored(database)
    names = petitions(database, YEARS[0], SEALED_FROM - 1, CASE_TYPES, parties=True, locations=locations)
    if set(names.case_number) != set(table.case_number):
        raise SystemExit("the sealed case table was not made from this database; run src/campaigns.py first")
    return table.merge(names[["case_number", "employer", "petitioner"]], on="case_number"), [source, *files]


def holdout_campaigns(raw):
    """Numbers of the first petitions of the campaigns of 2024 and 2025, for those with a county. For one share in gate G4."""
    table, _ = sealed_table(raw, "campaigns_2013_2025.csv.b64")
    first = (table.case_number == table.campaign) & table.case_type.isin(PETITIONS) & (table.date_filed >= str(SEALED_FROM))
    return table.case_number[first & table.county_fips.notna()]


def run(raw, database, answers):
    """Lines to print."""
    done, later, files = study_cases(raw, database, answers)
    names = load_names()
    table, pairs = build(done, names)
    added = later_petitions(done, later, table, names)
    lines = summary(table, pairs, len(done))
    place = done.state_from.value_counts()
    lines.append(f"Cases by the source of their state: database {place.get('database', 0)}, nlrb.gov {place.get('nlrb.gov', 0)}, "
                 f"employer's address {place.get('employer', 0)}")
    lines.append(f"G0 county codes valid and in the case state, tier recorded: {'PASS' if codes_valid(done, raw) else 'FAIL'}")
    filed_by = done.petitioner[done.case_type.isin(PETITIONS)].map(norm_name)
    listed = {e["petitioner"] for e in names["petitioners"]}
    unlisted = [p for p in filed_by if alias(p, names["petitioners"], "petitioner") not in listed]
    lines.append(f"RC and RM petitions without a listed national union: {len(unlisted)}, of these without a petitioner "
                 f"{unlisted.count('')}")
    spans = start_spans(done, names)
    lines.append(f"Cluster starts seen day by day (A22): {len(spans)}, of these gone after a later petition joined two clusters: "
                 f"{int((spans.gone_on != '').sum())}")
    lines.append(f"Sensitivity, nearly equal employer names joined as well: {units(build(done, names, near=True)[0])}")
    lines.append(f"Sensitivity, without the cases that have no state in the database: "
                 f"{units(build(done[done.state_from == 'database'], names)[0])}")
    lines.append(f"RC and RM petitions of {LATER}: {len(later)} read, {len(added)} belong to a campaign started by "
                 f"{YEARS[1]}-12-31, {int(added.sets_outcome.sum())} of these within {OUTCOME_DAYS} days of its first petition")
    lines.append("")
    for name, d in (("campaigns_2013_2025", table), ("campaign_links_2013_2025", pairs), ("cluster_starts_2013_2025", spans),
                    (f"campaign_petitions_{LATER}", added)):
        lines += write(raw, f"{name}.csv.b64", d)
    return [*lines, *files]


def main(raw, database, answers):
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    sealed.check_path(raw, answers)
    print("\n".join(sealed.quietly(run, raw, database, answers)))


if __name__ == "__main__":
    main(*sys.argv[1:])
