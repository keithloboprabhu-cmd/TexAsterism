"""UT Health San Antonio (UTHSCSA) start-up portfolio.

One rich-text block: an <h3> year heading followed by one <p> per company ("Name – what it
does"). The year is the one the page groups the company under. Acquisition notes in the name
("(Acquired, 2007, Volcano)") are moved to the description. No HQ is stated.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "uthscsa-startups"
URLS = ["https://oisp.uthscsa.edu/start-up-companies-success-stories/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, year = [], ""
    for el in soup.select("div.wpb_wrapper h3, div.wpb_wrapper p"):
        text = " ".join(el.get_text(" ", strip=True).replace("\xa0", " ").split())
        if el.name == "h3":
            year = text if re.fullmatch(r"(19|20)\d\d", text) else year
            continue
        if not year or not text:
            continue
        parts = re.split(r"\s*[–—]\s*", text, maxsplit=1)
        name, desc = parts[0].strip(), parts[1].strip() if len(parts) > 1 else ""
        note = re.search(r"\((Acquired[^)]*)\)", name)
        if note:
            name = name.replace(note.group(0), "").strip()
            desc = f"[{note.group(1)}] {desc}"
        name = re.sub(r"\s+([,.])", r"\1", name).strip(" .,~") if name.endswith("~") else re.sub(r"\s+([,.])", r"\1", name)
        if not name or len(name) > 80:
            continue
        a = el.find("a", href=True)
        href = a["href"] if a else ""
        if not href.startswith("http") or any(d in href for d in ("businesswire", "linkedin.com", "news", "crunchbase")):
            href = ""
        out.append({"company_name": name, "company_url": href, "cohort": f"UTHSA startup {year}", "year": year,
                    "description": desc[:197] + "…" if len(desc) > 200 else desc})
    return out
