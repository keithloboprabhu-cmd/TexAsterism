"""Peak Rock Capital (Austin) portfolio. Logo grid; company name is the logo alt text."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "peak-rock-capital"
URLS = ["https://www.peakrockcapital.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": img["alt"], "status": "unknown"} for img in soup.select("div.port img[alt]")]
