"""Form ADV firm list: registered and exempt-reporting investment advisers, published monthly by the SEC.

Access: https://www.sec.gov/data-research/sec-markets-data/information-about-registered-investment-advisers-exempt-reporting-advisers
Use here: an official headquarters (city, state, country) for venture firms that news stories only
name. Most U.S. venture managers appear as "exempt reporting advisers". A firm is matched on its full
normalised name, only when exactly one adviser headquarters fits. Phone numbers and street addresses
are dropped at ingest.
"""
from __future__ import annotations

import io
import re
import zipfile

import pandas as pd

from .. import config
from . import CONTACT, held, whole
from ..names import normalize_name
from .formd import _get, _session

LANDING = ("https://www.sec.gov/data-research/sec-markets-data/"
           "information-about-registered-investment-advisers-exempt-reporting-advisers")
EXTRACT = config.EXTRACTS / "adv_firms.parquet"
DROP = {"management", "advisors", "advisers", "adviser", "advisor", "company", "co", "gp", "manager", "associates", "services", "group"}


def match_key(name: str | None) -> str:
    toks = normalize_name(name or "").split(" ")
    while len(toks) > 1 and toks[-1] in DROP:
        toks.pop()
    return " ".join(toks)


def _pick(cols, *needles):
    return next((c for c in cols if all(n in c.lower() for n in needles)), None)


def build_extract(retrieved_at: str) -> pd.DataFrame:
    s = _session()
    html = _get(s, LANDING).text
    hrefs = [h if h.startswith("http") else "https://www.sec.gov" + h for h in re.findall(r'href="([^"]+\.(?:zip|xlsx))"', html, re.I)]
    print("adv links:", len(hrefs), hrefs[:6])
    exempt = [h for h in hrefs if "exempt" in h.lower()][:1]
    reg = [h for h in hrefs if "registered.zip" in h.lower()][:1] or [h for h in hrefs if "exempt.zip" not in h.lower()][:1]
    frames = []
    for url, kind in [(u, "era") for u in exempt] + [(u, "ria") for u in reg]:
        blob = _get(s, url).content
        if url.lower().endswith(".zip"):
            z = zipfile.ZipFile(io.BytesIO(blob))
            name = max(z.namelist(), key=lambda n: z.getinfo(n).file_size)
            blob = z.read(name)
        else:
            name = url
        df = pd.read_excel(io.BytesIO(blob), dtype=str) if name.lower().endswith(("xlsx", "xls")) else \
            pd.read_csv(io.BytesIO(blob), dtype=str, encoding="latin-1", on_bad_lines="skip")
        c = list(df.columns)
        print(kind, name, len(df), c[:25])
        out = pd.DataFrame({
            "business_name": df[_pick(c, "primary business name")], "legal_name": df[_pick(c, "legal name")],
            "city": df[_pick(c, "main office city")], "state": df[_pick(c, "main office state")],
            "country": df[_pick(c, "main office country")], "kind": kind, "source_url": LANDING})
        web = _pick(c, "website")
        out["website"] = df[web] if web else None
        frames.append(out)
    full = pd.concat(frames, ignore_index=True).drop_duplicates(["business_name", "legal_name", "city"])
    full.loc[full["website"].astype(str).str.contains(CONTACT), "website"] = None       # some filers type an e-mail address there
    whole(len(full), held(EXTRACT), 0.9)
    full["retrieved_at"] = retrieved_at
    full.to_parquet(EXTRACT, index=False, compression="zstd")
    return full


def lookup() -> dict[str, dict]:
    """match key -> firm, only for keys that point to a single headquarters."""
    if not EXTRACT.exists():
        return {}
    d = pd.read_parquet(EXTRACT)
    d = d.astype(object).where(d.notna(), None)
    out: dict[str, dict | None] = {}
    for r in d.to_dict("records"):
        for nm in {r["business_name"], r["legal_name"]}:
            k = match_key(nm)
            if len(k) < 4:
                continue
            if not r["city"]:        # the SEC withholds an office that is also a home: the firm is listed, its place is not
                out[k] = None
                continue
            hq = (str(r["city"]).title(), r["state"], r["country"])
            prev = out.get(k)
            if k in out and prev is None:
                continue
            if prev and prev["hq"] != hq:
                out[k] = None
            else:
                out[k] = {**r, "hq": hq}
    return {k: v for k, v in out.items() if v}
