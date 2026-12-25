"""Noro-Moseley Partners (Atlanta) current and select past companies with "City, ST".
Logos have no alt text, so names come from the profile link slug."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, logo_name, text_of

KIND = "portfolio"
SLUG = "noro-moseley-partners"
URLS = ["https://www.noromoseley.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for li in BeautifulSoup(html, "lxml").select("li.company"):
        a = li.select_one('a[href*="/company/"]')
        if not a:
            continue
        small = li.select_one(".text small")
        city, state = city_state(text_of(small))
        desc = text_of(li.select_one(".text p")).removesuffix(text_of(small)).strip()
        cls = li.get("class", [])
        out.append({"company_name": logo_name("", a["href"]), "hq_city": city, "hq_state": state,
                    "status": "active" if "current" in cls else ("exited" if "exited" in cls else "unknown"),
                    "description": desc[:200]})
    return out
