"""Name, domain and identifier normalisation used by matching and display."""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlparse

# Legal-form tokens dropped from the *end* of a name for matching purposes.
LEGAL_SUFFIXES = {
    "inc", "incorporated", "llc", "l l c", "lc", "corp", "corporation", "co", "company", "ltd",
    "limited", "lp", "llp", "pllc", "pbc", "pc", "plc", "gmbh", "sa", "bv", "ag", "holdings",
    "holding", "the", "usa", "us",
}
# Tokens that almost never distinguish two companies; down-weighted in similarity.
GENERIC_TOKENS = {
    "technologies", "technology", "tech", "labs", "lab", "systems", "solutions", "group",
    "software", "health", "energy", "bio", "biosciences", "therapeutics", "pharmaceuticals",
    "pharma", "medical", "global", "international", "services", "partners", "ventures",
    "capital", "networks", "network", "data", "digital", "ai", "robotics", "aerospace", "space",
    "industries", "innovations", "sciences", "science", "research", "analytics", "enterprises",
    "texas", "america", "american",
}

_ws = re.compile(r"\s+")
_nonalnum = re.compile(r"[^a-z0-9 ]+")
_paren = re.compile(r"\([^)]*\)")
_dba = re.compile(r"\b(d/?b/?a|doing business as|formerly known as|f/?k/?a|formerly)\b.*$", re.I)

FREE_MAIL_OR_PLATFORM = {
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "aol.com", "icloud.com",
    "linkedin.com", "facebook.com", "twitter.com", "x.com", "instagram.com", "youtube.com",
    "angel.co", "wellfound.com", "crunchbase.com", "linktr.ee", "bit.ly", "github.com",
    "apple.com", "google.com", "medium.com", "wixsite.com", "squarespace.com", "godaddysites.com",
    "sites.google.com", "notion.site", "webflow.io", "myshopify.com", "apps.apple.com",
    "play.google.com", "wordpress.com", "weebly.com", "carrd.co", "substack.com",
}


def ascii_fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")


def clean_display_name(name: str) -> str:
    """Tidy a raw name for display: collapse whitespace, strip trailing punctuation."""
    s = _ws.sub(" ", (name if isinstance(name, str) else "").strip()).strip(" ,;")
    return s


def aliases(name: str) -> list[str]:
    """Split 'X (formerly Y)' / 'X dba Y' into separate candidate names."""
    out = []
    raw = name if isinstance(name, str) else ""
    m = re.search(r"\b(?:d/?b/?a|doing business as)\b\s*(.+)$", raw, re.I)
    if m:
        out.append(m.group(1))
    for inner in re.findall(r"\(([^)]*)\)", raw):
        inner2 = re.sub(r"^(formerly|f/?k/?a|formerly known as|dba|d/b/a|aka|now)\s+", "", inner.strip(), flags=re.I)
        if inner2 and len(inner2) > 2:
            out.append(inner2)
    return out


def normalize_name(name: str) -> str:
    """Canonical matching key: lowercase ascii, no punctuation, no trailing legal forms."""
    if not isinstance(name, str):
        return ""
    s = ascii_fold(name).lower()
    s = _dba.sub("", s)
    s = _paren.sub(" ", s)
    s = s.replace("&", " and ").replace("+", " and ")
    s = re.sub(r"(?<=\w)['’`](?=s\b)", "", s)      # Bob's -> Bobs
    s = re.sub(r"\b([a-z])\.(?=[a-z]\b|[a-z]\.)", r"\1", s)  # a.i. -> ai
    s = _nonalnum.sub(" ", s)
    toks = [t for t in _ws.sub(" ", s).strip().split(" ") if t]
    while len(toks) > 1 and toks[-1] in LEGAL_SUFFIXES:
        toks.pop()
    if len(toks) > 1 and toks[0] == "the":
        toks = toks[1:]
    return " ".join(toks)


def core_name(name_norm: str) -> str:
    """Matching key with generic trailing words removed ('acme technologies' -> 'acme')."""
    toks = name_norm.split(" ")
    while len(toks) > 1 and toks[-1] in GENERIC_TOKENS:
        toks.pop()
    return " ".join(toks)


def squash(name_norm: str) -> str:
    return name_norm.replace(" ", "")


# Domains found to have been taken over (spam, gambling). Never shown or used for matching.
HIJACKED_DOMAINS = {"scriberule.com", "houstonexponential.org", "buildsecfoundry.com"}


def normalize_domain(url: str | None) -> str | None:
    """Registrable-ish domain of a URL; None for platforms and free mail hosts."""
    if not isinstance(url, str) or not url:
        return None
    u = url.strip().lower()
    if not u or u in {"n/a", "na", "none", "null", "-"}:
        return None
    if "@" in u and "/" not in u:
        u = u.split("@", 1)[1]
    if not re.match(r"^[a-z]+://", u):
        u = "http://" + u
    try:
        host = urlparse(u).hostname or ""
    except ValueError:
        return None
    host = host.strip(".")
    if host.startswith("www."):
        host = host[4:]
    if "." not in host or " " in host:
        return None
    parts = host.split(".")
    two_level = {"co.uk", "com.au", "co.in", "com.br", "co.jp", "com.mx", "co.il", "co.nz"}
    if len(parts) >= 3 and ".".join(parts[-2:]) in two_level:
        dom = ".".join(parts[-3:])
    else:
        dom = ".".join(parts[-2:])
    if dom in FREE_MAIL_OR_PLATFORM or host in FREE_MAIL_OR_PLATFORM or dom in HIJACKED_DOMAINS:
        return None
    return dom


def slugify(name: str) -> str:
    s = ascii_fold(name).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "x"


def zip5(z: str | None) -> str | None:
    if not z:
        return None
    m = re.match(r"^\s*(\d{5})", str(z))
    return m.group(1) if m else None
