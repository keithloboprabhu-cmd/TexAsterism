"""Entity resolution: merge mentions (one organisation as one source sees it) into entities.

Deterministic and explainable by design: every accepted or near-miss pair is stored in
`analytics.match_evidence` with the rule that fired and the features behind it, so any merge shown
on the site can be traced. Rules and thresholds are evaluated against labelled pairs in
`data/labels/er_pairs.csv` (see `evaluate.py`, METHODOLOGY.md §Matching).

Pipeline: blocking keys -> candidate pairs -> rule score in [0,1] -> accept at >= ACCEPT ->
union-find clusters -> stable slug ids.
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from itertools import combinations

import pandas as pd
from rapidfuzz import fuzz
from rapidfuzz.distance import JaroWinkler

from . import config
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


_SERIAL = re.compile(r"^(?:\d+\w?|[ivx]+(?:-?[a-z])?|[a-h]|qp|gp|north|south|east|west|north\w+|south\w+)$")


def _serials(norm: str) -> list[str]:
    """Numbers and letters that tell sister entities apart: 'Fund X' and 'Fund XII' are not spellings of each other."""
    return [t for t in norm.split(" ")[1:] if _SERIAL.match(t)]


def _clean(v):
    """pandas hands back NaN for SQL NULL; matching code wants None."""
    if v is None or isinstance(v, float) and v != v:
        return None
    return v


def investor_states() -> dict[str, str]:
    """slug -> stated headquarters state ('' when none), across every investor file."""
    out = {}
    for f in sorted((config.CURATED / "investors").glob("*.csv")):
        with f.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if not out.get(r["slug"]):          # a file that gives no place never hides one that does
                    out[r["slug"]] = r["hq_state"] or ""
    return out


def added_sources() -> set[str]:
    """Sources merged in from a second collection. They add evidence; they never rename or downgrade a
    company that the earlier sources already established."""
    p = config.CURATED / "extras_sources.txt"
    return set(p.read_text().split()) if p.exists() else set()


def late_sources() -> set[str]:
    """Checked batches collected after the site had its page addresses. They count like any source, but the
    earlier sources keep the company's name (so its address does not move) and its match score."""
    p = config.CURATED / "late_sources.txt"
    return set(p.read_text().split()) if p.exists() else set()


def load_company_aliases() -> dict[str, str]:
    """Hand-checked renames that no rule could infer (Firefly Research -> Firefly Aerospace)."""
    p = config.CURATED / "company_aliases.csv"
    if not p.exists():
        return {}
    with p.open(newline="", encoding="utf-8") as fh:
        return {normalize_name(r["alias"]): normalize_name(r["name"]) for r in csv.DictReader(fh)}


def load_keep_apart() -> set[frozenset]:
    """Hand-checked pairs of records that are different companies although a rule would join them
    (data/curated/company_not_same.csv: a, b, reason; a and b are record ids as in clean.mention)."""
    p = config.CURATED / "company_not_same.csv"
    if not p.exists():
        return set()
    with p.open(newline="", encoding="utf-8") as fh:
        return {frozenset((r["a"], r["b"])) for r in csv.DictReader(fh)}


def load_names() -> dict[str, str]:
    """What a company calls itself now, where a page says it changed its name
    (data/curated/company_names.csv: record, name, was, source_url; record is an id as in clean.mention)."""
    p = config.CURATED / "company_names.csv"
    if not p.exists():
        return {}
    with p.open(newline="", encoding="utf-8") as fh:
        return {r["record"]: r["name"] for r in csv.DictReader(fh)}


def load_same() -> dict[frozenset, dict]:
    """Hand-checked pairs of records that are one company although no rule can tell
    (data/curated/company_same.csv: a, b, name, reason, source_url; a and b are record ids as in clean.mention,
    name is what the joined company is called)."""
    p = config.CURATED / "company_same.csv"
    if not p.exists():
        return {}
    with p.open(newline="", encoding="utf-8") as fh:
        return {frozenset((r["a"], r["b"])): r for r in csv.DictReader(fh)}


