"""SWAN Impact Network (Austin-based non-profit impact angel network) portfolio.

Framer page with five tabs (Environment, Health & Wellness, Empowerment, Education, Exits);
only the first tab is in the static HTML, so the page is rendered and `interact` clicks each
tab and stashes the visible cards in hidden <section data-wc-tab="..."> blocks for `parse`.
Each card has the company name, an "Impact Goal: ..." line and a website link. The tab name is
used as the sector; companies under "Exits" are marked exited. No HQ is shown.
Note (from the page): SWAN itself does not invest; its angel members invest individually.
"""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "swan-impact-network"
URLS = ["https://swanimpact.org/portfolio"]
RENDER = True
TABS = ["Environment", "Health & Wellness", "Empowerment", "Education", "Exits"]

_GRAB = """
(tab) => {
  const seen = new Set(); const parts = [];
  for (const h of document.querySelectorAll('h5')) {
    if (h.closest('[data-wc-tab]')) continue;
    const r = h.getBoundingClientRect();
    if (!h.offsetParent || r.width === 0) continue;
    let el = h;
    for (let i = 0; i < 8 && el.parentElement && !el.querySelector('a[href]'); i++) el = el.parentElement;
    const a = el.querySelector('a[href]');
    const p = el.querySelector('p');
    const key = h.textContent.trim();
    if (seen.has(key)) continue; seen.add(key);
    parts.push({name: key, text: p ? p.textContent.trim() : '', href: a ? a.href : ''});
  }
  const s = document.createElement('section');
  s.setAttribute('data-wc-tab', tab); s.style.display = 'none';
  for (const c of parts) {
    const d = document.createElement('div'); d.className = 'wc-card';
    d.setAttribute('data-name', c.name); d.setAttribute('data-text', c.text); d.setAttribute('data-href', c.href);
    s.appendChild(d);
  }
  document.body.appendChild(s);
  return parts.length;
}
"""


async def interact(page):
    await page.evaluate("window.scrollTo(0, 0)")
    for tab in TABS:
        loc = page.get_by_text(tab, exact=True)
        n = await loc.count()
        for i in range(n):
            el = loc.nth(i)
            if await el.is_visible():
                await el.click()
                break
        await page.wait_for_timeout(1500)
        await page.evaluate(_GRAB, tab)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    recs: dict[str, dict] = {}
    for sec in soup.select("section[data-wc-tab]"):
        tab = sec["data-wc-tab"]
        for c in sec.select("div.wc-card"):
            name = c["data-name"].strip()
            if not name:
                continue
            r = recs.setdefault(name, {"company_name": name, "status": "active", "sector": ""})
            if c.get("data-href", "").startswith("http"):
                r["company_url"] = c["data-href"]
            if c.get("data-text"):
                r["description"] = c["data-text"][:200]
            if tab == "Exits":
                r["status"] = "exited"
            elif not r["sector"]:
                r["sector"] = tab
    return list(recs.values())
