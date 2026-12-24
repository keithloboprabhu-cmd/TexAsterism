"""Wild Basin Investments (Austin) "Selected Portfolio" on its one-page site: two groups,
"Current" (-> active, note = sector) and "Selected Exits" (-> exited, note = exit detail).
The firm calls the list "selected", so it is not its whole history. Links that point at a social
profile instead of a company site are dropped; tracking query strings are removed. No HQ shown."""
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "wild-basin-investments"
URLS = ["https://www.wildbasininvestments.com/"]
RENDER = False

NOT_COMPANY_SITES = ("linkedin.com", "twitter.com", "x.com", "facebook.com")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _clean(href: str) -> str:
    p = urlparse(href.strip())
    host = p.netloc.lower()
    if p.scheme not in ("http", "https") or any(host == s or host.endswith("." + s) for s in NOT_COMPANY_SITES):
        return ""
    return f"{p.scheme}://{p.netloc}/" if p.query else href.strip()


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for group in soup.select("div.portfolio-group"):
        label = _text(group.select_one(".portfolio-group-label")).lower()
        status = "exited" if "exit" in label else "active" if "current" in label else "unknown"
        for item in group.select("div.portfolio-item"):
            name_box = item.select_one(".portfolio-item-name")
            name = _text(name_box)
            if not name:
                continue
            a = name_box.select_one("a[href]")
            note = _text(item.select_one(".portfolio-item-note"))
            out.append({"company_name": name, "company_url": _clean(a["href"]) if a else "",
                        "status": status,
                        "sector": note if status == "active" else "",
                        "description": note[:200] if status != "active" else ""})
    return out
