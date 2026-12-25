"""Springdale Ventures (Austin) portfolio. Static grid of `article.pcard` brand cards with name,
one-line description, fund (I/II/III), category and, for exits, an "Exited" tag plus a short note.
The fund number is kept in the description; no per-company HQ or investment year is shown."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "springdale-ventures"
URLS = ["https://www.springdaleventures.com/portfolio/"]
RENDER = False


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select("article.pcard"):
        a = card.select_one(".pname a") or card.select_one(".pname")
        name = _text(a)
        if not name:
            continue
        web = (a.get("href") or "").strip() if a.name == "a" else ""
        tagline = _text(card.select_one(".pname + p") or card.select_one("div > p"))
        acq = card.select_one(".acq")
        exited = card.get("data-exit") == "1" or bool(acq and "exited" in _text(acq).lower())
        note = ""
        if acq:
            tag = acq.select_one(".tag-inline")
            if tag:
                tag.extract()
            note = _text(acq)
        fund = (card.get("data-fund") or "").strip()
        extra = "; ".join(x for x in (note, f"Fund {fund}" if fund else "") if x)
        out.append({"company_name": name, "company_url": web if web.startswith("http") else "",
                    "status": "exited" if exited else "active",
                    "description": (f"{tagline} ({extra})" if extra else tagline)[:200],
                    "sector": (card.get("data-cat") or "").strip()})
    return out
