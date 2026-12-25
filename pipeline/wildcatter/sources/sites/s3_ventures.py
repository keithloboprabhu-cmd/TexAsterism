"""S3 Ventures (Austin) portfolio. Squarespace summary grid; company name is only in the
link slug and logo file, so the display name is derived from the slug."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "s3-ventures"
URLS = ["https://www.s3vc.com/companies"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select("div.summary-item"):
        a = item.select_one("a.summary-title-link")
        if not a or not a.get("href"):
            continue
        slug = a["href"].strip("/").split("/")[-1]
        name = " ".join(w.upper() if len(w) <= 2 else w.capitalize() for w in slug.split("-"))
        lines = [l.strip() for l in (item.select_one(".summary-excerpt") or item).get_text("\n").splitlines() if l.strip()]
        sector = lines[0] if lines else ""
        city = state = ""
        for l in lines:
            m = re.match(r"^(.+?),\s*([A-Z]{2})$", l)
            if m:
                city, state = m.group(1), m.group(2)
        tags = "; ".join(dict.fromkeys(t.get_text(" ", strip=True) for t in item.select(".summary-metadata-item--tags a")))
        status = "exited" if re.search(r"\b(acq|ipo|merged)\b", tags, re.I) else "active"
        out.append({"company_name": name, "hq_city": city, "hq_state": state, "sector": sector,
                    "status": status, "description": (a.get_text(" ", strip=True).capitalize() + (f" ({tags})" if tags else ""))[:300]})
    return out
