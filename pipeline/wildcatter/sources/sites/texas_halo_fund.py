"""Texas HALO Fund (Houston; the sidecar funds of the Houston Angel Network) portfolio.
One hand-edited WordPress table: each row has a logo cell and a text cell that starts with
the company name (bold and/or linked, not consistently), a description, then "City, ST",
"Invested <Month Year>", optionally "Exited <Month Year>" and the fund number.
Name = the bold/linked text that opens the cell; where neither exists, the words before the
first verb ("... has/is/offers/provides ..."). HQ is taken only when a single "City, ST" is
stated (two-city and non-US entries stay empty). status = exited when the row says "Exited";
the page never says a company is still active, so other rows are unknown."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "texas-halo-fund"
URLS = ["https://www.texashalofund.com/texas-halo-fund-ii/halo-ii-portfolio/"]
RENDER = False

VERBS = r"(?:has|is|offers|provides|addresses|uses|makes|performs|supports|allows|aggregates)"
CITY = r"((?:St\. )?[A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+){0,2}),\s*([A-Z]{2})"
META = r"(?:I\s?nvested|Exited|Funds?\s+[IVX]+)"


def _short(text: str, n: int = 200) -> str:
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[0]
    if len(first) <= n:
        return first
    return first[: n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def _squash(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _name(td, text: str) -> str:
    squashed = _squash(text)
    cands = [el.get_text("", strip=True) for el in td.find_all(["strong", "b", "a"])]
    cands = [c for c in cands if c and squashed.startswith(_squash(c))]
    if cands:
        name = max(cands, key=len)
        # re-read the name from the visible text so stray markup splits ("Im munoGenesis") vanish
        return name.strip(" ,")
    link = next((a.get_text("", strip=True) for a in td.find_all("a", href=True) if a.get_text(strip=True)), "")
    if link:
        return link.strip(" ,")
    m = re.match(rf"^(.+?)\s+{VERBS}\b", text)
    if not m:
        return ""
    return re.split(r"[’']s\s", m.group(1))[0].strip(" ,")


def _url(tr, td, name: str) -> str:
    def ok(h):
        return h.startswith("http") and "texashalofund.com" not in h
    text_links = [a["href"].strip() for a in td.find_all("a", href=True) if ok(a["href"])]
    other = [a["href"].strip() for a in tr.find_all("a", href=True) if ok(a["href"]) and a["href"].strip() not in text_links]
    key = re.sub(r"[^a-z0-9]", "", name.lower())[:6]
    for href in text_links + other:  # prefer a link whose host matches the name (rows have copy-paste slips)
        host = re.sub(r"[^a-z0-9]", "", (urlparse(href).hostname or "").lower())
        if key and key in host:
            return href
    return (text_links or other or [""])[0]


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for tr in soup.select("table tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        td = max(tds, key=lambda t: len(t.get_text(strip=True)))
        text = " ".join(td.get_text(" ", strip=True).replace("\u200b", "").split())
        name = _name(td, text)
        if not name or len(text) < 40:
            continue
        meta = re.search(META, text)
        body, tail = (text[:meta.start()], text[meta.start():]) if meta else (text, "")
        city = state = ""
        ems = [" ".join(e.get_text(" ", strip=True).split()) for e in td.find_all("em")]
        exact = [m for m in (re.fullmatch(CITY, e) for e in ems) if m]
        if len(exact) == 1:
            city, state = exact[0].group(1), exact[0].group(2)
        elif not exact:
            m = re.search(CITY + r"\s*$", body)
            if m and not re.search(r"\band\s*$", body[:m.start()]):
                city, state = m.group(1), m.group(2)
        inv = re.search(r"I\s?nvested\s+[A-Z][a-z]+\s+((?:19|20)\d{2})", tail)
        out.append({"company_name": name, "company_url": _url(tr, td, name), "hq_city": city, "hq_state": state,
                    "status": "exited" if re.search(r"\bExited\s+[A-Z][a-z]+\s+\d{4}", tail) else "unknown",
                    "description": _short(body), "first_investment_year": inv.group(1) if inv else ""})
    return out
