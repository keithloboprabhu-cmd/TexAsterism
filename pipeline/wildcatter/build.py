"""Analytics layer: resolved mentions -> companies, investors, rounds, participations.

Applies the definitions in SPEC.md §1:
  * T1–T4 tracked-startup rules and the VERIFIED / LIKELY / UNCONFIRMED label (startup.py)
  * dated HQ timeline, moved-in / moved-out detection, ZIP-level placement
  * Form D <-> announced-round reconciliation (rounds.py)
  * conflicting values are kept in analytics.conflict with the rule that chose the shown one
"""
from __future__ import annotations

import csv
import html
import json
import re
from collections import Counter, defaultdict
from datetime import date

import pandas as pd

from . import config, geo
from .classify import classify, load_read
from .kinds import hold_back, listing_of, load_labels, load_listings, load_support, raised_elsewhere, relabel
from .names import normalize_name
from .resolve import added_sources, late_sources
from .rounds import event_ref, load_decisions, reconcile
from .sources.adv import LANDING as ADV_URL, lookup as adv_lookup, match_key
from .sources.curated import investor_places
from .startup import COUNTED, IMPLIES_TEXAS, evaluate, program_signal

BASIS_RANK = {"stated_hq": 0, "listing": 1, "award_address": 2, "filing_address": 3}
FAMILY_DESC_RANK = {"company_site": 0, "investor_page": 1, "program_page": 2, "university": 3, "news": 4,
                    "state": 5, "sec": 6, "federal_awards": 7, "patent": 8}


def _by_support(votes: Counter, obs: list[dict]) -> list[tuple]:
    """Places (state, city key) from the best supported down. An equal number of votes is settled by how many records of any kind name
    the city, then by the newest dated one, then by name: never by the day a page happened to be read."""
    def key(v):
        same = [o for o in obs if v[1] and geo.city_key(o["city"]) == v[1] and o["state"] in (v[0], None)]
        return (-votes[v], -len(same), -max((o["eff"].toordinal() for o in same if o["dated"] and o["eff"]), default=0), v[0] or "", v[1] or "")
    return sorted(votes, key=key)


def _clean(v):
    if v is None:
        return None
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.date()
    if v is pd.NaT:
        return None
    return v


def _records(con, sql: str) -> list[dict]:
    df = con.execute(sql).df()
    out = []
    for r in df.to_dict("records"):
        row = {}
        for k, v in r.items():
            if hasattr(v, "tolist") and not isinstance(v, (str, bytes)):
                v = v.tolist()          # DuckDB list columns arrive as numpy arrays
            elif isinstance(v, (float, pd.Timestamp, type(None), type(pd.NaT))):
                v = _clean(v)
            row[k] = v
        out.append(row)
    return out


_NOTE = re.compile(r"\s*[\[(][^\[\]()]*\b(?:stage|status|round|fund|acq|acquired|ipo|nyse|nasdaq|syndicate|angel)\b[^\[\]()]*(?:\([^()]*\))?[^\[\]()]*[\])]\s*$", re.I)
_ONLY_NOTE = re.compile(r"^(?:listed (?:on|under|as)|name derived|stage at|fund \w+\b|syndicate|angel\b|acquired by|strategic acquisition|veteran-led|seed\b|exited)", re.I)
# What a company did at an event or where a list names it: true, and not what it does.
_PART = re.compile(r"^(?:(?:pitching|presenting)(?: company)?(?: (?:&|and) office hours)?$|office hours(?: company)?$|participating in office hours\b"
                   r"|student(?:-led team from| venture,) .{0,120}$|named (?:one of the|as a previous|on the \d{4})\b|listed (?:with|in the)\b|finalist in\b|alumni pitch track\b|(?:[^.:;]{3,80}\b(?:prize|award)(?: for [^.:;]{3,60})?(?:;\s*|$)){1,6}$)", re.I)
_AWARD = re.compile(r"^(?:.*--\s*title\s*--\s*|(?:sbir|sttr)[^:]{0,40}:\s*|(?:sbir|sttr)\s+(?:fast[- ]track|phase\s+(?:i{1,3}b?|[123]))\b[\s:–-]*|full phase \w+ proposal$|small business (?:innovat\w+|technology transfer) research.{0,200}$)", re.I)


def tidy_description(text, family=None) -> str | None:
    """What the company does, without the collector's notes about funds and stages (those live in their own fields)."""
    t = re.sub(r"\s+", " ", html.unescape(html.unescape(text or ""))).strip()
    while (n := _NOTE.sub("", t)) != t:
        t = n
    t = re.sub(r"\.{3}$", "…", t.strip(" ;·"))
    if len(t) < 6 or _ONLY_NOTE.match(t) or _PART.match(t):
        return None
    if family == "federal_awards":
        t = _AWARD.sub("", t).strip()
        if len(t) < 12:
            return None
        if t.upper() == t:
            t = t.lower()
        t = "Award title: " + t[0].upper() + t[1:]
    return t[0].upper() + t[1:] if t[:2].islower() else t


def load_descriptions(path=None) -> dict[str, dict]:
    """{company id and normalized name: row} of descriptions.csv: one sentence and the company's own website, read by hand."""
    path = path or config.CURATED / "descriptions.csv"
    out = {}
    if path.exists():
        with path.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                out[r["company_id"]] = out[normalize_name(r["name"])] = r
    return out


def _js(v):
    if not v:
        return {}
    return v if isinstance(v, dict) else json.loads(v)


