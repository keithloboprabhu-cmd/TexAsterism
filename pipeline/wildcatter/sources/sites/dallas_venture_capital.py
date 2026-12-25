"""Dallas Venture Capital / DVC (Irving, TX; India office in Hyderabad) portfolio. Webflow CMS
list: each card has a logo, description, sector tags, "Investment Stage" and the fund vehicle
(Dallas Venture Capital or the predecessor Naya Ventures). Names are not on the list page, so
each company's own detail page on the investor's site (/portfolio/<slug>, ~30 pages) is read
for the name (h1), "Visit Site" link, "Headquarters Regions", and "Status" (Exit -> exited).
"Founded" on those pages is the company's founding year, not the investment year, and is not
used. Stage at investment and fund vehicle are appended to the description."""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ...fetch import Fetcher

KIND = "portfolio"
SLUG = "dallas-venture-capital"
URLS = ["https://www.dallasvc.com/portfolio"]
RENDER = False

US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC "
                "ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())


def _short(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 3].rsplit(" ", 1)[0] + "…"


def _labelled(soup, label: str) -> str:
    """Text of the element that follows a label such as 'Headquarters Regions' on a detail page."""
    node = soup.find(string=lambda t: t and t.strip() == label)
    if not node:
        return ""
    nxt = node.find_parent().find_next_sibling()
    return " ".join(nxt.get_text(" ", strip=True).split()) if nxt else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    f = Fetcher()
    out = []
    for card in soup.select("div.porfolio-filter_card-item"):
        link = card.select_one("a.porfolio-filter_card-link[href]")
        if not link:
            continue
        durl = urljoin(url, link["href"])
        desc = card.select_one(".portfolio-filter_card-subtitle")
        desc = desc.get_text(" ", strip=True) if desc else ""
        sector = card.select_one(".portfolio-filter_card-tag")
        sector = " ".join(sector.get_text(" ", strip=True).replace("\u200b", "").split()) if sector else ""
        stage = card.select_one(".portfolio-filter_card-flex p.text-weight-semibold")
        stage = stage.get_text(" ", strip=True) if stage else ""
        funds = "/".join(dict.fromkeys(p.get_text(" ", strip=True) for p in card.select(".portfolio-fund_card-tag p")))
        r = f.get(durl)
        if r.status != 200:
            continue
        d = BeautifulSoup(r.text, "lxml")
        h1 = d.find("h1")
        name = " ".join(h1.get_text(" ", strip=True).split()) if h1 else ""
        if not name:
            continue
        site = next((a["href"] for a in d.find_all("a", href=True) if a.get_text(strip=True) == "Visit Site" and a["href"].startswith("http")), "")
        hq = _labelled(d, "Headquarters Regions")
        city = state = ""
        m = re.match(r"^([^,()]+),\s*([A-Z]{2}|texas)(?:,\s*(US|USA|United States))?$", hq, re.I)
        if m and (m.group(2).upper() in US_STATES or m.group(2).lower() == "texas"):
            city, state = m.group(1).strip(), "TX" if m.group(2).lower() == "texas" else m.group(2).upper()
        st = _labelled(d, "Status").lower()
        status = "exited" if st.startswith("exit") else "active" if st.startswith("active") else "unknown"
        extra = "; ".join(x for x in (f"Investment Stage: {stage}" if stage else "", f"via {funds}" if funds else "",
                                      f"HQ listed as {hq}" if hq and not city else "") if x)
        out.append({"company_name": name, "company_url": site, "hq_city": city, "hq_state": state, "status": status,
                    "sector": sector, "source_url": durl,
                    "description": _short(desc, max(60, 200 - len(extra) - 3)) + (f" [{extra}]" if extra else "")})
    return out
