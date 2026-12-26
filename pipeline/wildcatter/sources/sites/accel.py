"""Accel (Palo Alto) companies page. A logo grid with a "Load more" button (100 per click);
names come from each logo's alt text. No company locations are given."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "accel"
URLS = ["https://www.accel.com/relationships"]
RENDER = True


async def interact(page):
    async def drop_prefetch(route):
        # Next.js prefetches every company page on screen; skip those extra requests.
        if "_rsc=" in route.request.url:
            await route.abort()
        else:
            await route.continue_()

    await page.route("**/companies/**", drop_prefetch)
    for _ in range(12):
        btn = page.get_by_text("Load more", exact=False)
        if not await btn.count():
            break
        try:
            await btn.first.click(timeout=5000)
        except Exception:
            break
        await page.wait_for_timeout(2500)


def parse(html: str, url: str) -> list[dict]:
    out = []
    for img in BeautifulSoup(html, "lxml").select(r"div.grid.h-\[100px\] img[alt]"):
        alt = img["alt"].strip()
        name = alt[:-5].strip() if alt.lower().endswith(" logo") else alt
        out.append({"company_name": name, "status": "unknown"})
    return out
