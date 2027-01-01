"""Per-site parsers for investor portfolio pages and program cohort pages.

Each module `<slug>.py` in this package describes ONE public page family:

    KIND = "portfolio"            # or "program"
    SLUG = "s3-ventures"          # must equal the file name with '-' for '_'
    URLS = ["https://www.s3vc.com/portfolio"]
    RENDER = False                # True -> load with headless Chromium (JS-built pages)

    def parse(html: str, url: str) -> list[dict]:
        '''Return one dict per company with any of the CSV columns (see runner).'''

    # optional, only with RENDER = True
    async def interact(page): ...   # e.g. click "load more" until exhausted

Run `python -m wildcatter.sources.sites <slug>` to fetch (robots.txt enforced, cached),
parse and write data/curated/<kind>/<slug>.csv. `--all` refreshes every site.
"""
from __future__ import annotations

import asyncio
import csv
import importlib
import pkgutil
import sys
from pathlib import Path
from urllib.parse import urlparse

from ... import config
from ...fetch import Blocked, Fetcher, utc_today
from .. import CONTACT, whole

PORTFOLIO_COLS = ["company_name", "company_url", "hq_city", "hq_state", "status", "description",
                  "sector", "first_investment_year", "source_url", "retrieved_at", "extraction"]
PROGRAM_COLS = ["company_name", "company_url", "hq_city", "hq_state", "cohort", "year", "description",
                "sector", "source_url", "retrieved_at", "extraction"]


async def _render(url: str, interact=None, ua: str = config.GENERIC_UA) -> str:
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        ctx = await browser.new_context(user_agent=ua, viewport={"width": 1400, "height": 2000})
        page = await ctx.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            await page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass
        # scroll to trigger lazy lists
        for _ in range(12):
            await page.mouse.wheel(0, 3000)
            await page.wait_for_timeout(350)
        if interact:
            await interact(page)
        html = await page.content()
        await browser.close()
        return html


def fetch_html(url: str, render: bool = False, interact=None, fetcher: Fetcher | None = None,
               max_age_days: float = 30) -> tuple[str, str]:
    """Return (html, retrieved_at). Enforces deny list + robots.txt for rendered pages too."""
    f = fetcher or Fetcher()
    if f.denied(url):
        raise Blocked(f"deny-listed host: {url}")
    if not render:
        r = f.get(url, max_age_days=max_age_days)
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status} for {url}")
        return r.text, r.retrieved_at
    if not f.allowed_by_robots(url):
        raise Blocked(f"robots.txt disallows: {url}")
    cache = config.CACHE / "rendered" / (urlparse(url).netloc + "_" + str(abs(hash(url))) + ".html")
    html = asyncio.run(_render(url, interact, f.ua))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(html)
    return html, utc_today()


def joined(rows: list[dict], before: list[dict]) -> list[dict]:
    """This reading of a page, plus what the file holds that it does not replace.

    Rows a reader added by hand stay as they are. A company the page no longer shows stays with the day it was last seen there:
    pages rotate, load in part and drop companies that were sold, and none of that undoes the investment or the membership.
    A field the page leaves empty keeps what the file had: saying nothing takes nothing back.
    A page that shows under 70% of what its last reading showed was not read whole, and is refused."""
    old = [r for r in before if r["extraction"] == "scraper"]
    last = max((r["retrieved_at"] for r in old), default="")
    whole(len(rows), sum(r["retrieved_at"] == last for r in old), 0.7)
    was = {r["company_name"].lower(): r for r in old}
    rows = [{k: v or (was.get(r["company_name"].lower()) or {}).get(k, "") for k, v in r.items()} for r in rows]
    shown = {r["company_name"].lower() for r in rows}
    gone = [r for r in old if r["company_name"].lower() not in shown]
    for r in gone:
        if "current member" in (r.get("cohort") or ""):
            r["cohort"] = r["cohort"].replace("current member", f"member, last listed {r['retrieved_at']}")
    return rows + gone + [r for r in before if r["extraction"] != "scraper"]


def run(slug: str) -> Path:
    mod = importlib.import_module(f"{__name__}.{slug.replace('-', '_')}")
    cols = PORTFOLIO_COLS if mod.KIND == "portfolio" else PROGRAM_COLS
    rows, seen = [], set()
    f = Fetcher()
    for url in mod.URLS:
        html, retrieved = fetch_html(url, getattr(mod, "RENDER", False), getattr(mod, "interact", None), f)
        for rec in mod.parse(html, url):
            name = " ".join(str(rec.get("company_name", "")).split())
            if not name or name.lower() in seen:
                continue
            seen.add(name.lower())
            rec = {**rec, "company_name": name}
            if CONTACT.search(str(rec.get("company_url") or "")):        # a mail link where the site should be
                rec["company_url"] = ""
            rec.setdefault("source_url", url)
            rec.setdefault("retrieved_at", retrieved)
            rec.setdefault("extraction", "scraper")
            rows.append({c: rec.get(c, "") or "" for c in cols})
    out = config.CURATED / ("programs" if mod.KIND == "program" else mod.KIND) / f"{mod.SLUG}.csv"
    if out.exists():
        with out.open(newline="", encoding="utf-8") as fh:
            rows = joined(rows, list(csv.DictReader(fh)))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(f"{slug}: {len(rows)} rows -> {out.relative_to(config.ROOT)}")
    return out


def all_slugs() -> list[str]:
    return sorted(m.name.replace("_", "-") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))


def main(argv: list[str]) -> int:
    slugs = all_slugs() if argv == ["--all"] else argv
    failed = 0
    for s in slugs:
        try:
            run(s)
        except Exception as e:  # keep refreshing the rest; report at the end
            failed += 1
            print(f"{s}: FAILED {type(e).__name__}: {e}", file=sys.stderr)
    return 1 if failed else 0
