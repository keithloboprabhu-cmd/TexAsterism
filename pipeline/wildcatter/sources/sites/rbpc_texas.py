"""Rice Business Plan Competition (Houston) — participating teams from Texas universities only.

Each year's page has a "Startup / University" table. The competition is international, so only
rows whose university is in Texas are kept; a team's university is not a stated HQ, so HQ stays
empty. The 2023 table carries extra link columns. The year comes from the page URL.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "rbpc-texas"
URLS = ["https://rbpc.rice.edu/2026/look-back-2026-startups", "https://rbpc.rice.edu/2025/startups",
        "https://rbpc.rice.edu/2024/startups", "https://rbpc.rice.edu/2023/startups",
        "https://rbpc.rice.edu/2022-startups", "https://rbpc.rice.edu/2021-Competition/2021-startups"]
RENDER = False

_TX = re.compile(r"Texas|^Rice\b|University of Houston|Baylor|Southern Methodist|\bSMU\b|"
                 r"\bUT (Austin|Dallas|Southwestern|Arlington|San Antonio|El Paso)|University of North Texas", re.I)


def parse(html: str, url: str) -> list[dict]:
    year = re.search(r"/(20\d\d)", url).group(1)
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tr in soup.select("table tr"):
        cells = tr.find_all(["td", "th"])
        if len(cells) < 2:
            continue
        name = re.sub(r"\(\s*web\s*\)", "", cells[0].get_text(" ", strip=True), flags=re.I).strip()
        uni = " ".join(cells[1].get_text(" ", strip=True).split())
        if not name or not _TX.search(uni):
            continue
        a = cells[0].find("a", href=True)
        href = a["href"].strip() if a else ""
        if not href.startswith("http") or any(d in href for d in ("linkedin.com", "youtube.com", "rice.edu")):
            href = ""
        out.append({"company_name": name, "company_url": href, "cohort": f"RBPC {year}", "year": year,
                    "description": f"Student-led team from {uni} at the Rice Business Plan Competition."})
    return out
