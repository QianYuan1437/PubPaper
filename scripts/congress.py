"""Discover ASCC and IFAC World Congress editions from the associations' calendars."""
from copy import copy
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit

ACA = "https://www.acacontrol.org/conference/ascc-news"
IFAC = "https://ifac-control.org/conferences/"
GUIDE = IFAC + "author-guide/"
CONGRESS = re.compile(r"https://ifac-control\.org/conferences/\d+(?:st|nd|rd|th)-ifac-world-congress(?:-in-[a-z-]+)?/")
NAMES = {"IFAC": "IFAC World Congress", "ASCC": "Asian Control Conference"}
PORTALS = {
    "IFAC": "https://ifac.papercept.net/",
    "ASCC": "https://controls.papercept.net/",
}
LABELS = {
    "征稿通知": {"call for papers", "call for papers (cfp)"},
    "重要日期": {"important dates", "important dates & deadlines", "key dates"},
    "格式指南": {"guide to authors", "author guidelines", "submission guideline", "submission guidelines"},
    "投稿系统": {"paper submission", "submit a manuscript", "submit a paper", "submit paper"},
}
INITIAL = re.compile(
    r"(?:initial submission due|all regular/survey papers, demonstration papers due|"
    r"(?:initial |full |regular )?papers? submission deadline|deadline for (?:regular |full )?paper submission)"
    r"(?: \*new deadline(?: \(firm!\))?)?", re.I
)


def _text(tag):
    return " ".join(tag.get_text(" ", strip=True).split()) if tag else ""


def _anchors(page, base):
    for a in page.select("a[href]"):
        try:
            url = urljoin(base, a["href"].strip())
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.scheme == "https" and not (parts.fragment or parts.query or "\\" in url):
            yield a, url


def _edition(code, minimum, get):
    """Read only upcoming events. Some calendars also list several past editions."""
    index = get(ACA if code == "ASCC" else IFAC)
    if not index:
        return None
    offers = {}
    if code == "ASCC":
        for card in index.select("article.news-card.upcoming"):
            title = _text(card.select_one(".news-title"))
            match = re.search(r"\bAsian Control Conference \(ASCC (20\d\d)\)", title, re.I)
            if match:
                offers[int(match[1])] = ACA, card
    else:
        for a in index.select('[data-group="upcoming"] a.ifac-event-calendar__row-link[href]'):
            match = re.fullmatch(r"(\d+(?:st|nd|rd|th) IFAC World Congress)(?: in [^,]+)?, [^,]*\b(20\d\d)",
                                 a.get("aria-label", ""))
            if not match or not CONGRESS.fullmatch(a["href"]):
                continue
            year = int(match[2])
            if year < minimum:
                continue
            detail = get(a["href"])
            if (detail and match[1] in _text(detail.select_one("h1"))
                    and re.search(rf"\b{year}\b", _text(detail.select_one(".ifac-conf-hero__subtitle")))):
                offers[year] = a["href"], detail
    year = min((y for y in offers if y >= minimum), default=None)
    return (year, *offers[year]) if year else None


def _site(code, year, url):
    # An organizer announcement alone does not imply that the usual domain exists.
    if code == "IFAC" and url == f"https://conferences.ifac-control.org/wc{year}/":
        return True
    return bool(re.fullmatch(rf"https://(?:www\.)?{code.lower()}{year}\.org/", url))


def _identity(code, year, soup):
    if not soup or NAMES[code].casefold() not in _text(soup).casefold():
        return False
    heading = " ".join(_text(t) for t in soup.select("title, h1, h2"))
    short = "IFAC|WC" if code == "IFAC" else "ASCC"
    return bool(re.search(rf"\b(?:{short}|{NAMES[code]})[\s()–-]*{year}\b", heading, re.I))


