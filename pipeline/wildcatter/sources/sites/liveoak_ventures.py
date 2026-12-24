"""LiveOak Ventures (Austin) portfolio. WordPress page whose table is built in the browser from a
`const data_posts = [...]` JSON array embedded in the HTML; we read that array directly.
Status comes from the page's own Status filter (Active / Acquired / IPO); the year is the page's
"First Partnered" value. The page states no per-company HQ, so HQ stays empty."""
import json
import re

KIND = "portfolio"
SLUG = "liveoak-ventures"
URLS = ["https://liveoak.vc/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    m = re.search(r"const data_posts\s*=\s*(\[.*?\]);\s*\n", html, re.S)
    if not m:
        return []
    out = []
    for p in json.loads(m.group(1)):
        name = (p.get("title_port") or "").strip()
        if not name:
            continue
        cur = (p.get("curr_status") or "").strip().lower()
        status = "active" if cur == "active" else "exited" if cur in ("acquired", "ipo") else "unknown"
        desc = " ".join((p.get("short_description") or "").split())
        label = " ".join((p.get("exit_label") or "").split())
        if label:
            desc = f"{desc} ({label})" if desc else label
        years = [t.get("name", "") for t in (p.get("curr_partner") or []) if re.fullmatch(r"\d{4}", t.get("name", ""))]
        if not years:
            years = re.findall(r"\b(?:19|20)\d{2}\b", re.sub(r"<[^>]+>", " ", p.get("key_dates") or ""))
        web = (p.get("website_url") or "").strip()
        out.append({"company_name": name, "company_url": web if web.startswith("http") else "",
                    "status": status, "description": desc[:200], "sector": (p.get("sector") or "").strip(),
                    "first_investment_year": min(years) if years else ""})
    return out
