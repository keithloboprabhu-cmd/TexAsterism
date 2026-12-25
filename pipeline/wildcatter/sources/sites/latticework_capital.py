"""Latticework Capital (Dallas, healthcare) portfolio grid: name is the logo alt text and the
item class carries active / realized."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "latticework-capital"
URLS = ["https://latticeworkcapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article.elementor-portfolio-item"):
        link = art.select_one("a.elementor-post__thumbnail__link[href]")
        if not link:
            continue
        slug = link["href"].rstrip("/").split("/")[-1]
        name = " ".join(w.upper() if len(w) <= 4 and "-" not in slug else w.capitalize() for w in slug.split("-"))
        status = "exited" if "portfolio_category-realized" in art.get("class", []) else "active"
        out.append({"company_name": name, "status": status})
    return out
