"""Tech Wildcatters (Dallas accelerator) portfolio.

Elementor "image box" grid. Only boxes titled "Name (YYYY)" are companies with a stated year;
the "featured exits" boxes are titled "Acquired by X" and show the company only as a logo with
an empty alt, so they are not parsed (most of those companies also appear in the dated list).

The box link is kept as company_url only when the domain visibly matches the company name —
several boxes link to an acquirer or a database profile instead of the company.
The page states no HQ city per company.
"""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "tech-wildcatters"
URLS = ["https://techwildcatters.com/portfolio/"]
RENDER = False

_TITLE = re.compile(r"^(.+?)\s*\(((?:19|20)\d{2})\)$")


def _own_site(name: str, href: str) -> str:
    host = (urlparse(href).hostname or "").lower().removeprefix("www.")
    key = re.sub(r"[^a-z0-9]", "", name.lower())[:4]
    return href if key and key in host.replace("-", "") else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for h in soup.select("h3.elementor-image-box-title"):
        m = _TITLE.match(h.get_text(" ", strip=True))
        if not m:
            continue
        a = h.find("a", href=True)
        out.append({"company_name": m.group(1), "company_url": _own_site(m.group(1), a["href"]) if a else "",
                    "cohort": m.group(2), "year": m.group(2)})
    return out
