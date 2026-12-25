"""Cathexis Holdings (Houston private investment holding company) disclosed portfolio links."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cathexis-holdings"
URLS = ["https://www.cathexis.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for h in soup.select("h2.list-item-content__title"):
        box = h.find_parent(class_="list-item-content") or h.parent.parent
        a = box.select_one("a.list-item-content__button[href]")
        out.append({"company_name": h.get_text(" ", strip=True), "company_url": a["href"] if a else "",
                    "status": "unknown"})
    return out
