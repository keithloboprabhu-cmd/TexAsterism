"""Gauge Capital (Southlake) portfolio. Logo cards; company name is the logo alt text."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "gauge-capital"
URLS = ["https://www.gaugecapital.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": img["alt"].strip(), "status": "unknown"} for img in soup.select("div.prt-card img[alt]")]
