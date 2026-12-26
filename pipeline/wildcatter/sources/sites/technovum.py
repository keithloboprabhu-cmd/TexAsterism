"""TechNovum (UT Health San Antonio commercialization accelerator) — first cohort announcement.

A news story lists the cohort as "Name, what it is building" list items after "The companies
are:". Cohort year 2020 (story dated April 2020). No HQ is stated.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "technovum"
URLS = ["https://uthscsa.edu/research/stories/technovum-accelerator-researchers-graduates-8-new-companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    lead = soup.find(string=re.compile(r"The companies are"))
    lst = lead.find_parent().find_next("ul") if lead else None
    out = []
    for li in lst.find_all("li") if lst else []:
        text = " ".join(li.get_text(" ", strip=True).split())
        m = re.match(r"(.+?(?:, (?:Inc|LLC)\.?)?),\s+(?:an?\s+)?(.*)", text)
        if not m:
            continue
        out.append({"company_name": m.group(1).strip(), "cohort": "First cohort", "year": "2020",
                    "description": m.group(2).rstrip(";, and.")[:200]})
    return out
