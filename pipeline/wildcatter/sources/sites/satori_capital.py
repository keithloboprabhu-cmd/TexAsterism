"""Satori Capital (Dallas / Fort Worth) partner companies; one h2 heading per company."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "satori-capital"
URLS = ["https://www.satoricapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": h.get_text(" ", strip=True), "status": "unknown"}
            for h in soup.select("article .et_pb_text_inner h2")]
