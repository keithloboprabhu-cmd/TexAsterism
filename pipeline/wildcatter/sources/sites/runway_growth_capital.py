"""Runway Growth Capital portfolio grid (venture lender). Names only."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "runway-growth-capital"
URLS = ["https://runwaygrowth.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": text_of(h), "status": "unknown"}
            for h in BeautifulSoup(html, "lxml").select("article.fusion-portfolio-post h2.entry-title")]
