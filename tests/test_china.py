import unittest
from datetime import date

from bs4 import BeautifulSoup

from scripts.china import CMS, HOMES, TCCT, TCPC, collect


class Pages(dict):
    """All requests, including inert JS schedule data, are local fixtures."""

    def __call__(self, url):
        if source := self.get(url):
            return BeautifulSoup(source, "html.parser")

    def text(self, url):
        return self.get(url)


class ChinaTests(unittest.TestCase):
    def test_ccc_discovery_and_schedule(self):
        home = "https://ccc2028.meeting666.com/"
        pages = Pages({
            TCCT: f'<a href="{home}">CCC 2028</a>',
            home: """<title>第47届中国控制会议（CCC2028）</title>
                <link rel="modulepreload" href="/_nuxt/abc.js">""",
            home + "_nuxt/abc.js": """{shortName:"CCC2028",title:"中国控制会议",
                submissionUrl:"https://cms.amss.ac.cn/",dates:{title:"重要日期",items:[
                {label:"提交论文初稿截止日期",date:"2027年12月15日"},
                {label:"提交论文终稿截止日期",date:"2028年04月30日"}]}}""",
            CMS + "resources.php": "Templates for Chinese Control Conference",
        })
        current = dict(year=2027, home="https://ccc2027.meeting666.com/", links=[])
        result = collect("CCC", current, pages)
        self.assertEqual(result["home"], home)
        self.assertEqual(result["year"], 2028)
        self.assertEqual(result["deadline"], date(2027, 12, 15))
        self.assertIn(("投稿系统", CMS), result["links"])
        self.assertIn(("论文模板", CMS + "resources.php"), result["links"])
        pages[home + "_nuxt/abc.js"] += '{label:"Paper Submission Deadline",date:"Jan 27, 2028"}'
        self.assertNotIn("deadline", collect("CCC", current, pages))
        pages[home + "_nuxt/abc.js"] = pages[home + "_nuxt/abc.js"].replace("CCC2028", "CCC2027")
        self.assertNotIn("deadline", collect("CCC", current, pages))

    def test_ccdc_exact_cell(self):
        pages = Pages({HOMES["CCDC"]: """<title>CCDC 2027</title>
            Chinese Control and Decision Conference<table><tr>
            <td><li>Deadline for Full Paper Submission</li></td>
            <td><s>20 December 2026</s>31 December 2026</td>
            <td>Notification of Acceptance</td><td>10 February 2027</td></tr>
            <tr><td>Deadline for Camera Ready Manuscript Submission</td>
            <td>15 March 2027</td></tr></table>"""})
        current = dict(year=2027, home=HOMES["CCDC"], links=[])
        self.assertEqual(collect("CCDC", current, pages)["deadline"], date(2026, 12, 31))
        pages[HOMES["CCDC"]] = pages[HOMES["CCDC"]].replace("<s>", "").replace("</s>", " ")
        self.assertNotIn("deadline", collect("CCDC", current, pages))

    def test_cac_uses_only_current_calls_and_secure_portals(self):
        page = '<title>2027中国自动化大会</title><a href="/article/type/4-1.html">论文投稿</a>'
        guide = HOMES["CAC"] + "article/type/4-1.html"
        pages = Pages({
            HOMES["CAC"]: page + "<p>再次延期 2027-07-02</p>",
            guide: """<title>投稿-2027中国自动化大会</title>
                <a href="http://review.cacpaper.com/8/login">投稿</a>
                <a href="https://review.cacpaper.com.invalid/8/login">投稿</a>
                <a href="https://review.cacpaper.com/9/login">投稿</a>模板下载""",
        })
        current = dict(year=2026, home=HOMES["CAC"], links=[])
        result = collect("CAC", current, pages)
        self.assertNotIn("deadline", result)
        self.assertEqual(result["links"], [
            ("投稿与模板", guide), ("投稿系统", "https://review.cacpaper.com/9/login")])
        pages[guide] = pages[guide].replace("2027", "2026")
        self.assertFalse(collect("CAC", current, pages)["links"])

    def test_cpcc_directory_and_http_public_material(self):
        home = "http://2027.cn-tcpc.org/home/"
        pages = Pages({
            TCPC: '<a href="https://2027.cn-tcpc.org/home/">CPCC2027会议官网</a>',
            home: """<title>第38届中国过程控制会议</title>CPCC2027
            <a href="https://cms.amss.ac.cn">投稿系统</a>
            <a href="https://2027.cn-tcpc.org/home/category/detail/templet/">论文模版</a>
            <p>论文投稿截止日期：2027年05月30日</p><p>论文终稿截止日期：2027年08月20日</p>""",
            home + "category/detail/templet/": "中国过程控制会议 CPCC2027 论文模版",
        })
        current = dict(year=2026, home=TCPC, links=[])
        result = collect("CPCC", current, pages)
        self.assertEqual(result["deadline"], date(2027, 5, 30))
        self.assertIn(("投稿系统", CMS), result["links"])
        self.assertIn(("论文模板", home + "category/detail/templet/"), result["links"])
        pages[home] += "<p>论文投稿截止日期：2027年06月30日</p>"
        self.assertNotIn("deadline", collect("CPCC", current, pages))

    def test_wrong_site_year_or_identity(self):
        pages = Pages({
            TCCT: '<a href="https://ccc2029.meeting666.com.bad.test/">CCC2029</a>',
            HOMES["CCDC"]: "<title>CCDC 2027</title>Unrelated event",
            HOMES["CAC"]: "<title>2025中国自动化大会</title>",
            TCPC: '<a href="https://2029.cn-tcpc.org/home/">CPCC2027会议官网</a>',
        })
        for code in ("CCC", "CCDC", "CAC", "CPCC"):
            result = collect(code, dict(year=2026, home="", links=[]), pages)
            self.assertEqual(set(result), {"note"})
