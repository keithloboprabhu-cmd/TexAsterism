"""IVP (Menlo Park / San Francisco) portfolio logo grid. Names come from the profile slug."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name

KIND = "portfolio"
SLUG = "ivp"
URLS = ["https://www.ivp.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    return [{"company_name": logo_name("", a["href"]), "status": "unknown"}
            for a in BeautifulSoup(html, "lxml").select('a.portfolio-grid-item[href^="/portfolio/"]')]
