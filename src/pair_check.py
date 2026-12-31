"""Pairs of petitions for the second coder: draws them, and computes the shares after the coder has answered (A19).

    python -m src.look <entry> src.pair_check draw 1 data/raw data/raw/nlrb/nlrb.db data/raw/nlrb/sealed/geocode_all.csv.b64
    python -m src.look <entry> src.pair_check score 1 data/raw

Session 1 takes place before registration and holds pairs of petitions that were both filed 2013-2023; the draw reads no later
petition. Session 2 holds the pairs with at least one petition filed in 2024 or later. It follows registration and the second
build of the sealed files (A21), and its draw refuses to run earlier.

Two kinds of pairs are mixed in random order. Joined pairs: every pair that a campaign rule joined (src/campaigns.py). Other
pairs: petitions by one national union that are not in one campaign, from five strata. Only neighbors in filing order count, and
a pair belongs to the first stratum that fits:

1. nearly equal employer names (`near_names`, A17), same county, at most 365 days apart
2. employer names not nearly equal, same facility address or ZIP code, at most 365 days apart
3. joined by rule 1 or 2, but kept apart by the 365-day end of a campaign
4. same employer and county, 366 to 545 days apart
5. same employer and state, at most 365 days apart; the counties differ or one is missing

N is the number of pairs in a stratum, n the number drawn; each drawn pair has the weight N / n. A stratum with fewer pairs than
planned is used in full. A pair joined by rule 3 or 4 can also belong to a stratum; it is shown once and counts in both places.

`draw` writes two files to data/raw/nlrb/second_coder/ (never committed): pairs_<session>.csv for the coder, with names, addresses
and filing dates only, and pairs_<session>_key.csv with rule, stratum and weight, which the coder does not get. The coder fills in
the columns `same_campaign` and `same_cluster` with yes, no or cannot tell. `score` prints totals only.

Intervals are 95%, exact (Clopper-Pearson). The weighted share uses the effective number of pairs of Korn and Graubard (1998):
p (1 - p) / variance, with their correction for degrees of freedom (answers minus strata), at most the number of answers. The
variance is that of a share within a stratified sample: pairs with `cannot tell` belong to the sample, a stratum that was used in
full counts like any other, and one with a single pair counts with its distance from the overall share. If the answers do not
differ within any stratum, the variance is 0, and (sum of weights)^2 / (sum of squared weights) takes the place of that number.
Kappa compares the rules with the coder over all pairs of a list, without weights. It is for reference only.
"""
import sys
from math import exp, lgamma, log
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src import sealed
from src.campaigns import DAYS, LATER, YEARS, build, joined, later_petitions, load_names, names_differ, prepared, study_cases
from src.g1_county_coding import petition_geocodes, with_counties
from src.look import ROOT, sha256
from src.missing_state import added_answers, stored
from src.petition_county import SEALED_FROM, norm_city
from src.petition_records import PETITIONS, petitions
from src.snapshot import pinned, problem, registered

QUESTIONS = ["same_campaign", "same_cluster"]
ANSWERS = ["yes", "no", "cannot tell"]
KEY = ["pair", "case_a", "case_b", "rule", "stratum", "N", "n", "days_apart", "names_differ", "in_one_campaign", "in_one_cluster"]
LATE = (366, 545)       # days, stratum 4
SIZES = ["near_names_same_county_0_365", "other_names_same_address_or_zip_0_365", "cut_by_365_day_end",
         "same_employer_and_county_366_545", "same_employer_and_state_county_differs_or_missing_0_365"]


def plan(config=ROOT / "config" / "prereg.yaml"):
    return yaml.safe_load(Path(config).read_text(encoding="utf-8"))["second_coder"]


