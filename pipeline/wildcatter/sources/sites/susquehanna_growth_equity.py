"""Susquehanna Growth Equity (Bala Cynwyd, PA) companies grid; names from logo alt text."""
from bs4 import BeautifulSoup

from ._outstate_common import logo_name, text_of

KIND = "portfolio"
SLUG = "susquehanna-growth-equity"
URLS = ["https://sgep.com/companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.company-item"):
        img = item.select_one("img.company-item-image")
        if not img or not img.get("alt"):
            continue
        titles = [text_of(t) for t in item.select(".outcome:not(.w-condition-invisible) .outcome-title")]
        status = "exited" if "Exited" in titles else ("active" if "Current" in titles else "unknown")
        out.append({"company_name": logo_name(img["alt"]), "status": status})
    return out
