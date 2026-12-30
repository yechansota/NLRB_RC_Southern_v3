"""Reading three lines of a case page, on invented pages and without network (A19, A21)."""
import pytest

from src import case_pages as cp

ROBOTS = "User-agent: *\nDisallow: /search/\n"
SEALED = ("Closed", "Certific. of Representative", "Votes for", "Withdrawal", "Acme")     # shown by every page below


def page(number="10-RC-123456", filed="02/01/2016", place="Saint Marys, GA", more="", tallies=1):
    """A case page in the form of nlrb.gov: one block with the details of the case, one for each tally with lines of the same form,
    the parties, and a related case of 2024. A line is left out if its value is None; `more` goes into the first block."""
    show = lambda *rows: "<div>" + "".join(f"<b>{k}: </b>{v}<br>" for k, v in rows if v is not None) + "</div>"
    block = '<div class="display-flex flex-justify flex-wrap">{}</div>'
    details = (show(("Case Number", number), ("Date Filed", filed), ("Status", "Closed")) + more
               + show(("Location", place), ("Region Assigned", "Region 10, Atlanta, Georgia"), ("Reason Closed", "Certific. of Representative")))
    tally = show(("Case Number", number), ("Date Filed", "03/03/2016"), ("Location", "Macon, GA"), ("Votes for", 10))
    return ("<html><head><style>b {}</style><script>x = '<b>Case Number: </b>99-RC-999999'</script></head><body>"
            "<!-- <b>Location: </b>Macon, GA --><nav>" + block.format("<b>Location: </b>Macon, GA") + "</nav>"
            '<div id="block-mainpagecontent" class="block"><h1>Acme &amp; Sons</h1>' + block.format(details) + block.format(tally) * tallies
            + "<table><tr><td><b>Location: </b>Macon, GA</td></tr></table><h2>Related Cases</h2><table><tr><td>10-CA-222222</td>"
            "<td>Date Filed: 05/05/2024</td><td>Location: Macon, GA</td><td>Withdrawal</td></tr></table></div></body></html>")


@pytest.fixture
def site(monkeypatch):
    """The site as {path: (problem, text)}; anything else is a refused page. `asked` lists the requests."""
    pages, asked = {"/robots.txt": ("", ROBOTS)}, []
    monkeypatch.setattr(cp, "fetch", lambda path: asked.append(path) or pages.get(path, ("HTTP status 403", "")))
    monkeypatch.setattr(cp.time, "sleep", lambda seconds: None)
    return pages, asked


def test_only_the_three_values_leave_a_page():
    values = {"Case Number": ("10-RC-123456",), "Date Filed": ("02/01/2016",), "Location": ("Saint Marys", "GA")}
    assert cp.take(page(), "10-RC-123456") == (values, "")
    assert cp.take(page().replace(": </b>", "</b>: ").replace("<b>", '<B class="label">'), "10-RC-123456") == (values, "")
    assert cp.take(page(place="Winston-Salem,\n  NC 27101-1234"), "10-RC-123456")[0]["Location"] == ("Winston-Salem", "NC")
    assert cp.take(page(), "10-RC-123456", ("Case Number", "Location"))[0].keys() == {"Case Number", "Location"}


@pytest.mark.parametrize("text, problem", [
    (page(place=None), "Location is missing"), (page(filed=None), "Date Filed is missing"), ("<html>Welcome</html>", "Case Number is missing"),
    (page(place=""), "Location has another form"), (page(place="Reason: Withdrawal"), "Location has another form"),
    (page(place="Georgia"), "Location has another form"), (page(filed="2016-02-01"), "Date Filed has another form"),
    (page(more="<b>Location: </b>Macon, GA"), "Location stands there 2 times"),
    (page(more="<b>Case Number: </b>10-RC-123456"), "Case Number stands there 2 times"),
    (page(number="10-RC-654321"), "Case Number is that of another case")])
def test_a_page_with_a_problem_gives_nothing(text, problem):
    """Nothing comes from a related case, a script or a comment, and the problem does not repeat the text of the page."""
    assert cp.take(text, "10-RC-123456") == ({}, problem)


@pytest.mark.parametrize("changes", [{}, {"place": None}, {"filed": None}, {"place": ""}, {"number": "10-RC-654321"},
                                     {"more": "<b>Date Filed: </b>02/01/2016"}])
