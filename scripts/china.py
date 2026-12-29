"""Small, source-specific readers for mainland control conferences."""
from datetime import date, datetime
import re
from urllib.parse import urljoin, urlsplit

TCCT = "https://tcct.amss.ac.cn/"
TCPC = "http://www.cn-tcpc.org/home/category/中国过程控制会议/过程控制会议/"
CMS = "https://cms.amss.ac.cn/"
HOMES = {"CAC": "https://cac.org.cn/", "CCDC": "http://www.ccdc.neu.edu.cn/"}
CN_DUE = re.compile(
    r"(?:提交论文初稿|论文初稿提交|论文投稿|全文投稿|初稿提交|提交初稿|征稿|投稿)"
    r"截止(?:日期|时间)?[：:]?(?:延[期长]至)?(20\d\d)[年./-](\d{1,2})[月./-](\d{1,2})日?"
)


def _text(tag):
    return " ".join(tag.stripped_strings) if tag else ""


def _links(page, base):
    if page:
        for tag in page.select("a[href]"):
            href = tag["href"].strip()
            if href and not re.search(r"[\s\\]", href):
                try:
                    yield _text(tag), urljoin(base, href)
                except ValueError:
                    continue


def _visible(tag):
    return " ".join(
        str(node).strip() for node in tag.strings
        if not node.find_parent(["del", "strike", "s", "template", "script", "style"])
        and not node.find_parent(style=re.compile(r"line-through|display\s*:\s*none", re.I))
    )


def _dates(page):
    """Only whole, unambiguous deadline fields, never news publication dates."""
    for tag in page.select("tr, li, p, dt, div"):
        if len(_text(tag)) > 100:
            continue
        match = CN_DUE.fullmatch(re.sub(r"\s+", "", _visible(tag)))
        if match:
            try:
                yield date(*map(int, match.groups()))
            except ValueError:
                continue


def _ccdc_due(page):
    for cell in page.select("td, th"):
        if _text(cell).casefold() != "deadline for full paper submission":
            continue
        value = cell.find_next_sibling("td")
        if not value:
            continue
        # The same row also has a separate date for notifications.
        text = _visible(value)
        for fmt in ("%d %B %Y", "%d %b %Y", "%B %d, %Y"):
            try:
                yield datetime.strptime(" ".join(text.split()), fmt).date()
                break
            except ValueError:
                continue


def _directory(code, current, get):
    """A new annual domain requires an explicit listing on the society website."""
    if code in HOMES:
        home = HOMES[code]
        return home, get(home)
    root = TCCT if code == "CCC" else TCPC
    candidates = []
    for label, url in [("", current["home"]), *_links(get(root), root)]:
        if code == "CCC":
            match = re.fullmatch(r"https://(?:www\.)?ccc(20\d\d)\.(?:meeting666\.com|cn|org)/?", url, re.I)
        else:
            match = re.fullmatch(r"https?://(20\d\d)\.cn-tcpc\.org/home/?", url)
        if not match or int(match[1]) < current["year"]:
            continue
        if url != current["home"] and not re.search(rf"{code}\s*{match[1]}(?!\d)", label, re.I):
            continue
        candidates.append((int(match[1]), url))
    for _, url in sorted(set(candidates), reverse=True):
        page = get(url)
        if code == "CPCC" and not page and url.startswith("https://"):
            # Some editions only have a working public HTTP archive.
            url = url.replace("https://", "http://", 1)
            page = get(url)
        if page:
            return url, page
    return None, None


def _identity(code, page, home):
    title = re.sub(r"\s+", "", _text(page.title))
    if code == "CAC":
        m = re.search(r"(20\d\d)年?中国自动化大会", title)
    elif code == "CCDC":
        m = re.fullmatch(r"CCDC(20\d\d)", title, re.I)
        if not re.search(r"Chinese Control and Decision Conference|中国控制与决策会议", _text(page), re.I):
            return None
    elif code == "CPCC":
        if "中国过程控制会议" not in title:
            return None
        m = re.search(r"CPCC\s*(20\d\d)(?!\d)", _text(page))
        if m and not urlsplit(home).hostname.startswith(m[1] + "."):
            return None
    else:
        m = re.search(r"中国控制会议[（(]?CCC(20\d\d)", title, re.I)
        if m and "ccc" + m[1] + "." not in urlsplit(home).hostname:
            return None
    return int(m[1]) if m else None


