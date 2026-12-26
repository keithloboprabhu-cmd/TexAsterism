"""Entity resolution: merge mentions (one organisation as one source sees it) into entities.

Deterministic and explainable by design: every accepted or near-miss pair is stored in
`analytics.match_evidence` with the rule that fired and the features behind it, so any merge shown
on the site can be traced. Rules and thresholds are evaluated against labelled pairs in
`data/labels/er_pairs.csv` (see `evaluate.py`, METHODOLOGY.md §Matching).

Pipeline: blocking keys -> candidate pairs -> rule score in [0,1] -> accept at >= ACCEPT ->
union-find clusters -> stable slug ids.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from itertools import combinations

import pandas as pd
from rapidfuzz import fuzz
from rapidfuzz.distance import JaroWinkler

from .geo import city_key
from .names import GENERIC_TOKENS, LEGAL_SUFFIXES, core_name, normalize_name, slugify, squash

ACCEPT = 0.80        # merge automatically at or above this score
REVIEW = 0.60        # store as "possible match" between REVIEW and ACCEPT (never merged)
MAX_BLOCK = 60       # blocks larger than this are too generic to enumerate

INVESTOR_GENERIC = {"ventures", "venture", "capital", "partners", "vc", "fund", "management", "group",
                    "investments", "advisors", "equity", "growth", "holdings", "llc", "lp", "the"}


def _distinctive(core: str) -> int:
    """0 = weak (short single token), 1 = ok, 2 = strong."""
    sq = squash(core)
    toks = [t for t in core.split(" ") if t not in GENERIC_TOKENS]
    if len(sq) >= 10 or len(toks) >= 2 and len(sq) >= 8:
        return 2
    if len(sq) >= 6:
        return 1
    return 0


def _clean(v):
    """pandas hands back NaN for SQL NULL; matching code wants None."""
    if v is None or isinstance(v, float) and v != v:
        return None
    return v


def prepare(df: pd.DataFrame) -> list[dict]:
    recs = []
    for r in df.to_dict("records"):
        r = {k: (_clean(v) if not hasattr(v, "__len__") or isinstance(v, str) else v) for k, v in r.items()}
        norm = r["name_norm"] or normalize_name(r["name"])
        al = r.get("aliases")
        al = [] if al is None else list(al)
        alias_norms = {normalize_name(a) for a in al if a} - {norm, ""}
        core = core_name(norm)
        recs.append({
            "id": r["mention_id"], "source": r["source"], "family": r["family"], "name": r["name"], "norm": norm,
            "core": core, "sq": squash(norm), "sqcore": squash(core), "alias_norms": alias_norms,
            "domain": r.get("domain") or None, "state": (r.get("state") or None),
            "city": city_key(r.get("city")) if r.get("city") else None, "zip": r.get("zip") or None,
            "duns": r.get("duns") or None, "uei": r.get("uei") or None, "cik": r.get("cik") or None,
            "dist": _distinctive(core),
        })
    return recs


def blocks(recs: list[dict]) -> dict[str, list[int]]:
    b = defaultdict(list)
    for i, r in enumerate(recs):
        keys = {"n:" + r["sq"], "c:" + r["sqcore"]}
        keys |= {"n:" + squash(a) for a in r["alias_norms"]}
        if r["domain"]:
            keys.add("d:" + r["domain"])
        for k in ("duns", "uei", "cik"):
            if r[k]:
                keys.add(f"{k}:{r[k]}")
        if len(r["sqcore"]) >= 8:
            keys.add("f:" + r["sqcore"][:6] + ":" + (r["state"] or "?"))
        for k in keys:
            if len(k) > 4:
                b[k].append(i)
    return b


_ROMAN = re.compile(r"^(?:[ivx]{1,5}|[a-z]*\d+[a-z0-9]*)$")     # II, 4, 2b, 15a, bastrop3


def _series_numbers(norm: str) -> tuple:
    return tuple(t for t in norm.split(" ") if _ROMAN.match(t))


def score_pair(a: dict, b: dict) -> tuple[float, str, dict]:
    """Return (score, rule, evidence). Pure function of two prepared mentions.

    Out-of-state investor lists (`remote`) often give a bare name and no city. Thousands of such
    names collide by chance with Texas filers, so without a location or a shared domain they merge
    only on an exact name of eight or more letters."""
    score, rule, ev = _score(a, b)
    bare = any(x.get("remote") and not x["state"] for x in (a, b))
    if bare and score >= ACCEPT and rule != "domain+name" and not rule.startswith("shared_"):
        distinctive = a["sq"] == b["sq"] and len(a["sq"]) >= 8
        if not distinctive:
            return 0.70, rule + "+bare_remote_listing", ev
    return score, rule, ev


SOFT_INVESTOR_WORDS = {"ventures", "venture", "partners", "vc"}


def score_investor(a: dict, b: dict) -> tuple[float, str, dict]:
    """Investors are named consistently and rarely share a name, so an identical name merges even when
    short ("S3 Ventures"); names that differ only in "ventures/partners" ("Live Oak Venture Partners",
    "LiveOak Ventures") merge when the distinctive part has seven or more letters."""
    score, rule, ev = _score(a, b)
    if score >= ACCEPT or (a["domain"] and b["domain"] and a["domain"] != b["domain"]) or \
            (a["state"] and b["state"] and a["state"] != b["state"]):
        return score, rule, ev
    full_a, full_b = squash(a["norm"]), squash(b["norm"])
    if full_a == full_b and len(full_a) >= 3:
        return 0.90, "investor_name_exact", {"name_a": a["name"], "name_b": b["name"]}
    endings = [r["norm"].split(" ")[len(r["core"].split(" ")):] for r in (a, b)]
    interchangeable = all(set(e) <= SOFT_INVESTOR_WORDS for e in endings)   # "Capital", "Equity", "Fund" tell firms apart
    if a["sqcore"] == b["sqcore"] and len(a["sqcore"]) >= 7 and interchangeable:
        return 0.82, "investor_core_name", {"name_a": a["name"], "name_b": b["name"]}
    return score, rule, ev


def _score(a: dict, b: dict) -> tuple[float, str, dict]:
    ev: dict = {}
    for k in ("duns", "uei", "cik"):
        if a[k] and b[k] and a[k] == b[k]:
            return 1.0, f"shared_{k}", {k: a[k]}
    name_exact = a["sq"] == b["sq"] and bool(a["sq"])
    alias_hit = (not name_exact) and (a["norm"] in b["alias_norms"] or b["norm"] in a["alias_norms"])
    core_exact = a["sqcore"] == b["sqcore"] and bool(a["sqcore"])
    sim = fuzz.token_sort_ratio(a["norm"], b["norm"]) / 100.0
    jw = JaroWinkler.normalized_similarity(a["sq"], b["sq"])
    same_domain = bool(a["domain"]) and a["domain"] == b["domain"]
    domain_conflict = bool(a["domain"]) and bool(b["domain"]) and not same_domain
    same_zip = bool(a["zip"]) and a["zip"] == b["zip"]
    both_state = bool(a["state"]) and bool(b["state"])
    same_state = both_state and a["state"] == b["state"]
    state_conflict = both_state and not same_state
    same_city = same_state and bool(a["city"]) and a["city"] == b["city"]
    near = same_zip or same_city
    dist = min(a["dist"], b["dist"])
    ev.update({"name_a": a["name"], "name_b": b["name"], "sim": round(sim, 3), "jw": round(jw, 3),
               "same_domain": same_domain, "domain_conflict": domain_conflict, "same_city": same_city,
               "same_zip": same_zip, "same_state": same_state, "state_conflict": state_conflict})

    if same_domain:
        label = a["domain"].split(".")[0]
        if name_exact or alias_hit or core_exact or sim >= 0.72 or (len(a["sqcore"]) >= 4 and a["sqcore"] in label) \
                or (len(b["sqcore"]) >= 4 and b["sqcore"] in label) or (len(label) >= 4 and (label in a["sq"] or label in b["sq"])):
            return 0.97, "domain+name", ev
        return 0.70, "domain_only", ev

    if name_exact or alias_hit:
        rule = "name_exact" if name_exact else "alias"
        pen = 0.03 if alias_hit else 0.0
        if near:
            s = 0.95
        elif same_state:
            s = 0.88 if dist >= 1 else 0.80
        elif state_conflict:
            s = 0.74 if dist == 2 else 0.50
        else:  # at least one side has no location
            s = (0.86, 0.82, 0.70)[2 - dist]
        if domain_conflict:
            s -= 0.12 if near else 0.25
            rule += "+domain_conflict"
        return round(s - pen, 3), rule + ("+near" if near else "+state" if same_state else "+xstate" if state_conflict else "+noloc"), ev

    if core_exact and len(a["sqcore"]) >= 5:
        if near:
            s = 0.88
        elif same_state:
            s = 0.80 if dist == 2 else 0.72
        elif state_conflict:
            s = 0.45
        else:
            s = 0.80 if dist == 2 else 0.66
        if domain_conflict:
            s -= 0.25
        return round(s, 3), "core_name" + ("+near" if near else "+state" if same_state else "+xstate" if state_conflict else "+noloc"), ev

    if _series_numbers(a["norm"]) != _series_numbers(b["norm"]):
        return 0.0, "different_series", ev      # "Fund II" is not "Fund III"
    if min(len(a["sq"]), len(b["sq"])) >= 8 and jw >= 0.95 and sim >= 0.88:
        s = 0.82 if near else 0.62 if same_state else 0.40
        if domain_conflict:
            s -= 0.25
        return round(s, 3), "fuzzy" + ("+near" if near else ""), ev
    return 0.0, "none", ev


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


MAX_NAMES_PER_DOMAIN = 3


def drop_shared_domains(recs: list[dict], reserved: set[str]) -> None:
    """A domain listed for many differently named companies (an acquirer's, an investor's own,
    a placeholder) identifies none of them."""
    names = defaultdict(set)
    for r in recs:
        if r["domain"]:
            names[r["domain"]].add(r["sqcore"])
    bad = reserved | {d for d, n in names.items() if len(n) > MAX_NAMES_PER_DOMAIN}
    for r in recs:
        if r["domain"] in bad:
            r["domain"] = None


def cluster(recs: list[dict], scorer=None) -> tuple[list[int], list[dict]]:
    """Return (cluster root per record, evidence rows for scored pairs >= REVIEW)."""
    uf = UnionFind(len(recs))
    seen, evidence = set(), []
    for key, idxs in blocks(recs).items():
        if len(idxs) < 2 or len(idxs) > MAX_BLOCK:
            continue
        for i, j in combinations(idxs, 2):
            if (i, j) in seen:
                continue
            seen.add((i, j))
            s, rule, ev = (scorer or score_pair)(recs[i], recs[j])
            if s >= REVIEW:
                evidence.append({"a": recs[i]["id"], "b": recs[j]["id"], "score": s, "rule": rule,
                                 "accepted": s >= ACCEPT, "evidence": json.dumps(ev)})
            if s >= ACCEPT:
                uf.union(i, j)
    return [uf.find(i) for i in range(len(recs))], evidence


# -- display names -------------------------------------------------------------------------
_KEEP_UPPER = {"AI", "ML", "IO", "USA", "US", "LLC", "LP", "RF", "3D", "IT", "HR", "VR", "AR", "XR", "UAV", "UAS",
               "EV", "RX", "MD", "DNA", "RNA", "IP", "AG", "UV", "IR", "GPS", "CNC", "API", "TX", "ATX", "DFW", "NASA"}
SOURCE_NAME_RANK = {"company_site": 0, "investor_page": 1, "program_page": 1, "university": 2, "news": 2,
                    "state": 3, "sec": 4, "federal_awards": 5, "patent": 6}


def pretty_name(name: str) -> str:
    s = re.sub(r"\s+", " ", name or "").strip(" ,.;")
    toks = s.split(" ")
    while len(toks) > 1 and re.sub(r"[^a-z]", "", toks[-1].lower()) in (LEGAL_SUFFIXES - {"the", "holdings", "holding", "co", "company"}):
        toks.pop()
        if toks and toks[-1].endswith(","):
            toks[-1] = toks[-1].rstrip(",")
    s = " ".join(toks).strip(" ,")
    letters = [c for c in s if c.isalpha()]
    if letters and (sum(c.isupper() for c in letters) / len(letters) > 0.85 and len(letters) > 4):
        out = []
        for t in s.split(" "):
            bare = re.sub(r"[^A-Za-z0-9]", "", t)
            if bare.upper() in _KEEP_UPPER or (len(bare) <= 3 and not re.search(r"[AEIOUY]", bare.upper())) or re.search(r"\d", bare):
                out.append(t.upper())
            else:
                out.append("-".join(p.capitalize() for p in t.lower().split("-")))
        s = " ".join(out)
    return s


def run(con, kind: str = "company") -> dict:
    df = con.execute("SELECT * FROM clean.mention WHERE kind = ?", [kind]).df()
    recs = prepare(df)
    if kind == "investor":
        for r in recs:  # investors: generic words are different ("X Ventures" vs "X Capital" are the same only by review)
            toks = r["norm"].split(" ")
            while len(toks) > 1 and toks[-1] in INVESTOR_GENERIC:
                toks.pop()
            r["core"] = " ".join(toks)
            r["sqcore"] = squash(r["core"])
            r["dist"] = _distinctive(r["core"])
    if kind == "company":
        remote = {"portfolio:" + r[0] for r in con.execute(
            "SELECT json_extract_string(extra, '$.slug') FROM clean.mention WHERE source = 'investor_list' AND coalesce(state, '') <> 'TX'"
        ).fetchall()}
        for r in recs:
            r["remote"] = r["source"] in remote
        investor_domains = {r[0] for r in con.execute(
            "SELECT domain FROM clean.mention WHERE source = 'investor_list' AND domain IS NOT NULL").fetchall()}
        drop_shared_domains(recs, investor_domains)
    roots, evidence = cluster(recs, score_investor if kind == "investor" else None)
    groups = defaultdict(list)
    for r, root in zip(recs, roots):
        groups[root].append(r)
    fam = dict(zip(df["mention_id"], df["family"]))
    rows, used = [], {}
    for root, members in sorted(groups.items(), key=lambda kv: min(m["id"] for m in kv[1])):
        members.sort(key=lambda m: (SOURCE_NAME_RANK.get(fam[m["id"]], 9), -len(m["name"]), m["id"]))
        # most common normalised form wins; ties go to the best-ranked source's spelling
        counts = defaultdict(int)
        for m in members:
            counts[m["norm"]] += 1
        best_norm = max(counts, key=lambda k: (counts[k], -min(SOURCE_NAME_RANK.get(fam[m["id"]], 9) for m in members if m["norm"] == k)))
        canon = next(m for m in members if m["norm"] == best_norm)
        display = pretty_name(canon["name"])
        slug = slugify(display)
        if slug in used:
            extra = next((m["city"] for m in members if m["city"]), None) or next((m["state"] for m in members if m["state"]), None)
            cand = f"{slug}-{slugify(extra)}" if extra else slug
            n = 2
            while cand in used:
                cand = f"{slug}-{n}"
                n += 1
            slug = cand
        used[slug] = True
        for m in members:
            rows.append({"mention_id": m["id"], "entity_id": slug, "kind": kind, "display_name": display})
    emap = pd.DataFrame(rows)
    evd = pd.DataFrame(evidence, columns=["a", "b", "score", "rule", "accepted", "evidence"])
    con.execute("CREATE TABLE IF NOT EXISTS analytics.entity_map (mention_id VARCHAR, entity_id VARCHAR, kind VARCHAR, display_name VARCHAR)")
    con.execute("CREATE TABLE IF NOT EXISTS analytics.match_evidence (a VARCHAR, b VARCHAR, score DOUBLE, rule VARCHAR, accepted BOOLEAN, evidence JSON, kind VARCHAR)")
    con.execute("DELETE FROM analytics.entity_map WHERE kind = ?", [kind])
    con.execute("DELETE FROM analytics.match_evidence WHERE kind = ?", [kind])
    if len(emap):
        con.execute("INSERT INTO analytics.entity_map SELECT * FROM emap")
    if len(evd):
        evd["kind"] = kind
        con.execute("INSERT INTO analytics.match_evidence SELECT * FROM evd")
    return {"mentions": len(recs), "entities": len(groups), "merged_pairs": int(evd["accepted"].sum()) if len(evd) else 0,
            "review_pairs": int((~evd["accepted"]).sum()) if len(evd) else 0}
