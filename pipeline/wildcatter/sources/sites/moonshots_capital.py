"""Moonshots Capital (Austin / Los Angeles) portfolio. WordPress grid of `article.portfolio-item`
cards whose data attributes hold the name, website and one-line description. Each card is tagged
with the vehicle it was made from (Fund 1-4, Syndicate, or "Angel" = the partners' personal
investments before the funds); that tag is kept in the description so angel deals can be told
apart from fund deals. Cards labelled "Exit" (with an "Acquired by ..." note) -> exited, the rest
active. Links to social profiles, news articles or acquirer
blog posts (common on exited cards) are not used as company_url. No per-company HQ is shown."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "moonshots-capital"
URLS = ["https://moonshotscapital.com/portfolio/"]
RENDER = False

SOCIAL = ("linkedin.com", "twitter.com", "x.com", "facebook.com", "instagram.com")


def _is_social(href: str) -> bool:
    host = re.sub(r"^https?://", "", href).split("/")[0].lower()
    return any(host == s or host.endswith("." + s) for s in SOCIAL)


def _company_url(href: str, exited: bool) -> str:
    """Keep only links that look like a company home page. For exited companies the card often
    links to a news article or the acquirer's blog post instead; those are dropped."""
    p = urlparse(href)
    if p.scheme not in ("http", "https") or _is_social(href):
        return ""
    segments = [x for x in p.path.split("/") if x]
    if len(segments) >= 2 or (exited and segments):
        return ""
    return f"{p.scheme}://{p.netloc}/" if (segments or p.query or p.fragment) else href


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("div.portfolio-grid article.portfolio-item"):
        name = (art.get("data-title") or "").strip() or _text(art.select_one("h3"))
        if not name:
            continue
        vehicle = _text(art.select_one(".featured-portfolio-hover--categories"))
        labels = [_text(s) for s in art.select(".portfolio-info-header-type .label")]
        exit_note = _text(art.select_one(".portfolio-exit-label"))
        ticker = (art.get("data-ipoticker") or "").strip()
        exited = "Exit" in labels or bool(exit_note)
        web = _company_url((art.get("data-url") or "").strip(), exited)
        tagline = " ".join((art.get("data-shorttitle") or "").split())
        extra = "; ".join(x for x in (exit_note, f"IPO: {ticker}" if ticker else "", vehicle,
                                      "Veteran-Led" if "Veteran-Led" in labels else "") if x)
        desc = f"{tagline} ({extra})" if tagline and extra else tagline or extra
        out.append({"company_name": name, "company_url": web,
                    "status": "exited" if exited else "active", "description": desc[:200]})
    return out
