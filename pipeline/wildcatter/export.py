"""Analytics layer -> static JSON for the site (site/data).

core.json holds every tracked company, investor, round, award and link in compact columnar
form so the browser can filter and aggregate everything itself: each number on the site is a
count or sum over these rows, which is what lets every number open its underlying records.
Long-form facts with their sources live in sharded detail files loaded on demand.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import shutil
from collections import Counter, defaultdict
from datetime import date, datetime, timezone

from .names import core_name, normalize_name, squash
from .resolve import pretty_name
from .places import Places, address_line
from . import config, geo
from .build import _records
from .rounds import date_precision, round_precision
from .classify import TAXONOMY

def moved_ids(here: dict[str, set[str]], path=None) -> dict[str, dict[str, str]]:
    """Old address -> current one, for records that were joined to another (data/moved_ids.csv, written by tools/old_links.py).
    A chain is followed to its end; an address that has a record of its own, or leads nowhere, is left out."""
    path, out = path or config.DATA / "moved_ids.csv", {}
    if not path.exists():
        return {"startup": {}, "investor": {}}
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for kind, ids in here.items():
        step, out[kind] = {r["old"]: r["new"] for r in rows if r["kind"] == kind}, {}
        for old in step:
            new, seen = step[old], {old}
            while new not in ids and new in step and new not in seen:
                seen.add(new)
                new = step[new]
            if old not in ids and new in ids:
                out[kind][old] = new
    return out


def live_site(url: str | None, lapsed: dict | None = None) -> str | None:
    """The web address to show, or None when the domain has lapsed and now shows someone else's (often gambling) page."""
    if not url:
        return url
    lapsed = LAPSED if lapsed is None else lapsed
    host = re.sub(r"^https?://", "", url.lower()).split("/")[0].removeprefix("www.")
    return None if host in lapsed else url


def _lapsed() -> dict[str, str]:
    p = config.CURATED / "websites_lapsed.csv"
    return {r["domain"]: r["what_it_shows_now"] for r in csv.DictReader(p.open(encoding="utf-8"))} if p.exists() else {}


LAPSED = _lapsed()
LABELS = ["VERIFIED", "LIKELY", "UNCONFIRMED", "LEFT_TEXAS"]       # a headline counts the first two
STATUSES = ["active", "acquired", "public", "shut_down", "moved_out", "exited"]
SIGNALS = ["portfolio", "announced_round", "formd_equity", "sbir", "state_award", "program", "university_spinout"]
FAMILIES = ["sec", "federal_awards", "state", "investor_page", "program_page", "news", "company_site", "university", "patent"]
RELATIONS = ["portfolio", "cohort", "round_participant", "round_lead"]
INVESTOR_TYPES = ["vc", "cvc", "angel_group", "family_office", "accelerator", "university_fund", "state_fund", "growth_pe", "unknown"]
SOURCE_INFO = {  # key prefix -> (display name, licence / terms note)
    "sbir": ("SBIR.gov award data", "U.S. government public data"),
    "formd": ("SEC Form D data sets", "U.S. government public data"),
    "portfolio": ("Investor portfolio page", "Facts and links only"),
    "program": ("Program / cohort page", "Facts and links only"),
    "news": ("News and press releases", "Extracted facts and links only; no article text"),
    "newsinv": ("Investors named in news", "Extracted facts and links only"),
    "nsf": ("NSF award search", "U.S. government public data"), "nih": ("NIH RePORTER", "U.S. government public data"),
    "usaspending": ("USAspending.gov", "U.S. government public data"),
    "exits": ("News and press releases (exits)", "Extracted facts and links only"),
    "state": ("State of Texas records", "Public records"),
    "hq_checked": ("Headquarters read by hand", "Facts and links only"),
    "company_site": ("Company's own website", "Facts and links only"),
    "investor_list": ("Investor's own site", "Facts and links only"),
}


STAGES = [("pre-seed", "Pre-seed"), ("seed", "Seed"), ("series-a", "Series A"), ("series-b", "Series B"), ("series-c", "Series C"),
          ("series-d-plus", "Series D+"), ("growth", "Growth & late"), ("other", "Other stated"), ("unstated", "Stage not stated")]


