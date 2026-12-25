"""Ara Partners (Houston, industrial decarbonization) portfolio cards; two result pages."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "ara-partners"
URLS = ["https://www.arapartners.com/portfolio/", "https://www.arapartners.com/portfolio/?ajax_page=2"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": h.get_text(" ", strip=True), "status": "unknown"}
            for h in soup.select("article.portfolio-card .portfolio-card__title")]
