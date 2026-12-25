"""Pharos Capital Group (Dallas) portfolio. Logo grid with empty alt text, so the display
name is derived from the link slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "pharos-capital-group"
URLS = ["https://www.pharosfunds.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select('a.portfolio-grid_item[href^="/portfolio/"]'):
        slug = a["href"].rstrip("/").split("/")[-1]
        out.append({"company_name": " ".join(w.capitalize() for w in slug.split("-")), "status": "unknown"})
    return out
