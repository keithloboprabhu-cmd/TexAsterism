"""LRVHealth (Boston) portfolio tiles."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "lrvhealth"
URLS = ["https://www.lrvhealth.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": a["aria-label"].strip(), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select("a.portfolio_card[aria-label]")]
