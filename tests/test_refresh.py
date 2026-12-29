from datetime import date
import unittest

from scripts.refresh import INDEX, extract, render, update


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
        def get(url, full):
            if full and "ccta" in url:
                return "OK", """<ul class="d-timeline"><li><div class="d-timeline-start">Feb 11, 2027</div>
                <label><div class="font-bold">Full Paper Submission Date</div></label></li></ul>"""
            return "HTTP 403", None

        today = date(2027, 2, 10)
        page, report, count = update(original, today, get)
        self.assertEqual(count, 1)
        self.assertEqual(page, render(original, "CCTA", 2027, date(2027, 2, 11), today))
        self.assertIn("2027-02-11", page)
        self.assertIn("HTTP 403", report)
        self.assertEqual(update(page, today, get)[0], page)

    def test_no_sources(self):
        original = INDEX.read_text(encoding="utf-8")
        page, _, count = update(original, date.today(), lambda *_: ("HTTP 403", None))
        self.assertEqual(count, 0)
        self.assertEqual(page, original)
