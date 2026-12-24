"""Perot Jain (Dallas) portfolio. WordPress grid of logo cards: each card shows only a logo,
a one-line description and a "LEARN MORE" link, so the display name is not in the page text.
Names come from the site's own public WordPress REST listing of the same `portfolio` post type
(/wp-json/wp/v2/portfolio), matched to each card by the logo alt text, logo file name or link
domain; a card that cannot be matched falls back to its cleaned alt text. Sector is the site's
own filter category from the same listing. Titles such as "Blink (Gefen)" / "Gatik (PJA)" carry
a site-internal vehicle tag; the tag is moved out of the name into the description.
The page gives no HQ and no active/exited signal, so those stay empty/unknown. The list
includes venture funds Perot Jain backs (category "Fund")."""
import html as _html
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "perot-jain"
URLS = ["https://perotjain.com/portfolio/"]
RENDER = False
API = "https://perotjain.com/wp-json/wp/v2/"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _titles() -> list[dict]:
    f = Fetcher()
    cats = {c["id"]: _html.unescape(c["name"]) for c in f.get(API + "portfolio_categories?per_page=100").json()}
    out = []
    for p in f.get(API + "portfolio?per_page=100").json():
        raw = _html.unescape(p["title"]["rendered"]).strip()
        m = re.match(r"^(.*?)\s*\(([^)]+)\)$", raw)
        name, tag = (m.group(1), m.group(2)) if m else (raw, "")
        sector = "; ".join(cats[c] for c in p.get("portfolio_categories", []) if c in cats and cats[c] != "Featured")
        out.append({"name": name, "tag": tag, "sector": sector, "key": _norm(name)})
    return out


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    titles = _titles()
    used, out = set(), []
    for card in soup.select("section.portfolio-cards article.single-card"):
        img, a, p = card.find("img"), card.find("a", href=True), card.find("p")
        alt = re.sub(r"\blogo\b", " ", (img.get("alt") or "").replace("-", " "), flags=re.I).strip() if img else ""
        href = a["href"] if a else ""
        host = (urlparse(href).hostname or "").removeprefix("www.")
        stem = re.sub(r"\.\w+$", "", img["src"].split("/")[-1]) if img else ""
        keys = [k for k in (_norm(alt), _norm(host.rsplit(".", 1)[0]), _norm(re.sub(r"logo.*$", "", stem, flags=re.I))) if len(k) >= 3]
        best = None
        for i, t in enumerate(titles):
            if i in used or len(t["key"]) < 3:
                continue
            score = max((min(len(k), len(t["key"])) for k in keys
                         if k == t["key"] or t["key"] in k or k in t["key"]
                         or (len(k) >= 5 and t["key"].startswith(k[:-1]))), default=0)  # alt "World" vs title "Worlds"
            if score and (best is None or score > best[0]):
                best = (score, i)
        rec = {"company_url": href, "status": "unknown"}
        desc = " ".join(p.get_text(" ", strip=True).split()) if p else ""
        if best:
            used.add(best[1])
            t = titles[best[1]]
            rec.update(company_name=t["name"], sector=t["sector"])
            if t["tag"]:
                desc = f"{desc} [listed as {t['name']} ({t['tag']})]"
        elif alt:
            rec["company_name"] = alt.title() if alt.islower() else alt
        else:
            continue
        rec["description"] = desc if len(desc) <= 200 else desc[:197].rsplit(" ", 1)[0] + "…"
        out.append(rec)
    return out
