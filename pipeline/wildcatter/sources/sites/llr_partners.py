"""LLR Partners (Philadelphia) portfolio logo grid; names from each tile's title attribute."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "llr-partners"
URLS = ["https://www.llrpartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": a["data-gtm-title"].strip(), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select("div.grid-item a[data-gtm-title]")]
