"""New announcements to read: headlines from outlets that offer an open feed, matched to startups on record.

A headline is a lead, never a source. This writes only data/queue/news.csv, which no build reads. A round enters the record when
someone has opened the article, written the row in data/curated/rounds and a second reader has checked it (ops/briefs/weekly_news.md).
Only the title, address and date are kept.
"""
from __future__ import annotations

import csv
import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

from . import config
from .fetch import Fetcher, utc_today

QUEUE = config.DATA / "queue" / "news.csv"
COLS = ["found_on", "published", "outlet", "title", "url", "startups", "status"]      # status: new, read (in the record), passed (not one of ours)
FEEDS = [       # outlet, address, whether it writes only about Texas
    ("Houston InnovationMap", "https://houston.innovationmap.com/feeds/feed.rss", True),
    ("EnergyCapital Houston", "https://energycapitalhtx.com/feeds/feed.rss", True),
    ("Silicon Hills News", "https://siliconhillsnews.com/feed/", True),
    ("Dallas Innovates", "https://dallasinnovates.com/feed/", True),
    ("Dallas Venture Deals", "https://dallasventuredeals.beehiiv.com/sitemap.xml", True),
    ("TechCrunch", "https://techcrunch.com/category/venture/feed/", False),
    ("PR Newswire", "https://www.prnewswire.com/rss/financial-services-latest-news/venture-capital-list.rss", False),
]
DEAL = re.compile(r"\b(rais(?:es|ed|ing)|secur(?:es|ed)|clos(?:es|ed)|lands?|landed|funding|funded|pre-?seed|seed|series [a-h]\b|"
                  r"venture deals|acqui(?:res?|red|sition)|merg(?:es|ed|er)|ipo|goes public|shuts? down|bankruptcy|relocat\w+|new fund|\$\d[\d.,]*\s?(?:m|b|k|million|billion)\b)", re.I)
TEXAS = re.compile(r"\b(texas|texan|austin|dallas|houston|san antonio|fort worth|plano|frisco|irving|round rock|college station|the woodlands|el paso|lubbock|waco)\b", re.I)
KEEP_DAYS = 120         # an unread lead older than this leaves the list


def items(body: str) -> list[dict]:
    """Title, address and day of each entry of an RSS feed or a sitemap."""
    out = []
    for x in ET.fromstring(body.encode()).iter():
        tag = x.tag.rsplit("}", 1)[-1]
        if tag not in ("item", "url"):
            continue
        g = {c.tag.rsplit("}", 1)[-1]: (c.text or "").strip() for c in x}
        url = g.get("link") or g.get("loc") or ""
        when = g.get("pubDate") or g.get("lastmod") or ""
        try:
            day = parsedate_to_datetime(when).date() if "," in when else date.fromisoformat(when[:10])
        except ValueError:
            continue
        title = html.unescape(g.get("title") or url.rstrip("/").rsplit("/", 1)[-1].replace("-", " "))
        if url.startswith("https://"):
            out.append({"title": re.sub(r"\s+", " ", title).strip(), "url": url.split("?")[0], "published": day.isoformat(), "text": re.sub(r"<[^>]+>", " ", g.get("description", ""))[:1500]})
    return out


def tracked_names() -> list[tuple[str, re.Pattern]]:
    co = json.loads((config.SITE_DATA / "core.json").read_text())["companies"]
    i, n = co["cols"].index("id"), co["cols"].index("name")
    return [(r[i], re.compile(rf"(?<!\w){re.escape(r[n])}(?!\w)")) for r in co["rows"] if len(r[n]) > 3]


def pick(rows: list[dict], texas: bool, names: list[tuple[str, re.Pattern]]) -> list[dict]:
    """The entries that may tell of a deal by a Texas startup. A national outlet must name Texas or one of its cities."""
    out = []
    for r in rows:
        if DEAL.search(r["title"]) and (texas or TEXAS.search(r["title"] + " " + r["text"])):
            out.append({**r, "startups": " ".join(k for k, p in names if p.search(r["title"]))[:200]})
    return out


def used() -> set[str]:
    """Addresses that already back a row of the record."""
    out = set()
    for p in config.CURATED.rglob("*.csv"):
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("source_url"):
                    out.add(r["source_url"].split("?")[0].rstrip("/"))
    return out


def merge(held: list[dict], found: list[dict], seen: set[str], today: str) -> list[dict]:
    """New leads after the held ones. What a reader marked stays, so nothing is offered twice."""
    floor = (date.fromisoformat(today) - timedelta(days=KEEP_DAYS)).isoformat()
    have = {r["url"].rstrip("/") for r in held}
    out = [r for r in held if r["status"] != "new" or (r["published"] >= floor and r["url"].rstrip("/") not in seen)]
    for r in sorted(found, key=lambda r: (r["published"], r["url"])):
        k = r["url"].rstrip("/")
        if k not in have and k not in seen and r["published"] >= floor:
            have.add(k)
            out.append({"found_on": today, "status": "new", **{c: r[c] for c in COLS if c not in ("found_on", "status")}})
    return out


def run() -> int:
    f, names, found, failed = Fetcher(), tracked_names(), [], 0
    for outlet, url, texas in FEEDS:
        try:
            r = f.get(url, max_age_days=0.5)
            if r.status != 200:
                raise RuntimeError(f"answer {r.status}")
            got = pick(items(r.text), texas, names)
            found += [{**x, "outlet": outlet} for x in got]
            print(f"news {outlet}: {len(got)} deal headlines")
        except Exception as e:  # one silent outlet must not stop the others
            failed += 1
            print(f"news {outlet}: FAILED {type(e).__name__}: {str(e)[:120]}")
    held = list(csv.DictReader(QUEUE.open(newline="", encoding="utf-8"))) if QUEUE.exists() else []
    out = merge(held, found, used(), utc_today())
    QUEUE.parent.mkdir(parents=True, exist_ok=True)
    with QUEUE.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"news queue: {sum(r['status'] == 'new' for r in out)} to read, {len(out) - len(held)} more than before")
    return 1 if failed == len(FEEDS) else 0
