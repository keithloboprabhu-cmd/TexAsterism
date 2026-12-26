"""TechFW (Fort Worth incubator/accelerator) — founders showcase and alumni.

"Our Founders" is a Wix repeater (one item per company: name, founder, description, link);
items are grouped by their repeater id suffix and founder names are not stored. "Alumni" is a
list of <h4> (once <h3>) names, most followed by a link whose *text* is the company URL (several
hrefs on the page point at the wrong site, so the text is used). Entries with no link stay empty.
No HQ or year is stated.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "techfw"
URLS = ["https://techfortworth.org/portfolio/"]
RENDER = False

_SKIP = ("linkedin.com", "facebook.com", "instagram.com", "techfortworth.org", "amazon.com")


def _clean(el) -> str:
    return " ".join(el.get_text(" ", strip=True).replace("\u200b", "").split())


def _own_link(heading) -> str:
    """The URL written out between this alumni heading and the next one, in the same column.

    Never looks past the next heading, so an entry without a link stays without one.
    """
    node = heading
    while node is not None and node.name != "div":
        node = node.parent
    for sib in node.find_next_siblings() if node is not None else []:
        if any(_clean(h) for h in sib.find_all(["h2", "h3", "h4"])):
            break
        for a in sib.find_all("a", href=True):
            text = a.get_text(strip=True).replace("\u200b", "")
            if text.startswith("http") and not any(d in text for d in _SKIP):
                return text
    return ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    item = re.compile(r"^comp-\w+__item-")
    cards: dict[str, list] = {}
    for el in soup.find_all("div", id=item):
        if el.find("div", id=item):  # the item's outer box repeats all of its text
            continue
        cards.setdefault(el["id"].split("__item-")[1], []).append(el)
    out = []
    for parts in cards.values():
        texts, link = [], ""
        for el in parts:
            t = _clean(el)
            if t:
                texts.append(t)
            for a in el.find_all("a", href=True):
                if not link and a["href"].startswith("http") and not any(d in a["href"] for d in _SKIP):
                    link = a["href"]
        if len(texts) < 3:
            continue
        desc = max(texts[1:], key=len)
        if len(desc) < 60 or len(texts[0]) > 60:
            continue
        out.append({"company_name": texts[0], "company_url": link, "cohort": "TechFW founders showcase",
                    "description": desc[:197] + "…" if len(desc) > 200 else desc})
    for h in soup.find_all(["h3", "h4"]):  # one alumni name on the page is an <h3>
        name = _clean(h)
        if name:
            out.append({"company_name": name, "company_url": _own_link(h), "cohort": "TechFW alumni"})
    return out
