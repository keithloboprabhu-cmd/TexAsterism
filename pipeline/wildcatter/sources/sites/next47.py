"""Next47 (Palo Alto) portfolio grid. Names come from the profile link slug."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name

KIND = "portfolio"
SLUG = "next47"
URLS = ["https://www.next47.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": logo_name("", a["href"]), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select('a.pf-grid-item[href^="/portfolio/"]')]
