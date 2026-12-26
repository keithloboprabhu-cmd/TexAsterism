"""Sputnik ATX (Austin) investments. Cards show only a logo, a website link, a blurb and
tags, so the display name is derived from the link (see _domain)."""
from bs4 import BeautifulSoup

from ._domain import name_from_link

KIND = "portfolio"
SLUG = "sputnik-atx"
URLS = ["https://sputnikatx.com/investments"]
RENDER = True


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select(".investments-card-wrapper"):
        link = card.select_one("a.link-invest[href^=http]")
        if not link:
            continue
        blurb = card.select_one('[fs-list-field="sub-text"]')
        text = blurb.get_text(" ", strip=True) if blurb else ""
        tags = [t.get_text(strip=True) for t in card.select(".invest-tags")]
        out.append({"company_name": name_from_link(link["href"], text), "company_url": link["href"],
                    "status": "unknown", "sector": "; ".join(tags)[:200]})
    return out
