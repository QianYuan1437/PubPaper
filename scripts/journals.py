"""Collect journal resources from publisher and editorial pages."""
import re
from urllib.parse import urljoin, urlsplit


# IEEE CSS publication slugs and the PaperPlaza tenants linked from those pages.
IEEE = {
    "L-CSS": ("ieee-control-systems-letters", "IEEE Control Systems Letters", "cssl"),
    "TAC": ("transactions-automatic-control", "Transactions on Automatic Control", "tac"),
    "TCST": ("transactions-control-systems-technology", "Transactions on Control Systems Technology", "tcst"),
}
ELSEVIER = {
    "Automatica": ("automatica", "Automatica"),
    "CEP": ("control-engineering-practice", "Control Engineering Practice"),
    "SCL": ("systems-and-control-letters", "Systems & Control Letters"),
    "NAHS": ("nonlinear-analysis-hybrid-systems", "Nonlinear Analysis: Hybrid Systems"),
    "ARC": ("annual-reviews-in-control", "Annual Reviews in Control"),
}
LATEX = "https://www.elsevier.com/researcher/author/policies-and-guidelines/latex-instructions"
WILEY = "https://onlinelibrary.wiley.com/journal/10991239"
# Wiley's own ForAuthors page gives RNC as its Research Exchange group code.
WILEY_GUIDE = "https://onlinelibrary.wiley.com/journal/10.1002/%28ISSN%291099-1239/homepage/ForAuthors.html"
WILEY_LATEX = "https://authors.wiley.com/author-resources/Journal-Authors/Prepare/latex-template.html"
NEU = "https://www.neu.edu.cn/kxyj/xsqk.htm"
CE_SITE = "http://www.kzgc.com.cn/CN/1671-7848/home.shtml"
WILEY_TITLE = "International Journal of Robust and Nonlinear Control"
CHINESE = {
    "CTA": ("https://jcta.alljournals.cn/cta_cn/ch/index.aspx", "控制理论与应用"),
    "CE": ("https://kzygc.cbpt.cnki.net/WKD/WebPublication/index.aspx?mid=kzyg", "控制工程"),
}


def _text(page):
    return " ".join(page.stripped_strings) if page is not None else ""


def _identity(page, name):
    if page is None:
        return False
    title = " ".join(_text(t) for t in page.select("title, h1"))
    return bool(re.search(r"(?<![a-z])" + re.escape(name) + r"(?![a-z])", title, re.I))


def _anchors(page, base):
    if page is None:
        return
    for anchor in page.select("a[href]"):
        try:
            url = urljoin(base, anchor["href"].strip())
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.scheme == "https" and not parts.fragment and not re.search(r"[\s\\]", url):
            yield _text(anchor), url


def _ieee(code, get):
    slug, name, tenant = IEEE[code]
    home = "https://ieeecss.org/publication/" + slug
    page = get(home)
    if not _identity(page, name):
        return {}
    links = {}
    anchors = list(_anchors(page, home))
    for _, url in anchors:
        if url not in (home + "/author-info", home + "/author-information"):
            continue
        guide = get(url)
        if _identity(guide, "Author Information") and name.lower() in _text(guide).lower():
            links["格式指南"] = url
            anchors.extend(_anchors(guide, url))
            break
    portal = "https://css.paperplaza.net/journals/" + tenant
    for _, url in anchors:
        if url not in (portal, portal + "/", portal + "/scripts/login.pl"):
            continue
        if name.lower() in _text(get(url)).lower():
            links["投稿入口"] = url
            break
    return links


def _elsevier(code, current, get):
    slug, name = ELSEVIER[code]
    home = "https://www.sciencedirect.com/journal/" + slug
    guide_url = home + "/publish/guide-for-authors"
    links = {}
    candidates = []
    for url in (home, guide_url):
        page = get(url)
        if not _identity(page, name):
            continue
        if url == guide_url and _identity(page, "Guide for authors"):
            links["作者指南"] = url
        for label, target in _anchors(page, url):
            if re.search(r"submit|submission|editorialmanager", label, re.I):
                candidates.append(target)
    # Independently verify the login banner. Editorial Manager /aric/ is
    # Antimicrobial Resistance & Infection Control, not Annual Reviews in Control.
    candidates.extend(u for label, u in current.get("links", []) if label == "投稿入口")
    for target in dict.fromkeys(candidates):
        if not re.fullmatch(r"https://www\.editorialmanager\.com/[a-zA-Z0-9_-]+/(?:default\.aspx)?", target):
            continue
        portal = get(target)
        if not _identity(portal, "Editorial Manager"):
            continue
        banner = _text(portal.select_one("#journalName")).strip().casefold()
        if banner == name.casefold() and "submit a manuscript" in _text(portal).casefold():
            links["投稿入口"] = target
            break
    # Publisher-wide template guidance is independent of journal availability.
    if _identity(get(LATEX), "LaTeX instructions for authors"):
        links["LaTeX 指南"] = LATEX
    return links