# ------------------------------------------------------------------------------------------------ draw
def strata(c, near, days=DAYS):
    """{(i, j): stratum 1 to 5}. `c`: rows of `prepared` with the column `campaign`; `near`: the same rows with nearly equal
    employer names joined."""
    c = c.assign(k_near=near.k_employer, k_zip=c.facility_zip, k_street=(c.facility_street + "|" + c.facility_city).str.lower()
                 .where(c.facility_street != "", ""))
    usable = c[c.petition & (c.k_union != "") & (c.k_employer != "")]
    apart = lambda i, j: c.campaign[i] != c.campaign[j]
    out = {}

    def add(stratum, keys, low, high, fits=lambda i, j: True):
        """Neighbors in filing order with the same values of `keys`; the last key must not be empty."""
        for _, g in usable[usable[keys[-1]] != ""].groupby([*keys, "k_union"], sort=False):
            for i, j in zip(g.index, g.index[1:]):
                if low <= c.day[j] - c.day[i] <= high and apart(i, j) and fits(i, j):
                    out.setdefault((i, j), stratum)

    add(1, ["k_near", "k_county"], 0, days["repeat"], lambda i, j: c.k_employer[i] != c.k_employer[j])
    for place in ("k_street", "k_zip"):
        add(2, [place], 0, days["repeat"], lambda i, j: c.k_near[i] != c.k_near[j])
    for i, j, _ in joined(c, days)[1]:
        if apart(i, j) and c.k_union[i]:
            out.setdefault((i, j), 3)
    add(4, ["k_employer", "k_county"], *LATE)
    add(5, ["k_employer", "unit_state"], 0, days["repeat"], lambda i, j: not c.k_county[i] == c.k_county[j] != "")
    return out


def session_pairs(session, done, later, names):
    """(rows of `prepared` with campaign and cluster, all joined pairs and all pairs of the strata) of one session. `done`:
    petitions up to 2023 for session 1, cases of 2013-2025 for session 2; `later`: petitions of 2026, only for session 2."""
    table, links = build(done, names)
    group = table.set_index("case_number")[["campaign", "cluster"]]
    if len(later):
        campaign = later_petitions(done, later, table, names).set_index("case_number").campaign
        group = pd.concat([group, pd.DataFrame({"campaign": campaign, "cluster": campaign.map(group.cluster)})])
        done = pd.concat([done, later], ignore_index=True)
    c = prepared(done, names)
    for unit in ("campaign", "cluster"):        # a petition of 2026 that belongs to no campaign stands alone
        c[unit] = c.case_number.map(group[unit]).fillna(c.case_number)
    row = {number: i for i, number in enumerate(c.case_number)}
    rules = {(row[a], row[b]): rule for a, b, rule in zip(links.case_a, links.case_b, links.rule)}
    for i, j, rule in joined(c, DAYS)[1]:       # links of the petitions of 2026
        if c.date_filed[j] >= str(LATER) and c.campaign[i] == c.campaign[j]:
            rules.setdefault((i, j), rule)
    kind = strata(c, prepared(done, names, near=True))
    in_session = lambda i, j: session == 1 or c.date_filed[i] < str(LATER) and c.date_filed[j] >= str(SEALED_FROM)
    rows = [(i, j, rules.get((i, j), 0), kind.get((i, j), 0), c.day[j] - c.day[i], names_differ(c, i, j),
             c.campaign[i] == c.campaign[j], c.cluster[i] == c.cluster[j])
            for i, j in sorted({*rules, *kind}) if in_session(i, j)]
    return c, pd.DataFrame(rows, columns=["i", "j", "rule", "stratum", *KEY[7:]])


def draw(pairs, sizes, seed):
    """All joined pairs and at most `sizes[k]` pairs of stratum k + 1, in random order, with N and n of the stratum."""
    rng, d = np.random.default_rng(seed), pairs.assign(N=0, n=0)
    for k, size in enumerate(sizes, 1):
        rows = d.index[d.stratum == k]
        n = min(len(rows), size)
        chosen = rng.choice(rows, n, replace=False) if n else rows
        d.loc[chosen, ["N", "n"]] = len(rows), n
    d["stratum"] = d.stratum.where(d.n > 0, 0)
    d = d[(d.rule > 0) | (d.stratum > 0)]
    d = d.loc[rng.permutation(d.index)].reset_index(drop=True)
    return d.assign(pair=range(1, len(d) + 1))


def address(r):
    """Address of the employer, and the city of the case if the address has none or another one."""
    text = ", ".join(x for x in (r.facility_street, r.facility_city, f"{r.facility_state} {r.facility_zip}".strip()) if x)
    same = norm_city(r.facility_city) == norm_city(r.unit_city) and r.facility_state == r.unit_state
    return text if same else "; ".join(x for x in (text, f"place of the case: {r.unit_city or 'city not known'}, {r.unit_state}") if x)


