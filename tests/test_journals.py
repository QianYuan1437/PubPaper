import unittest
from bs4 import BeautifulSoup

from scripts.journals import CHINESE, ELSEVIER, IEEE, LATEX, WILEY_GUIDE, collect


def page(title, content=""):
    return BeautifulSoup(f"<title>{title}</title>{content}", "html.parser")


class JournalTests(unittest.TestCase):
    def test_keep_on_failure(self):
        for code in [*IEEE, *ELSEVIER, *CHINESE, "IJRNC", "unknown"]:
            with self.subTest(code=code):
                current = {"links": [("投稿入口", "https://untrusted.invalid/")]}
                self.assertNotIn("links", collect(code, current, lambda _: None))
                self.assertEqual(len(current["links"]), 1)

    def test_ieee_guide_and_tenant(self):
        for code, (slug, name, tenant) in IEEE.items():
            with self.subTest(code=code):
                home = "https://ieeecss.org/publication/" + slug
                guide = home + "/author-info"
                login = "https://css.paperplaza.net/journals/" + tenant + "/scripts/login.pl"
                pages = {
                    home: page(name, f'<a href="{guide}">Author Information</a>'),
                    guide: page("Author Information", f'{name}<a href="{login}">Submission</a>'),
                    login: page("Log in", name),
                }
                self.assertEqual(dict(collect(code, {}, pages.get)["links"]),
                                 {"格式指南": guide, "投稿入口": login})
                pages[login] = page("Log in", "Different journal")
                self.assertNotIn("投稿入口", dict(collect(code, {}, pages.get)["links"]))

    def test_wrong_tenant_host_or_guide(self):
        url = "https://ieeecss.org/publication/transactions-automatic-control"
        html = """
        <a href="https://css.paperplaza.net/journals/cssl/">Other journal</a>
        <a href="https://evil.invalid/publication/transactions-automatic-control/author-info">Author Information</a>
        <a href="https://css.paperplaza.net.evil.invalid/journals/tac/">Fake</a>
        <a href="https://css.paperplaza.net/journals/tac/?next=https://evil.invalid">Login</a>"""
        def strict_get(target):
            self.assertEqual(target, url)
            return page("Transactions on Automatic Control", html)
        self.assertNotIn("links", collect("TAC", {}, strict_get))

    def test_elsevier_guide_and_login(self):
        base = "https://www.sciencedirect.com/journal/control-engineering-practice"
        destination = "https://www.editorialmanager.com/conengprac/"
        guide = base + "/publish/guide-for-authors"
        pages = {
            guide: page("Guide for authors - Control Engineering Practice",
                        f'<a href="{destination}">Submit your manuscript</a>'),
            destination: page("Editorial Manager", '<div id="journalName">Control Engineering Practice</div>Submit a Manuscript'),
            LATEX: page("LaTeX instructions for authors | Elsevier"),
        }
        self.assertEqual(dict(collect("CEP", {}, pages.get)["links"]),
                         {"作者指南": guide, "投稿入口": destination, "LaTeX 指南": LATEX})

    def test_editorial_manager_wrong_journal(self):
        url = "https://www.editorialmanager.com/aric/"
        pages = {url: page("Editorial Manager", '<div id="journalName">Antimicrobial Resistance &amp; Infection Control</div>Submit a Manuscript Annual Reviews in Control')}
        self.assertNotIn("links", collect("ARC", {"links": [("投稿入口", url)]}, pages.get))

    def test_ijrnc_research_exchange(self):
        url = "https://authors.wiley.com/journal/RNC"
        pages = {
            WILEY_GUIDE: page("International Journal of Robust and Nonlinear Control",
                              f'<a href="{url}">New submissions</a>'),
            url: page("Wiley Authors"),
        }
        self.assertEqual(dict(collect("IJRNC", {}, pages.get)["links"])["投稿入口"], url)

    def test_cta_relative_links_and_missing_template(self):
        base = "https://jcta.alljournals.cn/cta_cn/ch/"
        name = "欢迎访问《控制理论与应用》期刊网站！"
        pages = {
            base + "index.aspx": page(name, """
                <a href="author/login.aspx"></a>
                <a href="first_menu.aspx?parent_id=11">征稿简则</a>
                <a href="first_menu.aspx?parent_id=2">下载区</a>"""),
            base + "author/login.aspx": page(name),
            base + "first_menu.aspx?parent_id=11": page(name),
            base + "first_menu.aspx?parent_id=2": page(name, "版权协议"),
        }
        self.assertEqual(dict(collect("CTA", {}, pages.get)["links"]),
                         {"投稿入口": base + "author/login.aspx", "格式指南": base + "first_menu.aspx?parent_id=11"})

    def test_cnki_human_check(self):
        self.assertNotIn("links", collect("CE", {}, lambda _: page("验证码")))


    def test_accessible_publisher_resources_when_journal_is_blocked(self):
        from scripts.journals import NEU, CE_SITE, WILEY_LATEX
        guide = "http://www.kzgc.com.cn/CN/column/column9.shtml"
        pages = {
            NEU: page("学术期刊-东北大学", f'<a href="{CE_SITE}">控制工程</a>'),
            CE_SITE: page("控制工程", f'<a href="{guide}">投稿须知</a>'),
            guide: page("控制工程 投稿须知", "论文模板"),
            WILEY_LATEX: page("Wiley's PDF Design LaTeX Authoring"),
        }
        self.assertEqual(collect("CE", {}, pages.get)["links"], [("格式与模板", guide)])
        self.assertEqual(collect("IJRNC", {}, pages.get)["links"], [("LaTeX 指南", WILEY_LATEX)])
        del pages[NEU]
        self.assertNotIn("links", collect("CE", {}, pages.get))
