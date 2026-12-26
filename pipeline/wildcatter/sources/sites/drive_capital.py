"""Drive Capital (Columbus, OH) portfolio list. Names only."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "drive-capital"
URLS = ["https://www.drivecapital.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": a.get_text(" ", strip=True), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select('a[href^="/portfolio/"]')
            if a.find("p")]