def coder_sheet(c, drawn):
    """What the coder sees of each pair, and empty columns for the answers."""
    out = pd.DataFrame({"pair": drawn.pair})
    shown = pd.DataFrame({"employer": c.employer, "petitioner": c.petitioner, "address": [address(r) for r in c.itertuples()],
                          "filed": c.date_filed})
    for side, rows in (("a", drawn.i), ("b", drawn.j)):
        for column in shown:
            out[f"{side}_{column}"] = shown[column].iloc[rows].tolist()
    return out.assign(**dict.fromkeys(QUESTIONS, ""), note="")


def files(raw, session):
    folder = Path(raw, "nlrb", "second_coder")
    return folder / f"pairs_{session}.csv", folder / f"pairs_{session}_key.csv"


def write_session(raw, session, done, later, names, settings):
    """Draw a session, write its two files and return the lines to print."""
    sheet, key = files(raw, session)
    if sheet.exists() or key.exists():
        raise SystemExit(f"session {session} is drawn already; {sheet.as_posix()} is not overwritten")
    c, pairs = session_pairs(session, done, later, names)
    sizes = [settings["other_pairs"][name] for name in SIZES]
    drawn = draw(pairs, sizes, settings["sample_seed"])
    sheet.parent.mkdir(parents=True, exist_ok=True)
    coder_sheet(c, drawn).to_csv(sheet, index=False, encoding="utf-8-sig")
    drawn.assign(case_a=c.case_number.iloc[drawn.i].tolist(), case_b=c.case_number.iloc[drawn.j].tolist())[KEY].to_csv(key, index=False)
    lines = [f"Session {session}: {len(drawn)} pairs for the second coder",
             "  joined pairs: " + ", ".join(f"rule {r} {int((pairs.rule == r).sum())}" for r in (1, 2, 3, 4)),
             "  other pairs, N in the stratum and n drawn: " + "; ".join(
                 f"{k}. {name} {int((pairs.stratum == k).sum())} and {int((drawn.stratum == k).sum())}" for k, name in enumerate(SIZES, 1)),
             f"  in both parts: {int(((drawn.rule > 0) & (drawn.stratum > 0)).sum())}"]
    return lines + [f"  {name} {p.as_posix()}: SHA-256 {sha256(p)}" for name, p in (("for the coder", sheet), ("not for the coder", key))]


def run_draw(session, raw, database, answers):
    if session == 1:
        locations, names_of_files = stored(database)
        cases = petitions(database, YEARS[0], SEALED_FROM - 1, PETITIONS, keep_date=True, parties=True, locations=locations)
        geocodes, source = petition_geocodes(raw, cases, answers)
        done, later, inputs = with_counties(raw, cases, geocodes), cases.iloc[:0], [source, *names_of_files]
    else:
        done, later, inputs = study_cases(raw, database, answers)
    return [*write_session(raw, session, done, later, load_names(), plan()), *inputs]


# ------------------------------------------------------------------------------------------------ score
def beta_cdf(x, a, b):
    """Regularized incomplete beta function, by its continued fraction."""
    if x <= 0 or x >= 1:
        return float(x >= 1)
    if x > (a + 1) / (a + b + 2):
        return 1 - beta_cdf(1 - x, b, a)
    c, d = 1.0, 1 / (1 - (a + b) * x / (a + 1))
    total = d
    for m in range(1, 1000):
        before = total
        for part in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d, c = 1 / (1 + part * d), 1 + part / c
            total *= d * c
        if abs(total - before) < 1e-13 * abs(total):
            break
    return total * exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log(1 - x)) / a


def beta_quantile(q, a, b):
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if beta_cdf(middle, a, b) < q else (low, middle)
    return (low + high) / 2


def exact(p, n):
    """Clopper-Pearson interval of a share p of n answers, 95%; n need not be a whole number."""
    x = p * n
    return (0.0 if x <= 0 else beta_quantile(0.025, x, n - x + 1), 1.0 if x >= n else beta_quantile(0.975, x + 1, n - x))


def t_squared(df):
    """Square of the 97.5% point of the t distribution."""
    x = beta_quantile(0.05, df / 2, 0.5)
    return df * (1 - x) / x


