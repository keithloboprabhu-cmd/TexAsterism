"""PTV Healthcare Capital (Austin). The site only links the portfolio companies shown in its
footer strip; names are derived from the link slugs."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "ptv-healthcare-capital"
URLS = ["https://ptvhc.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select('.footer-portfolio-cell a[href^="/portfolio/"]'):
        slug = a["href"].strip("/").split("/")[-1].removesuffix("-inc")
        out.append({"company_name": " ".join(w.upper() if w == "ent" else w.capitalize() for w in slug.split("-")),
                    "status": "unknown"})
    return out
