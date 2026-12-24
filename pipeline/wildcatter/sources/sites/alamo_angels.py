"""Alamo Angels / Alamo Ventures (San Antonio angel network; alamoangels.com now points its
portfolio link at alamoventures.vc/success-stories).

The visible "Selected Portfolio" grid is logo-only with empty `alt` text, so the company name
is derived from the DOMAIN of the logo's link (e.g. vulcanelements.com -> "Vulcan Elements").
WORDS below only supplies word breaks / capitalisation for those domains; unknown domains fall
back to the capitalised domain label. Logos without a link have no recoverable name and are
skipped (one at the time of writing). "IPO", "Exited" and "Acquired by ..." badges set status.
HQ is filled only for companies whose "Featured Investments" paragraph on the same page says
"<Name>, headquartered in <City>, Texas". A hidden duplicate gallery on the page is ignored.
"""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "alamo-angels"
URLS = ["https://alamoventures.vc/success-stories/"]
RENDER = False

WORDS = {
    "vulcanelements": "Vulcan Elements", "spacex": "SpaceX", "samayhealth": "Samay Health",
    "altbionics": "Alt Bionics", "floatme": "FloatMe", "parlevelsystems": "Parlevel Systems",
    "bluegrassvascular": "Bluegrass Vascular", "supplypay": "SupplyPay",
    "liquetmedical": "Liquet Medical", "noleustechnologies": "Noleus Technologies",
}


def _name(href: str) -> str:
    host = (urlparse(href).hostname or "").lower().removeprefix("www.")
    label = host.split(".")[0]
    return WORDS.get(label, label.capitalize())


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    hq = {}
    for h in soup.find_all("h3"):
        for p in h.find_next_siblings("p"):
            m = re.match(r"\s*(.+?), headquartered in ([A-Z][\w .]+?), Texas\b", p.get_text(" ", strip=True))
            if m and m.group(1).lower() == h.get_text(" ", strip=True).lower():
                hq[m.group(1).lower()] = m.group(2)
    out = []
    for item in soup.select("div.jet-listing-grid__item"):
        a = item.find("a", href=True)
        if not a or not item.find("img"):
            continue
        name = _name(a["href"])
        badge = "; ".join(dict.fromkeys(t.get_text(" ", strip=True) for t in item.select(".elementor-widget-text-editor")))
        status = "exited" if re.search(r"\b(acquired|ipo|exited)\b", badge, re.I) else "active"
        city = hq.get(name.lower(), "")
        out.append({"company_name": name, "company_url": a["href"], "status": status,
                    "hq_city": city, "hq_state": "TX" if city else "",
                    "description": (badge + "; " if badge else "") + "name derived from link domain"})
    return out
