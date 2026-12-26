"""Kleiner Perkins (Menlo Park) partnerships table (each row carries a JSON record)."""
import json

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "kleiner-perkins"
URLS = ["https://kleinerperkins.com/partnerships/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for li in BeautifulSoup(html, "lxml").select("li.js-items[data-column]"):
        d = json.loads(li["data-column"])
        stage = d.get("stage") or ""
        out.append({"company_name": d.get("name", ""), "sector": (d.get("sector") or "").replace(",", "; "),
                    "first_investment_year": d.get("since") if str(d.get("since", "")).isdigit() else "",
                    "status": "exited" if stage in ("Acquired", "IPO") else "unknown"})
    return out
