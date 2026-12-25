"""Hercules Capital (San Mateo) venture-debt portfolio list. Names only."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "hercules-capital"
URLS = ["https://www.htgc.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": text_of(a), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select("div.portfolio-item-wrap h3 a")]
