"""Scout Ventures companies page. Webflow CMS list; each item carries the name, a description, an
optional exit note ("Acquired by X (Month Year)"), INDUSTRY, a WEBSITE link and hidden filter
fields (fund number, exit flag). status = exited when the page's exit flag is true or an
"Acquired by" note is present, otherwise active.
Two page quirks are normalised: (1) the CMS title of an acquired company has the acquirer appended
("agnostiq DataRobot", "Synapse Palantir") - the acquirer is removed from the name when the exit
note names it; (2) for exited companies the WEBSITE link often points at the acquirer, so it is
kept only if the company's own name appears in the link's host. No per-company HQ is shown."""
import re
from urllib.parse import urlparse

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "scout-ventures"
URLS = ["https://www.scout.vc/companies"]
RENDER = False


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    out = []
    for item in soup.select("div.companies_layout div.companies_item.w-dyn-item"):
        name = _text(item.select_one("h2"))
        if not name:
            continue
        note = _text(item.select_one(".line-spacing a")) or _text(item.select_one(".line-spacing"))
        acquirer = ""
        m = re.match(r"Acquired by\s+(.+?)(?:\s*\(|$)", note)
        if m:
            acquirer = m.group(1).strip()
            words = name.split()
            for n in range(1, len(words)):  # strip a trailing copy of the acquirer's name
                if _norm(" ".join(words[n:])) == _norm(acquirer):
                    name = " ".join(words[:n])
                    break
        field = {d.get("fs-cmsfilter-field"): _text(d) for d in item.select(".hidden-collection-item-info div[fs-cmsfilter-field]")}
        exited = field.get("exitstatus", "").lower() == "true" or bool(acquirer)
        web = ""
        for a in item.select("._w-company-website a[href]"):
            if _text(a).upper() == "WEBSITE" and a["href"].startswith("http"):
                web = a["href"].strip()
                break
        if web and exited and _norm(name.split()[0]) not in _norm(urlparse(web).netloc):
            web = ""  # acquirer's site, not the company's
        desc = _text(item.select_one("._w-company-modal-info .w-richtext"))
        first = re.split(r"(?<=[a-z0-9\)])\.\s", desc, maxsplit=1)[0]
        extra = "; ".join(x for x in (note, f"Fund {field['fund']}" if field.get("fund") else "") if x)
        room = 197 - len(extra) if extra else 200
        if len(first) > room:
            first = first[: room - 3].rstrip() + "..."
        out.append({"company_name": name, "company_url": web, "status": "exited" if exited else "active",
                    "sector": field.get("category", "") or _text(item.select_one("._w-company-modal-industry .is-capital")),
                    "description": f"{first} ({extra})" if extra and first else first or extra})
    return out
