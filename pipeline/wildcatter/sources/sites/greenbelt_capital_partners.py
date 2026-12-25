"""Greenbelt Capital Partners (Austin, energy transition) portfolio cards with name,
description, status and sector."""
from urllib.parse import urljoin

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "greenbelt-capital-partners"
URLS = ["https://www.greenbeltcapital.com/portfolio.html"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("a.p-card"):
        name = card.select_one(".p-card-name")
        if not name:
            continue
        desc = card.select_one(".p-card-desc")
        out.append({"company_name": name.get_text(" ", strip=True),
                    "status": {"active": "active", "realized": "exited"}.get(card.get("data-status"), "unknown"),
                    "sector": card.get("data-sector", ""),
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
