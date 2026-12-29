"""Annual conference directories and official calls for papers."""
from datetime import datetime, timedelta
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

# Match a single event inside one official schedule item, never a nearby date.
# code: (container, label selector, exact label, date selector, track)
TRACKS = {
    "CDC": ("article.event--card", "h3", "Initial Submissions (CDC only)", None, "单投初稿"),
    "CCTA": (".d-timeline li", "label .font-bold", "Full Paper Submission Date", ".d-timeline-start", "全文"),
    "ACC": (".single-schedule", "h3", "ACC Manuscript Submission", ".date", "初稿"),
    "ECC": (".dated-item .elementor-heading-title", None, "Papers submission deadline", ".keytext", "论文"),
}
DATE = re.compile(r"\b[A-Za-z]{3,9} \d{1,2}, 20\d\d\b")


def extract(code, year, page):
    root, heading, label, field, _ = TRACKS[code]
    soup = BeautifulSoup(str(page), "html.parser")
    for removed in soup.select("del, s, strike, template"):
        removed.decompose()
    matches = []
    for item in soup.select(root):
        tag = item.select_one(heading) if heading else item
        if not tag:
            continue
        text = tag.get_text(" ", strip=True) if heading else " ".join(tag.find_all(string=True, recursive=False))
        if " ".join(text.split()).casefold() == label.casefold():
            matches.append(item)
    if not matches:
        # A redesign may move the same track to a schedule table. Require
        # an exact label and a single date in that row, not the page text.
        labels = {label.casefold(), "full paper submission deadline", "regular paper submission deadline"}
        for row in soup.select("tr"):
            cells = row.find_all(["td", "th"], recursive=False)
            if any(" ".join(cell.stripped_strings).casefold().rstrip(":") in labels for cell in cells):
                matches.append(row)
        if matches:
            field, heading = None, None
    if not matches:
        raise ValueError("未找到初稿征稿项")
    if len(matches) > 1:
        raise ValueError("初稿征稿项不唯一")
    if field:
        fields = matches[0].select(field)
    elif heading:
        fields = [matches[0].select_one(heading).parent]
    else:
        fields = matches
    if len(fields) != 1:
        raise ValueError("日期字段缺失或不唯一")
    dates = DATE.findall(" ".join(fields[0].get_text(" ", strip=True).split()))
    if len(dates) != 1:
        raise ValueError("日期缺失或不唯一")
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            result = datetime.strptime(dates[0], fmt).date()
        except ValueError:
            continue
        if result.year in (year - 1, year):
            return result
    raise ValueError("日期无效或与会议届次不符")


PLAZA = "https://css.paperplaza.net/conferences/scripts/start.pl"
DIRECTORIES = {
    "CDC": PLAZA, "CCTA": PLAZA,
    "ACC": "https://a2c2.org/events/future-events",
    "ECC": "https://euca-ecc.org/ecc/",
}
DOMAINS = {"ACC": "a2c2.org", "CDC": "ieeecss.org", "CCTA": "ieeecss.org", "ECC": "euca-ecc.org"}


def discover(code, year, get):
    """Take only year-specific hosts actually linked by the organizer."""
    directory = DIRECTORIES[code]
    listing = get(directory)
    if not listing:
        return None
    if code == "ACC":
        page = listing.find("a", href=re.compile(rf"^(?:https://a2c2.org)?/event/conference/{year}-american-control-conference/?$"))
        listing = get(urljoin(directory, page["href"])) if page else None
        if not listing:
            return None
    suffix = str(year)[2:] if code == "ECC" else str(year)
    host = f"{code.lower()}{suffix}.{DOMAINS[code]}"
    for a in listing.select("a[href]"):
        if re.fullmatch(rf"https?://{re.escape(host)}/?(?:index\.html)?", a["href"], re.I):
            home = f"https://{host}/"
            doc = get(home)
            if doc and doc.title and re.search(rf"\b{code}[\s-]*(?:20)?{year % 100:02d}\b", doc.title.get_text(), re.I):
                return home
            break
    return None


GUIDES = {
    "征稿通知": r"call[- ]for[- ]papers",
    "格式指南": r"initial (?:paper preparation|author instructions)",
    "作者须知": r"author information|instructions for authors",
    "重要日期": r"important dates",
}


def resources(code, home, doc, get):
    links = {}
    for anchor in doc.select("a[href]"):
        label = " ".join(anchor.stripped_strings)
        url = urljoin(home, anchor["href"])
        if not url.startswith(home) or url == home or "#" in url:
            continue
        for name, pattern in GUIDES.items():
            if re.match(pattern, label, re.I):
                links.setdefault(name, url)
    pages = [doc]
    for name, url in list(links.items()):
        subpage = get(url)
        if subpage:
            pages.append(subpage)
        else:
            del links[name]

    host = "controls.papercept.net" if code == "ECC" else "css.paperplaza.net"
    for page in pages:
        for a in page.select("a[href]"):
            target = urlsplit(a["href"])
            if target.hostname != host or target.scheme not in ("http", "https"):
                continue
            if target.path.rstrip("/") in ("", "/conferences/scripts/start.pl"):
                links["投稿系统"] = f"https://{host}/conferences/scripts/start.pl"
    if "投稿系统" in links:
        support = f"https://{host}/conferences/support/"
        info = get(support + "support.php")
        if info:
            for a in info.select("a[href]"):
                url = urljoin(support, a["href"])
                if url == support + "tex.php" and re.search("latex", a.get_text(), re.I):
                    links["LaTeX 模板"] = url
                if url == support + "word.php" and re.search("word", a.get_text(), re.I):
                    links["Word 模板"] = url
    return links


def details(code, year, home, doc, get):
    links = resources(code, home, doc, get)
    result = {"year": year, "home": home, "links": list(links.items())}
    try:
        result["deadline"] = extract(code, year, doc)
    except ValueError as exc:
        result["note"] = str(exc)
        if str(exc) == "未找到初稿征稿项" and "重要日期" in links:
            try:
                result["deadline"] = extract(code, year, get(links["重要日期"]))
            except ValueError:
                pass
            else:
                del result["note"]
    return result


def collect(code, current, get):
    year, home, today = current["year"], current["home"], current["today"]
    doc = get(home)
    result = details(code, year, home, doc, get) if doc else {"note": "本届官网暂不可读"}
    latest = result.get("deadline", current.get("deadline"))
    if latest and latest + timedelta(days=1) >= today:
        return result
    # When the next committee has published only a placeholder, keep the
    # working submission links alongside a clearly marked preview.
    next_year = max(year + 1, today.year)
    url = discover(code, next_year, get)
    if url:
        next_doc = get(url)
        fresh = details(code, next_year, url, next_doc, get)
        pending = re.search(r"under (?:development|construction)|coming soon",
                            next_doc.get_text(" ", strip=True)[:350], re.I)
        if not pending and (fresh.get("deadline") or (today.year >= year and fresh["links"])):
            return fresh
        result.setdefault("links", []).append((f"{next_year} 届官网", url))
        result["note"] = "下届官网已发现，等待明确的征稿日程"
    return result
