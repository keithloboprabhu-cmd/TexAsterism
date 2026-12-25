"""Turnbridge Capital Partners (Dallas) portfolio grid on its single-page site."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "turnbridge-capital"
URLS = ["https://turnbridgecapital.com/"]
RENDER = True


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": n.get_text(" ", strip=True), "status": "unknown"}
            for n in soup.select(".port-grid .port-name")]
