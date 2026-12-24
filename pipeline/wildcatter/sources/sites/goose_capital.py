"""GOOSE Capital (Houston) portfolio. JavaScript app: the index groups logo tiles under sector
headings plus an "Acquired Companies" group; the company name is the logo `alt` text. Active
tiles link to a detail page on goose.capital (also JavaScript-built, so each is rendered, ~30
pages, 2 s apart) giving "Headquarters" (City, State, Country), a short "About" text and the
company website. Acquired tiles link straight to the company site and carry no HQ or sector."""
import re
import time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import fetch_html
from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "goose-capital"
URLS = ["https://www.goose.capital/portfolio"]
RENDER = True

STATES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
          "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
          "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
          "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
          "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
          "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
          "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
          "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
          "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
          "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA",
          "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY"}


def _short(text: str, n: int = 200) -> str:
    text = " ".join(text.split())
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[0]
    if len(first) <= n:
        return first
    return first[: n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _hq(text: str) -> tuple[str, str]:
    """'Houston, Texas, USA' -> ('Houston', 'TX'); non-US -> (city, '')."""
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if parts and parts[0].lower() in STATES and (len(parts) == 1 or parts[-1].upper() in ("USA", "US")):
        return "", STATES[parts[0].lower()]  # page gives only a state, e.g. "Illinois, USA"
    if len(parts) < 2:
        return "", ""
    if len(parts[1]) == 2 and parts[1].isupper() and (len(parts) == 2 or parts[-1].upper() in ("USA", "US")):
        return parts[0], parts[1]
    st = STATES.get(parts[1].lower())
    if st and (len(parts) == 2 or parts[-1].upper() in ("USA", "US", "UNITED STATES")):
        return parts[0], st
    return parts[0], ""


def _detail(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    rec = {}
    for dt in soup.select("dl dt"):
        dd = dt.find_next_sibling("dd")
        if dd and dt.get_text(strip=True).lower() == "headquarters":
            rec["hq_city"], rec["hq_state"] = _hq(dd.get_text(" ", strip=True))
    p = soup.select_one("main .prose p")
    if p:
        rec["description"] = _short(p.get_text(" ", strip=True))
    for a in soup.select("main a[href^=http]"):
        if "visit website" in a.get_text(" ", strip=True).lower():
            rec["company_url"] = a["href"].strip()
    return rec


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    f = Fetcher()
    out = []
    for sec in soup.select("section[aria-labelledby]"):
        head = sec.find("h3")
        if not head:
            continue
        label = head.get_text(" ", strip=True)
        acquired = label.lower().startswith("acquired")
        for a in sec.select("a[href]"):
            img = a.find("img", alt=True)
            if not img or not img["alt"].strip():
                continue
            rec = {"company_name": img["alt"].strip(), "status": "exited" if acquired else "active",
                   "sector": "" if acquired else label}
            href = a["href"]
            if href.startswith("/portfolio/"):
                detail = urljoin(url, href)
                time.sleep(2)
                try:
                    dhtml, when = fetch_html(detail, render=True, fetcher=f)
                    rec.update(_detail(dhtml))
                    rec.update({"source_url": detail, "retrieved_at": when})
                except Exception:
                    pass  # keep the index-level facts; detail fields stay empty
            elif href.startswith("http"):
                rec["company_url"] = href.strip()
            out.append(rec)
    return out
