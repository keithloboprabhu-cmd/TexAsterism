"""SEC Form ADV monthly firm rosters (registered and exempt reporting advisers).

Access: https://www.sec.gov/data-research/sec-markets-data/information-about-registered-investment-advisers-exempt-reporting-advisers
Terms: SEC fair-access policy; requests carry SEC_CONTACT_EMAIL (never committed).

Kept: advisers that manage venture capital funds (Schedule D count) or claim the venture capital
fund adviser exemption (Item 2B(1)). Texas ones are all loaded as investors; those elsewhere are
loaded only when their name matches an investor already named by another source, to supply a
headquarters. Dropped: street addresses, phone and fax numbers, people.
"""
from __future__ import annotations

import io
import json
import re
import zipfile

import pandas as pd

from .. import config
from ..fetch import Fetcher, utc_today
from ..names import clean_display_name, normalize_domain, normalize_name, zip5

LANDING = ("https://www.sec.gov/data-research/sec-markets-data/"
           "information-about-registered-investment-advisers-exempt-reporting-advisers")
RAW_DIR = config.RAW / "adv"
EXTRACT = config.EXTRACTS / "adv_tx.parquet"
SOURCE = "adv"


def download(fetcher: Fetcher | None = None) -> str:
    f = fetcher or Fetcher(user_agent=config.sec_user_agent(), min_interval=0.5)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    links = re.findall(r'href="([^"]*\.zip)"', f.get(LANDING, max_age_days=1).text)
    # newest month first on the page: one exempt and one registered roster
    pick = {"exempt": next(x for x in links if "exempt" in x), "registered": next(x for x in links if "exempt" not in x)}
    for name, link in pick.items():
        r = f.get("https://www.sec.gov" + link, max_age_days=20, timeout=180)
        if r.status != 200:
            raise RuntimeError(f"HTTP {r.status} for {link}")
        (RAW_DIR / f"{name}.zip").write_bytes(r.content)
        (RAW_DIR / f"{name}.url").write_text("https://www.sec.gov" + link)
    (RAW_DIR / "retrieved.txt").write_text(utc_today())
    return utc_today()


def build_extract(retrieved_at: str | None = None) -> pd.DataFrame:
    stamp = RAW_DIR / "retrieved.txt"
    retrieved_at = retrieved_at or (stamp.read_text().strip() if stamp.exists() else utc_today())
    frames = []
    for name in ("exempt", "registered"):
        z = zipfile.ZipFile(RAW_DIR / f"{name}.zip")
        df = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), dtype=str, encoding="latin-1", low_memory=False)
        n_vc = pd.to_numeric(df["Total number of VC funds"], errors="coerce").fillna(0)
        is_vc = (n_vc > 0) | (df.get("2B(1)", pd.Series("", index=df.index)).fillna("") == "Y")
        sub = df[is_vc]
        frames.append(pd.DataFrame({
            "crd": sub["Organization CRD#"], "name": sub["Primary Business Name"], "legal_name": sub["Legal Name"],
            "city": sub["Main Office City"], "state": sub["Main Office State"], "country": sub["Main Office Country"],
            "zip": sub["Main Office Postal Code"], "website": sub["Website Address"],
            "n_vc_funds": pd.to_numeric(sub["Total number of VC funds"], errors="coerce"),
            "filed": sub["Latest ADV Filing Date"], "roster": name,
            "file_url": (RAW_DIR / f"{name}.url").read_text().strip(),
        }))
    out = pd.concat(frames, ignore_index=True).drop_duplicates("crd")
    out["retrieved_at"] = retrieved_at
    # some firms type an email address as their website: keep only its domain
    out["website"] = out["website"].str.replace(r"[A-Za-z0-9_.+-]+@([A-Za-z0-9-]+\.[A-Za-z0-9.-]+)", r"\1", regex=True)
    config.EXTRACTS.mkdir(parents=True, exist_ok=True)
    out.to_parquet(EXTRACT, index=False, compression="zstd")
    return out


ADVISER_WORDS = {"management", "advisors", "advisers", "gp", "company", "co", "mgmt", "services"}


def firm_key(name: str) -> str:
    """'Lux Capital Management, LLC' -> 'luxcapital': the adviser entity's name minus its legal wording."""
    toks = normalize_name(name).split(" ")
    while len(toks) > 1 and toks[-1] in ADVISER_WORDS:
        toks.pop()
    return "".join(toks)


US_STATE = re.compile(r"^[A-Z]{2}$")


