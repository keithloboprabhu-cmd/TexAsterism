"""Blossom Street Ventures (Dallas) portfolio cards on the home page: blurb, company link and
date of investment. The name comes from the company link text."""
import re

from bs4 import BeautifulSoup

from ._domain import name_from_link
from ._hq import STATES

KIND = "portfolio"
SLUG = "blossom-street-ventures"
URLS = ["https://www.blossomstreetventures.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select(".collection-item-portfolio"):
        rich = card.select_one(".rich-text-portfolio")
        link = rich.select_one("a[href^=http]") if rich else None
        if not link:
            continue
        text = " ".join(rich.get_text(" ", strip=True).split())
        name = link.get_text(" ", strip=True) or name_from_link(link["href"], text)
        city = re.match(r"Based in ([A-Z][A-Za-z .]+?)(?:,\s*([A-Z]{2}))?,\s", text)
        year = ""
        for tag in card.select(".tag"):
            if "Date of Investment" in tag.get_text():
                m = re.search(r"\b(19|20)\d{2}\b", tag.get_text())
                year = m.group(0) if m else ""
        place = city.group(1) if city else ""
        state = (city.group(2) or "") if city else ""
        if place in STATES:  # "Based in New Jersey" names a state, not a city
            place, state = "", STATES[place]
        out.append({"company_name": name, "company_url": link["href"], "hq_city": place, "hq_state": state,
                    "status": "unknown", "first_investment_year": year})
    return out
