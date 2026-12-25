"""Fulcrum Equity Partners (Atlanta) investments table."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name, text_of

KIND = "portfolio"
SLUG = "fulcrum-equity-partners"
URLS = ["https://www.fulcrumep.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select('a[href*="/portfolio-details/"]'):
        img = a.find("img", alt=True)
        st = text_of(a.select_one(".portfolio-status")).lower()
        out.append({"company_name": logo_name(img["alt"] if img else "", a["href"]),
                    "status": "active" if st == "active" else ("exited" if st == "exited" else "unknown"),
                    "description": text_of(a.select_one(".description"))[:200],
                    "sector": text_of(a.select_one(".sector"))})
    return out
