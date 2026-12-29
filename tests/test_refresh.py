from datetime import date
import re
import unittest

from bs4 import BeautifulSoup
from scripts.annual import collect, DIRECTORIES, extract
from scripts.refresh import INDEX, Sources, merge, update


class RefreshTests(unittest.TestCase):
    def test_cdc_single_track(self):
        html = """
        <article class="event--card"><h3>Initial Submissions (L-CSS + CDC)</h3>March 17, 2027</article>
        <article class="event--card"><div><h3>Initial Submissions (CDC only)</h3>March 31, 2027</div></article>"""
        self.assertEqual(extract("CDC", 2027, html), date(2027, 3, 31))
        with self.assertRaises(ValueError):
            extract("CDC", 2027, html + html)

    def test_ecc_extension(self):
        html = """<div class="dated-item"><div class="elementor-heading-title">Papers submission deadline
        <div class="keytext"><s>October 31, 2026</s> November 9, 2026</div></div></div>"""
        self.assertEqual(extract("ECC", 2027, html), date(2026, 11, 9))
        with self.assertRaises(ValueError):
            extract("ECC", 2027, html.replace("<s>", "").replace("</s>", ""))

    def test_acc_ignores_note(self):
        html = """<div class="single-schedule"><div class="date">October 2, 2026</div>
        <h3>ACC Manuscript Submission</h3>extended from September 25, 2026</div>"""
        self.assertEqual(extract("ACC", 2027, html), date(2026, 10, 2))
        with self.assertRaises(ValueError):
            extract("ACC", 2028, html)

    def test_partial_failure_and_idempotence(self):
        original = INDEX.read_text(encoding="utf-8")
        original = re.sub(r'data-deadline="CCTA" data-year="\d+"', 'data-deadline="CCTA" data-year="2027"', original)

        def get(url, full):
            if full and "ccta" in url:
                return "OK", """<ul class="d-timeline"><li><div class="d-timeline-start">Feb 11, 2027</div>
                <label><div class="font-bold">Full Paper Submission Date</div></label></li></ul>"""
            return "HTTP 403", None

        today = date(2027, 2, 10)
        page, report, count = update(original, today, get)
        self.assertEqual(count, 1)
        self.assertIn("2027 届全文截止", page)
        self.assertIn("2027-02-11", page)
        self.assertIn("HTTP 403", report)
        self.assertEqual(update(page, today, get)[0], page)

    def test_no_sources(self):
        original = INDEX.read_text(encoding="utf-8")
        page, _, count = update(original, date.today(), lambda *_: ("HTTP 403", None))
        self.assertEqual(count, 0)
        self.assertEqual(page, original)

    def test_switch_edition_resets_dates_and_old_links(self):
        old = {"year": 2027, "home": "https://ecc27.euca-ecc.org/",
               "links": [("模板", "https://ecc27.euca-ecc.org/file")],
               "today": date(2027, 10, 1), "deadline": date(2026, 11, 9)}
        new = {"year": 2028, "home": "https://ecc28.euca-ecc.org/",
               "links": [("征稿通知", "https://ecc28.euca-ecc.org/cfp/"),
                         ("投稿系统", "http://www.ccdc.neu.edu.cn/")]}
        result, ok, skipped = merge("ECC", old, new, Sources(lambda *_: ("OK", "page")))
        self.assertIsNone(result["deadline"])
        self.assertEqual(len(result["links"]), 1)
        self.assertEqual(ok, ["征稿通知"])
        self.assertEqual(skipped, ["投稿系统"])
        with self.assertRaises(ValueError):
            merge("ECC", old, dict(new, year=2026), Sources(None))

    def test_ecc_requires_official_listing_and_identity(self):
        def html(s):
            return BeautifulSoup(s, "html.parser")
        old = {"year": 2027, "home": "https://ecc27.euca-ecc.org/",
               "today": date(2027, 8, 1), "deadline": date(2026, 11, 9)}
        home = "https://ecc28.euca-ecc.org/"
        pages = {DIRECTORIES["ECC"]: html(f'<a href="{home}">ECC 2028</a>'),
                 home: html('<title>Home - ECC28</title><a href="/call/">Call for Papers</a>'),
                 home + "call/": html("current edition")}
        self.assertEqual(collect("ECC", old, pages.get)["year"], 2028)
        pages[home] = html("<title>Home - ECC27</title>")
        self.assertNotIn("year", collect("ECC", old, pages.get))

    def test_directory_not_linked_before_deadline(self):
        old = {"year": 2027, "home": "https://cdc2027.ieeecss.org/",
               "today": date(2027, 3, 30), "deadline": date(2027, 3, 31)}
        seen = []
        collect("CDC", old, seen.append)
        self.assertEqual(seen, [old["home"]])

    def test_table_redesign_ignores_final_manuscripts(self):
        html = """<table>
        <tr><td>Regular paper submission deadline</td><td>March 8, 2028</td></tr>
        <tr><td>Final paper submission deadline</td><td>August 8, 2028</td></tr>
        </table>"""
        self.assertEqual(extract("ACC", 2028, html), date(2028, 3, 8))

    def test_acc_preview_does_not_replace_submission_cycle(self):
        home = "https://acc2028.a2c2.org/"
        detail = "https://a2c2.org/event/conference/2028-american-control-conference"
        old = {"year": 2027, "home": "https://acc2027.a2c2.org/",
               "today": date(2027, 1, 1), "deadline": date(2026, 10, 2)}
        pages = {DIRECTORIES["ACC"]: f'<a href="{detail}">ACC 2028</a>',
                 detail: f'<a href="{home}">View website</a>',
                 home: '<title>ACC 2028</title>Under development<a href="/dates/">Important Dates</a>',
                 home + "dates/": "L-CSS deadlines only"}
        result = collect("ACC", old, lambda url: BeautifulSoup(pages[url], "html.parser") if url in pages else None)
        self.assertEqual(result["links"], [("2028 届官网", home)])
        self.assertNotIn("year", result)

    def test_template_and_frame_links(self):
        html = BeautifulSoup(INDEX.read_text(encoding="utf-8"), "html.parser")
        self.assertEqual(len(html.select("[data-deadline]")), len(html.select('[data-entry-type="conference"]')))
        for a in html.select(".resources a"):
            self.assertEqual(a["target"], "_blank")
            self.assertIn("noopener", a["rel"])
            self.assertNotIn("editorialmanager.com/aric/", a["href"])
            if "投稿" in a.get_text():
                self.assertTrue(a["href"].startswith("https://"))