def _ifac_resources(guide):
    """The IFAC guide applies to all events, even before a specific call is published."""
    if not guide or "Author Guide" not in _text(guide.title) or "IFAC" not in _text(guide):
        return {}
    links = {"格式指南": GUIDE}
    for a in guide.select("p a[href]"):
        name = _text(a)
        url = a["href"]
        if name == "PaperPlaza Conference Manuscript Management System" and url in (
                "http://ifac.papercept.net/", PORTALS["IFAC"]):
            links["IFAC 投稿系统"] = PORTALS["IFAC"]
        elif re.fullmatch(r"https://ifac-control\.org/wp-content/uploads/20\d\d/\d\d/ifacconf_(latex|office)\.zip", url):
            if name == "LaTeX template package" and url.endswith("_latex.zip"):
                links["LaTeX 模板"] = url
            if name == "MS Word paper template" and url.endswith("_office.zip"):
                links["Word 模板"] = url
    return links


def _dates(page, year):
    # Both editions have used crossed-out dates and separate final/journal tracks.
    for item in page.select(".date-item, ul.main-years > li, tr"):
        row = copy(item)  # get() can return cached soup shared by several collectors.
        for old in row.select("s, del, strike, .strike-red, .line-through"):
            old.decompose()
        for label in row.select(":scope > p, :scope > span, :scope > td, :scope > th"):
            if not INITIAL.fullmatch(_text(label)):
                continue
            label.decompose()
            text = re.sub(r"(?<=\d)\s*(?:st|nd|rd|th)\s*,", ",", _text(row), flags=re.I)
            for fmt in ("%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%Y-%m-%d"):
                try:
                    date = datetime.strptime(text, fmt).date()
                except ValueError:
                    continue
                if date.year in (year - 1, year):
                    yield date
                    break
            else:
                yield None
            break


def collect(code, current, get):
    if code not in NAMES:
        return {}
    edition = _edition(code, current["year"], get)
    year, info, announcement = edition or (current["year"], None, None)
    sources = [url for _, url in _anchors(announcement, info)] if announcement else []
    if year == current["year"]:
        sources.append(current["home"])
    links = {}
    if code == "IFAC":
        if info:
            links["会议信息"] = info
        links.update(_ifac_resources(get(GUIDE)))

    home = None
    pages = []
    for url in dict.fromkeys(sources):
        if not _site(code, year, url):
            continue
        site = get(url)
        if _identity(code, year, site):
            home = url
            pages.append(site)
            break
    if not home and not edition:
        return {"note": "未核实届次或官网，保留现有信息"}
    if not home and year == current["year"] and _site(code, year, current["home"]):
        return {"note": "大会官网待复核，保留现有信息"}

    # Follow only named navigation on the verified site, never a past-year archive.
    if home:
        if code == "ASCC" and info:
            links["会议信息"] = info
        for a, url in _anchors(pages[0], home):
            name = _text(a).casefold()
            label = next((key for key, names in LABELS.items() if name in names), None)
            if not label or url == home or label in links:
                continue
            if label == "投稿系统" and url in (PORTALS[code], PORTALS[code] + "conferences/scripts/start.pl"):
                links[label] = url
            elif (url.startswith(home) and re.fullmatch(r"[a-zA-Z0-9_./-]+", url[len(home):])
                  and not re.search(r"20\d\d|\.pdf$", url[len(home):], re.I)):
                page = get(url)
                if page and not re.search(rf"\b20(?!{year % 100:02d})\d\d\b", _text(page.title)):
                    links[label] = url
                    pages.append(page)
    if "投稿系统" in links:
        links.pop("IFAC 投稿系统", None)
    if not home:
        links.pop("会议信息", None)
    result = {"home": home or info, "year": year, "links": list(links.items())}
    dates = {value for page in pages for value in _dates(page, year)}
    if len(dates) == 1 and None not in dates:
        result["deadline"] = dates.pop()
        result["note"] = "已核实大会官网初稿日期"
    elif home:
        result["note"] = "已核实大会官网，未识别唯一初稿日期"
    else:
        result["note"] = "主办方已公布届次，独立官网和初稿日期待核实"
    return result
