"""TechFW (Fort Worth incubator/accelerator) — founders showcase and alumni.

"Our Founders" is a Wix repeater (one item per company: name, founder, description, link);
items are grouped by their repeater id suffix and founder names are not stored. "Alumni" is a
list of <h4> names, each with a link whose *text* is the company URL (several hrefs on the page
point at the wrong site, so the text is used). No HQ or year is stated.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "techfw"
URLS = ["https://techfortworth.org/portfolio/"]
RENDER = False

_SKIP = ("linkedin.com", "facebook.com", "instagram.com", "techfortworth.org", "amazon.com")


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    cards: dict[str, list] = {}
    for el in soup.find_all("div", id=re.compile(r"^comp-\w+__item-")):
        cards.setdefault(el["id"].split("__item-")[1], []).append(el)
    out = []
    for parts in cards.values():
        texts, link = [], ""
        for el in parts:
            t = " ".join(el.get_text(" ", strip=True).replace("\u200b", "").split())
            if t:
                texts.append(t)
            for a in el.find_all("a", href=True):
                if not link and a["href"].startswith("http") and not any(d in a["href"] for d in _SKIP):
                    link = a["href"]
        if len(texts) < 3:
            continue
        desc = max(texts, key=len)
        if len(desc) < 60 or len(texts[0]) > 60:
            continue
        out.append({"company_name": texts[0], "company_url": link, "cohort": "TechFW founders showcase",
                    "description": desc[:197] + "…"})
    for h in soup.find_all("h4"):
        name = " ".join(h.get_text(" ", strip=True).replace("\u200b", "").split())
        if not name:
            continue
        link = ""
        for a in h.find_all_next("a", href=True, limit=1):
            text = a.get_text(strip=True).replace("\u200b", "")
            if text.startswith("http") and not any(d in text for d in _SKIP):
                link = text
        out.append({"company_name": name, "company_url": link, "cohort": "TechFW alumni"})
    return out
