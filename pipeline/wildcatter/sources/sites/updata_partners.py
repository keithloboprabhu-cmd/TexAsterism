"""Updata Partners (Washington, DC) portfolio cards with "City, ST". Names are only in the
profile link slug and logo image."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, logo_name, text_of

KIND = "portfolio"
SLUG = "updata-partners"
URLS = ["https://www.updata.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select("a.m-company-card"):
        city, state = city_state(text_of(a.select_one(".card-header .eyebrow")))
        args = a.get("data-args", "")
        status = "exited" if '"realized"' in args else ("active" if '"current"' in args else "unknown")
        out.append({"company_name": logo_name("", a.get("href", "")), "hq_city": city, "hq_state": state,
                    "status": status, "description": text_of(a.select_one(".card-footer p"))[:200]})
    return out
