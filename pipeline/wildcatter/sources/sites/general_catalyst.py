"""General Catalyst portfolio list. Names and sector/region tags only; no company cities."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "general-catalyst"
URLS = ["https://www.generalcatalyst.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.portfolio_collection-item"):
        h = item.find(["h2", "h3"])
        if h:
            out.append({"company_name": h.get_text(" ", strip=True), "status": "unknown"})
    return out
