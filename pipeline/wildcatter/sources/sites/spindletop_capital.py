"""Spindletop Capital (Austin, healthcare growth equity) portfolio image boxes."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "spindletop-capital"
URLS = ["https://www.spindletopcapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": h.get_text(" ", strip=True), "status": "unknown"}
            for h in soup.select("h3.elementor-image-box-title")]
