"""Central Texas Angel Network (CTAN, Austin) portfolio page.

Two blocks on one page:
1. An "Exited Deals" bullet list of company names (text).
2. A logo gallery (about 150 tiles) with a one-line caption and, usually, a website link.
   Tiles carry NO text name: the name is derived from the logo FILE NAME
   ("admittance-technologies-badge-central-texas-angel-network.png" -> "Admittance Technologies").
   When the caption starts with the same words ("AGED Diagnostics is developing ...") the
   caption's spelling is used; when the tile matches an "Exited Deals" entry the list's spelling
   is used and the row is marked exited. Captions ending "*EXITED*" also mark exits.
Exited-list entries with no tile are emitted as name-only exited rows. No HQ is shown.
"""
import re

from bs4 import BeautifulSoup

KIND = "portfolio"
SLUG = "central-texas-angel-network"
URLS = ["https://ctan.com/portfolio"]
RENDER = False


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _slug_from_file(u: str) -> str:
    s = u.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower().replace("+", "-")
    s = re.sub(r"-badge-central-texas-angel-network\d*$", "", s)
    s = re.sub(r"^central-texas-angel-network-(logo-|portfolio-)?", "", s)
    s = re.sub(r"-[0-9a-f]{8}$", "", s)
    s = re.sub(r"-logo\d*$|-0\d$", "", s)
    return s.strip("-")


def _from_caption(slug: str, cap: str) -> str:
    words, want = cap.split(), _norm(slug)
    for n in range(1, min(6, len(words)) + 1):
        cand = re.sub(r"('s|’s|[,.:;])$", "", " ".join(words[:n]))
        if _norm(cand) == want:
            return cand
    return ""


def _title(slug: str) -> str:
    small = {"co", "of", "on", "in", "my", "go", "me", "to", "by"}
    return " ".join(w.upper() if len(w) <= 2 and w not in small else w.capitalize() for w in slug.split("-"))


def parse(html: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    exited = []
    head = soup.find(string=re.compile(r"^\s*Exited Deals\s*$"))
    box = head.find_parent(class_="dmRespCol") if head else None  # the list is split over several <ul>
    for li in (box.find_all("li") if box else []):
        t = li.get_text(" ", strip=True)
        if t and t not in exited:
            exited.append(t)
    base = {t: _norm(re.split(r"\s+\(|\s+/\s+|\s+-\s+", t)[0]) for t in exited}

    tiles = []
    for it in soup.select("div.photoGalleryThumbs"):
        a = it.select_one(".image-container a")
        if not a or not a.get("data-image-url"):
            continue
        slug = _slug_from_file(a["data-image-url"])
        if not slug or slug in ("central-texas-angel-network",):
            continue
        cap = it.select_one(".caption-text")
        cap = cap.get_text(" ", strip=True) if cap else ""
        href = re.sub(r"\?srsltid=.*$", "", a.get("href") or "")
        tiles.append({"slug": slug, "key": _norm(slug), "cap": cap, "href": href})

    # match exited-list names to tiles: exact, then prefix, then long common prefix
    match = {}

    def common(a, b):
        n = 0
        while n < min(len(a), len(b)) and a[n] == b[n]:
            n += 1
        return n

    for rule in ("exact", "prefix", "common"):
        for t, b in base.items():
            if t in match.values():
                continue
            for tile in tiles:
                k = tile["key"]
                if k in match:
                    continue
                ok = (k == b if rule == "exact" else
                      (min(len(k), len(b)) >= 5 and (k.startswith(b) or b.startswith(k))) if rule == "prefix"
                      else common(k, b) >= 8)
                if ok:
                    match[k] = t
                    break

    out = []
    for tile in tiles:
        listed = match.get(tile["key"])
        cap = tile["cap"]
        is_exit = bool(listed) or "*EXITED*" in cap
        name = (re.split(r"\s+\(|\s+/\s+|\s+-\s+", listed)[0] if listed
                else _from_caption(tile["slug"], cap) or _title(tile["slug"]))
        desc = re.sub(r"\s*\*EXITED\*\s*", "", cap).strip()
        if listed and listed != name:
            desc = (f"Listed as '{listed}'. " + desc).strip()
        out.append({"company_name": name, "company_url": tile["href"],
                    "status": "exited" if is_exit else "active", "description": desc[:200]})
    for t in exited:
        aka = any(o != t and t.lower() in o.lower() for o in exited)  # e.g. "X (Was <t>)" already listed
        if t not in match.values() and not aka:
            name = re.split(r"\s+\(|\s+/\s+|\s+-\s+", t)[0]
            out.append({"company_name": name, "status": "exited",
                        "description": (f"Listed as '{t}' under Exited Deals" if t != name else "Listed under Exited Deals")})
    return out
