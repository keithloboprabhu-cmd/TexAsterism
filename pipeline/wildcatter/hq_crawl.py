"""Read companies' own websites for `hq_web`: home, contact, about and imprint pages, stored in the HTTP cache.

Only companies with a website and no other source for their location are read. `Fetcher` enforces robots.txt and the deny
list; each site gets at most four pages, two seconds apart, and a redirect to another domain is noted but never followed.
One line per finished site is appended to `data/cache/hq_web/sites.jsonl`, so an interrupted run resumes where it stopped.

    PYTHONPATH=pipeline python3 -m wildcatter.hq_crawl [limit]
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import re
import sys
import threading
import time
from collections import Counter
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from . import config, db
from .fetch import Blocked, Fetcher, Unreachable, utc_today
from .names import normalize_domain

MAX_PAGES = 4
LOG = config.CACHE / "hq_web" / "sites.jsonl"
# One page of each kind, in this order of worth. The words are looked for in the link's path and its text.
KINDS = [
    ("contact", re.compile(r"\b(contact|contact-?us|get-in-touch|kontakt|contacto)\b", re.I)),
    ("about", re.compile(r"\b(about|about-?us|company|who-we-are|our-story|our-company|mission|story)\b", re.I)),
    ("imprint", re.compile(r"\b(imprint|impressum|legal-notice|mentions-legales|locations?|offices?|headquarters)\b", re.I)),
]
SKIP_PATH = re.compile(r"\.(pdf|jpe?g|png|zip|docx?|pptx?|xml|mp4)$|/(blog|news|press|careers?|jobs?|privacy|terms|cases?|customers?|"
                       r"case-studies|events?|products?|support|help|login|cart|account|collections|store-locator)(/|$)", re.I)

TARGETS = """
SELECT c.domain, c.company_id, c.name, list(DISTINCT e.name_as_seen) FILTER (e.domain = c.domain) AS names
FROM analytics.company c JOIN analytics.company_evidence e USING (company_id)
WHERE c.domain IS NOT NULL AND c.category IN ('startup', 'not_tracked') AND e.family <> 'company_site'
  AND NOT EXISTS (SELECT 1 FROM analytics.location l WHERE l.company_id = c.company_id AND l.family <> 'company_site')
GROUP BY ALL ORDER BY c.domain, c.company_id"""


def targets(con=None) -> dict[str, list[str]]:
    """domain -> the names our sources give the companies at that address, for companies no source places anywhere."""
    con = con or db.connect(read_only=True)
    out: dict[str, list[str]] = {}
    for domain, _, name, names in con.execute(TARGETS).fetchall():
        have = out.setdefault(domain, [])
        have += [n for n in [*sorted(names or []), name] if n not in have]
    return out


def exited(con=None) -> set[str]:
    """Web addresses of companies that an investor lists as sold or a source reports as acquired or closed."""
    con = con or db.connect(read_only=True)
    return {d for d, in con.execute("SELECT DISTINCT domain FROM analytics.company WHERE domain IS NOT NULL AND status IN ('exited', 'acquired', 'shut_down')").fetchall()}


class SiteFetcher(Fetcher):
    """www.example.com and example.com are one site, so they share one two-second clock."""

    def _wait(self, host: str) -> None:
        super()._wait(normalize_domain(host) or host)


def pages_to_read(html: str, home: str) -> list[str]:
    """The contact, about and imprint pages the home page links to; the usual addresses when it links to none."""
    host = (urlparse(home).hostname or "").removeprefix("www.")
    links: dict[str, str] = {}
    for a in BeautifulSoup(html, "lxml").find_all("a", href=True):
        try:
            u = urlparse(urljoin(home, a["href"].strip()))
        except ValueError:
            continue
        if u.scheme not in ("http", "https") or (u.hostname or "").removeprefix("www.") != host or u.path in ("", "/") or SKIP_PATH.search(u.path):
            continue
        links.setdefault(f"https://{u.netloc}{u.path}", a.get_text(" ", strip=True)[:60])
    out = []
    for kind, rx in KINDS:
        hits = [u for u, text in links.items() if u not in out and (rx.search(urlparse(u).path.replace("_", "-")) or rx.search(text))]
        # a path that says so beats link text that says so; then the shortest path
        hits.sort(key=lambda u: (not rx.search(urlparse(u).path.replace("_", "-")), urlparse(u).path.count("/"), len(u)))
        if hits:
            out.append(hits[0])
        elif kind != "imprint":
            out.append(urljoin(home, "/" + kind))
    return out[:MAX_PAGES - 1]


def read_site(domain: str) -> dict:
    """{domain, status, final, pages: [{url, final, retrieved_at}]}; status: read | refused | dead | redirected | http_<code>."""
    f = SiteFetcher(min_interval=2.0)
    rec = {"domain": domain, "status": "dead", "final": None, "pages": [], "read_on": utc_today()}
    try:
        for home in (f"https://{domain}/", f"https://www.{domain}/"):
            try:
                r = f.get(home, timeout=15, stay_on=domain)
                break
            except (Unreachable, requests.RequestException):
                continue
        else:
            return rec
        rec["final"] = r.final_url
        if 300 <= r.status < 400:
            rec["status"] = "redirected"
            return rec
        if r.status != 200:
            rec["status"] = f"http_{r.status}"
            return rec
        rec["status"] = "read"
        rec["pages"].append({"url": home, "final": r.final_url, "retrieved_at": r.retrieved_at})
        for url in pages_to_read(r.text, r.final_url or home):
            try:
                p = f.get(url, timeout=15, stay_on=domain)
            except (Blocked, requests.RequestException):
                continue
            if p.status == 200:
                rec["pages"].append({"url": url, "final": p.final_url, "retrieved_at": p.retrieved_at})
        return rec
    except Blocked:
        rec["status"] = "refused"
        return rec
    finally:
        f.session.close()


def finished() -> dict[str, dict]:
    if not LOG.exists():
        return {}
    out = {}
    for line in LOG.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except ValueError:      # a line cut short by an interruption: that site is read again
            continue
        out[rec["domain"]] = rec
    return out


def crawl(workers: int = 40, limit: int | None = None) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    everything, done = targets(), finished()
    todo = sorted((d for d in everything if d not in done), key=lambda d: hashlib.sha1(d.encode()).digest())[:limit]   # shuffled, so a partial run is a fair sample
    print(f"sites {len(everything)}, already read {len(done)}, to read now {len(todo)}", flush=True)
    lock, tally, t0 = threading.Lock(), Counter(), time.time()
    if LOG.exists() and not LOG.read_bytes().endswith(b"\n"):
        LOG.write_bytes(LOG.read_bytes() + b"\n")
    with LOG.open("a", encoding="utf-8") as out, cf.ThreadPoolExecutor(workers) as pool:
        jobs = {pool.submit(read_site, d): d for d in todo}
        for n, job in enumerate(cf.as_completed(jobs), 1):
            try:
                rec = job.result()
            except Exception as e:  # noqa: BLE001  one malformed site must not stop the run
                rec = {"domain": jobs[job], "status": "dead", "final": None, "pages": [], "read_on": utc_today(), "error": type(e).__name__}
            with lock:
                out.write(json.dumps(rec) + "\n")
                out.flush()
            tally[rec["status"]] += 1
            if n % 100 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} in {time.time() - t0:.0f}s {dict(tally)}", flush=True)


if __name__ == "__main__":
    crawl(limit=int(sys.argv[1]) if len(sys.argv) > 1 else None)
