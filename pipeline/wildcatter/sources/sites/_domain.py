"""Shared helper for logo-only portfolio pages: derive a display name from a company link.
If the surrounding text spells the domain out as words ("Biky Bikes" for bikybikes.com), that
spelling is used; otherwise the capitalised domain label."""
import re
from urllib.parse import urlparse


def name_from_link(href: str, text: str = "") -> str:
    host = urlparse(href).netloc.lower().removeprefix("www.")
    parts = host.split(".")
    if len(parts) > 2 and parts[0] in ("app", "get", "shop", "go", "join", "welcome", "home"):
        parts = parts[1:]
    label = parts[0]
    key = re.sub(r"[^a-z0-9]", "", label)
    words = re.findall(r"[A-Za-z0-9]+", text or "")
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            run = words[i:i + n]
            if "".join(run).lower() == key and run[0][0].isupper():
                return " ".join(run)
    return " ".join(w.capitalize() for w in label.split("-"))
