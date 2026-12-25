"""Emergence Capital (San Francisco area) portfolio logo wall. Names come from the profile slug."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name

KIND = "portfolio"
SLUG = "emergence-capital"
URLS = ["https://www.emcap.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": logo_name("", a["href"]), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select('a.portfolio-item[href^="/portfolio/"]')]
