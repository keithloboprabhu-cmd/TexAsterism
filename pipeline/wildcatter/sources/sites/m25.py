"""M25 (Chicago) portfolio logo grid; unannounced investments are skipped.
Where the logo alt text is a description, the name comes from the profile link slug."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "m25"
URLS = ["https://m25vc.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.logo-item"):
        img = item.select_one("img.client-logo")
        if not img or not img.get("alt") or img["alt"].startswith("Unannounced"):
            continue
        st = text_of(item.select_one('[fs-cmsfilter-field="status"]'))
        status = {"Active": "active", "Exit": "exited", "Inactive": "unknown"}.get(st, "unknown")
        web = img.get("id", "")
        name = img["alt"].strip()
        link = item.select_one('a.logo-wrap[href^="/company/"]')
        if (len(name) > 40 or name.endswith(".")) and link:  # alt holds a description
            name = link["href"].rstrip("/").split("/")[-1].replace("-", " ").title()
        out.append({"company_name": name, "status": status,
                    "company_url": web if web.startswith("http") else ""})
    return out
