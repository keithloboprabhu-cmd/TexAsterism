"""Juniper Capital (Houston, oil and gas) investments, listed per basin under Current /
Partially Realized / Realized headings."""
from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "juniper-capital"
URLS = ["https://juncap.com/portfolio/"]
RENDER = False


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for box in soup.select(".hotspot-content"):
        status = "unknown"
        for el in box.find_all(["strong", "li"]):
            text = el.get_text(" ", strip=True)
            if el.name == "strong":
                status = "exited" if text.startswith("Realized") else "active"
            elif text and text != "Diversified Minerals Company":
                out.append({"company_name": text, "status": status})
    return out
