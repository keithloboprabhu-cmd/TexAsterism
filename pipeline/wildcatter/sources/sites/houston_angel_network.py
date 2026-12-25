"""Houston Angel Network portfolio. Webflow tabs ("All Industries" plus one tab per industry);
each tile is a link to the company site with a background logo and a short overlay blurb.
The page prints NO company names: the name is derived from the logo file name (hash prefix,
extension and "_logo"/"edited" suffixes removed). Most files are named for the company
("Steelhead Composites.jpg"); a minority are squashed lower-case tokens ("marsmaterials_logo")
which come out as one title-cased word — treat those names as approximate and rely on the URL.
Sector is the industry tab a tile appears under (the "All" tab is capped at 100 tiles, so the
industry tabs are read too). Tiles pointing to the same site are merged. The page gives no
HQ and no active/exited signal, so status is unknown."""
import re
from urllib.parse import unquote, urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "houston-angel-network"
URLS = ["https://www.houstonangelnetwork.org/portfolio"]
RENDER = False


def _name_from_logo(style: str) -> str:
    m = re.search(r'url\("([^"]+)"\)', style or "") or re.search(r"url\('?([^')]+)", style or "")
    if not m:
        return ""
    fn = unquote(m.group(1).rsplit("/", 1)[-1])
    fn = re.sub(r"^[0-9a-f]{24}_", "", fn)                      # Webflow asset hash
    fn = re.sub(r"(\s*\.(webp|png|jpe?g|svg|gif))+$", "", fn, flags=re.I)
    fn = re.sub(r"^\d{6,}[-_]", "", fn)                          # upload timestamp
    fn = re.sub(r"[-_ ](logo([-_ ]color)?|edited)$", "", fn, flags=re.I)
    fn = " ".join(fn.replace("_", " ").split())
    return " ".join(w[:1].upper() + w[1:] for w in fn.split()) if fn.islower() else fn


def _key(href: str, name: str) -> str:
    host = (urlparse(href).hostname or "").lower().removeprefix("www.")
    return host or "name:" + re.sub(r"[^a-z0-9]", "", name.lower())


def _quality(name: str) -> tuple:
    """Prefer names that look like written names (spaces / mixed case) over squashed tokens."""
    return (" " in name, name != name.title() or " " in name, len(name))


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    merged: dict[str, dict] = {}
    for pane in soup.select(".w-tab-pane"):
        tab = (pane.get("data-w-tab") or "").strip()
        sector = "" if tab.lower().startswith("all") else tab
        for item in pane.select(".companies__item"):
            a = item.find("a", href=True)
            logo = item.select_one(".comanies__logo")
            name = _name_from_logo(logo.get("style", "")) if logo else ""
            if not a or not name:
                continue
            href = a["href"].strip()
            href = href if href.startswith("http") and "hugedomains.com" not in href else ""
            blurb = item.select_one(".companies__overlay")
            rec = merged.setdefault(_key(href, name), {"company_name": name, "company_url": href,
                                                       "status": "unknown", "sector": "", "description": ""})
            if _quality(name) > _quality(rec["company_name"]):
                rec["company_name"] = name
            if sector and sector not in rec["sector"].split("|"):
                rec["sector"] = "|".join(filter(None, [rec["sector"], sector]))
            if blurb and not rec["description"]:
                rec["description"] = " ".join(blurb.get_text(" ", strip=True).split())[:200]
    return list(merged.values())
