"""The Artemis Fund (Houston) portfolio. The index is a JavaScript-built logo grid whose only
text is the link to each company's detail page on the fund's own site, so the parser follows
those (~35) detail pages through the polite fetcher. Each detail page gives the company name
(h1), a sector label above it, "Location: City, ST", "Partner Since: YYYY" and an external
company link. The site does not label active vs exited companies, so status is unknown —
except where the fund's own "website" link points to a press release whose URL says the company
was acquired ("...-acquires-..." / "...-to-acquire-..."): those are marked exited and the press
link is not stored as the company URL. "Washington D.C." is stored as city Washington, state DC."""
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "the-artemis-fund"
URLS = ["https://www.theartemisfund.com/portfolio/"]
RENDER = True

SKIP_HOSTS = ("linkedin.com", "airtable.com", "getmorphic.com", "theartemisfund.com", "twitter.com",
              "x.com", "facebook.com", "instagram.com")
NEWS_HOSTS = ("prnewswire.com", "businesswire.com", "globenewswire.com")


def _short(text: str, n: int = 200) -> str:
    text = " ".join(text.split())
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[0]
    if len(first) <= n:
        return first
    return first[: n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _detail(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    h1 = soup.find("h1")
    if not h1:
        return {}
    rec = {"company_name": h1.get_text(" ", strip=True)}
    prev = h1.find_previous(string=lambda s: bool(s and s.strip()))
    if prev and len(prev.strip()) < 40 and prev.strip().lower() not in ("contact", "perspectives"):
        rec["sector"] = prev.strip().title() if prev.strip().isupper() else prev.strip()
    nxt = h1.find_next(string=lambda s: bool(s and len(s.strip()) > 40))
    if nxt:
        rec["description"] = _short(nxt)
    text = soup.get_text("\n")
    m = re.search(r"Location:\s*([^\n,]+),\s*([A-Z]{2})\b", text)
    if m:
        rec["hq_city"], rec["hq_state"] = m.group(1).strip(), m.group(2)
    elif re.search(r"Location:\s*Washington,? D\.?C\.?", text):
        rec["hq_city"], rec["hq_state"] = "Washington", "DC"
    m = re.search(r"Partner Since:\s*((?:19|20)\d{2})", text)
    if m:
        rec["first_investment_year"] = m.group(1)
    for a in soup.find_all("a", href=True):
        host = (urlparse(a["href"]).hostname or "").lower()
        if a["href"].startswith("http") and not any(host == h or host.endswith("." + h) for h in SKIP_HOSTS):
            if any(host.endswith(n) for n in NEWS_HOSTS):
                if re.search(r"-(acquires|to-acquire|acquired-by)-", a["href"]):
                    rec["status"] = "exited"
                continue
            rec["company_url"] = a["href"].strip()
            break
    return rec


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    links = []
    for a in soup.select('a[href^="/portfolio/"]'):
        href = urljoin(url, a["href"])
        if href.rstrip("/") != url.rstrip("/") and href not in links:
            links.append(href)
    f = Fetcher()
    out = []
    for href in links:
        r = f.get(href.replace("&", "%26"))
        rec = _detail(r.text) if r.status == 200 else {}
        if not rec.get("company_name"):
            continue  # no name without the detail page; never guess one from a slug
        rec.setdefault("status", "unknown")
        rec.update({"source_url": href, "retrieved_at": r.retrieved_at})
        out.append(rec)
    return out
