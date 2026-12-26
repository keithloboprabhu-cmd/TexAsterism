"""Battery Ventures (Boston) "list of all companies": legal names only. An asterisk marks an
exit; parentheticals (ticker, acquirer or trade name) are moved into the description."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "battery-ventures"
URLS = ["https://www.battery.com/list-of-all-companies/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for p in BeautifulSoup(html, "lxml").select(".blog-article p"):
        text = " ".join(p.get_text(" ", strip=True).split())
        if not text or len(text) > 120 or text.startswith(("*", "All investments")):
            continue
        exited = text.endswith("*")
        text = text.rstrip("* ").strip()
        name, _, extra = text.partition(" (")
        out.append({"company_name": name.strip(" ,"), "status": "exited" if exited else "active",
                    "description": ("(" + extra)[:200] if extra else ""})
    return out
