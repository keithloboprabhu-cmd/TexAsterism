"""Halliburton Labs (Houston) participant companies. Each card states name, one-line
description, city/state and the company link; the sector column holds the site's category."""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "halliburton-labs"
URLS = ["https://halliburtonlabs.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("a.grid-item.participant"):
        title = card.select_one(".grid-item-title")
        if not title:
            continue
        desc = card.select_one(".grid-item-description")
        addr = card.select_one(".grid-item-address")
        m = re.match(r"^\s*(.+?),\s*([A-Z]{2})\s*$", addr.get_text(" ", strip=True) if addr else "")
        out.append({"company_name": title.get_text(" ", strip=True), "company_url": card.get("href", ""),
                    "hq_city": m.group(1) if m else "", "hq_state": m.group(2) if m else "",
                    "description": desc.get_text(" ", strip=True)[:200] if desc else "",
                    "sector": card.get("data-status", "")})
    return out