def stage_bucket(s: str | None) -> str:
    """Sources word stages many ways. Bucket the wording; never infer a stage from the amount."""
    if not s:
        return "unstated"
    t = s.lower().replace("_", "-")
    named = set(re.findall(r"pre-seed|seed|series[- ][a-k]\b|growth", re.sub(r"pre-series[- ][a-k]", "seed", t)))
    if len(named) > 1 and re.search(r"\band\b|&|\+|/", t):
        return "other"            # one figure for two rounds ("pre-seed and seed"): neither stage alone
    if t.startswith(("pre-seed", "angel", "friends")):
        return "pre-seed"
    m = re.search(r"series[- ]([a-k])", t)
    if m and not t.startswith("pre-series"):
        return {"a": "series-a", "b": "series-b", "c": "series-c"}.get(m.group(1), "series-d-plus")
    if "seed" in t or t.startswith("pre-series"):
        return "seed"
    if re.search(r"growth|late|mezz|pre-ipo", t):
        return "growth"
    return "other"


def _int(v):
    return int(v) if v is not None else None


def _iso(d):
    return d.isoformat() if isinstance(d, (date, datetime)) else d


COMPANY_SHARDS, INVESTOR_SHARDS = 96, 32     # few enough files for any static host, small enough to load on a click


def _shard(cid: str, n: int = COMPANY_SHARDS) -> str:
    """FNV-1a, because the browser computes the same hash to find the file."""
    h = 2166136261
    for b in cid.encode():
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return str(h % n)


def _mask(values, vocab) -> int:
    return sum(1 << vocab.index(v) for v in values if v in vocab)


def _src_name(source: str) -> str:
    return SOURCE_INFO.get(source.split(":")[0], (source, ""))[0]


def _shows(srcs: list[dict], amount) -> str | None:
    """The page to link beside a round: an announcement that states the amount shown, else any source that does, else an announcement."""
    same = [s for s in srcs if amount and s["amount"] == amount]
    news = [s for s in srcs if s["type"] == "round"]
    return next((s["source_url"] for s in [*(s for s in same if s["type"] == "round"), *same, *news, *srcs] if s["source_url"]), None)


