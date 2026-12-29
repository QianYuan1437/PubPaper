"""Offline fixtures reproducing the ACA news card and IFAC event calendar layouts."""
from datetime import date
import unittest

from bs4 import BeautifulSoup

from scripts.congress import ACA, GUIDE, IFAC, collect


def html(markup):
    return BeautifulSoup(markup, "html.parser")


ASCC = {"year": 2026, "home": "https://www.ascc2026.org/", "links": []}
NEWS = """<article class="news-card upcoming"><h3 class="news-title">
The 16th Asian Control Conference (ASCC 2028)</h3>{}</article>
<article class="news-card"><a href="https://ascc2026.org/">ASCC 2026</a></article>"""
COUNCIL = IFAC + "24th-ifac-world-congress/"
HOME = "https://conferences.ifac-control.org/wc2029/"
CALENDAR = f"""<div data-group="upcoming">
<a aria-label="24th IFAC World Congress, 8 – 13 July 2029" class="ifac-event-calendar__row-link"
href="{COUNCIL}"></a></div>"""
DETAIL = f"""<h1>24th IFAC World Congress</h1>
<p class="ifac-conf-hero__subtitle">Amsterdam, 8-13 July 2029.</p>
<a href="{HOME}">Visit the Congress website</a>"""


class CongressTests(unittest.TestCase):
    def test_aca_announcement_needs_no_assumed_site(self):
        pages = {ACA: html(NEWS.format(""))}
        result = collect("ASCC", ASCC, pages.__getitem__)
        self.assertEqual((result["year"], result["home"], result["links"]), (2028, ACA, []))
        self.assertNotIn("deadline", result)

    def test_same_edition_upgrade_and_extended_date(self):
        url = "https://ascc2028.org/"
        pages = {
            ACA: html(NEWS.format(f'<a href="{url}">Conference site</a>')),
            url: html("""<title>ASCC – 2028 – Asian Control Conference</title>
                <a href="submission-guideline/">Submission Guideline</a>
                <a href="https://controls.papercept.net/conferences/scripts/start.pl">Paper Submission</a>
                <div class="date-item"><strong><span class="strike-red">March 15th, 2028</span>
                <span class="new-date">April 16<sup>th</sup>, 2028</span></strong>
                <p>Initial submission due <span>*new deadline (FIRM!)</span></p></div>
                <div class="date-item"><strong>May 20, 2028</strong><p>Final submission due</p></div>"""),
            url + "submission-guideline/": html("<title>Submission Guideline – ASCC 2028</title>"),
        }
        current = {"year": 2028, "home": ACA, "links": []}
        result = collect("ASCC", current, pages.get)
        self.assertEqual(result["home"], url)
        self.assertEqual(result["deadline"], date(2028, 4, 16))
        self.assertEqual(dict(result["links"])["格式指南"], url + "submission-guideline/")
        self.assertIn("投稿系统", dict(result["links"]))
        self.assertIsNotNone(pages[url].select_one(".strike-red"))

    def test_reject_untrusted_and_misidentified_home(self):
        source = NEWS.format("""<a href="https://ascc2028.org.example.com/">ASCC 2028</a>
           <a href="https://ascc2028.org/">Conference site</a>
           <a href="https://ascc2026.org/">Prior year</a>""")
        pages = {ACA: html(source), "https://ascc2028.org/": html("<title>ASCC 2028 · Another conference</title>")}
        self.assertEqual(collect("ASCC", ASCC, pages.__getitem__)["home"], ACA)

    def test_ifac_calendar_links_and_regular_track(self):
        pages = {
            IFAC: html(CALENDAR),
            COUNCIL: html(DETAIL),
            GUIDE: html("<title>Author Guide – IFAC</title>"),
            HOME: html("""<title>Home - WC 2029</title><h2>IFAC World Congress</h2>
                <a href="dates/">Important Dates</a><a href="../wc2026/">Call for Papers</a>"""),
            HOME + "dates/": html("""<title>IFAC 2029</title><ul class="main-years">
                <li><b>November 2, 2028</b><span>Submission for Journal options due</span></li>
                <li><b>December 5, 2028</b><span>All regular/survey papers, demonstration papers due
                <span>*new deadline (FIRM!)</span></span></li></ul>"""),
        }
        current = {"year": 2026, "home": "https://ifac2026.org/", "links": []}
        result = collect("IFAC", current, pages.__getitem__)
        self.assertEqual((result["year"], result["home"]), (2029, HOME))
        self.assertEqual(dict(result["links"]), {"会议信息": COUNCIL, "格式指南": GUIDE, "重要日期": HOME + "dates/"})
        self.assertEqual(result["deadline"], date(2028, 12, 5))
        pages[COUNCIL] = html(DETAIL.replace("July 2029", "July 2026"))
        self.assertNotIn("year", collect("IFAC", current, pages.get))

    def test_ambiguous_dates_and_transport_failure(self):
        current = {"year": 2029, "home": HOME, "links": []}
        row = "<tr><td>Paper submission deadline</td><td>{}</td></tr>"
        for other in ("2028-12-08", "2028-02-30", "2025-12-22"):
            site = "<h1>IFAC World Congress 2029</h1>" + row.format("2028-12-09") + row.format(other)
            self.assertNotIn("deadline", collect("IFAC", current, {HOME: html(site)}.get))
        self.assertEqual(set(collect("IFAC", current, {}.get)), {"note"})

    def test_ifac_generic_resources_are_distinct_from_open_submissions(self):
        base = "https://ifac-control.org/wp-content/uploads/2026/07/ifacconf_"
        guide = html(f"""<title>Author Guide – IFAC</title>
            <p><a href="http://ifac.papercept.net/">PaperPlaza Conference Manuscript Management System</a></p>
            <p><a href="{base}latex.zip">LaTeX template package</a></p>
            <p><a href="{base}office.zip">MS Word paper template</a></p>
            <p><a href="https://elsewhere.example/office.zip">MS Word paper template</a></p>""")
        pages = {GUIDE: guide, HOME: html("<h1>IFAC World Congress 2029</h1>")}
        result = collect("IFAC", {"year": 2029, "home": HOME, "links": []}, pages.get)
        links = dict(result["links"])
        self.assertEqual(links["Word 模板"], base + "office.zip")
        self.assertEqual(links["LaTeX 模板"], base + "latex.zip")
        self.assertEqual(links["IFAC 投稿系统"], "https://ifac.papercept.net/")
        self.assertNotIn("deadline", result)
