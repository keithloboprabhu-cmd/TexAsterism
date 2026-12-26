"""Norwest (nvp.com/companies) company tiles: name, website, exit note. No locations."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "norwest"
URLS = ["https://www.nvp.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for li in BeautifulSoup(html, "lxml").select("li.nwco-tile"):
        a = li.select_one("a.nwco-tile__inner[href^=http]")
        out.append({"company_name": text_of(li.select_one(".nwco-tile__name")),
                    "company_url": a["href"] if a else "",
                    "status": "exited" if li.get("data-status") == "alumni" else "active",
                    "sector": li.get("data-sector", ""),
                    "description": text_of(li.select_one(".nwco-panel__desc"))[:200]})
    return out
