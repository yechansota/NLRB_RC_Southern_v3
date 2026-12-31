"""How campaigns ended: outcomes of Stage 2 (PROTOCOL section 5) and wins and losses for H3 (section 7).

The class of a case is read from the text of its closing reason only (A28). Closing fields are sealed until registration, so
`closings` refuses to read them before; everything here was written and tested on invented cases. A text that fits no class, or
more than one, stops the script and is shown without case numbers and without counts. Its class then goes into prereg.yaml
(`stage2.closing_reasons.other_texts`) and into the deviation log before any outcome is counted.

The functions print nothing and write no file.
"""
import re, sqlite3

import numpy as np
import pandas as pd
import yaml

from src.campaigns import build
from src.look import ROOT
from src.petition_records import PETITIONS
from src.snapshot import registered
from src.stage1_panel import first_day, last_day

RULES = yaml.safe_load((ROOT / "config" / "prereg.yaml").read_text(encoding="utf-8"))["stage2"]
ORDER, HORIZON, PETITION_DAYS = RULES["outcome_order"], RULES["horizon_days"], RULES["outcome_petition_days"]
CLOSING = {"filing": {"case_number", "date_closed", "reason_closed"}, "election": {"case_number"}}


def words(text):
    return " ".join(re.findall(r"[a-z]+", str(text or "").lower()))


def reason_class(text, other=RULES["closing_reasons"]["other_texts"]):
    """Class of a closing reason, or None if it fits none or more than one."""
    t = words(text)
    if t in {words(k): v for k, v in other.items()}:
        return {words(k): v for k, v in other.items()}[t]
    found = {name for name, lists in RULES["closing_reasons"]["words"].items() if any(all(w in t for w in part) for part in lists)}
    return found.pop() if len(found) == 1 else None


def closings(path, numbers):
    """Closing date, closing reason and whether an election is recorded, for the cases `numbers`. After registration only."""
    if not registered():
        raise SystemExit("refused: closing fields are sealed until the study is registered (PROTOCOL section 9)")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.set_authorizer(lambda action, table, column, *_: sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_READ and (
        table not in CLOSING or column and column not in CLOSING[table]) else sqlite3.SQLITE_OK)
    rows = pd.read_sql_query("select case_number, date_closed, reason_closed from filing", con)
    voted = {n for n, in con.execute("select case_number from election")}
    con.close()
    rows = rows[rows.case_number.isin(set(numbers))].reset_index(drop=True)
    return classified(rows.assign(election=rows.case_number.isin(voted)))


def classified(closings):
    """`closings` with the class of each closed case; an open case has neither a date nor a class."""
    c = closings.assign(date_closed=closings.date_closed.fillna("").str[:10], reason_closed=closings.reason_closed.fillna(""))
    closed = c.date_closed != ""
    if (~closed & (c.reason_closed != "")).any() or (closed & ~c.date_closed.str.fullmatch(r"\d{4}-\d\d-\d\d")).any():
        raise SystemExit("closing reasons without a closing date, or dates in another form")
    result = c.reason_closed.map(reason_class).where(closed)
    unknown = sorted(set(c.reason_closed[closed & result.isna()]))
    if unknown:
        raise SystemExit("closing reasons without a class; enter them in prereg.yaml stage2.closing_reasons.other_texts and in the "
                         "deviation log: " + "; ".join(t or "(empty)" for t in unknown))
    return c.assign(result=result)


def days_after(day, start):
    return (pd.to_datetime(day.replace("", None)) - pd.to_datetime(start)).dt.days


def outcomes(petitions, closings, rule="any_case"):
    """Outcome of each campaign on day 365 (`certified`, `lost`, `withdrawn_dismissed` or `open`). `petitions`: RC and RM petitions with
    campaign, case_number, date_filed, those of 2026 included. `rule`: `any_case` (primary), `first_petition` or
    `all_petitions_to_day_365` (A15, A16)."""
    p = petitions.merge(closings[["case_number", "date_closed", "result", "election"]], on="case_number", how="left", validate="one_to_one",
                        indicator=True)
    if (p.pop("_merge") != "both").any():
        raise ValueError("petitions without a record in the database")
    p = p.sort_values(["date_filed", "case_number"])
    start = p.groupby("campaign").date_filed.transform("min")
    filed = days_after(p.date_filed, start)
    if rule == "first_petition":
        p = p[~p.campaign.duplicated()]
    else:
        p = p[filed <= {"any_case": PETITION_DAYS, "all_petitions_to_day_365": HORIZON}[rule]]
    ended = days_after(p.date_closed, start[p.index]) <= HORIZON
    p = p.assign(now=p.result.where(ended, "open"))
    has = pd.DataFrame({name: (p.now == name).groupby(p.campaign).any() for name in [*ORDER, "open"]})
    out = np.select([has.certified, has.open, has.lost], ["certified", "open", "lost"], "withdrawn_dismissed")
    voted = ((p.now == "withdrawn_dismissed") & p.election).groupby(p.campaign).any()
    return pd.DataFrame({"outcome": out, "open_with_closed_petition": (out == "open") & has[ORDER].any(axis=1),
                         "withdrawn_after_election": (out == "withdrawn_dismissed") & voted}, index=has.index)


def wins_and_losses(cases, names, closings, fips, quarters, cut=frozenset()):
    """{"win" and "loss": campaigns that ended in the four quarters before each quarter, counties in the rows}, as known on the last
    day before the quarter: campaigns are built from the petitions filed by then, and later closings do not count (A22, A27). A
    win counts on the day the first case was certified; a loss on the day the last case closed, if none was certified and one was
    lost. Only petitions and closings that set the outcome count (A16)."""
    out = {name: np.zeros((len(fips), len(quarters))) for name in ("win", "loss")}
    cases = cases[cases.case_type.isin(PETITIONS)]
    row = {f: i for i, f in enumerate(fips)}
    for t, q in enumerate(quarters):
        end, first = last_day(q - 1), first_day(q - 4)
        known = cases[cases.date_filed.str[:10] <= end]
        if known.empty:
            continue
        table = build(known, names, cut=cut)[0]
        county = table.set_index("case_number").county_fips
        p = table[table.sets_outcome].merge(closings[["case_number", "date_closed", "result"]], on="case_number")
        start = p.groupby("campaign").date_filed.transform("min")
        closed = (p.date_closed != "") & (p.date_closed <= end) & (days_after(p.date_closed, start) <= HORIZON)
        p = p.assign(result=p.result.where(closed, "open"))
        for campaign, g in p.groupby("campaign"):
            won = g.date_closed[g.result == "certified"]
            if len(won):
                name, day = "win", won.min()
            elif (g.result == "lost").any() and (g.result != "open").all():
                name, day = "loss", g.date_closed.max()
            else:
                continue
            if day >= first and county[campaign] in row:
                out[name][row[county[campaign]], t] += 1
    return out
