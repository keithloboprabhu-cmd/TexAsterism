"""University of Houston UH Innovation — startup companies (Technology Bridge / Innov8 Hub).

JavaScript-rendered cards: name, affiliation ("UH Startup", "Technology Bridge Community",
"Innov8 Hub Graduate"), description, "Founded: YYYY", industry and website. The page says most
tenants come from outside UH, so this is an incubator community, not a spinout list. No HQ.
"""
import re

from bs4 import BeautifulSoup

KIND = "program"
SLUG = "uh-innovation"
URLS = ["https://www.uh.edu/innovation/startups/companies/"]
RENDER = True


async def interact(page):
    """The cards are paginated in the browser: walk "Next" and keep every page's <article>s."""
    cards = []
    for _ in range(20):
        fresh = [c for c in await page.evaluate("() => Array.from(document.querySelectorAll('article'), a => a.outerHTML)")
                 if c not in cards]
        if not fresh:
            break
        cards += fresh
        if not await page.evaluate("""() => { const b = Array.from(document.querySelectorAll('button, a'))
                .find(e => e.textContent.trim() === 'Next'); if (!b) return false; b.click(); return true; }"""):
            break
        await page.wait_for_timeout(800)
    await page.evaluate("""c => { document.body.innerHTML = c.join(''); }""", cards)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for art in soup.select("article"):
        # the page's main column is itself an <article> wrapped round every card: cards are leaves
        if art.find("article"):
            continue
        h = art.find("h2")
        if not h:
            continue
        aff = art.find("em")
        ind = ""
        for p in art.find_all("p"):
            label = p.find("strong")
            if label and label.get_text(strip=True).startswith("Industry"):
                ind = p.get_text(" ", strip=True).split(":", 1)[1]
        # only the "Visit Website" button is the company's site; "Read Story" is a UH news item
        a = next((x for x in art.find_all("a", href=re.compile(r"^https?://"))
                  if x.get_text(" ", strip=True).startswith("Visit Website")), None)
        paras = [p.get_text(" ", strip=True) for p in art.find_all("p", class_="mt-0")
                 if "text-muted" not in p.get("class", [])]
        desc = " ".join(" ".join(paras).replace("\ufffd", " ").split())
        # "Founded" is the company's founding year, not a program year, so it is not put in `year`
        out.append({"company_name": h.get_text(" ", strip=True), "company_url": a["href"] if a else "",
                    "cohort": aff.get_text(strip=True) if aff else "",
                    "sector": "|".join(x.strip() for x in ind.split(",") if x.strip()),
                    "description": desc[:197] + "…" if len(desc) > 200 else desc})
    return out
