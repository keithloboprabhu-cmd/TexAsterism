"""Silversmith Capital Partners (Boston) portfolio; location field is country only."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "silversmith-capital"
URLS = ["https://www.silversmith.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-collection_item"):
        a = item.select_one("a.portfolio-collection_link")
        name = a.get("aria-label", "") if a else ""
        st = text_of(item.select_one("[data-status-primary]"))
        status = "active" if st == "Current" else ("exited" if st else "unknown")
        out.append({"company_name": name, "status": status, "sector": text_of(item.select_one('[fs-list-field="industry"]')),
                    "description": text_of(item.select_one(".portfolio-collection_info-wrapper p"))[:200]})
    return out