def test_nothing_shows_whether_votes_were_counted(changes):
    """V3-31: a tally has lines of the same form in a block of its own. Neither the values nor the problem depend on it."""
    texts = [page(**changes, tallies=n) for n in (0, 1, 3)]
    assert [len(cp.blocks(text)) for text in texts] == [1, 2, 4]
    first, *others = [cp.take(text, "10-RC-123456") for text in texts]
    assert others == [first, first] and bool(first[1]) == bool(changes)


def test_the_first_block_ends_with_its_own_end_or_with_the_next_block():
    text = page()
    for changed in (text, text.replace("<br></div>", "<br>", 1), text.replace("<div>", "<div><div class='column'></div>")):
        first = cp.blocks(changed)[0]
        assert "Region 10" in first and "Macon" not in first and cp.take(changed, "10-RC-123456")[1] == ""


@pytest.mark.parametrize("old, new", [("block-mainpagecontent", "block-other"), ("display-flex flex-justify flex-wrap", "columns")])
def test_a_page_in_another_form_gives_nothing(old, new):
    text = page().replace(old, new)
    assert cp.blocks(text) == [] and cp.take(text, "10-RC-123456") == ({}, "Case Number is missing")


@pytest.mark.parametrize("place, more, expected", [
    (None, "", ({"Case Number": ("10-RC-123456",), "Location": None}, "")), ("Georgia", "", ({"Case Number": ("10-RC-123456",), "Location": None}, "")),
    ("Macon, GA", "<b>Location: </b>Rome, GA", ({}, "Location stands there 2 times"))])
def test_a_line_that_may_lack(place, more, expected):
    assert cp.take(page(place=place, more=more), "10-RC-123456", ("Case Number", "Location"), may_lack=("Location",)) == expected


def test_a_page_that_does_not_come_is_asked_for_once_more(site, monkeypatch):
    pages, asked = site
    pages |= {f"/case/{i}": ("", f"page {i}") for i in "567"}
    answers, waits = {"/case/6": ["request rejected by the site"]}, []
    monkeypatch.setattr(cp, "fetch", lambda path: asked.append(path) or (
        (answers[path].pop(), "") if answers.get(path) else pages.get(path, ("HTTP status 403", ""))))
    monkeypatch.setattr(cp.time, "sleep", waits.append)
    assert list(cp.pages("5678")) == [("5", "", "page 5"), ("7", "", "page 7"), ("6", "", "page 6"), ("8", "HTTP status 403", "")]
    assert [p[-1] for p in asked[1:]] == list("567868") and waits == [3, 3, 3, 3, 60, 3, 3]


@pytest.mark.parametrize("robots, reason", [
    (("", "User-agent: *\nDisallow: /case/"), "it does not allow case pages"), (("", "<html>Welcome</html>"), "not a robots.txt file"),
    (("HTTP status 404", ""), "HTTP status 404"), (("no answer (SSLError)", ""), "SSLError")])
def test_without_a_robots_txt_that_allows_it_no_page_is_read(site, robots, reason):
    site[0]["/robots.txt"] = robots
    with pytest.raises(SystemExit) as stop:
        list(cp.pages(["10-RC-100005"]))
    assert reason in str(stop.value) and "no page was read" in str(stop.value) and site[1] == ["/robots.txt"]


@pytest.mark.parametrize("extra, delay", [("", 3), ("Crawl-delay: 1\n", 3), ("Crawl-delay: 10\n", 10)])
def test_the_crawl_delay_of_the_site_is_kept(site, extra, delay):
    site[0]["/robots.txt"] = ("", ROBOTS + extra)
    assert cp.permission() == ("", delay)


@pytest.mark.parametrize("status, text, expected", [
    (200, "<h1>Acme</h1>", ("", "<h1>Acme</h1>")), (403, "Access denied", ("HTTP status 403", "")),
    (200, "<html><title>Request Rejected</title></html>", ("request rejected by the site", "")),
    (None, "", ("no answer (SSLError)", ""))])
def test_problems_of_a_request_are_named(monkeypatch, status, text, expected):
    import requests

    class Answer:
        status_code = status

    Answer.text = text

    def get(url, headers, timeout):
        assert url == "https://www.nlrb.gov/case/10-RC-100005"
        if status is None:
            raise requests.exceptions.SSLError("certificate")
        return Answer

    monkeypatch.setattr(requests, "get", get)
    assert cp.fetch("/case/10-RC-100005") == expected
