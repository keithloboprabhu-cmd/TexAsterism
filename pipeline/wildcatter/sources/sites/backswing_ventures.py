"""Backswing Ventures (Austin, defense tech) portfolio grid; names are the card titles."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "backswing-ventures"
URLS = ["https://backswingventures.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": a.get_text(" ", strip=True), "status": "unknown"}
            for a in soup.select(".gw-gopf-post-title h2 a")]
