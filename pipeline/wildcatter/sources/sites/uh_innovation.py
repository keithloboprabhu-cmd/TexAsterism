"""University of Houston UH Innovation — startup companies (Technology Bridge / Innov8 Hub).

JavaScript-rendered cards: name, affiliation ("UH Startup", "Technology Bridge Community",
"Innov8 Hub Graduate"), description, "Founded: YYYY", industry and website. The page says most
tenants come from outside UH, so this is an incubator community, not a spinout list. No HQ.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "uh-innovation"
URLS = ["https://www.uh.edu/innovation/startups/companies/"]
RENDER = True


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article"):
        h = art.find("h2")
        if not h:
            continue
        aff = art.find("em")
        text = art.get_text(" ", strip=True)
        ind = re.search(r"Industry:\s*(.*?)\s*(?:Visit Website|$)", text)
        a = art.find("a", href=re.compile(r"^https?://"))
        paras = [p.get_text(" ", strip=True) for p in art.find_all("p") if not p.find(["em", "strong"])]
        desc = " ".join(max(paras, key=len, default="").split())
        # "Founded" is the company's founding year, not a program year, so it is not put in `year`
        out.append({"company_name": h.get_text(" ", strip=True), "company_url": a["href"] if a else "",
                    "cohort": aff.get_text(strip=True) if aff else "",
                    "sector": "|".join(x.strip() for x in ind.group(1).split(",")) if ind else "",
                    "description": desc[:197] + "…" if len(desc) > 200 else desc})
    return out
