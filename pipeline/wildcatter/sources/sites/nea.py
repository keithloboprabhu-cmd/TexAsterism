"""NEA (HQ Menlo Park area; offices stated on its site) portfolio. The page embeds a
schema.org ItemList of every company; no company locations are given."""
import json

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "nea"
URLS = ["https://www.nea.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for sc in BeautifulSoup(html, "lxml").find_all("script", type="application/ld+json"):
        data = json.loads(sc.string or "{}")
        if not isinstance(data, dict) or data.get("@type") != "ItemList":
            continue
        for li in data.get("itemListElement", []):
            item = li.get("item", {})
            note = (item.get("description") or "").strip()
            status = "exited" if note.startswith(("Acquired", "Public", "IPO")) else (
                "active" if note.startswith("Private") else "unknown")
            out.append({"company_name": item.get("name", ""), "status": status})
    return out