def load_elsewhere(con) -> dict:
    """Headquarters for out-of-state investors named elsewhere: exact firm-name match only, and only
    when every matching adviser sits in the same place. Run after the curated loader."""
    named = {}
    for name, state in con.execute("SELECT name, state FROM clean.mention WHERE kind = 'investor' AND source <> 'adv'").fetchall():
        named.setdefault(firm_key(name), set()).add(state or None)
    df = con.execute("SELECT * FROM raw.adv WHERE coalesce(state, '') <> 'TX' ORDER BY crd").df()
    df = df.astype(object).where(df.notna(), None)
    hits: dict[str, list] = {}
    for r in df.itertuples(index=False):
        keys = {firm_key(r.name or ""), firm_key(r.legal_name or "")} & set(named)
        for k in keys:
            if len(k) >= 3:
                hits.setdefault(k, []).append(r)
    mentions, locs = [], []
    for key, rows in hits.items():
        places = {((r.city or "").title(), r.state or "", r.country or "") for r in rows}
        states = named[key] - {None}
        if len(places) != 1 or (states and rows[0].state not in states):
            continue
        r = rows[0]
        city = (r.city or "").title() or None
        state = r.state if r.state and US_STATE.match(r.state) else None
        country = "US" if r.country == "United States" else r.country
        mid = f"{SOURCE}:{r.crd}"
        name = pretty(clean_display_name(r.name or r.legal_name))
        url = f"https://adviserinfo.sec.gov/firm/summary/{r.crd}"
        web = r.website if normalize_domain(r.website) else None
        mentions.append({
            "mention_id": mid, "source": SOURCE, "family": "sec", "kind": "investor", "name": name,
            "name_norm": normalize_name(key if len(rows) > 1 else name), "aliases": None,
            "website": web.lower() if web else None, "domain": normalize_domain(web), "city": city, "state": state,
            "zip": None, "country": country, "duns": None, "uei": None, "cik": None, "founded_year": None,
            "description": None, "sector_hint": None, "first_date": None, "last_date": None, "people": None,
            "source_url": url, "retrieved_at": r.retrieved_at,
            "extra": json.dumps({"type": "vc", "n_vc_funds": int(r.n_vc_funds or 0), "roster": r.roster,
                                 "file_url": r.file_url, "filed": r.filed, "match_key": key}),
        })
        locs.append({"mention_id": mid, "city": city, "state": state, "zip": None, "country": country, "obs_date": None,
                     "basis": "filing_address", "source": SOURCE, "source_url": url, "retrieved_at": r.retrieved_at})
    mdf, ldf = pd.DataFrame(mentions), pd.DataFrame(locs)
    mdf = mdf.drop_duplicates("mention_id")
    con.execute("INSERT INTO clean.mention BY NAME SELECT * FROM mdf")
    con.execute("INSERT INTO clean.location_obs BY NAME SELECT * FROM ldf")
    return {"matched_out_of_state": len(mdf)}


def pretty(name: str) -> str:
    from ..resolve import pretty_name
    toks = pretty_name(name).split(" ")
    while len(toks) > 1 and toks[-1].strip(",.").lower() in ADVISER_WORDS:
        toks.pop()
    return " ".join(toks).strip(" ,")


def load(con) -> dict:
    from ..db import reset_source
    from ..resolve import pretty_name
    reset_source(con, SOURCE)
    con.execute(f"CREATE OR REPLACE TABLE raw.adv AS SELECT * FROM read_parquet('{EXTRACT}')")
    df = con.execute("SELECT * FROM raw.adv WHERE state = 'TX' ORDER BY crd").df()
    df = df.astype(object).where(df.notna(), None)
    mentions, locs = [], []
    for r in df.itertuples(index=False):
        mid = f"{SOURCE}:{r.crd}"
        name = pretty_name(clean_display_name(r.name or r.legal_name))
        url = f"https://adviserinfo.sec.gov/firm/summary/{r.crd}"
        web = r.website if normalize_domain(r.website) else None
        city = (r.city or "").title() or None
        legal = clean_display_name(r.legal_name)
        mentions.append({
            "mention_id": mid, "source": SOURCE, "family": "sec", "kind": "investor", "name": name,
            "name_norm": normalize_name(name), "aliases": [legal] if normalize_name(legal) != normalize_name(name) else None,
            "website": web.lower() if web else None, "domain": normalize_domain(web), "city": city, "state": "TX",
            "zip": zip5(r.zip), "country": "US", "duns": None, "uei": None, "cik": None, "founded_year": None,
            "description": None, "sector_hint": None, "first_date": None, "last_date": None, "people": None,
            "source_url": url, "retrieved_at": r.retrieved_at,
            "extra": json.dumps({"type": "vc", "n_vc_funds": int(r.n_vc_funds or 0), "roster": r.roster,
                                 "file_url": r.file_url, "filed": r.filed}),
        })
        locs.append({"mention_id": mid, "city": city, "state": "TX", "zip": zip5(r.zip), "country": "US", "obs_date": None,
                     "basis": "filing_address", "source": SOURCE, "source_url": url, "retrieved_at": r.retrieved_at})
    mdf, ldf = pd.DataFrame(mentions), pd.DataFrame(locs)
    con.execute("INSERT INTO clean.mention BY NAME SELECT * FROM mdf")
    con.execute("INSERT INTO clean.location_obs BY NAME SELECT * FROM ldf")
    return {"investors": len(mdf)}
