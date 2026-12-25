"""DivInc (Austin / Houston) accelerator portfolio.

Webflow CMS list, fully present in the static HTML: one card per *founder*, each naming the
company, the accelerator track (Women in Tech, Sports Tech, …) and the cohort number. Cards are
collapsed to one row per company (first card wins). The page gives no HQ city and no cohort
year, so those stay empty. Website links that point at social/profile sites are dropped.
"""
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "divinc"
URLS = ["https://www.divinc.org/portfolio"]
RENDER = False

_NOT_COMPANY_SITES = ("linkedin.com", "crunchbase.com", "facebook.com", "instagram.com", "twitter.com", "x.com")


def _field(item, name: str) -> str:
    el = item.select_one(f'[fs-list-field="{name}"]')
    return el.get_text(" ", strip=True) if el else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select(".cms_list-item"):
        name = _field(item, "make")
        if not name:
            continue
        track, cohort = _field(item, "Accelerator"), _field(item, "year")
        a = item.select_one(".card_price a[href]")
        site = a["href"].strip() if a else ""
        host = (urlparse(site).hostname or "").lower()
        if not site.startswith("http") or any(host == d or host.endswith("." + d) for d in _NOT_COMPANY_SITES):
            site = ""
        label = " – ".join(x for x in (f"Cohort {cohort}" if cohort else "", track) if x)
        out.append({"company_name": name, "company_url": site, "cohort": label, "sector": track})
    return out