def prepare(df: pd.DataFrame) -> list[dict]:
    recs = []
    renames = load_company_aliases()
    for r in df.to_dict("records"):
        r = {k: (_clean(v) if not hasattr(v, "__len__") or isinstance(v, str) else v) for k, v in r.items()}
        norm = r["name_norm"] or normalize_name(r["name"])
        al = r.get("aliases")
        al = [] if al is None else list(al)
        alias_norms = {normalize_name(a) for a in al if a} - {norm, ""}
        renamed_to = renames.get(norm) if r.get("kind", "company") == "company" else None
        if renamed_to:
            alias_norms.add(renamed_to)
        core = core_name(norm)
        recs.append({
            "id": r["mention_id"], "source": r["source"], "family": r["family"], "name": r["name"], "norm": norm,
            "core": core, "sq": squash(norm), "sqcore": squash(core), "alias_norms": alias_norms,
            "domain": r.get("domain") or None, "state": (r.get("state") or None),
            "city": city_key(r.get("city")) if r.get("city") else None, "zip": r.get("zip") or None,
            "duns": r.get("duns") or None, "uei": r.get("uei") or None, "cik": r.get("cik") or None,
            "dist": _distinctive(core), "renamed_to": renamed_to,
        })
    # A core name is rare when few different company names use its first word: "Kronologic" is, "Branch" is not.
    users = defaultdict(set)
    for r in recs:
        for t in set(r["norm"].split(" ")):
            users[t].add(r["sqcore"])
    for r in recs:
        first = r["core"].split(" ")[0] if r["core"] else ""
        r["common"] = " " not in r["core"] and len(users[first]) > 15
        r["rare"] = len(r["sqcore"]) >= 5 and len(users[first]) <= 2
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
            if len(k) > 4 or r.get("alias") and k == "n:" + r["sq"]:
                b[k].append(i)
    return b


def score_pair(a: dict, b: dict) -> tuple[float, str, dict]:
    """Return (score, rule, evidence). Pure function of two prepared mentions.

    Records from the added sources are held to a stricter standard, each rule after a sampled failure:
    when either side gives no location they need the same full name (not just the same core word), ten letters or more
    if the list is an out-of-state investor's, and a shared web address counts only when the two names
    also resemble each other (a listing sometimes links the acquirer's or another firm's site)."""
    score, rule, ev = _score_pair(a, b)
    checked = a.get("renamed_to") == b["norm"] or b.get("renamed_to") == a["norm"]
    if checked and (score >= ACCEPT or score >= 0.70 and ev.get("same_state") and not ev.get("domain_conflict")):
        return max(score, 0.95), rule + "+reviewed_rename", ev     # a person or reviewer checked this pair of names
    if score < ACCEPT or rule.startswith("shared_") or rule == "own_website" or not (a.get("added") or b.get("added")):
        return score, rule, ev
    if rule == "domain+name":
        alike = (a["sq"] == b["sq"] or a["sqcore"] in b["sq"] or b["sqcore"] in a["sq"]
                 or fuzz.token_sort_ratio(a["norm"], b["norm"]) >= 72)
        return (score, rule, ev) if alike else (0.70, rule + "+unlike_names", ev)
    unplaced = not (a["state"] and b["state"])       # either side gives no location to check the other against
    if unplaced and (a["sq"] != b["sq"] or ((a.get("remote") or b.get("remote")) and len(a["sq"]) < 10)):
        return 0.70, rule + "+added_without_location", ev
    return score, rule, ev


