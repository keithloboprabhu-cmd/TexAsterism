"""Unusual Ventures (Menlo Park) portfolio pop-ups; names come from each pop-up's id slug."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "unusual-ventures"
URLS = ["https://www.unusual.vc/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for m in BeautifulSoup(html, "lxml").select("div.portfolio-modal[id]"):
        a = m.select_one(".right_area a[href^=http]")
        out.append({"company_name": m["id"].replace("-", " ").title(), "company_url": a["href"] if a else "",
                    "status": "unknown", "description": text_of(m.select_one(".title_area h4"))[:200]})
    return out
