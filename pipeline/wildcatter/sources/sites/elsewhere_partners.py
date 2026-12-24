"""Elsewhere Partners (Austin) portfolio. Craft CMS page with two logo grids. Only the "Current
Portfolio" grid (tiles tagged "current" / "acquired") is the firm's own portfolio and is parsed;
the "Previous Experience" grid lists companies the team worked with before the firm existed and is
deliberately left out. Tiles are logos only, so each company's page on the investor's site is
fetched (cached, rate-limited) for the name (page <title>), description, "Date Invested" year and
website link. No per-company HQ is shown."""
import re

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "elsewhere-partners"
URLS = ["https://elsewhere.partners/portfolio"]
RENDER = False

SOCIAL = ("linkedin.com", "twitter.com", "x.com", "facebook.com", "elsewhere.partners")


def _is_social(href: str) -> bool:
    host = re.sub(r"^https?://", "", href).split("/")[0].lower()
    return any(host == s or host.endswith("." + s) for s in SOCIAL)


def _detail(fetcher: Fetcher, detail_url: str) -> dict:
    try:
        r = fetcher.get(detail_url)
    except Exception:
        return {}
    if r.status != 200:
        return {}
    soup = BeautifulSoup(r.text, "lxml")
    rec = {}
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if "|" in title:
        rec["company_name"] = title.split("|", 1)[1].strip()
    area = soup.select_one("div.text-area")
    if not area:
        return rec
    p = area.find("p")
    if p and not p.find("a"):
        rec["description"] = " ".join(p.get_text(" ", strip=True).split())
    for li in area.select("ul.info-list li"):
        label = li.find("strong")
        if label and "date invested" in label.get_text(" ", strip=True).lower():
            y = re.search(r"\b(19|20)\d{2}\b", li.get_text(" ", strip=True))
            if y:
                rec["first_investment_year"] = y.group(0)
    for a in area.select("p a[href]"):
        if a["href"].startswith("http") and not _is_social(a["href"]):
            rec["company_url"] = a["href"].strip()
            break
    return rec


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    section = soup.select_one("section#current-companies")
    if not section:
        return []
    fetcher = Fetcher()
    out = []
    for a in section.select("a.item[href]"):
        tag = a.get_text(" ", strip=True).lower()
        status = "exited" if "acquired" in tag else "active" if "current" in tag else "unknown"
        rec = _detail(fetcher, a["href"])
        if not rec.get("company_name"):
            # fall back to the link slug (logo-only tile)
            rec["company_name"] = a["href"].rstrip("/").split("/")[-1].replace("-", " ").title()
        desc = rec.get("description", "")
        first = re.split(r"(?<=[a-z0-9\)])\.\s", desc, maxsplit=1)[0]
        rec["description"] = (first if len(first) <= 200 else first[:197].rstrip() + "...")
        rec["status"] = status
        rec["source_url"] = a["href"]
        out.append(rec)
    return out
