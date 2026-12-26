"""gener8tor / gBETA — companies from the accelerator's Texas-city cohorts only.

The portfolio grid is rendered by JavaScript: each card has a company name, a program label such
as "gBETA Houston Fall 2020" and a website link. Only cards whose program label names a Texas
city are kept. The grid states no HQ.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "gener8tor-texas"
URLS = ["https://www.gener8tor.com/portfolio"]
RENDER = True

_TX = re.compile(r"Houston|Dallas|Austin|San Antonio|Fort Worth|El Paso|Lubbock|Texas|Waco|McAllen|Corpus Christi|Arlington", re.I)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("div.card"):
        n = card.select_one(".company-name")
        p = card.select_one(".program-name")
        if not n or not p or not _TX.search(p.get_text()):
            continue
        program = " ".join(p.get_text(" ", strip=True).split())
        y = re.search(r"20\d\d", program)
        a = card.select_one("a.card-link-icon[href]")
        href = a["href"].strip() if a else ""
        out.append({"company_name": n.get_text(" ", strip=True), "company_url": href if href.startswith("http") else "",
                    "cohort": program, "year": y.group(0) if y else ""})
    return out
