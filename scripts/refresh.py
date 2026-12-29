"""Refresh the four explicitly supported submission tracks and audit directory links."""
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

INDEX = Path(__file__).resolve().parents[1] / "docs/index.html"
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
    soup = BeautifulSoup(page, "html.parser")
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
    if len(matches) != 1:
        raise ValueError("未找到唯一的初稿征稿项")
    fields = matches[0].select(field) if field else [matches[0].select_one(heading).parent]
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


def render(page, code, year, deadline, today):
    track = TRACKS[code][-1]
    # Do not announce closure while it may still be deadline day in another zone.
    state = "已截止" if today > deadline + timedelta(days=1) else "截止"
    value = f'{year} 届{track}{state} <time datetime="{deadline}">{deadline}</time>'
    pattern = rf'(<span data-deadline="{code}" data-year="{year}">).*?(</span>)'
    page, count = re.subn(pattern, lambda m: m[1] + value + m[2], page)
    if count != 1:
        raise ValueError(f"请检查 {code} 的日期标记")
    return page


def fetch(url, full=False):
    request = Request(quote(url, safe=":/?&=+%#"), headers={
        "User-Agent": "PubPaper/1.0 (+https://github.com/QianYuan1437/PubPaper)"
    })
    try:
        with urlopen(request, timeout=12) as response:
            if response.status != 200:
                return f"HTTP {response.status}", None
            if full and (urlsplit(response.url).netloc != urlsplit(url).netloc
                         or urlsplit(response.url).scheme != "https"):
                return "官网跳转到其他来源", None
            data = response.read(2_000_000 if full else 8192)
            if not data or re.search(b"captcha|just a moment\\.\\.\\.|access denied", data[:4096], re.I):
                return "空页面或需要浏览器验证", None
            return "OK", data.decode("utf-8", "replace") if full else None
    except HTTPError as exc:
        return f"HTTP {exc.code}", None
    except (OSError, HTTPException, ValueError) as exc:
        return type(exc).__name__, None


def update(page, today, get=fetch):
    soup = BeautifulSoup(page, "html.parser")
    urls = sorted({a["href"] for a in soup.select('a[href^="https://"], a[href^="http://"]')})
    sources = {}
    for code in TRACKS:
        marker = soup.select_one(f'article[data-code="{code}"] .timing [data-deadline="{code}"]')
        if not marker:
            raise ValueError(f"缺少 {code} 的日期标记")
        url = marker.find_parent("article").select_one(".resources a")["href"]
        year = int(marker["data-year"])
        if not url.startswith("https://") or not re.search(rf"(?:20)?{year % 100:02d}\.", urlsplit(url).hostname):
            raise ValueError(f"请核对 {code} 的官网与届次")
        sources[url] = code, year

    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = dict(zip(urls, pool.map(lambda url: get(url, url in sources), urls)))
    report = [f"## PubPaper · {today}", "", "### 会议初稿截止日", ""]
    successful = 0
    for url, (code, year) in sources.items():
        status, body = responses[url]
        try:
            if not body:
                raise ValueError(status)
            deadline = extract(code, year, body)
        except ValueError as exc:
            print(f"::warning::{code} 保留原信息，{exc}")
            report.append(f"- [{code}]({url}) 保留原信息，{exc}")
            continue
        page = render(page, code, year, deadline, today)
        report.append(f"- [{code}]({url}) {year} 届，{deadline}")
        successful += 1

    issues = [(url, status) for url, (status, _) in responses.items() if status != "OK"]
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
        raise SystemExit("所有日期源均不可用，保留线上版本")
    if page != original:
        INDEX.write_text(page, encoding="utf-8", newline="\n")
