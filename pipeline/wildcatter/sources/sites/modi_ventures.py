"""Modi Ventures (Houston, biotech and health) featured portfolio companies linked from the
home page; names are derived from the link slugs."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "modi-ventures"
URLS = ["https://modiventures.com/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select('a[href^="/portfolio-companies-collection/"]'):
        slug = a["href"].split("?")[0].rstrip("/").split("/")[-1]
        out.append({"company_name": " ".join(w.capitalize() for w in slug.split("-")), "status": "unknown"})
    return out
