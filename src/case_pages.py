"""Takes three lines from a case page of nlrb.gov: Case Number, Date Filed and Location (A19, A21).

src/spot_check.py and src/missing_state.py read the pages through this module, so that nobody has to open one. A page also shows
status, closing reason and tally, which are sealed for cases of the five study states (protocol section 9). So no page is
stored or printed, and a line is taken only if it has one of the three labels and its value has the form of a case number, a
date or a place.

A line is a label in bold type with its value right behind it. The program that fills the database reads the same pages in the
same way (github.com/labordata/nlrb-scrapy).

Pages are asked for one by one, at least DELAY seconds apart, and only if the robots.txt of the site can be read and allows
case pages.
"""
import html, re, time
from urllib.robotparser import RobotFileParser

SITE = "https://www.nlrb.gov"
AGENT = "case-record-check/1.0"
DELAY = 3     # seconds between two pages, or the crawl delay of the site if that is longer
PAUSE = 60    # seconds before the one more try for pages that did not come
FORMS = {"Case Number": r"(\d{2}-[A-Z]{2}-\d{6})", "Date Filed": r"(\d{1,2}/\d{1,2}/\d{4})",
         "Location": r"([^\W\d_][^,:<>\d]{0,60}?)\s*,\s*([A-Z]{2})(?: \d{5}(?:-\d{4})?)?"}


def fetch(path):
    """(problem, text) of a page of the site. The problem is empty if the page came. The site can refuse a request with a page
    of its own under HTTP status 200."""
    import requests

    try:
        answer = requests.get(SITE + path, headers={"User-Agent": AGENT}, timeout=60)
    except requests.RequestException as error:
        return f"no answer ({type(error).__name__})", ""
    if answer.status_code != 200:
        return f"HTTP status {answer.status_code}", ""
    if "<title>request rejected</title>" in answer.text.lower():
        return "request rejected by the site", ""
    return "", answer.text


def permission():
    """(why no case page may be read, seconds between two pages) by the robots.txt of the site; the reason is empty if they may."""
    problem, text = fetch("/robots.txt")
    rules = RobotFileParser()
    rules.parse(text.splitlines())
    if not problem and not re.search(r"(?im)^\s*user-agent\s*:", text):
        problem = "not a robots.txt file"
    if not problem and not rules.can_fetch(AGENT, SITE + "/case/10-RC-100000"):
        problem = "it does not allow case pages"
    return problem, max(DELAY, rules.crawl_delay(AGENT) or 0)


def pages(numbers):
    """(number, problem, page) of these cases, one after the other. A page that does not come is asked for once more after the
    others; `problem` says why it did not come then either."""
    problem, delay = permission()
    if problem:
        raise SystemExit(f"robots.txt of nlrb.gov: {problem}; no page was read")
    late = []
    for number in numbers:
        time.sleep(delay)
        problem, page = fetch("/case/" + number)
        if problem:
            late.append(number)
        else:
            yield number, "", page
    if late:
        time.sleep(PAUSE)
    for number in late:
        time.sleep(delay)
        yield (number, *fetch("/case/" + number))


def take(page, number, labels=tuple(FORMS), may_lack=()):
    """({label: groups of its value}, problem) for the page of case `number`. If a line is missing, stands there twice or has
    another form, or if the page shows another case, nothing is taken and the problem names the line, never its text. A label in
    `may_lack` gives None if its line is missing or has another form."""
    page = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", page)
    text = lambda s: " ".join(html.unescape(s).split()).strip(": ")
    lines = [(text(k), text(v)) for k, v in re.findall(r"(?i)<b(?:\s[^>]*)?>([^<]*)</b\s*>([^<]*)", page)]
    out = {}
    for label in labels:
        values = [v for k, v in lines if k == label]
        value = re.fullmatch(FORMS[label], values[0]) if len(values) == 1 else None
        if len(values) > 1:
            return {}, f"{label} stands there {len(values)} times"
        if not value and label not in may_lack:
            return {}, f"{label} " + ("has another form" if values else "is missing")
        out[label] = value.groups() if value else None
    return (out, "") if out["Case Number"][0] == number else ({}, "Case Number is that of another case")