def _ccc_schedule(page, home, year, get, links):
    """Read literal schedule fields in the conference's public Nuxt data, never execute JS."""
    read = getattr(get, "text", None)
    if not read:
        return
    # Last preload is normally the small bilingual meeting data module.
    for tag in reversed(page.select('link[rel="modulepreload"][href]')[:10]):
        if not re.fullmatch(r"/_nuxt/[a-zA-Z0-9_-]+\.js", tag["href"]):
            continue
        body = read(urljoin(home, tag["href"]))
        if not isinstance(body, str) or not re.search(rf"shortName:\s*[`'\"]CCC{year}[`'\"]", body):
            continue
        if "中国控制会议" not in body or "重要日期" not in body:
            continue
        if re.search(r"submissionUrl:\s*[`'\"]https://cms\.amss\.ac\.cn/?[`'\"]", body):
            links.append(("投稿系统", CMS))
        if re.search(r"投稿须知[`'\"],\s*to:\s*[`'\"]/submission/guidelines[`'\"]", body):
            links.append(("投稿须知", urljoin(home, "/submission/guidelines")))
        for raw in re.findall(r"label:\s*[`'\"]提交论文初稿截止日期[`'\"],\s*date:\s*[`'\"]([^'\"`]+)[`'\"]", body):
            try:
                yield datetime.strptime(raw, "%Y年%m月%d日").date()
            except ValueError:
                pass
        # The English schedule in the same data file must agree when present.
        for raw in re.findall(r"label:\s*[`'\"]Paper Submission Deadline[`'\"],\s*date:\s*[`'\"]([^'\"`]+)[`'\"]", body):
            for fmt in ("%b %d, %Y", "%B %d, %Y"):
                try:
                    yield datetime.strptime(raw, fmt).date()
                    break
                except ValueError:
                    continue
        return


def _resources(code, home, page, year, get, links):
    host = urlsplit(home).netloc
    for label, url in _links(page, home):
        parts = urlsplit(url)
        if code == "CAC" and label == "论文投稿" and parts.netloc == host and parts.scheme == "https":
            if not re.fullmatch(r"/article/type/\d+-\d+\.html", parts.path):
                continue
            guide = get(url)
            if not guide or _identity(code, guide, url) != year:
                continue
            links.append(("投稿与模板" if "模板下载" in _text(guide) else "论文投稿", url))
            for _, dest in _links(guide, url):
                if re.fullmatch(r"https://review\.cacpaper\.com/\d+/login/?", dest):
                    links.append(("投稿系统", dest))
            yield from _dates(guide)
            return
        if code == "CPCC" and parts.netloc == host and label in ("论文模板", "论文模版"):
            if parts.scheme in ("https", "http") and parts.path.startswith("/home/category/"):
                dest = urljoin(home, parts.path)
                guide = get(dest)
                if (guide and "中国过程控制会议" in _text(guide)
                        and re.search(rf"CPCC\s*{year}(?!\d)", _text(guide))):
                    links.append(("论文模板", dest))
        if code == "CPCC" and label == "投稿系统" and url.rstrip("/") == CMS.rstrip("/"):
            links.append(("投稿系统", CMS))
        if code == "CCDC" and label == "First Submission" and parts.netloc == host:
            if parts.path != "/firstSubmit/list.htm":
                continue
            guide = get(urljoin(home, parts.path))
            if not guide or re.sub(r"\s+", "", _text(guide.title)) != f"CCDC{year}":
                continue
            links.append(("初稿指南", urljoin(home, parts.path)))
            for _, dest in _links(guide, url):
                if re.fullmatch(r"https?://cms\.amss\.ac\.cn/?", dest):
                    links.append(("投稿系统", CMS))
            return


def collect(code, current, get):
    if code not in ("CCC", "CAC", "CPCC", "CCDC"):
        return {}
    home, page = _directory(code, current, get)
    year = _identity(code, page, home) if page else None
    if not year or year < current["year"]:
        return {"note": "未确认当届官网，保留原资料"}
    links = []
    dates = set(_dates(page))
    if code == "CCC":
        links.append(("专委会", TCCT))
        dates.update(_ccc_schedule(page, home, year, get, links))
        templates = get(CMS + "resources.php")
        if templates and "Templates for Chinese Control Conference" in _text(templates):
            links.append(("论文模板", CMS + "resources.php"))
    else:
        dates.update(_resources(code, home, page, year, get, links))
        if code == "CCDC":
            dates.update(_ccdc_due(page))
    result = {"year": year, "home": home, "links": list(dict.fromkeys(links))}
    if len(dates) == 1 and next(iter(dates)).year in (year - 1, year):
        result["deadline"] = dates.pop()
        result["note"] = "官网初稿日程" if code != "CCDC" else "官网全文投稿日程"
    else:
        result["note"] = "当届官网已确认，未找到唯一可核实的初稿日期"
    return result
