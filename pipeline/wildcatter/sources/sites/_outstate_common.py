"""Small shared helpers for the out-of-state investor parsers (not a site module)."""
import json
import re

from bs4 import BeautifulSoup

from .insight_partners import STATES

CODES = set(STATES.values())


def city_state(text: str) -> tuple[str, str]:
    """("Austin", "TX") from "Austin, TX" / "Austin, Texas[, USA]"; empty strings otherwise."""
    parts = [p.strip().rstrip(".") for p in (text or "").split(",")]
    if len(parts) == 3 and parts[2].replace(".", "") in ("US", "USA", "United States"):
        parts = parts[:2]
    if len(parts) != 2:
        return "", ""
    city, st = parts
    state = st if st in CODES else STATES.get(st.lower(), "")
    if not state or len(city) > 40 or re.search(r"[&/;|]", city):
        return "", ""
    return ("" if city.lower() == st.lower() else city), state


def next_payload(html: str) -> str:
    """Concatenated text of a Next.js page's self.__next_f.push() chunks."""
    buf = []
    for sc in BeautifulSoup(html, "lxml").find_all("script"):
        t = sc.string or ""
        if t.startswith("self.__next_f.push("):
            a = json.loads(t[len("self.__next_f.push("):].rstrip(";").rstrip(")"))
            if len(a) > 1 and isinstance(a[1], str):
                buf.append(a[1])
    return "".join(buf)


def text_of(el) -> str:
    return " ".join(el.get_text(" ", strip=True).split()) if el else ""


def logo_name(alt: str, href: str = "") -> str:
    """Company name from a logo's alt text, falling back to the profile link slug."""
    alt = re.sub(r"\s*\b(company\s+)?logo\b\s*$", "", (alt or "").strip(), flags=re.I).strip()
    if alt:
        return alt
    return href.rstrip("/").split("/")[-1].replace("-", " ").title()


def tagline(text: str) -> str:
    """First sentence of a longer blurb if it fits in 200 characters, else nothing."""
    first = re.split(r"(?<=[a-z0-9\)][.!?])\s+(?=[A-Z])", " ".join((text or "").split()), maxsplit=1)[0]
    return first if len(first) <= 200 else ""
