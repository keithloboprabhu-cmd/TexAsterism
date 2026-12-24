"""Bios Partners (Fort Worth) portfolio. WordPress page with one modal per company under two
headings: "Portfolio Companies" (active) and "Acquired/Exited Portfolio Companies" (exited).
Each modal has a modality label (used as sector), a description that starts with the bold
company name, and a "Visit Their Site" button. The button link is dropped when its host does
not resemble the company name (one exit links to the acquirer's press release). No HQ given."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "bios-partners"
URLS = ["https://biospartners.com/portfolio/"]
RENDER = False


def _short(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 3].rsplit(" ", 1)[0] + "…"


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out, status = [], "active"
    for el in soup.select("h2, div.modal-body"):
        if el.name == "h2":
            status = "exited" if re.search(r"acquired|exited", el.get_text(), re.I) else "active"
            continue
        body = el.select_one(".wp-editor")
        if not body:
            continue
        btn = body.select_one("span.button")
        m = re.search(r"openInNewTab\(\"(https?://[^\"]+)\"", btn.get("onclick", "")) if btn else None
        if btn:
            btn.extract()
        text = " ".join(body.get_text(" ", strip=True).split())
        strong = body.find("strong")
        name = " ".join(strong.get_text(" ", strip=True).split()) if strong else ""
        if not name:
            mm = re.match(r"^(.{2,50}?)\s+(?:\(|is\b)", text)
            if not mm:
                continue
            name = mm.group(1)
        site = m.group(1) if m else ""
        if site and re.sub(r"[^a-z0-9]", "", name.lower())[:3] not in re.sub(r"[^a-z0-9]", "", urlparse(site).hostname or ""):
            site = ""
        sec = el.select_one(".icon-description")
        out.append({"company_name": name, "company_url": site, "status": status,
                    "sector": sec.get_text(" ", strip=True) if sec else "", "description": _short(text)})
    return out
