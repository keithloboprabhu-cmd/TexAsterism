"""Voyager Interests (Houston, energy services) portfolio tiles; each states a headquarters."""
from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "voyager-interests"
URLS = ["https://www.voyagerinterests.com/porfolio-companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tile in soup.select("div.pglist.portfolio"):
        title = tile.select_one(".dvtitle")
        if not title:
            continue
        info = {}
        for row in tile.select(".dvdetail tr"):
            cells = [c.get_text(" ", strip=True) for c in row.find_all("td")]
            if len(cells) == 2:
                info[cells[0].rstrip(":")] = cells[1]
        city, state = city_state(info.get("Headquarters", ""))
        out.append({"company_name": title.get_text(" ", strip=True), "hq_city": city, "hq_state": state,
                    "status": "unknown"})
    return out