def weighted(groups):
    """(share, effective number, number of answers) for strata given as (N, n, yes, no); the weight of a pair is N / n."""
    g = np.array([(N / n, n, yes, no) for N, n, yes, no in groups if yes + no], dtype=float).reshape(-1, 4)
    if not len(g):
        return None, 0.0, 0
    w, n, yes, no = g.T
    total, answers = (w * (yes + no)).sum(), (yes + no).sum()
    p = (w * yes).sum() / total
    mean, square = w * (yes * (1 - p) - no * p) / total, w ** 2 * (yes * (1 - p) ** 2 + no * p ** 2) / total ** 2
    variance = float(np.sum(np.where(n > 1, n / np.maximum(n - 1, 1) * (square - mean ** 2 / n), square)))
    if variance > 1e-15:
        effective = p * (1 - p) / variance * t_squared(answers - 1) / t_squared(max(answers - len(g), 1))
    else:
        effective = total ** 2 / (w ** 2 * (yes + no)).sum()
    return float(p), float(min(effective, answers)), int(answers)


def kappa(rule, coder):
    chance = rule.mean() * coder.mean() + (1 - rule.mean()) * (1 - coder.mean())
    return None if chance > 1 - 1e-12 else ((rule == coder).mean() - chance) / (1 - chance)


def kappa_text(d, question, column, draws, seed):
    """Kappa of the rules with the coder, with a bootstrap interval within rule and stratum."""
    d = d[d[question].isin(["yes", "no"])]
    rule, coder = d[column].to_numpy(dtype=float), (d[question] == "yes").to_numpy(dtype=float)
    value = kappa(rule, coder) if len(d) else None
    if value is None:
        return "not estimable"
    rng = np.random.default_rng(seed)
    groups = [np.flatnonzero(g) for g in (((d.session == s) & (d.rule == r) & (d.stratum == k)).to_numpy()
                                          for s, r, k in d[["session", "rule", "stratum"]].drop_duplicates().itertuples(index=False))]
    rows = (np.concatenate([rng.choice(g, len(g)) for g in groups]) for _ in range(draws))
    again = [k for k in (kappa(rule[i], coder[i]) for i in rows) if k is not None]
    low, high = np.percentile(again, [2.5, 97.5])
    return f"{value:.2f} [{low:.2f}, {high:.2f}]"


def results(d):
    """Shares of one list of answered pairs: {name: (share, interval, yes, no, cannot tell)}, the strata, and the part of the yes
    answers that comes from strata 3 and 4, by weight."""
    count = lambda x: tuple(int((x == a).sum()) for a in ANSWERS)
    out = {}
    for name, rules, question in (("rules 1 and 2", (1, 2), "same_campaign"), ("rules 3 and 4", (3, 4), "same_cluster")):
        yes, no, open_ = count(d[question][d.rule.isin(rules)])
        out[name] = (yes / (yes + no), exact(yes / (yes + no), yes + no), yes, no, open_) if yes + no else (None, None, 0, 0, open_)
    groups = {key: (g.N.iloc[0], g.n.iloc[0], *count(g.same_campaign)) for key, g in d[d.stratum > 0].groupby(["session", "stratum"])}
    share, effective, answers = weighted([g[:4] for g in groups.values()])
    out["others"] = (share, exact(share, effective) if answers else None, effective, answers, sum(g[4] for g in groups.values()))
    yes = {key: N / n * y for key, (N, n, y, _, _) in groups.items()}
    late = sum(v for (_, stratum), v in yes.items() if stratum in (3, 4)) / sum(yes.values()) if sum(yes.values()) else 0.0
    return out, groups, late


def called_for(found, late, rules):
    """The action rules that one list of pairs calls for."""
    out, low = set(), rules["joined_pairs"]["yes_min"]
    if any(found[name][0] is not None and found[name][0] < low for name in ("rules 1 and 2", "rules 3 and 4")):
        out |= {f"joined pairs below {low:.0%} yes: main measurement limitation in the README; after session 2 the analyses are "
                "repeated without the links that got a no"}
    if (found["others"][0] or 0) > rules["other_pairs"]["weighted_yes_max"]:
        out |= {f"other pairs above {rules['other_pairs']['weighted_yes_max']:.0%} yes: the analysis with nearly equal names stands "
                "next to the primary one"}
        if late > 0.5:
            out |= {"most of these yes answers come from strata 3 and 4: the analysis with doubled day limits stands there as well"}
    return out


