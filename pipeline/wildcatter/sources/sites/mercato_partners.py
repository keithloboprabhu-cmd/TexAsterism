"""Mercato Partners (Utah) portfolio cards with "City, ST"."""
from bs4 import BeautifulSoup

from ._outstate_common import tagline, city_state, text_of

KIND = "portfolio"
SLUG = "mercato-partners"
URLS = ["https://www.mercatopartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.portfolio-card"):
        name = text_of(card.select_one(".person-card__heading-text"))
        if not name:
            continue
        city, state = city_state(text_of(card.select_one(".person-card__title-text")))
        site = card.select_one("a.card-modal-hidden-fields__external-url")
        href = site.get("href", "") if site else ""
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "status": "unknown",
                    "company_url": href if href.startswith("http") else "",
                    "description": tagline(text_of(card.select_one(".person-card__synopsis-text")))})
    return out
