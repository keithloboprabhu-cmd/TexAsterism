"""iSelect Fund (St. Louis) portfolio; each company overlay states "Location: City, ST"."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, text_of

KIND = "portfolio"
SLUG = "iselect-fund"
URLS = ["https://www.iselectfund.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for box in BeautifulSoup(html, "lxml").select("div.companyOverlay"):
        a = box.select_one(".compName a")
        info = box.select_one(".compInfo")
        if not a or not info:
            continue
        city = state = ""
        for strong in info.find_all("strong"):
            if strong.get_text(strip=True) == "Location:":
                city, state = city_state(str(strong.next_sibling or "").strip())
        href = a.get("href", "")
        out.append({"company_name": text_of(a), "hq_city": city, "hq_state": state, "status": "unknown",
                    "company_url": href if href.startswith("http") else ""})
    return out
