"""Silverton Partners (Austin) portfolio. WordPress archive list with one row per company:
round of first investment, status (Active or Acquired/IPO), category and location as the page
states them. Exit notes that the page appends to the name ("(acq. Oracle)", "(NYSE: PING)") are
moved into the description. The company website is only on each company's detail page on the
investor's site (first link in its `ul.links` block), so those pages are fetched too (cached, rate-limited)."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "silverton-partners"
URLS = ["https://www.silvertonpartners.com/portfolio/"]
RENDER = False

REGIONS = {"ontario": "ON", "alberta": "AB", "british columbia": "BC", "quebec": "QC"}
SOCIAL = ("linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com", "silvertonpartners.com")


def _is_social(href: str) -> bool:
    host = urlparse(href).netloc.lower()
    return any(host == s or host.endswith("." + s) for s in SOCIAL)


def _website(fetcher: Fetcher, detail_url: str) -> str:
    """First non-social external link in the detail page's `ul.links` block."""
    try:
        r = fetcher.get(detail_url)
    except Exception:
        return ""
    if r.status != 200:
        return ""
    soup = BeautifulSoup(r.text, "lxml")
    for a in soup.select("ul.links a[href]"):
        href = a["href"].strip()
        if href.startswith("http") and not _is_social(href):
            return href
    return ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    fetcher = Fetcher()
    out = []
    for item in soup.select("div.archives-item"):
        a = item.select_one(".image-wrapper a[title]")
        if not a:
            continue
        raw = " ".join(a["title"].split())
        m = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", raw)
        name, note = (m.group(1), m.group(2)) if m else (raw, "")
        tags = [li.get_text(" ", strip=True) for li in item.select(".taxonomies li")]
        status = "exited" if "Acquired/IPO" in tags else "active" if "Active" in tags else "unknown"
        sector = "; ".join(t for t in tags if t not in ("Active", "Acquired/IPO"))
        geo = item.select_one(".geo-wrapper")
        loc = geo.get_text(" ", strip=True) if geo else ""
        city = state = ""
        g = re.match(r"^(.+?),\s*(.+)$", loc)
        if g:
            region = g.group(2).strip()
            if re.fullmatch(r"[A-Za-z]{2}", region):
                city, state = g.group(1), region.upper()
            elif region.lower() in REGIONS:
                city, state = g.group(1), REGIONS[region.lower()]
        d = item.select_one(".description-wrapper")
        text = " ".join(d.get_text(" ", strip=True).split()) if d else ""
        if note:  # the page often repeats the ticker at the start of the text
            text = re.sub(r"^\([^)]*\)\s*", "", text)
        first = re.split(r"(?<=[a-z0-9\)])\.\s", text, maxsplit=1)[0].rstrip(".")
        rnd = item.select_one(".first-investment-wrapper")
        rnd = rnd.get_text(" ", strip=True) if rnd else ""
        extra = "; ".join(x for x in (note, f"first round: {rnd}" if rnd else "") if x)
        desc = first[: 197 - len(extra)].rstrip() if extra else first[:200]
        desc = f"{desc} ({extra})" if extra else desc
        out.append({"company_name": name, "company_url": _website(fetcher, a["href"]),
                    "hq_city": city, "hq_state": state, "status": status, "sector": sector,
                    "description": desc})
    return out
