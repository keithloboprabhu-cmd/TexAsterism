"""Tailwater Capital (Dallas) portfolio. Empty logo links whose aria-label is the company
name, grouped into active and realized blocks."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "tailwater-capital"
URLS = ["https://www.tailwatercapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for block in soup.select(".partners-category[data-category]"):
        status = {"active": "active", "realized": "exited"}.get(block["data-category"], "unknown")
        for a in block.select("a.partner[aria-label]"):
            out.append({"company_name": a["aria-label"], "status": status})
    return out
