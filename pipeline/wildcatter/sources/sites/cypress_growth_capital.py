"""Cypress Growth Capital (Dallas) portfolio. Royalty-based growth capital, so most positions
are not equity. The grid is logos only; each logo opens a lightbox (`#popup-<slug>`) that states
Headquarters, Sector, a description, Fund and Status (Active / Exited, with the exit route in
brackets). The company name appears only in the lightbox id slug, so the display name is taken
from the opening words of the description when they spell the slug (keeps the site's own
capitalisation, e.g. "VeilSun") and otherwise from the slug itself. Fund number and exit route
are appended to the description. No company links are shown."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "cypress-growth-capital"
URLS = ["https://www.cypressgrowthcapital.com/portfolio"]
RENDER = False


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _short(s: str, n: int = 200) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 3].rsplit(" ", 1)[0] + "…"


def _name(slug: str, desc: str) -> str:
    want, words = _norm(slug), desc.split()
    for k in range(1, min(6, len(words)) + 1):
        cand = " ".join(words[:k]).rstrip(",.:;")
        if _norm(cand) == want:
            return cand
    return " ".join(w.upper() if w in ("ai", "it", "hr", "us") else w.capitalize() for w in slug.split("-"))


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("a.lightbox-opener[href^='#popup-']"):
        box = soup.find(id=a["href"][1:])
        if box is None:
            continue
        slug = a["href"][len("#popup-"):]
        fields, desc = {}, ""
        for p in box.find_all("p"):
            t = " ".join(p.get_text(" ", strip=True).split())
            m = re.match(r"^(Headquarters|Sector|Fund|Status)\s*:\s*(.*)$", t)
            if m:
                fields[m.group(1)] = re.sub(r"^Fund\s+", "", m.group(2).strip()) if m.group(1) == "Fund" else m.group(2).strip()
            elif t and not desc:
                desc = t
        city = state = ""
        m = re.match(r"^(.+?),\s*([A-Z]{2})$", fields.get("Headquarters", ""))
        if m:
            city, state = m.group(1), m.group(2)
        st = fields.get("Status", "")
        status = "exited" if st.lower().startswith("exited") else "active" if st.lower().startswith("active") else "unknown"
        route = re.search(r"\(([^)]+)\)", st)
        extra = "; ".join(x for x in (f"Fund {fields['Fund']}" if fields.get("Fund") else "", route.group(1) if route else "") if x)
        out.append({"company_name": _name(slug, desc), "hq_city": city, "hq_state": state, "status": status,
                    "sector": fields.get("Sector", ""),
                    "description": _short(desc, 200 - len(extra) - 3) + (f" [{extra}]" if extra else "")})
    return out
