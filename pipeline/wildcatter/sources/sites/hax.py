"""HAX (SOSV's hard-tech program; Newark, NJ) company listing, first page as served."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "hax"
URLS = ["https://www.hax.co/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": h.get_text(" ", strip=True), "status": "unknown"}
            for h in BeautifulSoup(html, "lxml").select("h3.filtered-listing__item-title")]
