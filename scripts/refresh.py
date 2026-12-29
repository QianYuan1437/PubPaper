"""Refresh all supported venues and audit directory links."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from html import escape
from http.client import HTTPException
import os
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

from scripts import annual, china, congress, journals

INDEX = Path(__file__).resolve().parents[1] / "docs/index.html"
TRACKS = {code: track[-1] for code, track in annual.TRACKS.items()}
TRACKS.update(CCC="初稿", CCDC="全文", CPCC="初稿", CAC="初稿", ASCC="初稿", IFAC="初稿")


def fetch(url, full=False):
    request = Request(quote(url, safe=":/?&=+%#"), headers={
        "User-Agent": "PubPaper/1.0 (+https://github.com/QianYuan1437/PubPaper)"
    })
    try:
        with urlopen(request, timeout=12) as response:
            if response.status != 200:
                return f"HTTP {response.status}", None
            source = urlsplit(url).hostname.removeprefix("www.")
            target = urlsplit(response.url).hostname.removeprefix("www.")
            if (source, target) == ("ifac.papercept.net", "ifac-sms.org") and not full:
                source = target
            if target != source or (url.startswith("https:") and urlsplit(response.url).scheme != "https"):
                return "官网跳转到其他来源", None
            if "showvalidatecode" in response.url.lower():
                return "需要浏览器验证", None
            mime = response.headers.get_content_type()
            if not full:
                return "OK", None
            if mime not in ("text/html", "application/xhtml+xml") and not (
                    url.endswith(".js") and mime in ("application/javascript", "text/javascript")):
                return "非网页资料", None
            data = response.read(3_000_001)
            if len(data) > 3_000_000:
                return "页面超出采集上限", None
            if not data or re.search(b"<title[^>]*>[^<]*(captcha|just a moment|access denied)", data[:8192], re.I):
                return "空页面或需要浏览器验证", None
            encoding = response.headers.get_content_charset()
            if not encoding:
                charset = re.search(rb'charset=["\x27]?([\w-]+)', data[:2048], re.I)
                encoding = charset[1].decode() if charset else "utf-8"
            return "OK", data.decode(encoding, "replace")
    except HTTPError as exc:
        return f"HTTP {exc.code}", None
    except (OSError, HTTPException, ValueError, LookupError) as exc:
        return type(exc).__name__, None


class Sources:
    def __init__(self, request):
        self.request = request
        self.responses = {}
        self.pages = {}

    def preload(self, urls, full=True):
        todo = sorted(set(urls) - self.responses.keys())
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.responses.update(zip(todo, pool.map(lambda u: self.request(u, full), todo)))

    def text(self, url):
        if url not in self.responses:
            self.responses[url] = self.request(url, True)
        return self.responses[url][1]

    def __call__(self, url):
        if url not in self.pages:
            text = self.text(url)
            self.pages[url] = BeautifulSoup(text, "html.parser") if text else None
        return self.pages[url]


def read_card(card, today):
    anchors = card.select(".resources a[href]")
    marker = card.select_one("[data-deadline]")
    code = card["data-code"]
    if code in TRACKS and (not marker or marker["data-deadline"] != code):
        raise ValueError(f"缺少 {code} 届次标记")
    saved = marker and marker.find("time")
    return {"year": int(marker["data-year"]) if marker else 0,
            "home": anchors[0]["href"], "links": [(a.get_text(strip=True), a["href"]) for a in anchors[1:]],
            "deadline": date.fromisoformat(saved["datetime"]) if saved else None, "today": today}


def trusted(url):
    parts = urlsplit(url)
    if not parts.hostname or parts.username or re.search(r"[\s\\<>]", url):
        return False
    if parts.scheme == "https":
        return True
    if re.fullmatch(r"http://www\.kzgc\.com\.cn/CN/column/column\d+\.shtml", url):
        return True
    return parts.scheme == "http" and bool(re.fullmatch(
        r"(?:www\.ccdc\.neu\.edu\.cn|(?:www|20\d\d)\.cn-tcpc\.org)", parts.netloc))


def merge(code, old, new, sources):
    year = new.get("year", old["year"])
    changed = year != old["year"]
    if changed and (not old["year"] or year < old["year"] or year > old["today"].year + 5 or not new.get("home")):
        raise ValueError("届次异常或缺少主办方页面")
    home = new.get("home", old["home"])
    if (changed or home != old["home"]) and (not trusted(home) or not sources(home)):
        raise ValueError("新官网未通过验证")
    deadline = new.get("deadline")
    if deadline and deadline.year not in (year - 1, year):
        raise ValueError("初稿日期与届次不符")
    if not changed and not deadline:
        deadline = old["deadline"]
    # A new edition invalidates all old resources, including dated templates.
    links = dict([] if changed else old["links"])
    accepted, skipped = [], []
    for label, url in new.get("links", []):
        if not trusted(url) or ("投稿" in label and not url.startswith("https://")):
            skipped.append(label)
            continue
        if links.get(label) != url and url != home:
            if url not in sources.responses:
                sources.responses[url] = sources.request(url, False)
            if sources.responses[url][0] != "OK":
                skipped.append(label)
                continue
            links = {k: v for k, v in links.items() if v != url}
            links[label] = url
        accepted.append(label)
    if changed and not deadline and not accepted and code not in ("ASCC", "IFAC"):
        raise ValueError("新届资料不足，暂不替换")
    return dict(year=year, home=home, deadline=deadline, links=list(links.items())), accepted, skipped


def resource_markup(card, info):
    first = card.select_one(".resources a")
    name = first["aria-label"].split(" 官网")[0].split(" 主办方公告")[0]
    home_label = "主办方公告" if info["home"] == congress.ACA or congress.CONGRESS.fullmatch(info["home"]) else "官网"
    rows = []
    for label, url in [(home_label, info["home"]), *info["links"]]:
        title = ' title="公开资料页，使用 HTTP 连接"' if url.startswith("http:") else ""
        aria = label if label.startswith(name + " ") else f"{name} {label}"
        rows.append(f'              <a target="_blank" rel="noopener"{title} href="{escape(url)}" '
                    f'aria-label="{escape(aria)}（新标签页）">{escape(label)}'
                    '<svg aria-hidden="true"><use href="#external"/></svg></a>')
    return "\n".join(rows)


def render(block, card, old, info):
    code = card["data-code"]
    if old["links"] != info["links"] or old["home"] != info["home"]:
        markup = resource_markup(card, info)
        block = re.sub(r'(<div class="resources">).*?(</div>)',
                       lambda m: m[1] + "\n" + markup + "\n            " + m[2], block, flags=re.S)
    year, deadline = info["year"], info["deadline"]
    if not year or (year == old["year"] and not deadline):
        return block
    if deadline:
        state = "已截止" if old["today"] > deadline + timedelta(days=1) else "截止"
        timing = f'{year} 届{TRACKS[code]}{state} <time datetime="{deadline}">{deadline}</time>'
    else:
        timing = f"{year} 届初稿日期待核实。"
    status, badge = ("rolling", "按届征稿") if deadline else ("waiting", "征稿待核实")
    block = re.sub(r'data-status="[^"]+"', f'data-status="{status}"', block)
    return re.sub(r'<p class="timing">.*?</p>',
                  f'<p class="timing"><span class="status">{badge}</span>'
                  f'<span data-deadline="{code}" data-year="{year}">{timing}</span></p>', block)


def update(page, today, get=fetch):
    soup = BeautifulSoup(page, "html.parser")
    cards = {c["data-code"]: c for c in soup.select("article.venue-card")}
    if len(cards) != len(soup.select(".venue-card")) or not TRACKS.keys() <= cards.keys():
        raise ValueError("目录缺少会议或条目标识重复")
    sources = Sources(get)
    sources.preload(c.select_one(".resources a")["href"] for c in cards.values())
    report = [f"## PubPaper · {today}", "", "### 本次核对的字段", ""]
    successful = 0

    def refresh(match):
        nonlocal successful
        block = match[0]
        code = match[1]
        card = cards[code]
        old = read_card(card, today)
        if code in annual.TRACKS:
            reader = annual
        elif code in ("CCC", "CCDC", "CAC", "CPCC"):
            reader = china
        elif code in ("IFAC", "ASCC"):
            reader = congress
        else:
            reader = journals
        try:
            new = reader.collect(code, old, sources)
            info, accepted, skipped = merge(code, old, new, sources)
        except (ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
            print(f"::warning::{code} {type(exc).__name__}")
            report.append(f"- {code} · 资料格式异常，保留原信息")
            return block
        year = info["year"]
        labels = []
        if new.get("home"):
            labels.append(f"{year} 届" if year else "官网")
        if new.get("deadline"):
            labels.append(f'{TRACKS[code]}截止 {info["deadline"]}')
        labels.extend(accepted)
        successful += bool(labels)
        note = new.get("note", "") if year or not labels else "其他字段保留"
        if skipped:
            note += " 待复核 " + "、".join(skipped)
        report.append(f'- [{code}]({info["home"]}) · {"、".join(labels)} {note}')
        return render(block, card, old, info) if labels else block

    page, total = re.subn(r'<article class="venue-card" data-code="([^"]+)".*?</article>', refresh, page, flags=re.S)
    if total != len(cards):
        raise ValueError("目录结构改变，请核对卡片")
    urls = {a["href"] for a in BeautifulSoup(page, "html.parser").select('a[href^="https://"], a[href^="http://"]')}
    sources.preload(urls, full=False)
    issues = [(url, sources.responses[url][0]) for url in sorted(urls) if sources.responses[url][0] != "OK"]
    report.extend(["", f"### 外链检查 · {len(urls)} 个地址，{len(issues)} 个待复核", "",
                   "访问受限或超时不代表链接失效。以下地址未自动修改。", ""])
    report.extend(f"- {status} · {escape(url)}" for url, status in issues)
    return page, "\n".join(report), successful


if __name__ == "__main__":
    today = datetime.now(timezone(timedelta(hours=8))).date()
    original = INDEX.read_text(encoding="utf-8")
    page, report, successful = update(original, today)
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text(report + "\n", encoding="utf-8")
    if not successful:
        raise SystemExit("所有采集源均不可用，保留线上版本")
    if page != original:
        INDEX.write_text(page, encoding="utf-8", newline="\n")