def export(con) -> dict:
    out = config.SITE_DATA
    out.mkdir(parents=True, exist_ok=True)
    for sub in ("company", "investor"):
        shutil.rmtree(out / sub, ignore_errors=True)
        (out / sub).mkdir()
    metros = geo.metros()
    metro_keys = list(metros)
    ind_keys = [k for k, _ in TAXONOMY]

    comps_all = _records(con, "SELECT * FROM analytics.company")
    comps = sorted([c for c in comps_all if c["tracked"] and c["lat"] is not None], key=lambda c: c["company_id"])
    cidx = {c["company_id"]: i for i, c in enumerate(comps)}
    all_by_id = {c["company_id"]: c for c in comps_all}
    investors = sorted(_records(con, "SELECT * FROM analytics.investor"), key=lambda r: r["investor_id"])
    parts = _records(con, "SELECT * FROM analytics.participation")
    rounds = _records(con, "SELECT * FROM analytics.round ORDER BY date NULLS FIRST, round_id")
    grants = _records(con, "SELECT * FROM analytics.grant ORDER BY date NULLS FIRST, grant_id")
    exits = _records(con, "SELECT * FROM analytics.exit ORDER BY date NULLS FIRST")
    members = _records(con, "SELECT * FROM analytics.program_membership")
    locations = _records(con, "SELECT * FROM analytics.location ORDER BY date")
    conflicts = _records(con, "SELECT * FROM analytics.conflict")
    evidence = _records(con, "SELECT * FROM analytics.company_evidence")
    programs = {r["slug"]: r for r in _records(con, "SELECT * FROM raw.program_index")}

    # ---- investors: keep profiled ones and any name-only investor tied to a tracked company ------
    inv_companies = defaultdict(set)
    for p in parts:
        inv_companies[p["investor_id"]].add(p["company_id"])
    investors = [i for i in investors if i["profiled"] or any(c in cidx for c in inv_companies[i["investor_id"]])]
    iidx = {i["investor_id"]: n for n, i in enumerate(investors)}

    # ---- how exact each date is: 0 a day, 1 a month, 2 a year -------------------------------------
    said, exit_how = {}, {}
    for e, t, d, x, u in con.execute("SELECT event_id, type, event_date, detail, source_url FROM clean.event WHERE type IN ('round', 'formd', 'exit')").fetchall():
        note = ((json.loads(x) if isinstance(x, str) else x) or {}).get("notes") or ""
        if t == "exit":
            exit_how[(d, u)] = date_precision(note)
        else:
            said[e] = (d, note if t == "round" else "")
    vague = set(con.execute("""SELECT m.entity_id, e.event_date FROM clean.event e JOIN analytics.entity_map m ON m.mention_id = e.mention_id
                               WHERE e.type = 'grant' AND e.date_precision = 'year'""").fetchall())
    exact = ("day", "month", "year").index
    round_how = lambda r: exact(round_precision(r["date"], [said[e] for e in json.loads(r["event_ids"]) if e in said]))      # noqa: E731
    exit_exact = lambda x: exact(exit_how.get((x["date"], x["source_url"]), "day"))                                       # noqa: E731
    grant_how = lambda g: 2 if (g["company_id"], g["date"]) in vague else 0                                               # noqa: E731
    # ---- rounds ----------------------------------------------------------------------------------
    r_rows, ridx = [], {}
    part_by_round = defaultdict(list)
    for p in parts:
        if p["round_id"]:
            part_by_round[p["round_id"]].append(p)
    for r in rounds:
        if r["company_id"] not in cidx:
            continue
        srcs = json.loads(r["sources"])
        ridx[r["round_id"]] = len(r_rows)
        invs = sorted({iidx[p["investor_id"]] for p in part_by_round[r["round_id"]] if p["investor_id"] in iidx})
        leads = sorted({iidx[p["investor_id"]] for p in part_by_round[r["round_id"]] if p["relation"] == "round_lead" and p["investor_id"] in iidx})
        r_rows.append([cidx[r["company_id"]], _iso(r["date"]), r["amount"], r["amount_kind"], stage_bucket(r["stage"]), r["amount_basis"],
                       invs, leads, int(bool(r["has_formd"])), int(bool(r["has_announcement"])),
                       _shows(srcs, r["amount"]), round_how(r)])
    # ---- grants ------------------------------------------------------------------------------------
    agencies = sorted({g["agency"] or "State of Texas" for g in grants})
    subtypes = sorted({g["subtype"] or "" for g in grants})
    g_rows = [[cidx[g["company_id"]], _iso(g["date"]), g["amount"], subtypes.index(g["subtype"] or ""),
               agencies.index(g["agency"] or "State of Texas"), grant_how(g)] for g in grants if g["company_id"] in cidx]
    # ---- links (investor <-> tracked company) ------------------------------------------------------
    l_rows, seen = [], set()
    for p in parts:
        if p["investor_id"] in iidx and p["company_id"] in cidx:
            key = (p["investor_id"], p["company_id"], p["relation"], p["round_id"])
            if key in seen:
                continue
            seen.add(key)
            l_rows.append([iidx[p["investor_id"]], cidx[p["company_id"]], RELATIONS.index(p["relation"]),
                           ridx.get(p["round_id"], -1), p["date"].year if p["date"] else None])
    inv_of_company = defaultdict(set)
    for l in l_rows:
        inv_of_company[l[1]].add(l[0])
    # ---- companies -----------------------------------------------------------------------------------
    c_cols = ["id", "name", "city", "metro", "lat", "lon", "prec", "label", "status", "inds", "founded", "first_seen",
              "last", "equity", "grants", "n_rounds", "n_grants", "signals", "families", "moved_in", "moved_out",
              "desc", "domain", "investors", "addr", "addr_src", "addr_url", "was", "unstated"]
    c_rows = []
    spots, ev_of = Places(), _group(evidence, "company_id")

    def street(row, cik=None):
        if not row:
            return ["", "", ""]
        url = row["source_url"]
        if row["kind"] == "cik":
            url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={row['key']}&type=D"
        return [address_line(row), row["source"], url]

    for c in comps:
        d = c["description"] or ""
        at = None if c["moved_out"] else spots.company(c, ev_of.get(c["company_id"], []))
        lat, lon = (at["lat"], at["lon"]) if at else (round(c["lat"], 5), round(c["lon"], 5))   # a ZIP or city centre, never nudged to look exact
        old = None if at or c["moved_out"] else spots.company(c, ev_of.get(c["company_id"], []), older=True)
        was = 0
        if old:
            line, src, url = street(old)
            was = [old["lat"], old["lon"], line, f"{src}, {str(old['as_of'])[:4]}", url]
        c_rows.append([
            c["company_id"], c["name"], c["hq_city"], metro_keys.index(c["metro"]), lat, lon,
            3 if at else {"zip": 0, "city": 1, "implied": 2}.get(c["loc_precision"], 1), LABELS.index(c["label"]),
            STATUSES.index(c["status"]), [ind_keys.index(t) for t in c["industries"]], _int(c["founded_year"]),
            _int(c["first_seen_year"]), _iso(c["last_activity"]), round(c["equity_total"] or 0), round(c["grant_total"] or 0),
            c["n_rounds"], c["n_grants"], _mask(c["signals"], SIGNALS), _mask(c["families"], FAMILIES),
            int(bool(c["moved_in"])), int(bool(c["moved_out"])), (d[:157] + "…") if len(d) > 160 else d, live_site(c["domain"]),
            sorted(inv_of_company[cidx[c["company_id"]]]), *street(at), was, round(c["unstated_total"] or 0),
        ])
    # ---- investor rows + detail -----------------------------------------------------------------------
    i_cols = ["id", "name", "type", "city", "state", "country", "region", "tx", "metro", "lat", "lon", "stages",
              "sectors", "website", "profiled", "n_listed", "n_located", "n_tx", "desc", "addr", "addr_src", "addr_url"]
    i_rows = []
    parts_by_inv = defaultdict(list)
    inv_shards = defaultdict(dict)
    for p in parts:
        parts_by_inv[p["investor_id"]].append(p)
    for inv in investors:
        ps = parts_by_inv[inv["investor_id"]]
        listed = {p["company_id"] for p in ps}
        located = {c for c in listed if all_by_id[c]["current_state"] or all_by_id[c]["hq_city"]}
        tx = {c for c in listed if c in cidx and comps[cidx[c]]["label"] in ("VERIFIED", "LIKELY")}
        at = spots.investor(inv)
        i_rows.append([inv["investor_id"], inv["name"], INVESTOR_TYPES.index(inv["type"] if inv["type"] in INVESTOR_TYPES else "unknown"),
                       inv["hq_city"], inv["hq_state"], inv["hq_country"], inv["region"], int(bool(inv["tx_based"])),
                       metro_keys.index(inv["metro"]) if inv["metro"] else -1, at["lat"] if at else inv["lat"], at["lon"] if at else inv["lon"], inv["stages"], inv["sectors"],
                       live_site(inv["website"]), int(bool(inv["profiled"])), len(listed), len(located), len(tx), inv["description"], *street(at)])
        portfolio = []
        for cid in sorted(listed, key=lambda x: all_by_id[x]["name"].lower()):
            c = all_by_id[cid]
            p0 = next(p for p in ps if p["company_id"] == cid)
            portfolio.append({"id": cid if cid in cidx else None, "name": c["name"],
                              "hq": ", ".join(x for x in (c["current_city"] or c["hq_city"], c["current_state"]) if x) or None,
                              "tracked": cid in cidx, "label": c["label"] if cid in cidx else None,
                              "relation": sorted({p["relation"] for p in ps if p["company_id"] == cid}),
                              "status": p0["status"], "source_url": p0["source_url"], "retrieved_at": _iso(p0["retrieved_at"])})
        inv_shards[_shard(inv["investor_id"], INVESTOR_SHARDS)][inv["investor_id"]] = {
            "stages": inv["stages"], "sectors": inv["sectors"], "portfolio_url": inv["portfolio_url"], "founded_year": inv["founded_year"],
            "hq_basis": inv["hq_basis"], "hq_url": inv["hq_url"], "source_url": inv["source_url"], "retrieved_at": _iso(inv["retrieved_at"]),
            "portfolio": portfolio}
    for sh, payload in inv_shards.items():
        (out / "investor" / f"{sh}.json").write_text(json.dumps(payload, separators=(",", ":"), default=str))
    # ---- company detail shards -------------------------------------------------------------------------
    by = lambda rows, key="company_id": _group(rows, key)  # noqa: E731
    g_by, r_by, x_by, m_by, loc_by, ev_by = by(grants), by(rounds), by(exits), by(members), by(locations), by(evidence)
    conf_by = _group(conflicts, "entity_id")
    p_by = by(parts)
    inv_name = {i["investor_id"]: i["name"] for i in investors}
    shards = defaultdict(dict)
    for c in comps:
        cid = c["company_id"]
        shards[_shard(cid)][cid] = {
            "name": c["name"], "description": c["description"], "description_source": c["description_source"],
            "description_family": c["description_family"], "domain": live_site(c["domain"]),
            "reasons": json.loads(c["reasons"]), "industry_why": json.loads(c["industry_why"]),
            "current": {"city": c["current_city"], "state": c["current_state"]},
            **({"undated": {"equity": c["undated_equity"], "unstated": c["undated_unstated"]}} if c["undated_equity"] or c["undated_unstated"] else {}),
            "locations": [{"city": l["city"], "state": l["state"], "zip": l["zip"], "date": _iso(l["date"]), "dated": bool(l["dated"]),
                           "basis": l["basis"], "source": _src_name(l["source"]), "url": l["source_url"]} for l in _dedupe_locs(loc_by[cid])],
            "rounds": [{"date": _iso(r["date"]), "exact": round_how(r), "amount": r["amount"], "kind": r["amount_kind"], "stage": r["stage"],
                        "basis": r["amount_basis"], **({"why": r["kind_reason"], "why_url": r["kind_url"]} if r["kind_reason"] else {}), "sources": [{**s, "name": _src_name(s["source"])} for s in json.loads(r["sources"])],
                        "investors": sorted({(p["investor_id"], inv_name.get(p["investor_id"], p["investor_id"]), p["relation"]) for p in part_by_round[r["round_id"]]})}
                       for r in r_by[cid]],
            "grants": [{"date": _iso(g["date"]), "exact": grant_how(g), "amount": g["amount"], "label": g["label"], "title": g["title"],
                        "source": _src_name(g["source"]), "url": g["source_url"]} for g in g_by[cid]],
            "programs": [{"label": m["label"], "program": m["program"], "year": m["year"], "url": m["source_url"]} for m in m_by[cid]],
            "exits": [{"type": x["exit_type"], "date": _iso(x["date"]), "exact": exit_exact(x), "label": x["label"], "amount": x["amount"], "url": x["source_url"]} for x in x_by[cid]],
            "investors": [{"id": p["investor_id"] if p["investor_id"] in iidx else None, "name": inv_name.get(p["investor_id"], p["investor_id"]),
                           "relation": p["relation"], "status": p["status"], "url": p["source_url"], "retrieved_at": _iso(p["retrieved_at"])}
                          for p in sorted(p_by[cid], key=lambda p: (p["investor_id"], p["relation"]))],
            "evidence": [{"source": _src_name(e["source"]), "key": e["source"], "family": e["family"], "seen_as": e["name_as_seen"],
                          "where": ", ".join(x for x in (e["city"], e["state"]) if x) or None, "url": e["source_url"],
                          "retrieved_at": _iso(e["retrieved_at"]), "match": e["match_score"]} for e in ev_by[cid]],
            "conflicts": [{"attribute": k["attribute"], "shown": k["shown"], "rule": k["rule"], "candidates": json.loads(k["candidates"])} for k in conf_by[cid]],
        }
    for sh, payload in shards.items():
        (out / "company" / f"{sh}.json").write_text(json.dumps(payload, separators=(",", ":"), default=str))
    # ---- meta ------------------------------------------------------------------------------------------
    src_rows = _records(con, """SELECT split_part(source, ':', 1) AS key, count(*) AS mentions, max(retrieved_at) AS retrieved_at,
                                 count(DISTINCT source) AS n_sources FROM clean.mention GROUP BY 1 ORDER BY 1""")
    as_of = max((s["retrieved_at"] for s in src_rows if s["retrieved_at"]), default=None)
    headline = [c for c in comps if c["label"] in ("VERIFIED", "LIKELY")]
    meta = {
        "name": "TexAsterism", "as_of": _iso(as_of), "formd_through": _iso(con.execute("SELECT max(filing_date) FROM raw.formd").fetchone()[0]), "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "start_year": config.START_YEAR,
        "counts": {"companies_tracked": len(headline), "companies_unconfirmed": sum(c["label"] == "UNCONFIRMED" for c in comps), "companies_left": sum(c["label"] == "LEFT_TEXAS" for c in comps),
                   "investors": len(investors), "investors_tx": sum(1 for i in investors if i["tx_based"]),
                   "rounds": len(r_rows), "grants": len(g_rows), "links": len(l_rows),
                   "records_examined": len(comps_all),
                   "excluded": dict(Counter(c["category"] for c in comps_all if not c["tracked"]))},
        "sources": [{"key": s["key"], "name": SOURCE_INFO.get(s["key"], (s["key"], ""))[0], "terms": SOURCE_INFO.get(s["key"], ("", ""))[1],
                     "mentions": s["mentions"], "pages": s["n_sources"], "retrieved_at": _iso(s["retrieved_at"])} for s in src_rows],
        "vocab": {"labels": LABELS, "statuses": STATUSES, "signals": SIGNALS, "families": FAMILIES, "relations": RELATIONS,
                  "investor_types": INVESTOR_TYPES, "agencies": agencies, "grant_subtypes": subtypes, "regions": geo.REGION_ORDER, "stages": STAGES},
        "population_vintage": json.loads(geo.METRO_FILE.read_text())["population_vintage"],
    }
    also = defaultdict(set)                      # other names the record holds for one startup, so that a search finds it
    for cid, name in con.execute("SELECT e.entity_id, m.name FROM analytics.entity_map e JOIN clean.mention m USING (mention_id) WHERE m.kind = 'company'").fetchall():
        if cid in cidx:
            n, d = (squash(core_name(normalize_name(x)) or normalize_name(x)) for x in (name, comps[cidx[cid]]["name"]))
            if n and n not in d and d not in n:
                also[cidx[cid]].add(pretty_name(name))
    core = {
        "meta": meta,
        "also": [[i, *sorted(also[i])[:3]] for i in sorted(also)],
        "metros": [{"key": k, **{f: v[f] for f in ("name", "short", "population", "lat", "lon")}, "n_counties": len(v["counties"])} for k, v in metros.items()],
        "industries": [{"key": k, "label": l} for k, l in TAXONOMY],
        "programs": [{"key": k, "name": v["name"], "type": v["type"], "city": v["hq_city"], "state": v["hq_state"], "url": v["website"]} for k, v in sorted(programs.items())],
        "companies": {"cols": c_cols, "rows": c_rows},
        "investors": {"cols": i_cols, "rows": i_rows},
        "rounds": {"cols": ["c", "date", "amount", "kind", "stage", "basis", "investors", "leads", "formd", "announced", "url", "exact"], "rows": r_rows},
        "grants": {"cols": ["c", "date", "amount", "subtype", "agency", "exact"], "rows": g_rows},
        "links": {"cols": ["i", "c", "rel", "round", "year"], "rows": l_rows},
        "funds": {"cols": ["name", "city", "metro", "date", "amount", "target", "url"],
                  "rows": [[f["name"], f["city"], metro_keys.index(f["metro"]) if f["metro"] in metro_keys else -1, _iso(f["date"]), f["amount"], f["target"], f["source_url"]]
                           for f in _records(con, "SELECT * FROM analytics.fund ORDER BY date")]},
        "memberships": {"cols": ["c", "program", "year"], "rows": [[cidx[m["company_id"]], m["program"], m["year"]] for m in members if m["company_id"] in cidx]},
        "exits": {"cols": ["c", "type", "date", "amount", "label", "url", "exact"],
                  "rows": [[cidx[x["company_id"]], x["exit_type"], _iso(x["date"]), x["amount"], x["label"], x["source_url"], exit_exact(x)] for x in exits if x["company_id"] in cidx]},
    }
    (out / "core.json").write_text(json.dumps(core, separators=(",", ":"), default=str))
    (out / "moved.json").write_text(json.dumps(moved_ids({"startup": {r[0] for r in c_rows}, "investor": {r[0] for r in i_rows}}), separators=(",", ":"), sort_keys=True))
    return {"companies": len(c_rows), "investors": len(i_rows), "rounds": len(r_rows), "grants": len(g_rows), "links": len(l_rows),
            "core_bytes": (out / "core.json").stat().st_size, "shards": len(shards)}


def _group(rows, key):
    d = defaultdict(list)
    for r in rows:
        d[r[key]].append(r)
    return d


def _dedupe_locs(rows):
    out, last = [], None
    for l in rows:
        k = (geo.city_key(l["city"]), l["state"], l["basis"], l["source"])
        if k != last:
            out.append(l)
        last = k
    return out
