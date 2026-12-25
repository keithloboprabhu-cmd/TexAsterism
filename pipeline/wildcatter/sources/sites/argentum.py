"""Argentum (New York) portfolio; each pop-up states "Location", sector, status and website."""
from bs4 import BeautifulSoup

from ._outstate_common import city_state, text_of

KIND = "portfolio"
SLUG = "argentum"
URLS = ["https://www.argentumgroup.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for det in BeautifulSoup(html, "lxml").select("div.Portfolios-details"):
        box = det.find_parent("div", class_="modal")
        if not box:
            continue
        fields = {text_of(d.find("span")): text_of(d.find("strong")) for d in det.find_all("div", recursive=False)}
        # visible text order: Location | value | ... | Investment Status | value | company name | blurb
        texts = list(box.stripped_strings)
        i = texts.index("Investment Status") + 2 if "Investment Status" in texts else len(texts)
        if i >= len(texts):
            continue
        city, state = city_state(fields.get("Location", ""))
        site = [a["href"] for a in box.find_all("a", href=True)
                if a["href"].startswith("http") and "argentumgroup.com" not in a["href"]]
        st = fields.get("Investment Status", "")
        out.append({"company_name": texts[i], "hq_city": city, "hq_state": state,
                    "sector": fields.get("Industry Sector", ""), "company_url": site[0] if site else "",
                    "status": "exited" if st == "Exited" else ("active" if st in ("Active", "Current") else "unknown")})
    return out
