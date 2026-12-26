"""Felicis (Menlo Park) portfolio. The page's schema.org ItemList gives each company's
website, one-line description and, for many, a location."""
import json

from bs4 import BeautifulSoup

from ._outstate_common import city_state

KIND = "portfolio"
SLUG = "felicis"
URLS = ["https://www.felicis.com/portfolio"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    for sc in BeautifulSoup(html, "lxml").find_all("script", type="application/ld+json"):
        data = json.loads(sc.string or "{}")
        if data.get("@type") == "CollectionPage":
            break
    else:
        return []
    out = []
    for li in data["mainEntity"]["itemListElement"]:
        c = li.get("item", {})
        city, state = city_state((c.get("location") or {}).get("name", ""))
        out.append({"company_name": c.get("name", ""), "company_url": c.get("url", ""), "status": "unknown",
                    "hq_city": city, "hq_state": state,
                    "description": " ".join((c.get("description") or "").split())[:200]})
    return out
