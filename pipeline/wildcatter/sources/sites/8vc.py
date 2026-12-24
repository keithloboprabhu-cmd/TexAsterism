"""8VC (Austin / San Francisco) portfolio. Webflow CMS grid split over two lists (100 + rest) on
/companies; each card has the name, description, website link and a stage tag ("Exited" -> exited,
anything else -> active). Sector ("industry"), "Region" (HQ as 8VC states it) and fund are only on
each company's page on 8vc.com, so those pages are fetched too (cached, rate-limited).
Region is used as HQ only when it reads "City, ST"; other values ("Israel", "Bay Area") are kept
in the description instead of being forced into city/state. Stage and fund go in the description."""
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "8vc"
URLS = ["https://www.8vc.com/companies"]
RENDER = False

SOCIAL = ("linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com", "8vc.com")


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _is_social(href: str) -> bool:
    host = urlparse(href).netloc.lower()
    return any(host == s or host.endswith("." + s) for s in SOCIAL)


def _detail(fetcher: Fetcher, detail_url: str) -> dict:
    try:
        r = fetcher.get(detail_url)
    except Exception:
        return {}
    if r.status != 200:
        return {}
    soup = BeautifulSoup(r.text, "lxml")
    info = {}
    for cell in soup.select("div.info-cell"):
        if "w-condition-invisible" in (cell.get("class") or []):
            continue
        label = _text(cell.select_one(".info-cell_small-text")).lower()
        value = _text(cell.select_one(".heading-small-h4"))
        if label and value:
            info[label] = value
    info["industry"] = "; ".join(dict.fromkeys(
        _text(t) for t in soup.select(".companies-tags-list [fs-cmsfilter-field=industry]") if _text(t)))
    return info


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    fetcher = Fetcher()
    out = []
    for item in soup.select("div.companies-collection_wrapper div.companies-collection_item"):
        name = _text(item.select_one("[fs-cmsfilter-field=name]"))
        if not name:
            img = item.select_one("img.company-logo_image[alt]")
            name = (img["alt"] if img else "").strip()
        if not name:
            continue
        stage = _text(item.select_one("[fs-cmsfilter-field=stage]"))
        web = detail_url = ""
        for a in item.select("a.card-link[href]"):
            href = a["href"].strip()
            if href.startswith("/companies/"):
                detail_url = urljoin(url, href)
            elif href.startswith("http") and not _is_social(href) and not web:
                web = href
        info = _detail(fetcher, detail_url) if detail_url else {}
        city = state = ""
        region = info.get("region", "")
        m = re.fullmatch(r"(.+?),\s*([A-Z]{2})", region)
        if m:
            city, state = m.group(1), m.group(2)
        stage = stage or info.get("stage", "")
        extra = "; ".join(x for x in (f"stage: {stage}" if stage else "",
                                      info.get("fund", ""),
                                      f"region: {region}" if region and not m else "") if x)
        text = _text(item.select_one(".card-description-text"))
        first = re.split(r"(?<=[a-z0-9\)])\.\s", text, maxsplit=1)[0]
        room = 197 - len(extra) if extra else 200
        if len(first) > room:
            first = first[: room - 3].rstrip() + "..."
        out.append({"company_name": name, "company_url": web, "hq_city": city, "hq_state": state,
                    "status": "exited" if stage.lower() == "exited" else "active",
                    "sector": info.get("industry", ""),
                    "description": f"{first} ({extra})" if first and extra else first or extra,
                    "source_url": detail_url or url})
    return out
