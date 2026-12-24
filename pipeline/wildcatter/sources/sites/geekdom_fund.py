"""Geekdom Fund (San Antonio) investments page. WordPress "employees" grid reused for companies:
one grid of current investments, then a second grid under an "ACQUIRED" heading.
Names are taken exactly as the page captions them (some are abbreviations or misspelt on the
page, e.g. "ee", "Patien 10"); no HQ or sector is shown."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "geekdom-fund"
URLS = ["https://geekdomfund.com/investments/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for grid in soup.select("div.mk-employees"):
        head = grid.find_previous("h2", class_="title")
        acquired = bool(head and "acquired" in head.get_text(" ", strip=True).lower())
        for li in grid.select("li.mk-employee-item"):
            name = li.select_one("span.team-member-name")
            if not name:
                continue
            a = li.find("a", href=True)
            out.append({"company_name": name.get_text(" ", strip=True),
                        "company_url": a["href"] if a and a["href"].startswith("http") else "",
                        "status": "exited" if acquired else "active",
                        "description": "Listed under 'Acquired'" if acquired else ""})
    return out
