"""Green Park & Golf Ventures (Dallas; also Houston and Austin offices) "Representative
Investments" page. Squarespace image blocks with captions grouped under h3 headings (Medical
Devices, Therapeutics, Diagnostic, Consumer Health, Health IT, Tech/SaaS, Exits). The heading is
the sector; companies under "Exits" are status=exited (their sector is then not stated).
The name is the bold first line of the caption; a few captions have no name line, so the name
is the leading words of the description before "is"/"builds". The link is kept only when it
agrees with the link text or the company name (one caption links to an unrelated domain).
No HQ is given."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "green-park-golf-ventures"
URLS = ["https://www.gpgventures.com/investments"]
RENDER = False


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _short(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 3].rsplit(" ", 1)[0] + "…"


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, section = [], ""
    for el in soup.select("h3, div.image-caption"):
        if el.name == "h3":
            section = el.get_text(" ", strip=True)
            continue
        paras = [p for p in el.find_all("p") if p.get_text(strip=True)]
        if not paras:
            continue
        link = el.find("a", href=True)
        texts = [" ".join(p.get_text(" ", strip=True).split()) for p in paras if not (p.find("a") and p.get_text(strip=True) == link.get_text(strip=True))] if link else \
                [" ".join(p.get_text(" ", strip=True).split()) for p in paras]
        ticker = next((t for t in texts if re.match(r"^(Nasdaq|NYSE)\s*:", t, re.I)), "")
        texts = [t for t in texts if t != ticker]
        strong = paras[0].find("strong")
        first = texts[0] if texts else ""
        if len(first) <= 45 and not re.search(r"\b(is|are|builds)\b", first):
            name, desc = first, " ".join(texts[1:])
        else:
            st = " ".join(strong.get_text(" ", strip=True).split()) if strong else ""
            m = re.match(r"^(.{2,40}?),?\s+(?:is|builds)\b", first)
            if st and len(st) <= 45 and first.startswith(st) and not re.search(r"\b(is|builds)\b", st):
                name, desc = st, first[len(st):].strip()
            elif m:
                name, desc = m.group(1), first
            else:
                continue
        href = link["href"] if link else ""
        if href:
            host = _norm((urlparse(href).hostname or "").removeprefix("www."))
            shown = _norm(re.sub(r"^https?://(www\.)?", "", link.get_text(strip=True)).split("/")[0])
            if not (shown[:4] and shown[:4] in host) and _norm(name)[:4] not in host:
                href = ""
        if ticker:
            desc = f"{desc} ({ticker})"
        out.append({"company_name": name, "company_url": href, "description": _short(desc),
                    "sector": "" if section.lower() == "exits" else section,
                    "status": "exited" if section.lower() == "exits" else "active"})
    return out
