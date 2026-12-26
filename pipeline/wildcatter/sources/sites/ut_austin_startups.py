"""UT Austin Discovery to Impact — the "select list" of UT-affiliated startups.

The cards are rendered by JavaScript: <h3> name, domain tags, last round, a "Website" link and a
one-line description. Contact links (personal emails) are ignored. No HQ is stated.
"""
from bs4 import BeautifulSoup

KIND = "program"
SLUG = "ut-austin-startups"
URLS = ["https://discoverytoimpact.utexas.edu/startups/"]
RENDER = True


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("li"):
        h = card.find("h3")
        web = next((a for a in card.find_all("a", href=True) if a.get_text(strip=True) == "Website"), None)
        if not h or not web:
            continue
        sectors = [li.get_text(" ", strip=True) for li in (h.find_next_sibling("ul") or card).find_all("li")]
        close = card.find(string=lambda s: s and s.strip() == "Close")
        desc = ""
        if close:
            strings = [s.strip() for s in card.stripped_strings]
            i = len(strings) - 1 - strings[::-1].index("Close")
            desc = " ".join(strings[i - 1].split()) if i else ""
        href = web["href"].split(" ")[0]
        out.append({"company_name": h.get_text(" ", strip=True), "company_url": href if href.startswith("http") else "",
                    "cohort": "UT Austin startup", "sector": "|".join(sectors[:3]),
                    "description": desc[:197] + "…" if len(desc) > 200 else desc})
    return out
