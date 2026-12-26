"""Health Wildcatters (Dallas healthcare accelerator) portfolio. Logo images only: companies
whose logo links to a website are listed, and the display name is derived from the domain."""
from bs4 import BeautifulSoup

from ._domain import name_from_link

KIND = "program"
SLUG = "health-wildcatters"
URLS = ["https://www.healthwildcatters.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a.image-slide-anchor[href^=http]"):
        href = a["href"]
        if "healthwildcatters" in href or "linkedin.com" in href:
            continue
        out.append({"company_name": name_from_link(href), "company_url": href})
    return out
