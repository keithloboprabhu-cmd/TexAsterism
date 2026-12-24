"""TMC Innovation (Texas Medical Center, Houston) — full portfolio / company list
(TMCx accelerator cohorts, TMCxi, TMCx+, ACMD, …).

The page lists every company as plain text. Cohort year, program and focus area exist only as
filter facets ("By Date", "By Program", "By Focus") that the page applies through its own
filter form. `interact` therefore ticks each facet in turn in a headless browser, presses
Apply, reads the names shown, and records the result in a JSON <script> appended to the page;
`parse` joins those facets back onto the full list.

Field notes:
* `year` is set only when a company sits under exactly one "By Date" year; several years are
  listed in `cohort`. `cohort` = program facet(s) + year(s), exactly as the filters label them.
* `sector` = "By Focus" facet(s).
* A trailing "*" on a name (the page's own unexplained marker) is stripped.
* The page states no HQ city. Links to social/profile sites are not stored as company_url.
* The list also contains a few non-startups (corporate partners / TMCx+ tenants) — the page
  does not distinguish them, so they are kept as listed.
"""
import json
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "tmc-innovation"
URLS = ["https://www.tmc.edu/innovation/all-companies/"]
RENDER = True

_NOT_COMPANY_SITES = ("linkedin.com", "crunchbase.com", "facebook.com", "twitter.com", "x.com", "angel.co")
_NAMES_JS = """() => Array.from(document.querySelectorAll('div.company .member-subtitle'))
                 .map(e => e.textContent.replace(/\\s+/g, ' ').trim())"""


def _clean(name: str) -> str:
    return " ".join(name.replace("*", " ").split())


def _is_filter_call(r) -> bool:
    return ("admin-ajax.php" in r.url and r.request.method == "POST"
            and "getPostsByAjax" in (r.request.post_data or ""))


async def interact(page):
    await page.evaluate("window.scrollTo(0, 0)")
    facets = await page.evaluate(
        """() => Array.from(document.querySelectorAll('form.form-filters input[type=checkbox]'))
                 .map(i => ({id: i.id, name: i.dataset.name, tax: i.dataset.tax}))""")
    apply = page.locator("form.form-filters button", has_text="Apply")

    async def open_drawer():
        # the filter drawer is an animated show/hide that closes again after every Apply
        for _ in range(5):
            if await apply.is_visible():
                return
            await page.click("a.filter-toggle")
            await page.wait_for_timeout(1500)

    async def apply_filters():
        async with page.expect_response(_is_filter_call, timeout=30000):
            await apply.click()
        await page.wait_for_timeout(2500)  # let the list re-draw; keeps requests >= 2 s apart

    results = []
    for f in facets:
        label = page.locator("label.checkbox", has=page.locator("#" + f["id"]))
        try:
            await open_drawer()
            await label.click(timeout=10000)  # real click: the page listens for change events
            await apply_filters()
            results.append({**f, "companies": await page.evaluate(_NAMES_JS)})
        except Exception:
            pass  # facet could not be applied; leave it out rather than guess
        # untick again; if that fails stop, because later facets would be combined filters
        try:
            await open_drawer()
            if await page.evaluate("id => document.getElementById(id).checked", f["id"]):
                await label.click(timeout=10000)
        except Exception:
            break
    await page.evaluate(
        """data => { const s = document.createElement('script'); s.type = 'application/json';
                     s.id = 'wildcatter-facets'; s.textContent = JSON.stringify(data);
                     document.body.appendChild(s); }""", results)
    try:  # put the unfiltered list back for parse()
        await open_drawer()
        await apply_filters()
    except Exception:
        pass


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    facets: dict[str, dict[str, list[str]]] = {}
    tag = soup.find("script", id="wildcatter-facets")
    for f in json.loads(tag.string) if tag and tag.string else []:
        kind = {"tmcx_portfolio_item_date": "year", "tmcx_portfolio_item_program": "program",
                "tmcx_portfolio_item_focus": "focus"}.get(f.get("tax"))
        if not kind:
            continue
        for n in f.get("companies", []):
            facets.setdefault(_clean(n).lower(), {}).setdefault(kind, []).append(f["name"])
    # all facet lists together must not simply mirror the full list (i.e. the filter did work)
    out = []
    for box in soup.select("div.company"):
        name = _clean(box.get_text(" ", strip=True))
        if not name:
            continue
        a = box.find("a", href=True)
        site = a["href"].strip() if a else ""
        host = (urlparse(site).hostname or "").lower()
        if not site.startswith("http") or any(host == d or host.endswith("." + d) for d in _NOT_COMPANY_SITES):
            site = ""
        f = facets.get(name.lower(), {})
        years = sorted(set(f.get("year", [])))
        programs = list(dict.fromkeys(f.get("program", [])))
        out.append({"company_name": name, "company_url": site,
                    "cohort": " ".join(x for x in ("/".join(programs), "/".join(years)) if x),
                    "year": years[0] if len(years) == 1 else "",
                    "sector": "|".join(dict.fromkeys(f.get("focus", [])))})
    n_all = len(out)
    # guard: if a "facet" returned the whole list, the filter did not apply -> drop facet data
    bad = {k for k in ("year", "program", "focus")
           if any(len([1 for v in facets.values() if name in v.get(k, [])]) >= n_all
                  for name in {x for v in facets.values() for x in v.get(k, [])})}
    if bad:
        for r in out:
            r["cohort"] = r["year"] = r["sector"] = ""
    return out
