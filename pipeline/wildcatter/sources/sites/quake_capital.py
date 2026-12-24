"""Quake Capital Partners (Austin) startup portfolio. WordPress grid that shows 12 cards and a
"Load more" button (AJAX), so the page is rendered and the button clicked until it disappears.
Each card has the name, a group tag (Pre-seed / Seed / Series A = "funding stage at the time of
first investment", or Exit), a Sector and the company URL. Exit tag -> exited, otherwise active.
The first-investment stage is kept in the description. No per-company HQ is shown."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "quake-capital"
URLS = ["https://quakecapital.com/startup-portfolio/"]
RENDER = True

CARD = "div.sc_blogger_item"
MORE = "nav.sc_item_pagination_load_more a"


async def interact(page):
    stale = 0
    for _ in range(80):
        before = await page.locator(CARD).count()
        btn = page.locator(MORE).first
        if await btn.count() == 0 or not await btn.is_visible():
            break
        try:
            await btn.scroll_into_view_if_needed(timeout=5000)
            await btn.click(timeout=5000)
        except Exception:
            break
        for _ in range(20):
            await page.wait_for_timeout(500)
            if await page.locator(CARD).count() > before:
                break
        stale = stale + 1 if await page.locator(CARD).count() == before else 0
        if stale >= 2:
            break


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for card in soup.select(CARD):
        name = _text(card.select_one(".sc_blogger_item_title"))
        if not name:
            continue
        groups = [_text(a) for a in card.select(".post_categories a")]
        sector = web = ""
        for item in card.select(".portfolio_page_details_item"):
            label = _text(item.select_one(".portfolio_page_details_item_title")).lower()
            value = item.select_one(".portfolio_page_details_item_value")
            if label == "sector":
                sector = _text(value)
            elif label == "url" and value is not None and value.get("href", "").startswith("http"):
                web = value["href"].strip()
        stages = [g for g in groups if g.lower() != "exit"]
        out.append({"company_name": name, "company_url": web,
                    "status": "exited" if any(g.lower() == "exit" for g in groups) else "active",
                    "sector": sector,
                    "description": f"Stage at first investment: {', '.join(stages)}" if stages else ""})
    return out
