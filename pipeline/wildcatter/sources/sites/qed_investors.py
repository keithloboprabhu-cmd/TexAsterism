"""QED Investors (Alexandria, VA) companies; each tile carries a hidden city/country record."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, logo_name, text_of

KIND = "portfolio"
SLUG = "qed-investors"
URLS = ["https://www.qedinvestors.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for a in BeautifulSoup(html, "lxml").select('a.link-block[href^="/companies/"]'):
        hide = a.find_next_sibling("div", class_="hide")
        img = a.find("img")
        if not hide:
            continue
        fields = [text_of(d) for d in hide.find_all("div", recursive=False) if not d.get("class")]
        city = state = ""
        for f in fields:
            c, s = city_state(f)
            if s:
                city, state = c, s
        status = "active" if "Active" in fields else ("exited" if "Exited" in fields else "unknown")
        out.append({"company_name": logo_name(img.get("alt", "") if img else "", a["href"]),
                    "hq_city": city, "hq_state": state, "status": status})
    return out
