"""Texas Tech Innovation Hub at Research Park (Lubbock) — tenant directory.

Each tenant has its own directory link; the list is paginated client-side or by ?page. Texas
Tech's own units in the directory are skipped (they are not companies). No HQ is stated.
"""
from bs4 import BeautifulSoup

KIND = "program"
SLUG = "ttu-innovation-hub"
URLS = ["https://www.depts.ttu.edu/research/research-park/portfolio/tenants/index.php"]
RENDER = True

_NOT_STARTUPS = ("texas tech", "texas manufacturing assistance", "warner seeds", "explore hub")


async def interact(page):
    """Walk the directory's "Next" button and keep every page's tenant names."""
    seen = []
    for _ in range(8):
        names = await page.evaluate("""() => Array.from(document.querySelectorAll('a, h3, h4'))
            .filter(e => e.textContent.includes('→')).map(e => ({name: e.textContent.replace('→','').trim(),
            href: e.closest('a') ? e.closest('a').href : ''}))""")
        fresh = [n for n in names if n not in seen]
        if not fresh:
            break
        seen += fresh
        # click from script: a cookie-consent backdrop covers the button
        if not await page.evaluate("""() => { const b = document.getElementById('tenant-next');
                if (!b || b.disabled) return false; b.click(); return true; }"""):
            break
        await page.wait_for_timeout(1500)
    await page.evaluate("""d => { const s = document.createElement('script'); s.type = 'application/json';
        s.id = 'wildcatter-tenants'; s.textContent = JSON.stringify(d); document.body.appendChild(s); }""", seen)


def parse(html: str, url: str) -> list[dict]:
    import json
    tag = BeautifulSoup(html, "lxml").find("script", id="wildcatter-tenants")
    out = []
    for t in json.loads(tag.string) if tag else []:
        name = " ".join(t["name"].split())
        if not name or name.lower().startswith(_NOT_STARTUPS):
            continue
        out.append({"company_name": name, "cohort": "Innovation Hub tenant"})
    return out
