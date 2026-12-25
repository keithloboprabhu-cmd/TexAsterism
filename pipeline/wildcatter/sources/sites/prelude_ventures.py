"""Prelude Ventures (San Francisco) portfolio cards."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "prelude-ventures"
URLS = ["https://www.preludeventures.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": text_of(a), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select("a[data-card-link]") if text_of(a)]
