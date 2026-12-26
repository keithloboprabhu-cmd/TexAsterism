"""BIP Ventures (Atlanta) portfolio grid (first 100 entries, as served)."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "bip-ventures"
URLS = ["https://www.bipventures.vc/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio_list_grid_item--wrapper"):
        phase = text_of(item.select_one('[fs-cmsfilter-field="phase"]')).lower()
        out.append({"company_name": text_of(item.select_one('[fs-cmsfilter-field="name"]')),
                    "status": "active" if phase == "active" else ("exited" if phase in ("exited", "exit", "realized") else "unknown"),
                    "sector": text_of(item.select_one('[fs-cmsfilter-field="sector"]'))})
    return out
