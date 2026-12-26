"""Matrix (San Francisco / Boston) portfolio name list with websites."""
from bs4 import BeautifulSoup

from ._outstate_common import text_of

KIND = "portfolio"
SLUG = "matrix-partners"
URLS = ["https://www.matrix.vc/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select("div.collection-item.bottom-margin-0-25"):
        a = item.select_one("a.text-size-large")
        if not a:
            continue
        cats = [text_of(c) for c in item.select('[fs-list-field="category"]')]
        href = a.get("href", "")
        out.append({"company_name": text_of(a), "company_url": href if href.startswith("http") else "",
                    "status": "exited" if {"IPO", "Acquired"} & set(cats) else "unknown",
                    "sector": "; ".join(c for c in cats if c not in ("IPO", "Acquired"))})
    return out
