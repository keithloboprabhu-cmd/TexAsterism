"""Chicago Ventures company index (first 100 rows, as served). No locations."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "chicago-ventures"
URLS = ["https://www.chicagoventures.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": text_of(h), "status": "unknown"}
            for h in BeautifulSoup(html, "lxml").select("div.project-index_item h4.project-index_title")]
