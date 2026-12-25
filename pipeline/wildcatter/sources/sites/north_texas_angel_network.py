"""North Texas Angel Network (Dallas) portfolio. Image tiles linking to company sites with no
text, so the display name is derived from the domain."""
from bs4 import BeautifulSoup

from ._domain import name_from_link

KIND = "portfolio"
SLUG = "north-texas-angel-network"
URLS = ["https://northtexasangels.org/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    return [{"company_name": name_from_link(a["href"]), "company_url": a["href"], "status": "unknown"}
            for a in soup.select(".items-grid__item a[href^=http]")]
