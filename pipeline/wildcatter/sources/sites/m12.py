"""M12, Microsoft's venture fund (Redmond). Four pages of flip cards; no locations."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "m12"
URLS = ["https://m12.vc/portfolio/"] + [
    f"https://m12.vc/portfolio/?jsf=jet-engine:portfolio_grid&pagenum={n}" for n in range(2, 5)]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    out = []
    for item in BeautifulSoup(html, "lxml").select(".jet-listing-grid__item"):
        heads = [h.get_text(" ", strip=True) for h in item.select("h2.elementor-heading-title")]
        link = item.select_one("a.elementor-button-link[href^=http]")
        if heads:
            out.append({"company_name": heads[0], "sector": heads[1] if len(heads) > 1 else "", "status": "unknown",
                        "company_url": link["href"] if link and "m12.vc" not in link["href"] else "",
                        "source_url": "https://m12.vc/portfolio/"})
    return out
