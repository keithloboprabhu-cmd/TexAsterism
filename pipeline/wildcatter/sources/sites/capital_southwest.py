"""Capital Southwest (Dallas, BDC) portfolio. JS search list paged by a "Load More" button;
logos carry no text, so the display name is derived from the link slug."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "capital-southwest"
URLS = ["https://www.capitalsouthwest.com/portfolio"]
RENDER = True


async def interact(page):
    for name in ("Decline",):
        try:
            await page.get_by_role("button", name=name).click(timeout=3000)
        except Exception:
            pass
    for _ in range(40):
        more = page.locator("button.ais-InfiniteHits-loadMore:not([disabled])")
        if not await more.count() or "disabled" in (await more.first.get_attribute("class") or "").lower():
            break
        await more.first.click()
        await page.wait_for_timeout(1500)


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for a in soup.select("li.ais-InfiniteHits-item a[href]"):
        slug = a["href"].rstrip("/").split("/")[-1]
        name = " ".join(w.upper() if w in ("it", "llc", "ii") else w.capitalize() for w in slug.split("-"))
        out.append({"company_name": name, "status": "unknown"})
    return out
