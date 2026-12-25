"""TMC Innovation (Texas Medical Center, Houston) — full portfolio / company list
(TMCx accelerator cohorts, TMCxi, TMCx+, ACMD, …).

The page lists every company as plain text. Cohort year, program and focus area exist only as
filter facets ("By Date", "By Program", "By Focus"). The page's own filter form posts the
ticked facet to the site's `getPostsByAjax` endpoint and swaps in the returned list. `interact`
issues that same request from inside the loaded page, once per facet (2.5 s apart), and stores
the names returned for each facet in a JSON <script> appended to the page; `parse` joins the
facets back onto the full list. Companies that appear only under a facet (the static list is
served from a page cache and can lag) are included too.

Field notes:
* `year` is set only when a company sits under exactly one "By Date" year; when there are
  several, all are listed in `cohort`. `cohort` = program facet(s) + year(s) as the filters
  label them (e.g. "TMCx 2018").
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
_KIND = {"tmcx_portfolio_item_date": "year", "tmcx_portfolio_item_program": "program",
         "tmcx_portfolio_item_focus": "focus"}

_FACETS_JS = """() => Array.from(document.querySelectorAll('form.form-filters input[type=checkbox]'))
    .map(i => ({term_id: parseInt(i.value, 10), name: i.dataset.name, tax: i.dataset.tax}))"""

# Same request the page's "Apply" button sends for a single ticked facet.
_FILTER_JS = """async (f) => {
  const type = document.getElementById('terms-container').dataset.type;
  const body = new URLSearchParams({action: 'getPostsByAjax', type,
                                    terms: JSON.stringify([{taxonomy: f.tax, term_id: f.term_id}])});
  const r = await fetch(window.tmc.ajaxUrl, {method: 'POST', body});
  if (!r.ok) return null;
  const doc = new DOMParser().parseFromString((await r.json()).content || '', 'text/html');
  return Array.from(doc.querySelectorAll('div.company')).map(c => {
    const a = c.querySelector('a[href]');
    return {name: c.textContent.replace(/\\s+/g, ' ').trim(), href: a ? a.getAttribute('href') : ''};
  });
}"""

_STORE_JS = """data => { const s = document.createElement('script'); s.type = 'application/json';
  s.id = 'wildcatter-facets'; s.textContent = JSON.stringify(data); document.body.appendChild(s); }"""


async def interact(page):
    results = []
    for f in await page.evaluate(_FACETS_JS):
        try:
            companies = await page.evaluate(_FILTER_JS, f)
        except Exception:
            companies = None
        if companies is not None:  # a failed facet is left out rather than guessed
            results.append({**f, "companies": companies})
        await page.wait_for_timeout(2500)
    await page.evaluate(_STORE_JS, results)


def _clean(name: str) -> str:
    return " ".join(name.replace("*", " ").split())


def _site(href: str) -> str:
    href = (href or "").strip()
    host = (urlparse(href).hostname or "").lower()
    if not href.startswith("http") or any(host == d or host.endswith("." + d) for d in _NOT_COMPANY_SITES):
        return ""
    return href


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    companies: dict[str, dict] = {}  # key -> {name, site, year[], program[], focus[]}

    def entry(name: str, href: str) -> dict:
        name = _clean(name)
        e = companies.setdefault(name.lower(), {"name": name, "site": "", "year": [], "program": [], "focus": []})
        e["site"] = e["site"] or _site(href)
        return e

    for box in soup.select("div.company"):
        a = box.find("a", href=True)
        if _clean(box.get_text(" ", strip=True)):
            entry(box.get_text(" ", strip=True), a["href"] if a else "")
    n_listed = len(companies)
    tag = soup.find("script", id="wildcatter-facets")
    for f in json.loads(tag.string) if tag and tag.string else []:
        kind = _KIND.get(f.get("tax"))
        members = [c for c in f.get("companies", []) if _clean(c.get("name", ""))]
        # a facet that returns (nearly) the whole list means the filter was ignored: skip it
        if not kind or not members or len(members) >= 0.9 * max(n_listed, 1):
            continue
        for c in members:
            e = entry(c["name"], c.get("href", ""))
            if f["name"] not in e[kind]:
                e[kind].append(f["name"])
    out = []
    for e in companies.values():
        years = sorted(e["year"])
        out.append({"company_name": e["name"], "company_url": e["site"],
                    "cohort": " ".join(x for x in ("/".join(e["program"]), "/".join(years)) if x),
                    "year": years[0] if len(years) == 1 else "",
                    "sector": "|".join(e["focus"])})
    return out
