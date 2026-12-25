"""Interlock Partners (Dallas, with a New York office) portfolio. Squarespace summary list on
/companies: title, a sector line, a one-sentence description and a "Website" link per company.
The page gives no HQ and no active/exited signal (the dates shown are CMS post dates, not
investment dates, and are ignored)."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "interlock-partners"
URLS = ["https://interlock.vc/companies"]
RENDER = False


def _short(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 3].rsplit(" ", 1)[0] + "…"


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select("div.summary-item"):
        a = item.select_one("a.summary-title-link")
        if not a:
            continue
        paras = item.select(".summary-excerpt p")
        site = next((x["href"] for p in paras for x in p.find_all("a", href=True) if x["href"].startswith("http")), "")
        texts = [p.get_text(" ", strip=True) for p in paras if not p.find("a")]
        texts = [t for t in texts if t]
        sector = texts[0] if len(texts) > 1 and len(texts[0]) < 60 and not texts[0].endswith(".") else ""
        desc = texts[-1] if texts and texts[-1] != sector else ""
        out.append({"company_name": a.get_text(" ", strip=True), "company_url": site, "sector": sector,
                    "status": "unknown", "description": _short(desc)})
    return out
