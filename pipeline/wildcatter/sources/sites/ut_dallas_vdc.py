"""UT Dallas Venture Development Center (Richardson) — resident companies.

Each resident is a media-and-text block: logo, linked bold name, one-line description. Email
links are not stored. No HQ or join year is stated per company.
"""
from bs4 import BeautifulSoup

KIND = "program"
SLUG = "ut-dallas-vdc"
URLS = ["https://venture.utdallas.edu/companies/"]
RENDER = False

# typos on the page -> the name its own description and URL write
_NAME_FIXES = {"Emtec Solution": "Emtech Solution"}


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for box in soup.select("div.wp-block-media-text.company"):
        p = box.select_one("div.wp-block-media-text__content p")
        if not p:
            continue
        tag = p.find(["a", "strong"])
        name = " ".join(tag.get_text(" ", strip=True).split()) if tag else ""
        a = p.find("a", href=True)
        href = a["href"].strip() if a else ""
        img = box.find("img", alt=True)
        if not name and img:
            name = img["alt"].strip()
        if not name:
            continue
        desc = " ".join(p.get_text(" ", strip=True).split())
        if desc.startswith(name):
            desc = desc[len(name):].strip()
        out.append({"company_name": _NAME_FIXES.get(name, name), "company_url": href if href.startswith("http") else "",
                    "cohort": "VDC resident", "description": desc[:197] + "…" if len(desc) > 200 else desc})
    return out
