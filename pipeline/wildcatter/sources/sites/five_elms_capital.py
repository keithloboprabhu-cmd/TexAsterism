"""Five Elms Capital (Kansas City) portfolio cards with "City, State"."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, text_of

KIND = "portfolio"
SLUG = "five-elms-capital"
URLS = ["https://www.fiveelms.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio-item"):
        name = text_of(item.select_one(".item-name"))
        if not name:
            continue
        city, state = city_state(text_of(item.select_one(".item-location")))
        st = text_of(item.select_one(".item-status")).lower()
        out.append({"company_name": name, "hq_city": city, "hq_state": state,
                    "status": "active" if st == "active" else ("exited" if st else "unknown"),
                    "description": text_of(item.select_one(".item-grid-text"))[:200]})
    return out