def _score_pair(a: dict, b: dict) -> tuple[float, str, dict]:
    ev: dict = {}
    if "company_site" in (a.get("family"), b.get("family")):
        # A website speaks only for the company that uses it: same address and same name. It never joins companies by itself.
        same = bool(a["domain"]) and a["domain"] == b["domain"] and (a["sq"] == b["sq"] or bool(a["sqcore"]) and a["sqcore"] == b["sqcore"])
        return (0.97, "own_website", {"name_a": a["name"], "name_b": b["name"], "same_domain": True}) if same else (0.0, "none", ev)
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
    rare = bool(a.get("rare")) and bool(b.get("rare"))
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
            s = 0.86 if len(a["sq"]) >= 6 else 0.83 if len(a["sq"]) >= 3 else 0.70    # under six letters it merges, but the profile stays unconfirmed
        if domain_conflict:
            s -= 0.12 if near else 0.06 if dist == 2 and len(a["sq"]) >= 10 and not state_conflict else 0.25   # sites get renamed; long names rarely collide
            rule += "+domain_conflict"
        return round(s - pen, 3), rule + ("+near" if near else "+state" if same_state else "+xstate" if state_conflict else "+noloc"), ev

    if core_exact and len(a["sqcore"]) >= 5 and not a.get("common"):     # 'Energy Services' and 'Energy Innovations' share nothing
        if near:
            s = 0.88
        elif same_state:
            s = 0.80 if dist == 2 or rare else 0.72
        elif state_conflict:
            s = 0.45
        else:
            s = 0.80 if rare else 0.75 if dist == 2 else 0.66
        if domain_conflict:
            s -= 0.25
        return round(s, 3), "core_name" + ("+near" if near else "+state" if same_state else "+xstate" if state_conflict else "+noloc"), ev

    if min(len(a["sq"]), len(b["sq"])) >= 8 and jw >= 0.95 and sim >= 0.88 and _serials(a["norm"]) == _serials(b["norm"]):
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


def investor_key(norm: str) -> str:
    """'X Venture Partners', 'X Venture Capital' and 'X Ventures' are spellings of one house name."""
    n = re.sub(r"\b(vc|venture)$", "ventures", re.sub(r"\bventure (partners|capital)\b", "ventures", norm))
    return squash(re.sub(r"\bcapital partners$", "capital", n))


def load_investor_aliases() -> dict[str, str]:
    p = config.CURATED / "investor_aliases.csv"
    if not p.exists():
        return {}
    with p.open(newline="", encoding="utf-8") as fh:
        return {normalize_name(r["alias"]): normalize_name(r["name"]) for r in csv.DictReader(fh)}


def score_investor_pair(a: dict, b: dict) -> tuple[float, str, dict]:
    """Investor names form a small, mostly unique universe, so an identical house name is enough;
    names that share only a first word ('Highland Capital Partners' / 'Highland Capital Management') are not."""
    s, rule, ev = score_pair(a, b)
    if a["norm"] == b["norm"] and (a.get("alias") or b.get("alias")):          # a curated alias says so, however short the name
        return 0.95, "investor_alias", ev
    if s >= ACCEPT and not rule.startswith("core_name"):
        return s, rule, ev
    s = min(s, 0.75)
    ta, tb = sorted((a["norm"].split(" "), b["norm"].split(" ")), key=len)
    if len(ta) >= 2 and tb[:len(ta)] == ta and all(t in INVESTOR_GENERIC for t in tb[len(ta):]):
        return 0.84, "investor_longer_form", ev          # 'March Capital' / 'March Capital Partners'
    if a["sq"] == b["sq"] or investor_key(a["norm"]) == investor_key(b["norm"]):
        return 0.90, "investor_name", ev
    if a["sqcore"] == b["sqcore"] and len(a["sqcore"]) >= 3 and (a["sq"] == a["sqcore"] or b["sq"] == b["sqcore"]):
        return 0.82, "investor_short_name", ev
    return s, rule, ev