def _wiley(get):
    links = {}
    template = get(WILEY_LATEX)
    if _identity(template, "LaTeX Authoring") and "wiley" in _text(template.title).lower():
        links["LaTeX 指南"] = WILEY_LATEX
    guides = [WILEY_GUIDE]
    page = get(WILEY)
    if _identity(page, WILEY_TITLE):
        for _, url in _anchors(page, WILEY):
            if re.fullmatch(r"https://onlinelibrary\.wiley\.com/page/journal/10991239/homepage/(?:guide|ForAuthors)\.html?", url):
                guides.insert(0, url)
    for url in guides:
        page = get(url)
        if not _identity(page, WILEY_TITLE):
            continue
        links["作者指南"] = url
        for _, target in _anchors(page, url):
            if target == "https://authors.wiley.com/journal/RNC" and _identity(get(target), "Wiley Authors"):
                links["投稿入口"] = target
                break
        break
    return links


def _neu_guide(get):
    # The editor's site has no working TLS. Publish only the public guide,
    # never author logins or downloadable files over HTTP.
    university = get(NEU)
    if not _identity(university, "东北大学") or not any(
            _text(a) == "控制工程" for a in university.find_all("a", href=CE_SITE)):
        return {}
    page = get(CE_SITE)
    if not _identity(page, "控制工程"):
        return {}
    for a in page.select("a[href]"):
        url = urljoin(CE_SITE, a["href"])
        if _text(a) == "投稿须知" and re.fullmatch(r"http://www\.kzgc\.com\.cn/CN/column/column\d+\.shtml", url):
            guide = get(url)
            if _identity(guide, "控制工程") and "论文模板" in _text(guide) and "投稿须知" in _text(guide.title):
                return {"格式与模板": url}
    return {}


def _chinese(code, get):
    home, name = CHINESE[code]
    page = get(home)
    if not _identity(page, name):
        return {}
    links = {}
    prefix = home.rsplit("/", 1)[0] + "/"
    for label, url in _anchors(page, home):
        if not url.startswith(prefix) or url == home:
            continue
        path = url[len(prefix):]
        if code == "CTA":
            if path == "author/login.aspx":
                role = "投稿入口"
            elif re.fullmatch(r"first_menu\.aspx\?parent_id=\d+", path):
                role = {"征稿简则": "格式指南", "下载区": "模板下载"}.get(label)
            else:
                continue
        else:
            if not re.fullmatch(r"[A-Za-z]+\.aspx\?mid=kzyg(?:&[A-Za-z]+=\d+)*", path):
                continue
            role = {"作者投稿": "投稿信息", "投稿须知": "格式指南", "投稿指南": "格式指南"}.get(label)
        if not role or role in links:
            continue
        target = get(url)
        if not _identity(target, name):
            continue
        if role == "模板下载" and not re.search(r"template|模板", _text(target), re.I):
            continue
        links[role] = url
    return links


def collect(code, current, get):
    """Return only independently verified fields. The caller merges by label."""
    if code in IEEE:
        links = _ieee(code, get)
    elif code in ELSEVIER:
        links = _elsevier(code, current, get)
    elif code == "IJRNC":
        links = _wiley(get)
    elif code in CHINESE:
        links = _chinese(code, get)
        if code == 'CE' and '格式指南' not in links:
            links.update(_neu_guide(get))
    else:
        links = {}
    if not links:
        return {"note": "未确认期刊身份或资源链接，保留原记录"}
    return {"links": list(links.items()), "note": "已核对" + "、".join(links) + "，其他字段保留"}