def _year(d):
    return d.year if isinstance(d, date) else None


FUND_COLS = ["cik", "name", "city", "metro", "date", "amount", "target", "n_investors", "source_url", "retrieved_at"]


def _funds(con) -> list[dict]:
    """Texas venture funds that told the SEC they are raising (Form D, fund type 'Venture Capital Fund').
    Fund money is money raised by investors, so it is kept apart from money raised by startups."""
    if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='raw' AND table_name='formd'").fetchone()[0]:
        return []
    from .sources.formd import filing_url
    rows = _records(con, """SELECT * FROM raw.formd WHERE fund_type = 'Venture Capital Fund' AND state = 'TX' ORDER BY filing_date, accession""")
    by = defaultdict(list)
    for r in rows:
        by[(r["cik"], r["file_num"] or r["accession"])].append(r)
    out = []
    for (cik, _), rs in by.items():
        last = rs[-1]
        city = (last["city"] or "").title()
        loc = geo.locate(last["zip"], city) or {}
        out.append({"cik": cik, "name": last["name"], "city": loc.get("city") or city, "metro": loc.get("metro"), "date": rs[0]["filing_date"],
                    "amount": last["total_sold"], "target": last["total_offering"], "n_investors": last["n_investors"],
                    "source_url": filing_url(cik, last["accession"]), "retrieved_at": last["retrieved_at"]})
    return out


def _sisters(con) -> dict[str, int]:
    """CIK -> how many Form D filers share its first word and an officer. Chains file once per clinic, well or building."""
    groups, mine = defaultdict(set), defaultdict(set)
    for cik, name, people in con.execute("SELECT DISTINCT cik, name, people FROM raw.formd WHERE people IS NOT NULL AND name IS NOT NULL").fetchall():
        w = re.sub(r"^the ", "", (name or "").lower()).split(" ")[0].strip(",.")
        for p in people.split("|"):
            groups[(w, p.lower())].add(cik)
            mine[cik].add((w, p.lower()))
    return {cik: max(len(groups[k]) for k in ks) for cik, ks in mine.items()}


def profile_totals(rounds: list[dict]) -> dict:
    """What a startup's page adds up. A round with no date is listed there and left out of the totals, as it is everywhere
    else on the site; what those rounds come to is kept apart, so the page can say so.
    `unstated` is announced money no source calls equity or debt."""
    equity = [r for r in rounds if r["amount_kind"] == "equity"]
    unstated = [r for r in rounds if r["amount_kind"] == "undisclosed" and r["has_announcement"]]
    add = lambda rs, dated: sum(r["amount"] or 0 for r in rs if bool(r["date"]) == dated)  # noqa: E731
    return {"equity_total": add(equity, True), "unstated_total": add(unstated, True),
            "undated_equity": add(equity, False), "undated_unstated": add(unstated, False)}


def investor_place(ms: list[dict], hq_rows: dict[str, dict], adv: dict[str, dict]) -> tuple:
    """(city, state, country, basis, source link) of one investor: its profile, then hq.csv, then the adviser register by name."""
    profs = [m for m in ms if m["source"] == "investor_list"]
    for m in profs:              # two profiles of one firm: the one that gives a place speaks
        if m["city"] or m["state"]:
            return m["city"], m["state"], m["country"], "own_site", m["source_url"]
    names = list(dict.fromkeys(m["name"] for m in ms))
    row = next((hq_rows[k] for k in map(normalize_name, names) if k in hq_rows), None)
    if row:
        return (row["hq_city"] or None, row["hq_state"] or None, row["hq_country"],
                "form_d" if "sec.gov/Archives" in row["source_url"] else "form_adv" if "sec.gov" in row["source_url"] else "own_site", row["source_url"])
    hit = next((adv[k] for k in map(match_key, names) if k in adv), None)
    if hit:
        us = (hit["country"] or "").lower().startswith("united states")
        return str(hit["city"]).title(), hit["state"] if us else None, "US" if us else (hit["country"] or "").title() or None, "form_adv", ADV_URL
    return None, None, profs[0]["country"] if profs else None, None, None


