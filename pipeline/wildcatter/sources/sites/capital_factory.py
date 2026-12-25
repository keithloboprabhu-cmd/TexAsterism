"""Capital Factory (Austin) portfolio — companies backed through its Texas Fund and All Access.

The portfolio page is a Next.js app; the complete company list (name, tagline, sectors, stage,
city, fund vehicle, exit status, website) is embedded in the page's streamed React payload
(`self.__next_f.push` chunks) under a `"companies":[...]` key, so no rendering is needed.

Notes on fields:
* The page gives a city only ("Based in Austin"), never a state, so `hq_state` stays empty.
  A company with several cities gets no `hq_city`; the cities are appended to the description.
* `cohort` = the fund vehicle label the page shows (Texas Fund I / Texas Fund II / All Access).
* Stage and exit facts (acquirer, ticker, exit date) are appended to the description in brackets.
* `source_url` = the company's own profile page on capitalfactory.com.
"""
import json
import re

KIND = "program"
SLUG = "capital-factory"
URLS = ["https://www.capitalfactory.com/portfolio"]
RENDER = False

_CHUNK = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')
_VEHICLE = {"texas_fund_i": "Texas Fund I", "texas_fund_ii": "Texas Fund II", "all_access": "All Access"}


def _val(v):
    """React flight encodes undefined as the string "$undefined"."""
    return None if v in (None, "$undefined") else v


def _companies(html: str) -> list[dict]:
    for raw in _CHUNK.findall(html):
        if '\\"companies\\":[' not in raw:
            continue
        text = json.loads('"' + raw + '"')
        i = text.find('"companies":[')
        arr, _ = json.JSONDecoder().raw_decode(text[i + len('"companies":'):])
        return arr
    return []


def _clip(s: str, n: int) -> str:
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0] + "…"


def parse(html: str, url: str) -> list[dict]:
    out = []
    for c in _companies(html):
        name = _val(c.get("name"))
        if not name:
            continue
        cities = [x for x in (_val(c.get("cities")) or []) if x]
        extras = []
        if len(cities) > 1:
            extras.append("cities: " + ", ".join(cities))
        stage = _val(c.get("stage"))
        if stage:
            extras.append("stage: " + stage)
        status = _val(c.get("exitStatus"))
        if status in ("acquired", "public"):
            bits = [status]
            if _val(c.get("acquirer")):
                bits.append("by " + c["acquirer"])
            if _val(c.get("ticker")):
                bits.append(c["ticker"])
            if _val(c.get("exitDate")):
                bits.append(c["exitDate"])
            extras.append(" ".join(bits))
        tail = "".join(f" [{e}]" for e in extras)
        site = _val(c.get("url")) or _val(c.get("profileHref")) or ""
        sectors = [s for s in (_val(c.get("sectors")) or []) if s] or ([c["sector"]] if _val(c.get("sector")) else [])
        out.append({
            "company_name": name,
            "company_url": site,
            "hq_city": cities[0] if len(cities) == 1 else "",
            "hq_state": "",
            "cohort": _VEHICLE.get(_val(c.get("holdingVehicle")) or "", ""),
            "description": _clip(_val(c.get("tagline")) or "", 200) + tail,
            "sector": "|".join(sectors),
            "source_url": f"https://www.capitalfactory.com/portfolio/{c['slug']}" if _val(c.get("slug")) else url,
        })
    return out
