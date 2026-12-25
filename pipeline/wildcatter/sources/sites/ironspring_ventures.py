"""Ironspring Ventures (Austin) portfolio. WordPress grid: each card has the company name, a
one-line description and a value-chain filter class (build / design / distribute / operate).
HQ ("City, ST"), tags and the company website are only on each company's page on ironspring.com
(Elementor blockquotes: "City, ST / Founded: YYYY" and "Tag | Tag | Tag"), so those pages are
fetched too (cached, rate-limited). Non-US locations ("Monterrey, MX") are kept as text in the
description, not as hq_state. The page shows no exit flags, so status is "unknown"."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "ironspring-ventures"
URLS = ["https://ironspring.com/portfolio-companies/"]
RENDER = False

SKIP_HOSTS = ("linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com", "youtube.com",
              "ironspring.com", "wpengine.com")
STAGES = {"build", "design", "distribute", "operate"}
US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
                "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _tag(t: str) -> str:
    """The site's tags are typed in mixed case ("TRansport & Logistics"); normalise the casing."""
    fixed = {"ai": "AI", "saas": "SaaS"}
    return " ".join(fixed.get(w.lower(), w.capitalize()) for w in t.split())


def _skip(href: str) -> bool:
    host = urlparse(href).netloc.lower()
    return any(host == s or host.endswith("." + s) for s in SKIP_HOSTS)


def _detail(fetcher: Fetcher, detail_url: str) -> dict:
    try:
        r = fetcher.get(detail_url)
    except Exception:
        return {}
    if r.status != 200:
        return {}
    soup = BeautifulSoup(r.text, "lxml")
    rec = {}
    for q in soup.select("p.elementor-blockquote__content"):
        lines = [l.strip() for l in q.get_text("\n").splitlines() if l.strip()]
        if any(l.lower().startswith("founded") for l in lines):
            m = re.fullmatch(r"(.+?),\s*([A-Za-z]{2})", lines[0]) if lines else None
            if m and m.group(2).upper() in US_STATES:
                city = m.group(1).strip()
                rec["hq_city"], rec["hq_state"] = (city.title() if city.isupper() else city), m.group(2).upper()
            elif lines and not lines[0].lower().startswith("founded"):
                rec["hq_other"] = lines[0]  # non-US location, kept as text only
        elif len(lines) == 1 and " | " in lines[0]:
            rec["sector"] = "; ".join(_tag(t) for t in lines[0].split("|") if t.strip())
    for a in soup.select(".elementor-social-icons-wrapper a[href]"):
        href = a["href"].strip()
        if href.startswith("http") and not _skip(href):
            rec["company_url"] = href
            break
    return rec


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    fetcher = Fetcher()
    full = {}  # full-length descriptions live in the hidden popups; the cards truncate them
    for pop in soup.select("div.gs_p_popup div.gs_p_popup_content"):
        full[_text(pop.select_one("h2"))] = _text(pop.select_one("p"))
    out = []
    for card in soup.select("div.gs_p_portfolio div.single-gsp"):
        name = _text(card.select_one("h2"))
        if not name:
            continue
        link = card.select_one("a.gs_p_link[href]")
        rec = _detail(fetcher, link["href"]) if link else {}
        chain = "; ".join(c.capitalize() for c in (card.get("class") or []) if c in STAGES)
        rec.setdefault("sector", chain)
        desc = full.get(name) or _text(card.select_one("figcaption p"))
        other = rec.pop("hq_other", "")
        if other:
            desc = f"{desc[: 190 - len(other)]} (HQ: {other})"
        rec.update({"company_name": name, "status": "unknown", "description": desc[:200]})
        out.append(rec)
    # Detail pages are cloned from one another and a few still carry the previous company's
    # website link. If several companies share a link, keep it only where the name matches the host.
    counts = {}
    for r in out:
        if r.get("company_url"):
            counts[r["company_url"]] = counts.get(r["company_url"], 0) + 1
    for r in out:
        u = r.get("company_url", "")
        if u and counts[u] > 1:
            host = re.sub(r"[^a-z0-9]", "", urlparse(u).netloc.lower())
            if re.sub(r"[^a-z0-9]", "", r["company_name"].lower()) not in host:
                r["company_url"] = ""
    return out
