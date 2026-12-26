"""Rock Health (San Francisco) portfolio grid; company categories carry region and exit flags."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "rock-health"
URLS = ["https://rockhealth.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for art in BeautifulSoup(html, "lxml").select("article.type-companies"):
        h = art.select_one("h2.entry-title")
        if h:
            exited = "company-category-exited" in art.get("class", [])
            out.append({"company_name": h.get_text(" ", strip=True), "status": "exited" if exited else "unknown"})
    return out
