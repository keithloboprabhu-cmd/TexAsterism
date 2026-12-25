"""West Texas Angel Network (WTAN; Lubbock, founded 2015 as the Lubbock Angel Network).

The network does not publish its full portfolio (its site says 44 companies funded). This parser
reads the "investment thesis" page, which names (a) four current holdings as cards and (b) three
realized exits in a table. One card ("Seraph Hub Fuel Fund") is a fund, not a company; it is kept
because the page lists it, with the description saying so.
HQ city is filled only when the card/table text itself places the company in a named Texas city
("still runs out of Lubbock", "brewery in Lubbock's ...", "Houston legal-operations software").
"""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "west-texas-angel-network"
URLS = ["https://westtexasangelnetwork.com/investment-thesis"]
RENDER = False

CITIES = "Lubbock|Amarillo|Midland|Odessa|Abilene|San Angelo|Houston|Austin|Dallas|Fort Worth|San Antonio|El Paso"
HQ_PATTERNS = [
    rf"^({CITIES}) [a-z]",                                   # "Lubbock license-plate-recognition ..."
    rf"\b(?:runs out of|based in|headquartered in) ({CITIES})\b",
    rf"\b(?:brewery|company|startup|business) in ({CITIES})\b",
]


def _city(text: str) -> str:
    for pat in HQ_PATTERNS:
        m = re.search(pat, text)
        if m:
            return m.group(1)
    return ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    head = soup.find("h2", string=re.compile("Proud to Back"))
    sec = head.find_parent("section") if head else None
    for h in (sec.find_all("h3") if sec else []):
        ps = [p.get_text(" ", strip=True) for p in h.find_next_siblings("p")]
        body = ps[-1] if ps else ""
        city = _city(body)
        tagline = ps[0] if len(ps) > 1 else ""
        out.append({"company_name": h.get_text(" ", strip=True), "status": "active",
                    "hq_city": city, "hq_state": "TX" if city else "",
                    "description": tagline[:200]})
    head = soup.find("h2", string=re.compile("Realized Exits"))
    sec = head.find_parent("section") if head else None
    for li in (sec.select("ul li") if sec else []):
        ps = li.find_all("p")
        if len(ps) < 2:
            continue
        desc = ps[1].get_text(" ", strip=True)
        city = _city(desc)
        out.append({"company_name": ps[0].get_text(" ", strip=True), "status": "exited",
                    "hq_city": city, "hq_state": "TX" if city else "", "description": desc[:200]})
    return out
