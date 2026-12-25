"""SJF Ventures (Durham, NC) portfolio tiles with "City, ST"."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, text_of

KIND = "portfolio"
SLUG = "sjf-ventures"
URLS = ["https://www.sjfventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolioItem"):
        name = text_of(item.select_one(".pHover .title"))
        if not name:
            continue
        city, state = city_state(text_of(item.select_one(".pHover .location")))
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "status": "unknown",
                    "description": text_of(item.select_one(".pHover .description"))[:200]})
    return out
