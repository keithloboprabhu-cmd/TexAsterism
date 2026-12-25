"""Mercury Fund (Houston) portfolio. Webflow CMS grid: each card carries the company name in a
`logo` attribute, with a modal holding a description, website link and "Headquarters" line.
The page repeats cards under "Current investments" and "Exits" headings; status comes from
which of those sections a company appears in; companies listed only under "Recent funding
rounds" (not under "Exits") are treated as active. Sector is the card's own filter tag (often
empty). Non-US headquarters keep the city and leave the state empty."""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "mercury-fund"
URLS = ["https://www.mercuryfund.com/portfolio"]
RENDER = False

US_STATE = re.compile(r"^(.+?),\s*([A-Z]{2})$")


def _short(text: str, n: int = 200) -> str:
    """First sentence, cut at a word boundary to <= n characters."""
    text = " ".join(text.split())
    first = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)[0]
    if len(first) <= n:
        return first
    return first[: n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    status = {}
    for sec in soup.select("main section.portfolio-companies"):
        head = sec.select_one(".text-block-4")
        label = head.get_text(" ", strip=True).lower() if head else ""
        st = "exited" if label.startswith("exit") else "active" if label.startswith(("current", "recent")) else None
        if not st:
            continue
        for card in sec.select(".portfolio-card[logo]"):
            if status.get(card["logo"].strip()) != "exited":
                status[card["logo"].strip()] = st
    out = []
    for item in soup.select("section.portfolio-companies-all div.w-dyn-item"):
        card = item.find("div", class_="portfolio-card", recursive=False)
        if not card or not card.get("logo"):
            continue
        name = card["logo"].strip()
        desc = item.select_one(".text-block-12")
        link = item.select_one(".div-block-23 a[href^=http]")
        city = state = ""
        for block in item.select(".div-block-25"):
            label = block.select_one(".text-block-13")
            val = block.select_one(".text-block-14")
            if label and val and label.get_text(strip=True).lower() == "headquarters":
                hq = val.get_text(" ", strip=True)
                m = US_STATE.match(hq)
                if m:
                    city, state = m.group(1), m.group(2)
                elif "," in hq:  # non-US, e.g. "Calgary, Canada": keep the city, leave state empty
                    city = hq.split(",")[0].strip()
        out.append({"company_name": name, "company_url": link["href"].strip() if link else "",
                    "hq_city": city, "hq_state": state, "status": status.get(name, "unknown"),
                    "description": _short(desc.get_text(" ", strip=True)) if desc else "",
                    "sector": (item.get("data-filter") or "").strip()})
    return out