def report(name, d, settings):
    """(lines on one list of answered pairs, action rules it calls for)."""
    found, groups, late = results(d)
    percent = lambda share, ends: "no answers" if share is None else f"{share:.1%} [{ends[0]:.1%}, {ends[1]:.1%}]"
    lines = [f"{name}: {len(d)} pairs"]
    for part, question in (("rules 1 and 2", "same_campaign"), ("rules 3 and 4", "same_cluster")):
        share, ends, yes, no, open_ = found[part]
        lines.append(f"  joined by {part}, {question}: yes {percent(share, ends)}; yes {yes}, no {no}, cannot tell {open_}")
    share, ends, effective, answers, open_ = found["others"]
    lines.append(f"  other pairs, same_campaign: weighted yes {percent(share, ends)}; answers {answers}, effective number "
                 f"{effective:.1f}, cannot tell {open_}")
    for (session, stratum), (N, n, yes, no, open_) in groups.items():
        lines.append(f"    session {session}, stratum {stratum}: N {N}, judged {n}, yes {yes}, no {no}, cannot tell {open_}, share of "
                     f"yes {f'{yes / (yes + no):.1%}' if yes + no else 'no answers'}")
    how = settings["intervals"]["kappa"]
    for question, column in zip(QUESTIONS, ("in_one_campaign", "in_one_cluster")):
        lines.append(f"  for reference, kappa of {question}: {kappa_text(d, question, column, how['draws'], how['seed'])}")
    return lines, called_for(found, late, settings["action_rules"])


def answered(raw, session):
    """Key and answers of a session; stops if an answer is missing, or if two answers contradict each other."""
    sheet, key = (pd.read_csv(p, encoding="utf-8-sig", keep_default_na=False) for p in files(raw, session))
    if sorted(sheet.pair) != key.pair.tolist():
        raise SystemExit(f"session {session}: the pairs in the sheet are not the drawn ones")
    given = sheet.set_index("pair")[QUESTIONS].astype(str).apply(lambda x: x.str.strip().str.lower())
    for fault, rows in (("without yes, no or cannot tell for both questions", ~given.isin(ANSWERS).all(axis=1)),
                        ("with yes to same_campaign but not to same_cluster", (given.same_campaign == "yes") & (given.same_cluster != "yes"))):
        if rows.any():
            raise SystemExit(f"session {session}, pairs {fault}: " + ", ".join(map(str, given.index[rows])))
    return key.join(given, on="pair").assign(session=session)


def rejected(raw):
    """Links that the second coder rejected in both sessions, as (question, two case numbers), for `campaigns.build` (A28). "No" to
    `same_campaign` cuts what rules 1 and 2 join, "no" to `same_cluster` what rules 3 and 4 join; "cannot tell" cuts nothing."""
    d = pd.concat([answered(raw, s) for s in (1, 2)], ignore_index=True)
    return frozenset((q, frozenset(pair)) for q in QUESTIONS for pair in zip(d.case_a[d[q] == "no"], d.case_b[d[q] == "no"]))


def score(raw, session, settings):
    """Lines to print for one session; after session 2 also for both together."""
    lists = [answered(raw, s) for s in range(1, session + 1)]
    names = [f"Session {s}" for s in range(1, session + 1)]
    if session == 2:
        lists, names = [*lists, pd.concat(lists, ignore_index=True)], [*names, "Both sessions"]
    lines, called = [], set()
    for name, d in zip(names, lists):
        text, wanted = report(name, d, settings)
        lines, called = [*lines, *text], called | wanted
    lines += ["Action rules (the limits are the author's choice): " + ("none applies" if not called else "")] + [f"  {c}" for c in sorted(called)]
    return lines + [f"file {p.as_posix()}: SHA-256 {sha256(p)}" for s in range(1, session + 1) for p in files(raw, s)]


def main(step, session, raw, *inputs):
    session = int(session)
    if step not in ("draw", "score") or session not in (1, 2):
        raise SystemExit("usage: draw or score, then session 1 or 2")
    if session == 2 and not (registered() and added_answers(raw)):
        raise SystemExit("refused: session 2 follows registration and the second build of the sealed files")
    if step == "score":
        print("\n".join(score(raw, session, plan())))
        return
    database, answers = inputs
    reason = problem(pinned(), database)
    if reason:
        raise SystemExit(f"refused: {reason}")
    sealed.check_path(raw, answers)
    print("\n".join(sealed.quietly(run_draw, session, raw, database, answers)))


if __name__ == "__main__":
    main(*sys.argv[1:])
