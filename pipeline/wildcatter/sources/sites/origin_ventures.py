"""Origin Ventures (Chicago) portfolio flip cards; names from logo alt text."""
from bs4 import BeautifulSoup

from ._outstate_common import tagline, text_of

KIND = "portfolio"
SLUG = "origin-ventures"
URLS = ["https://www.originventures.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "lxml").select("div.flip-card"):
        img = card.select_one("img.flip-card-img")
        if img and img.get("alt"):
            desc = text_of(card.select_one(".flip-card-back p"))
            out.append({"company_name": img["alt"].strip(), "status": "unknown", "description": tagline(desc)})
    return out
