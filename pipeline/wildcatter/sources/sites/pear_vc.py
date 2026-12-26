"""Pear VC (Menlo Park) companies list."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "pear-vc"
URLS = ["https://www.pear.vc/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for box in BeautifulSoup(html, "lxml").select("div.companies-all-box"):
        a = box.select_one("a.stretched-link[href^=http]")
        out.append({"company_name": text_of(box.select_one(".left-area h5")), "status": "unknown",
                    "company_url": a["href"].split("#")[0] if a else "",
                    "description": text_of(box.select_one(".center-area p"))[:200]})
    return out
