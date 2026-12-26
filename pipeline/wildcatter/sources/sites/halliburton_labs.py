"""Halliburton Labs (Houston clean-energy accelerator) — participants and alumni.

Server-rendered cards: name, one-line description, "City, ST" location, year joined and a
website link. Only companies the page places in a US state or Canadian province are written:
overseas participants are dropped, because a row with no state would let the pipeline infer a
Texas presence from the program.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "halliburton-labs"
URLS = ["https://halliburtonlabs.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("a.participant"):
        h = card.select_one(".grid-item-title")
        addr = card.select_one(".grid-item-address")
        m = re.fullmatch(r"(.+?),\s*([A-Z]{2})", " ".join(addr.get_text(" ", strip=True).split())) if addr else None
        if not h or not m:
            continue
        year = card.get("data-yearfounded", "")  # the page's filter labels this "Year Joined"
        desc = card.select_one(".grid-item-description")
        out.append({"company_name": h.get_text(" ", strip=True), "company_url": card.get("href", ""),
                    "hq_city": m.group(1), "hq_state": m.group(2), "cohort": f"Joined {year}" if year else "",
                    "year": year, "sector": card.get("data-status", ""),
                    "description": desc.get_text(" ", strip=True)[:200] if desc else ""})
    return out
