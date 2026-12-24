"""Greentown Labs Houston — climatetech incubator member startups (current and alumni).

The member directory is a Next.js page; the whole directory (name, member type, status,
campus, system, technology areas, one-line description) is embedded in the streamed React
payload under `"companies":[...]`, so no rendering is needed.

Kept: startup members whose Greentown campus is "Houston" or "Both" (Boston-only members are
out of scope for a Texas program list; corporate partners are not startups).
The campus is where the membership is held, not a stated company headquarters, so the HQ
columns stay empty. `cohort` = membership status (current member / alumni).
`source_url` = the member's own profile page on greentownlabs.com when the directory links one.
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "greentown-houston"
URLS = ["https://greentownlabs.com/members/"]
RENDER = False

_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
_STATUS = {"active": "Greentown Houston – current member", "alumni": "Greentown Houston – alumni"}


def _val(v):
    return None if v in (None, "$undefined") else v


def _companies(html: str) -> list[dict]:
    best = []
    for raw in _CHUNK.findall(html):
        if '\\"companies\\":[{' not in raw:
            continue
        text = json.loads('"' + raw + '"')
        i = text.find('"companies":[{')
        arr, _ = json.JSONDecoder().raw_decode(text[i + len('"companies":'):])
        if len(arr) > len(best):
            best = arr
    return best


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    profile = {}
    for a in soup.select('a[href^="/members/"]'):
        profile.setdefault(" ".join(a.get_text(" ", strip=True).split()).lower(), urljoin(url, a["href"]))
    out = []
    for c in _companies(html):
        if _val(c.get("member_type")) != "startup" or _val(c.get("location")) not in ("Houston", "Both"):
            continue
        name = " ".join((_val(c.get("name")) or "").split())
        if not name:
            continue
        areas = [a for a in (_val(c.get("technology_areas")) or []) if a]
        sector = "|".join([s for s in [_val(c.get("system"))] if s] + areas)
        desc = " ".join((_val(c.get("brief_description")) or "").split())[:200]
        if c.get("location") == "Both":
            desc += " [Greentown campuses: Boston and Houston]"
        out.append({"company_name": name, "cohort": _STATUS.get(_val(c.get("status")) or "", "Greentown Houston"),
                    "description": desc, "sector": sector,
                    "source_url": profile.get(name.lower(), url)})
    return out