def cluster(recs: list[dict], scorer=None, apart: set[frozenset] | None = None, same: dict | None = None) -> tuple[list[int], list[dict]]:
    """Return (cluster root per record, evidence rows for scored pairs >= REVIEW).
    A pair listed in `apart` is never joined directly, whatever it scores; the evidence row says so."""
    apart = apart or set()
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
            if s >= ACCEPT and frozenset((recs[i]["id"], recs[j]["id"])) in apart:
                s, rule = min(s, 0.70), rule + "+kept_apart_by_review"
            if s >= REVIEW:
                evidence.append({"a": recs[i]["id"], "b": recs[j]["id"], "score": s, "rule": rule,
                                 "accepted": s >= ACCEPT, "evidence": json.dumps(ev)})
            if s >= ACCEPT:
                uf.union(i, j)
    at = {r["id"]: i for i, r in enumerate(recs)}
    for pair, row in (same or {}).items():
        if row["a"] in at and row["b"] in at and pair not in apart:
            uf.union(at[row["a"]], at[row["b"]])
            evidence.append({"a": row["a"], "b": row["b"], "score": 1.0, "rule": "joined_by_review", "accepted": True,
                             "evidence": json.dumps({"reason": row["reason"], "source_url": row.get("source_url") or None})})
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
    if len(toks) == 2 and toks[0].lower() == "the" and len(s.split(" ")) > 2:      # The Embryo Corporation is not The Embryo
        toks = s.split(" ")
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
    if kind == "company":
        added, states = added_sources(), investor_states()
        for r in recs:
            r["added"] = r["source"] in added
            slug = r["source"].split(":", 1)[-1]
            r["remote"] = r["added"] and slug in states and states[slug] != "TX"
    if kind == "investor":
        for r in recs:  # investors: generic words are different ("X Ventures" vs "X Capital" are the same only by review)
            toks = r["norm"].split(" ")
            while len(toks) > 1 and toks[-1] in INVESTOR_GENERIC:
                toks.pop()
            r["core"] = " ".join(toks)
            r["sqcore"] = squash(r["core"])
            r["dist"] = _distinctive(r["core"])
    if kind == "investor":
        al = load_investor_aliases()
        known = set(al.values())
        for r in recs:
            r["alias"] = r["norm"] in known
            if r["norm"] in al:
                r["norm"], r["alias"] = al[r["norm"]], True
                r["sq"] = squash(r["norm"])
    same = load_same() if kind == "company" else {}
    named = {x: r["name"] for r in same.values() if r.get("name") for x in (r["a"], r["b"])}
    now = load_names() if kind == "company" else {}
    roots, evidence = cluster(recs, score_investor_pair if kind == "investor" else None,
                              apart=load_keep_apart() if kind == "company" else None, same=same)
    groups = defaultdict(list)
    for r, root in zip(recs, roots):
        groups[root].append(r)
    fam = dict(zip(df["mention_id"], df["family"]))
    rows, used = [], {}
    added = added_sources() | late_sources()
    core_of = lambda ms: ([m for m in ms if m["source"] not in added and m["family"] != "company_site"]      # noqa: E731
                          or [m for m in ms if m["family"] != "company_site"] or ms)
    # earlier companies name themselves first, so their page addresses do not move
    for root, members in sorted(groups.items(), key=lambda kv: (all(m["family"] == "company_site" for m in kv[1]), all(m["source"] in added or m["family"] == "company_site" for m in kv[1]), min(m["id"] for m in core_of(kv[1])))):
        everyone, members = members, list(core_of(members))
        members.sort(key=lambda m: (SOURCE_NAME_RANK.get(fam[m["id"]], 9), -len(m["name"]), m["id"]))
        # most common normalised form wins; ties go to the best-ranked source's spelling
        counts = defaultdict(int)
        for m in members:
            counts[m["norm"]] += 1
        best_norm = max(counts, key=lambda k: (counts[k], -min(SOURCE_NAME_RANK.get(fam[m["id"]], 9) for m in members if m["norm"] == k)))
        target = next((m["renamed_to"] for m in everyone if m.get("renamed_to")), None)
        renamed = [m for m in everyone if m["norm"] == target] if target else []
        canon = renamed[0] if renamed else next(m for m in members if m["norm"] == best_norm)
        display = next((now[m["id"]] for m in everyone if m["id"] in now), None) or next((named[m["id"]] for m in everyone if m["id"] in named), None) or pretty_name(canon["name"])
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
        for m in everyone:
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
