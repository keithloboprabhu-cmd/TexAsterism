"""Highlander Partners (Dallas) portfolio. Each popup states the company name and location;
tiles carry an exit class."""
from bs4 import BeautifulSoup

from ._hq import city_state

KIND = "portfolio"
SLUG = "highlander-partners"
URLS = ["https://highlanderpartners.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for block in soup.select("div.block.port"):
        ref = block.select_one('a.tg[href^="#"]')
        detail = soup.select_one(f"div.mini_detail{ref['href'].replace('#', '#')}") if ref else None
        if not detail or not detail.select_one("h1"):
            continue
        loc = detail.select_one("h1 ~ p")
        city, state = city_state(loc.get_text(" ", strip=True) if loc else "")
        site = detail.find("a", href=True, string=lambda s: s and s.strip().startswith("www"))
        out.append({"company_name": detail.select_one("h1").get_text(" ", strip=True),
                    "company_url": site["href"] if site else "", "hq_city": city, "hq_state": state,
                    "status": "exited" if "t_exit" in block.get("class", []) else "active"})
    return out