def build(con) -> dict:
    added = added_sources()
    late = added | late_sources()
    placed = {}                                       # headquarters read from a page by hand, one row for each company checked
    p = config.CURATED / "hq_checked.csv"
    if p.exists():
        with p.open(newline="", encoding="utf-8") as fh:
            placed = {r["company_id"]: r for r in csv.DictReader(fh)}
    described = load_descriptions()                   # what a company does, in one sentence written from a page a reader opened
    used_descriptions = set()
    reviewed = set()
    for f in sorted((config.DATA / "labels").glob("added_review*.csv")):
        with f.open(newline="", encoding="utf-8") as fh:
            reviewed |= {normalize_name(r["name"]) for r in csv.DictReader(fh) if r["verdict"] == "correct"}
    needs_review = []
    excluded = {}
    if (config.CURATED / "exclusions.csv").exists():
        with (config.CURATED / "exclusions.csv").open(newline="", encoding="utf-8") as fh:
            excluded = {normalize_name(r["name"]): r["reason"] for r in csv.DictReader(fh)}
    mentions = {m["mention_id"]: m for m in _records(con, "SELECT * FROM clean.mention")}
    read_on = min(date.today(), max((date.fromisoformat(str(m["retrieved_at"])[:10]) for m in mentions.values() if m["retrieved_at"]), default=date.today()))
    for m in mentions.values():
        m["extra"] = _js(m.get("extra"))
    emap = _records(con, "SELECT * FROM analytics.entity_map")
    ent_of = {r["mention_id"]: r["entity_id"] for r in emap}
    with (config.CURATED / "industry_overrides.csv").open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
        tag_overrides = {normalize_name(r["name"]): r["tags"].split("|") for r in rows}
        tags_read = {normalize_name(r["name"]) for r in rows if r["basis"].startswith("Read on ")}      # these win over the keywords too
    industries_read = load_read()                        # and so does what a reader chose for one record
    sisters = _sisters(con)
    filed_from = defaultdict(list)                       # where each offering was filed from, in every version of its Form D
    for first, city, state in con.execute("""SELECT f.accession, g.city, g.state FROM raw.formd f JOIN raw.formd g ON g.cik = f.cik AND (g.accession = f.accession OR g.file_num = f.file_num)
                                             ORDER BY f.accession, g.filing_date, g.accession""").fetchall():
        filed_from["formd:" + first].append((city, state))
    ent_name = {(r["kind"], r["entity_id"]): r["display_name"] for r in emap}
    members = defaultdict(list)
    for r in emap:
        members[(r["kind"], r["entity_id"])].append(r["mention_id"])
    ev_by_m, loc_by_m = defaultdict(list), defaultdict(list)
    for e in _records(con, "SELECT * FROM clean.event"):
        e["detail"] = _js(e.get("detail"))
        ev_by_m[e["mention_id"]].append(e)
    for lo in _records(con, "SELECT * FROM clean.location_obs"):
        loc_by_m[lo["mention_id"]].append(lo)
    links = _records(con, "SELECT * FROM clean.link")
    links_by_company_m = defaultdict(list)
    for k in links:
        links_by_company_m[k["company_mention_id"]].append(k)
    programs = {r["slug"]: r for r in _records(con, "SELECT * FROM raw.program_index")}
    scores = defaultdict(lambda: 1.0)
    read_as_one = defaultdict(set)                       # joins a person has read: their score no longer matters
    with (config.CURATED / "joins_read.csv").open(newline="", encoding="utf-8") as fh:
        csv.field_size_limit(10 ** 7)
        for i, r in enumerate(csv.DictReader(fh)):
            for x in json.loads(r["members"]):
                read_as_one[x].add(i)
    for r in _records(con, "SELECT a, b, score FROM analytics.match_evidence WHERE accepted"):
        if read_as_one.get(r["a"], set()) & read_as_one.get(r["b"], set()):
            continue
        new = [x for x in (r["a"], r["b"]) if x in mentions and mentions[x]["source"] in added]
        # a weak match to an added record says nothing about the older record it was matched to
        for x in (new if len(new) == 1 else (r["a"], r["b"])):
            scores[x] = min(scores[x], r["score"])

    decisions = load_decisions()
    for n, d in enumerate(x for ds in decisions.values() for x in ds):
        d["_n"] = n
    decided, undecided = set(), {}
    listings, round_labels, support = load_listings(), load_labels(), load_support()
    supported = set()
    unlisted, unlabelled = set(listings), {(k, d["ref"]): d for k, ds in round_labels.items() for d in ds}
    companies, conflicts, locations, rounds_out, grants_out, exits_out, memberships = [], [], [], [], [], [], []
    signals_out, evidence_out = [], []
    round_ids_by_event = {}

    for (kind, cid), mids in sorted(members.items()):
        if kind != "company":
            continue
        ms = [mentions[i] for i in sorted(mids)]
        events = [e for m in ms for e in ev_by_m[m["mention_id"]]]
        # ---- location observations (SPEC 1.6) ---------------------------------------------
        obs = []
        for m in ms:
            mo = list(loc_by_m[m["mention_id"]])
            if m["family"] == "federal_awards":
                # an award address counts as HQ evidence only in years when it is the firm's modal award state
                per_year = defaultdict(Counter)
                for e in ev_by_m[m["mention_id"]]:
                    st, y = e["detail"].get("award_state"), _year(e["event_date"])
                    if st and y:
                        per_year[y][st] += 1
                modal = {y: c.most_common(1)[0][0] for y, c in per_year.items()}
                overall = Counter(modal.values()).most_common(1)[0][0] if modal else m["state"]
                keep = []
                for o in mo:
                    y = _year(o["obs_date"])
                    if (y and modal.get(y) == o["state"]) or (not y and o["state"] == overall):
                        keep.append(o)
                mo = keep
                # extend each kept observation through the last year that state stayed modal
                for y, st in modal.items():
                    cand = [o for o in mo if o["state"] == st]
                    if cand:
                        o = dict(max(cand, key=lambda o: (o["obs_date"] or date(1900, 1, 1))))
                        o["obs_date"] = date(y, 12, 31) if y < date.today().year else o["obs_date"]
                        mo.append(o)
            if not mo and (m["city"] or m["state"]):
                mo = [{"mention_id": m["mention_id"], "city": m["city"], "state": m["state"], "zip": m["zip"],
                       "country": m["country"], "obs_date": None, "basis": "listing", "source": m["source"],
                       "source_url": m["source_url"], "retrieved_at": m["retrieved_at"]}]
            for o in mo:
                st = (o["state"] or "").strip().upper() or None
                if st and len(st) != 2:
                    st = {"TEXAS": "TX"}.get(st, st)
                if not st and o["country"] and o["country"] != "US":
                    st = o["country"]        # abroad: the country stands where the state would, so it counts as a place outside Texas
                eff = o["obs_date"] or (o["retrieved_at"] if o["basis"] in ("listing", "stated_hq") else None)
                obs.append({**o, "state": st, "family": m["family"], "eff": eff, "dated": o["obs_date"] is not None})
        if cid in placed and (placed[cid]["city"] or placed[cid]["state"]):
            r = placed[cid]
            seen = date.fromisoformat(r["checked_on"])
            obs.append({"mention_id": None, "city": r["city"], "state": r["state"] or r["country"], "zip": None, "country": r["country"], "obs_date": None, "basis": "stated_hq",
                        "source": "hq_checked", "source_url": r["source_url"], "retrieved_at": seen, "family": r["family"], "eff": seen, "dated": False})
        tx_fams = sorted({o["family"] for o in obs if o["state"] == "TX" and o["eff"] and o["eff"].year >= 2015})
        tx_hist = any(o["state"] == "TX" for o in obs)
        dated = sorted([o for o in obs if o["eff"] and o["state"]], key=lambda o: (o["eff"], -BASIS_RANK.get(o["basis"], 9)))
        current = None
        if dated:
            latest_day = dated[-1]["eff"]
            # everything within a year of the newest statement competes; best basis wins, then majority
            window = [o for o in dated if (latest_day - o["eff"]).days <= 365]
            best_basis = min(BASIS_RANK.get(o["basis"], 9) for o in window)
            top = [o for o in window if BASIS_RANK.get(o["basis"], 9) == best_basis]
            votes = Counter((o["state"], geo.city_key(o["city"])) for o in top)
            ranked = _by_support(votes, obs)
            win = ranked[0]
            if not win[1]:              # a page that only says "Texas" agrees with one that names the city there; it is no rival to it
                win = next((v for v in ranked if v[0] == win[0] and v[1]), win)
            current = next(o for o in reversed(top) if (o["state"], geo.city_key(o["city"])) == win)
            hand = next((o for o in dated if o["source"] == "hq_checked"), None)
            # a person read the page to settle the place: only a filing or award of a later day outvotes it. A list that is merely
            # read again carries a new date and no new fact.
            if hand and not any(o["dated"] and o["eff"] > hand["eff"] for o in dated):
                current = hand
            alts = {(o["state"], geo.city_key(o["city"])) for o in window}
            if len({a[0] for a in alts}) > 1 or len(alts) > 1 and len({a[1] for a in alts if a[1]}) > 1:
                conflicts.append({"entity_id": cid, "attribute": "hq", "shown": f"{current['city'] or ''}, {current['state']}".strip(", "),
                                  "rule": "newest statements within 12 months; stated HQ > investor/program listing > award address > filing address; then majority",
                                  "candidates": json.dumps([{"value": f"{o['city'] or ''}, {o['state']}".strip(', '), "basis": o["basis"], "source": o["source"],
                                                             "source_url": o["source_url"], "date": str(o["eff"])} for o in window])})
        tx_obs = [o for o in dated if o["state"] == "TX"]
        first_state = dated[0]["state"] if dated else None
        moved_out = bool(current and current["state"] != "TX" and tx_obs and tx_obs[-1]["eff"] < current["eff"])
        moved_in = bool(tx_obs and first_state and first_state != "TX" and dated[0]["eff"] < tx_obs[0]["eff"]
                        and (tx_obs[0]["eff"] - dated[0]["eff"]).days > 365)
        # ---- map placement: ZIP centroid of the latest Texas observation, else city centroid --------
        place, loc_basis = None, None
        tx_pool = sorted([o for o in obs if o["state"] == "TX"], key=lambda o: (o["eff"] or date(1900, 1, 1)))
        if tx_pool:
            ref = tx_pool[-1]
            if current and current["state"] == "TX":
                ref = current
            ck = geo.city_key(ref["city"])
            with_zip = [o for o in reversed(tx_pool) if o["zip"] and (not ck or geo.city_key(o["city"]) == ck)]
            place = geo.locate(with_zip[0]["zip"] if with_zip else None, ref["city"])
            if place is None and with_zip:
                place = geo.locate(with_zip[0]["zip"], None)
            loc_basis = ref["basis"]
        # ---- programs / implied Texas presence -----------------------------------------------
        prog_events = [e for e in events if e["type"] == "program"]
        tx_programs = [e for e in prog_events if (programs.get(e["detail"].get("program") or "", {}).get("hq_state") or "").upper() == "TX"
                       and (programs.get(e["detail"].get("program"), {}).get("type") in IMPLIES_TEXAS)]
        implied_place = None
        if not tx_hist and not any(o["state"] for o in obs) and tx_programs:
            p = programs[tx_programs[0]["detail"]["program"]]
            implied_place = geo.locate(None, p.get("hq_city"))
        # ---- signals (SPEC T4) -----------------------------------------------------------------
        sig = []
        for e in events:
            if e["type"] == "grant" and (e["subtype"] or "").startswith(("sbir", "sttr")):
                sig.append(("sbir", e["event_date"], e["source"], e["source_url"]))
            elif e["type"] == "grant" and (e["subtype"] or "").startswith("state:"):
                sig.append(("state_award", e["event_date"], e["source"], e["source_url"]))
            elif e["type"] == "program":
                st = program_signal(programs.get(e["detail"].get("program") or "", {}).get("type") or e["subtype"])
                if st:
                    sig.append((st, e["event_date"], e["source"], e["source_url"]))
            elif e["type"] == "round" and e["amount_kind"] != "contract":      # a customer contract is not a raise
                sig.append(("announced_round", e["event_date"], e["source"], e["source_url"]))
            elif e["type"] == "formd" and e["amount_kind"] == "equity" and (e["amount"] or 0) >= 250000:
                sig.append(("formd_equity", e["event_date"], e["source"], e["source_url"]))
        plinks = [k for m in ms for k in links_by_company_m[m["mention_id"]]]
        for k in plinks:
            if k["relation"] == "portfolio":
                sig.append(("portfolio", k["link_date"], k["source"], k["source_url"]))
        # ---- ages --------------------------------------------------------------------------------
        fy = [m["founded_year"] for m in ms if m["founded_year"]]
        founded = Counter(fy).most_common(1)[0][0] if fy else None
        if len(set(fy)) > 1:
            conflicts.append({"entity_id": cid, "attribute": "founded_year", "shown": str(founded), "rule": "most common value across sources; ties -> earliest",
                              "candidates": json.dumps([{"value": m["founded_year"], "source": m["source"], "source_url": m["source_url"]} for m in ms if m["founded_year"]])})
        all_dates = [e["event_date"] for e in events if e["event_date"]] + [m["first_date"] for m in ms if m["first_date"]] \
            + [k["link_date"] for k in plinks if k["link_date"]]
        # A 2027 accelerator batch announced in 2026 was seen in 2026, on whatever day the record is rebuilt.
        first_seen = min(min(all_dates), read_on).year if all_dates else None
        last_dated = min(max(all_dates), read_on) if all_dates else None
        if founded and first_seen and founded > first_seen:      # a later filing gives the year a parent or a successor was formed
            conflicts.append({"entity_id": cid, "attribute": "founded_year", "shown": "", "rule": "left blank: later than the company's own first dated record",
                              "candidates": json.dumps([{"value": m["founded_year"], "source": m["source"], "source_url": m["source_url"]} for m in ms if m["founded_year"]])})
            founded = min((y for y in fy if y <= first_seen), default=None)
        sig_dates = [s[1] for s in sig if s[1]]
        # ---- money ---------------------------------------------------------------------------------
        mine, missed = decisions.get(normalize_name(ent_name[(kind, cid)]), []), []
        rounds = reconcile(cid, events, mine, missed)
        gone = {d["_n"] for d in missed}
        decided |= {d["_n"] for d in mine} - gone
        undecided.update({d["_n"]: d for d in missed})
        key = normalize_name(ent_name[(kind, cid)])
        listing = listing_of(listings.get(key), [e for e in events if e["type"] == "exit"])
        not_found = []
        relabel(rounds, listing, round_labels.get(key), {e["event_id"]: event_ref(e) for e in events if e["type"] in ("round", "formd")}, not_found)
        hold_back(rounds, events, support.get(key), supported)
        raised_elsewhere(rounds, filed_from, [o["eff"] for o in obs if o["state"] == "TX" and o["eff"]])
        unlisted.discard(key)
        lost = {d["ref"] for d in not_found}
        for d in round_labels.get(key, []):
            if d["ref"] not in lost:
                unlabelled.pop((key, d["ref"]), None)
        for r in rounds:
            for eid in r["event_ids"]:
                round_ids_by_event[eid] = r["round_id"]
        rounds_out.extend(rounds)
        totals = profile_totals(rounds)
        g_events = [e for e in events if e["type"] == "grant"]
        grant_total = sum(e["amount"] or 0 for e in g_events)
        for e in g_events:
            grants_out.append({"grant_id": e["event_id"], "company_id": cid, "date": e["event_date"], "amount": e["amount"],
                               "subtype": e["subtype"], "label": e["label"], "agency": e["detail"].get("agency"),
                               "title": e["detail"].get("title"), "source": e["source"], "source_url": e["source_url"],
                               "retrieved_at": e["retrieved_at"], "confidence": e["confidence"]})
        for e in prog_events:
            memberships.append({"company_id": cid, "program": e["detail"].get("program"), "label": e["label"],
                                "cohort": e["detail"].get("cohort"), "year": e["detail"].get("year"),
                                "source_url": e["source_url"], "retrieved_at": e["retrieved_at"]})
        ex = sorted([e for e in events if e["type"] == "exit"], key=lambda e: (e["event_date"] or date(1900, 1, 1)))
        for e in ex:
            exits_out.append({"company_id": cid, "exit_type": e["subtype"], "date": e["event_date"], "amount": e["amount"],
                              "label": (e["label"] or "").replace("|", " and ") or None, "acquirer": e["detail"].get("acquirer"), "source_url": e["source_url"],
                              "retrieved_at": e["retrieved_at"], "confidence": e["confidence"]})
        says = lambda w: len({m["source"] for m in ms if m["extra"].get("status") == w})                 # noqa: E731
        listed_exited = says("exited") >= max(1, says("active"))     # one investor leaving does not outvote two that stay
        # ---- text, industries ------------------------------------------------------------------------
        descs = sorted([(FAMILY_DESC_RANK.get(m["family"], 9), -len(m["description"] or ""), m) for m in ms if m["description"]], key=lambda t: t[:2])
        descs = [d for d in descs if tidy_description(d[2]["description"], d[2]["family"])]
        description = tidy_description(descs[0][2]["description"], descs[0][2]["family"]) if descs else None
        desc_src = descs[0][2]["source_url"] if descs else None
        desc_family = descs[0][2]["family"] if descs else None
        read = described.get(cid) or described.get(normalize_name(ent_name[(kind, cid)]))
        if read and read["company_id"] != cid and (kind, read["company_id"]) in ent_name:
            read = None                               # the sentence belongs to another company of this name
        if read:
            used_descriptions.add(read["company_id"])
            if read["description"]:
                description, desc_src, desc_family = read["description"], read["desc_url"], "read"
        sbir_text = " ".join(f"{e['detail'].get('title') or ''}. {(e['detail'].get('abstract') or '')[:400]}" for e in g_events[-6:])
        text = " ".join([m["description"] or "" for m in ms]) + " " + sbir_text
        hints = [m["sector_hint"] for m in ms if m["sector_hint"] and m["family"] != "federal_awards"]
        agencies = Counter(e["detail"].get("agency") for e in g_events if e["detail"].get("agency"))
        formd_groups = sorted({e["detail"].get("industry_group") for e in events if e["type"] == "formd" and e["detail"].get("industry_group")})
        tags, why = classify(text, hints, agencies, formd_groups, explain=True, name=ent_name[(kind, cid)])
        named = normalize_name(ent_name[(kind, cid)])
        if named in tag_overrides and (tags == ["other"] or named in tags_read):
            tags = tag_overrides[named]
            why = {t: ["tagged by hand from a page" if named in tags_read else "tagged by hand, no source text"] for t in tags}
        if cid in industries_read or named in industries_read:
            tags = industries_read.get(cid) or industries_read[named]
            why = {t: ["read from the text on file"] for t in tags}
        # ---- the definition ----------------------------------------------------------------------------
        n_sbir = sum(1 for e in g_events if (e["subtype"] or "").startswith(("sbir", "sttr")))
        sbir_years = sorted({_year(e["event_date"]) for e in g_events if e["event_date"]})
        verdict = evaluate(
            name=ent_name[(kind, cid)], families=sorted({m["family"] for m in ms}), tx_families=tx_fams,
            tx_historical=tx_hist, has_any_location=any(o["state"] for o in obs), implied_tx=implied_place is not None,
            founded_year=founded, first_seen_year=first_seen, first_signal_year=min(sig_dates).year if sig_dates else None,
            signal_types=sorted({s[0] for s in sig}), n_sbir=n_sbir,
            sbir_span=(sbir_years[-1] - sbir_years[0]) if sbir_years else 0,
            formd_groups=formd_groups, formd_fund_flag=any(e["detail"].get("pooled_fund") for e in events if e["type"] == "formd"),
            formd_age_over_five=any(e["detail"].get("over_five") for e in events if e["type"] == "formd"),
            formd_revenue=sorted({e["detail"].get("revenue_range") for e in events if e["type"] == "formd" and e["detail"].get("revenue_range")}),
            sister_entities=max((sisters.get(str(m["cik"]), 0) for m in ms if m["cik"]), default=0),
            min_match_score=min((scores[m["mention_id"]] for m in ([x for x in ms if x["source"] not in late] or ms)), default=1.0),
        )
        counted = lambda v: v["tracked"] and v["label"] in COUNTED                 # noqa: E731
        if counted(verdict) and any(m["source"] in added for m in ms):
            earlier = [m for m in ms if m["source"] not in added]
            base = evaluate(
                name=ent_name[(kind, cid)], families=sorted({m["family"] for m in ms if m["source"] not in added}), tx_families=sorted({o["family"] for o in obs if o["source"] not in added and o["state"] == "TX" and o["eff"] and o["eff"].year >= 2015}),
                tx_historical=tx_hist, has_any_location=any(o["state"] for o in obs), implied_tx=implied_place is not None,
                founded_year=founded, first_seen_year=first_seen, first_signal_year=min(sig_dates).year if sig_dates else None,
                signal_types=sorted({s[0] for s in sig if s[2] not in added}), n_sbir=n_sbir,
                sbir_span=(sbir_years[-1] - sbir_years[0]) if sbir_years else 0,
                formd_groups=formd_groups, formd_fund_flag=any(e["detail"].get("pooled_fund") for e in events if e["type"] == "formd"),
                formd_age_over_five=any(e["detail"].get("over_five") for e in events if e["type"] == "formd"),
                formd_revenue=sorted({e["detail"].get("revenue_range") for e in events if e["type"] == "formd" and e["detail"].get("revenue_range")}),
                sister_entities=max((sisters.get(str(m["cik"]), 0) for m in ms if m["cik"]), default=0),
                min_match_score=min((scores[m["mention_id"]] for m in ([x for x in ms if x["source"] not in late] or ms)), default=1.0),
            ) if earlier else None
            if base is None or not counted(base):
                needs_review.append({"company_id": cid, "name": ent_name[(kind, cid)]})
                if normalize_name(ent_name[(kind, cid)]) not in reviewed:
                    verdict = {**verdict, "label": "UNCONFIRMED",
                               "reasons": verdict["reasons"] + ["Label: UNCONFIRMED because it rests on added records that have not been reviewed"]}
        why = excluded.get(normalize_name(ent_name[(kind, cid)]))
        if why:
            verdict = {**verdict, "tracked": False, "label": "EXCLUDED", "category": "excluded_by_review",
                       "reasons": verdict["reasons"] + [f"Excluded after review: {why}"]}
        if ex and ex[-1]["subtype"] in ("acquired",):
            status = "acquired"
        elif ex and ex[-1]["subtype"] in ("ipo", "spac", "direct_listing"):
            status = "public"
        elif ex and ex[-1]["subtype"] == "shutdown":
            status = "shut_down"
        elif (ex and ex[-1]["subtype"] == "moved_out") or (moved_out and current["basis"] in ("stated_hq", "listing")):
            status = "moved_out"
            if verdict["tracked"]:                    # a Texas startup has its headquarters in Texas: this one is shown, not counted
                verdict = {**verdict, "label": "LEFT_TEXAS", "reasons": verdict["reasons"] + ["Label: LEFT TEXAS because a page places the headquarters elsewhere now"]}
        elif listings.get(key) and not listings[key]["delisted_on"]:
            status = "public"
        elif listed_exited:
            status = "exited"
        else:
            status = "active"
        if moved_out and status != "moved_out" and verdict["label"] in COUNTED and cid in placed and current["source"] == "hq_checked":
            verdict = {**verdict, "label": "LEFT_TEXAS", "reasons": verdict["reasons"] + ["Label: LEFT TEXAS because a page places the headquarters elsewhere now"]}
        if moved_out and status != "moved_out" and verdict["label"] in COUNTED:
            verdict = {**verdict, "label": "UNCONFIRMED",
                       "reasons": verdict["reasons"] + ["Label: UNCONFIRMED because its newest filing or award gives an address outside Texas and no page settles it"]}
        if cid in placed and not (placed[cid]["city"] or placed[cid]["state"]) and verdict["label"] in COUNTED:
            verdict = {**verdict, "label": "UNCONFIRMED",
                       "reasons": verdict["reasons"] + ["Label: UNCONFIRMED because recent pages disagree on where its headquarters is"]}
        webs = Counter(m["domain"] for m in ms if m["domain"])
        domain = (read and read["website"]) or (webs.most_common(1)[0][0] if webs else None)
        if len(webs) > 1:
            conflicts.append({"entity_id": cid, "attribute": "website", "shown": domain, "rule": "most common domain across sources",
                              "candidates": json.dumps([{"value": m["domain"], "source": m["source"], "source_url": m["source_url"]} for m in ms if m["domain"]])})
        shown_place = place or implied_place
        companies.append({
            "company_id": cid, "name": ent_name[(kind, cid)], "status": status, "tracked": verdict["tracked"],
            "label": verdict["label"], "category": verdict["category"], "reasons": json.dumps(verdict["reasons"]),
            "hq_city": (shown_place or {}).get("city"), "hq_zip": (place or {}).get("zip"), "county": (shown_place or {}).get("county"),
            "metro": (shown_place or {}).get("metro"), "lat": (shown_place or {}).get("lat"), "lon": (shown_place or {}).get("lon"),
            "loc_precision": "implied" if (implied_place and not place) else (place or {}).get("precision"),
            "loc_basis": loc_basis, "current_state": current["state"] if current else None,
            "current_city": current["city"] if current else None, "moved_in": moved_in, "moved_out": moved_out,
            "founded_year": founded, "first_seen_year": first_seen, "last_activity": last_dated,
            "industries": tags, "industry_why": json.dumps(why), "description": description, "description_source": desc_src,
            "description_family": desc_family, "domain": domain,
            "families": sorted({m["family"] for m in ms}), "tx_families": tx_fams, "n_mentions": len(ms),
            "signals": sorted({s[0] for s in sig}), **totals, "grant_total": grant_total,
            "n_rounds": len([r for r in rounds if r["amount_kind"] in ("equity", "undisclosed", "mixed")]), "n_grants": len(g_events),
            "n_sbir": n_sbir, "sources": sorted({m["source"] for m in ms}),
        })
        for o in sorted(dated, key=lambda o: o["eff"]):
            locations.append({"company_id": cid, "city": o["city"], "state": o["state"], "zip": o["zip"], "date": o["eff"],
                              "dated": o["dated"], "basis": o["basis"], "family": o["family"], "source": o["source"],
                              "source_url": o["source_url"], "retrieved_at": o["retrieved_at"]})
        for s in sig:
            signals_out.append({"company_id": cid, "signal": s[0], "date": s[1], "source": s[2], "source_url": s[3]})
        for m in ms:
            evidence_out.append({"company_id": cid, "mention_id": m["mention_id"], "source": m["source"], "family": m["family"],
                                 "name_as_seen": m["name"], "city": m["city"], "state": m["state"], "domain": m["domain"],
                                 "source_url": m["source_url"], "retrieved_at": m["retrieved_at"], "match_score": scores[m["mention_id"]]})

    stale = [d for ds in decisions.values() for d in ds if d["_n"] not in decided]
    if stale:      # a decision that no longer finds its two records would silently stop applying, and the money would count twice again
        raise ValueError("data/curated/round_decisions.csv names records that are not in the data (was a round's date or amount edited?):\n" + "\n".join(
            f"  {d['company']}: {d['a']} / {d['b']}" + (f" (missing {undecided[d['_n']]['missing']})" if d["_n"] in undecided else " (no company of that name)") for d in stale))
    unused_support = [f"  amount_support.csv: {d['company']}: {ref}" for ds in support.values() for ref, d in ds.items() if ref not in supported]
    lost = sorted({r["company_id"] for r in described.values()} - used_descriptions)
    if lost:
        print("descriptions.csv: no company for", ", ".join(lost[:20]))
    if unlisted or unlabelled or unused_support:      # the same for a listing or a label: silently not applying it would put the money back in the total
        raise ValueError("records named in data/curated are not in the data:\n" + "\n".join(
            [f"  listings.csv: no company {listings[k]['company']!r}" for k in sorted(unlisted)]
            + [f"  round_labels.csv: {d['company']}: {d['ref']}" for d in unlabelled.values()] + unused_support))
    comp_by_id = {c["company_id"]: c for c in companies}
    # ---- investors -----------------------------------------------------------------------------------
    investors, participations = [], []
    adv, hq_rows = adv_lookup(), investor_places()
    for (kind, iid), mids in sorted(members.items()):
        if kind != "investor":
            continue
        ms = [mentions[i] for i in sorted(mids)]
        prof = next((m for m in ms if m["source"] == "investor_list"), None)
        x = prof["extra"] if prof else {}
        city, state, country, hq_basis, hq_url = investor_place(ms, hq_rows, adv)
        st = (state or "").upper()
        region = geo.region_of(city, st, country) if (st or country) else "Unknown"
        pt, metro = None, None
        if st == "TX":
            loc = geo.locate(None, city)
            if loc:
                pt, metro = (loc["lat"], loc["lon"]), loc["metro"]
        elif st:
            pt = geo.locate_us(city, st)
        investors.append({
            "investor_id": iid, "name": ent_name[(kind, iid)], "type": x.get("type") or "unknown", "profiled": prof is not None,
            "hq_city": city, "hq_state": st or None, "hq_country": country, "hq_basis": hq_basis, "hq_url": hq_url, "region": region, "tx_based": st == "TX",
            "metro": metro, "lat": pt[0] if pt else None, "lon": pt[1] if pt else None,
            "stages": x.get("stages") or [], "sectors": x.get("sectors") or [], "website": prof["website"] if prof else None,
            "portfolio_url": x.get("portfolio_url"), "founded_year": prof["founded_year"] if prof else None,
            "description": prof["description"] if prof else None, "source_url": (prof or ms[0])["source_url"],
            "retrieved_at": (prof or ms[0])["retrieved_at"],
        })
    seen_part = set()
    for k in links:
        iid, cid = ent_of.get(k["investor_mention_id"]), ent_of.get(k["company_mention_id"])
        if not iid or not cid:
            continue
        rid = round_ids_by_event.get(k["event_id"]) if k["relation"].startswith("round") else None
        key = (iid, cid, k["relation"] if not rid else "round", rid, k["source"])
        if key in seen_part:
            continue
        seen_part.add(key)
        participations.append({"investor_id": iid, "company_id": cid, "relation": k["relation"], "round_id": rid,
                               "date": k["link_date"], "status": k["status"], "source": k["source"],
                               "source_url": k["source_url"], "retrieved_at": k["retrieved_at"], "confidence": k["confidence"]})

    def put(name: str, rows: list[dict], cols: list[str] | None = None):
        df = pd.DataFrame(rows, columns=cols) if not rows else pd.DataFrame(rows)
        con.execute(f"CREATE OR REPLACE TABLE analytics.{name} AS SELECT * FROM df")

    put("company", companies)
    con.execute("CREATE OR REPLACE TABLE analytics.needs_review (company_id VARCHAR, name VARCHAR)")
    if needs_review:
        con.executemany("INSERT INTO analytics.needs_review VALUES (?, ?)", [[r["company_id"], r["name"]] for r in needs_review])
    put("fund", _funds(con), FUND_COLS)
    put("investor", investors)
    put("round", [{**r, "sources": json.dumps(r["sources"], default=str), "event_ids": json.dumps(r["event_ids"])} for r in rounds_out],
        ["round_id", "company_id", "date", "amount", "amount_kind", "stage", "amount_basis", "n_sources", "sources", "event_ids", "has_formd", "has_announcement", "confidence", "kind_reason", "kind_url"])
    put("participation", participations, ["investor_id", "company_id", "relation", "round_id", "date", "status", "source", "source_url", "retrieved_at", "confidence"])
    put("grant", grants_out, ["grant_id", "company_id", "date", "amount", "subtype", "label", "agency", "title", "source", "source_url", "retrieved_at", "confidence"])
    put("exit", exits_out, ["company_id", "exit_type", "date", "amount", "label", "acquirer", "source_url", "retrieved_at", "confidence"])
    put("program_membership", memberships, ["company_id", "program", "label", "cohort", "year", "source_url", "retrieved_at"])
    put("location", locations, ["company_id", "city", "state", "zip", "date", "dated", "basis", "family", "source", "source_url", "retrieved_at"])
    put("conflict", conflicts, ["entity_id", "attribute", "shown", "rule", "candidates"])
    put("signal", signals_out, ["company_id", "signal", "date", "source", "source_url"])
    put("company_evidence", evidence_out)
    c = Counter((x["tracked"], x["label"]) for x in companies)
    return {"companies": len(companies), "tracked": sum(1 for x in companies if x["tracked"]),
            "by_label": {f"{'tracked' if t else 'untracked'}:{l}": n for (t, l), n in sorted(c.items(), key=str)},
            "investors": len(investors), "rounds": len(rounds_out), "participations": len(participations)}
