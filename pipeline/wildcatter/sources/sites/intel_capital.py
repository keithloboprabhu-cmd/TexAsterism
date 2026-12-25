"""Intel Capital (Santa Clara) portfolio list. Names only."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "intel-capital"
URLS = ["https://www.intelcapital.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": s.get_text(" ", strip=True), "status": "unknown"}
            for s in BeautifulSoup(html, "lxml").select("li.company span.company-title")]
