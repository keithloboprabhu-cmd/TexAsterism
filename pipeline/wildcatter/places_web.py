"""Addresses organisations publish on their own websites (home, contact and about pages).

robots.txt and the deny list are enforced by `Fetcher`; each host gets at most four pages, two seconds apart.
Only a Texas street address is kept, and only when it does not look like a home (SPEC 1.6).
"""
from __future__ import annotations

import concurrent.futures as cf
import json
import re
from html import unescape
from urllib.parse import urljoin, urlparse

import pandas as pd

from . import config
from .fetch import Fetcher, utc_today
from .names import normalize_domain
from .places import MAJOR_ROAD, NEVER, SUITE, UNIT, _key_street, geocode, house_like, reads_as_business

OUT = config.EXTRACTS / "places_web.parquet"
STREET_WORD = (r"(?:st|street|ave|avenue|blvd|boulevard|rd|road|dr|drive|ln|lane|pkwy|parkway|hwy|highway|way|ct|court|cir|circle|"
               r"pl|place|plaza|loop|trail|trl|fwy|freeway|expy|expressway|pike|square|sq|center|tower|crossing|broadway|congress)")
ADDRESS = re.compile(
    rf"(?<![\w-])(\d{{1,6}}\s+(?:[NSEW]\.?\s+)?[A-Za-z0-9.'&\- ]{{0,45}}?\b{STREET_WORD}\b\.?"      # number and street
    r"(?:\s+(?:north|south|east|west|[NSEW])\b\.?)?"
    r"(?:\s*[,|•·\-]?\s*(?:suite|ste\.?|unit|floor|fl\.?|building|bldg\.?|#)\s*[\w\-]{1,8})?"
    r"(?:\s*[,|•·\-]?\s*\d{1,2}(?:st|nd|rd|th)\s+floor)?)"
    r"\s*[,|•·\-]?\s*([A-Z][A-Za-z.\- ]{2,28}?)\s*,?\s*(?:TX|Tx|Texas)\b\.?(?:\s*,?\s*(7\d{4}))?", re.I)
CONTACT = re.compile(r'href="([^"#]+)"[^>]*>(?:\s|<[^>]+>)*[^<]{0,30}?(contact|about|locations?|visit|company)', re.I)


def visible_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1>", " ", html)
    html = re.sub(r"(?i)<br\s*/?>|</(p|div|li|address|h\d|span|td)>", " | ", html)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def from_jsonld(html: str) -> list[tuple[str, str, str]]:
    out = []
    for block in re.findall(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html):
        try:
            stack = [json.loads(block.strip())]
        except ValueError:
            continue
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                stack += list(x.values())
                street, region = x.get("streetAddress"), str(x.get("addressRegion") or "")
                if isinstance(street, str) and region.strip().upper() in ("TX", "TEXAS"):
                    out.append((" ".join(street.split()), str(x.get("addressLocality") or "").strip(), str(x.get("postalCode") or "")[:5]))
    return out


def addresses_in(html: str) -> list[tuple[str, str, str]]:
    found = from_jsonld(html)
    for m in ADDRESS.finditer(visible_text(html)):
        found.append((" ".join(m.group(1).split()).strip(" ,|-"), m.group(2).strip(" ,|-"), m.group(3) or ""))
    return list(dict.fromkeys(a for a in found if re.match(r"\d", a[0]) and len(a[0]) < 90))


def one_site(domain: str, want_city: str) -> dict | None:
    f = Fetcher(min_interval=2.0)
    base = f"https://{domain}/"
    seen, queue, found = set(), [base, urljoin(base, "contact"), urljoin(base, "about")], []
    linked = False
    while queue and len(seen) < 4:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            r = f.get(url, timeout=15)
        except Exception:  # noqa: BLE001  blocked, unreachable or malformed: this site gives us nothing
            if url == base:
                return None
            continue
        if r.status != 200 or len(r.content) > 3_000_000:
            continue
        html = r.text
        found += [(a, url, r.retrieved_at) for a in addresses_in(html)]
        if any(c.lower() == want_city.lower() for (_, c, _), _, _ in found):
            break
        if not linked:
            linked = True
            host = urlparse(base).hostname
            extra = [urljoin(url, h) for h, _ in CONTACT.findall(html)[:6]]
            queue = [u for u in dict.fromkeys(extra) if (urlparse(u).hostname or "").endswith(host)][:2] + queue
    if not found:
        return None
    same = [x for x in found if x[0][1].lower() == want_city.lower()]
    (street, city, zip_), url, when = (same or found)[0]
    return {"kind": "domain", "key": domain, "street": street, "city": city, "state": "TX", "zip": zip_,
            "source": "Organisation's website", "source_url": url, "as_of": when or utc_today()}


def looks_like_business(row: dict, is_firm: bool, shared: int) -> bool:
    """Self-published, but without a suite a street line still has to read like an office, not a house."""
    s = row["street"]
    if NEVER.search(s):
        return False
    if SUITE.search(s) or reads_as_business(s, shared):
        return True
    if UNIT.search(s) or house_like(s):
        return False
    return is_firm or bool(MAJOR_ROAD.search(s))


def targets() -> list[tuple[str, str, bool]]:
    """(domain, city, is_investment_firm) for tracked startups and Texas investors in the built site data."""
    core = json.loads((config.SITE_DATA / "core.json").read_text())
    table = lambda t: [dict(zip(t["cols"], r)) for r in t["rows"]]  # noqa: E731
    out: dict[str, tuple] = {}
    for v in table(core["investors"]):
        d = normalize_domain(v["website"] or "")
        if d and v["tx"]:
            out[d] = (d, v["city"] or "", True)
    for c in table(core["companies"]):
        d = c["domain"]
        if d and c["label"] < 2 and d not in out:
            out[d] = (d, c["city"] or "", False)
    return list(out.values())


def build(workers: int = 48, limit: int | None = None) -> pd.DataFrame:
    todo = targets()[:limit]
    print(f"websites to read: {len(todo)}", flush=True)
    rows, firm = [], {}
    with cf.ThreadPoolExecutor(workers) as pool:
        jobs = {pool.submit(one_site, d, city): (d, is_firm) for d, city, is_firm in todo}
        for n, job in enumerate(cf.as_completed(jobs), 1):
            d, is_firm = jobs[job]
            try:
                row = job.result()
            except Exception:  # noqa: BLE001
                row = None
            if row:
                rows.append(row)
                firm[d] = is_firm
            if n % 250 == 0:
                print(f"{n}/{len(todo)} read, {len(rows)} with a Texas address", flush=True)
    shared: dict[tuple, set] = {}
    for r in rows:
        shared.setdefault((_key_street(r["street"]), r["zip"]), set()).add(r["key"])
    kept = [r for r in rows if looks_like_business(r, firm[r["key"]], len(shared[(_key_street(r["street"]), r["zip"])]))]
    print(f"Texas addresses found {len(rows)}, read as business {len(kept)}", flush=True)
    placed = geocode(kept)
    df = pd.DataFrame(placed, columns=["kind", "key", "street", "city", "zip", "lat", "lon", "match", "source", "source_url", "as_of"])
    df.to_parquet(OUT, index=False, compression="zstd")
    print(f"placed {len(df)} from websites", flush=True)
    return df


if __name__ == "__main__":
    build()
