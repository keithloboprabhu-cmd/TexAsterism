"""Lux Capital (New York / Menlo Park) companies page."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "lux-capital"
URLS = ["https://luxcapital.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": text_of(n), "status": "unknown"}
            for n in BeautifulSoup(html, "lxml").select(".company_name") if text_of(n) not in ("", "{name}")]
