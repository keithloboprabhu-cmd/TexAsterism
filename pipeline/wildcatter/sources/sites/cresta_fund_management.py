"""Cresta Fund Management (Dallas, sustainable infrastructure). The portfolio page's grid is
incomplete without scripting, so the companies linked from the home page are used; names are
derived from the link slugs."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cresta-fund-management"
URLS = ["https://www.crestafunds.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select('a[href*="crestafunds.com/portfolio/"], a[href^="/portfolio/"]'):
        slug = a["href"].rstrip("/").split("/")[-1]
        name = " ".join(w.upper() if w == "lf" else w.capitalize() for w in slug.split("-"))
        out.append({"company_name": name, "status": "unknown"})
    return out
