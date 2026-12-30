"""The weekly issue: what a week holds, frozen when the issue is set, and what has changed on the record since.

An issue is dated a Monday and covers the seven days before it, Monday to Sunday. Its records are written once to
data/issues/<year>.json and are never rewritten by a build. Each build compares them with the record as it now stands
and writes both to site/data/issues, so a page can show an issue as it was set and say what is different today.

    python -m wildcatter issue                     set the newest issue whose week is over
    python -m wildcatter issue --back 2025-01-06   also set every missing issue from that Monday on, as back issues
    python -m wildcatter issue --reset             throw the issues away first (before anything is public, never after)
    python -m wildcatter issue --against core.json compare the record with an older core.json, for the first issue

What is in a week, by fixed rules:
  rounds   dated in the week, of tracked startups; a round known only to its month or year is in no week
  exits    dated in the week, by the same rule
  funds    Form D filings by Texas venture funds dated in the week
  first    startups whose earliest dated record of any kind is a round or an award dated in the week
  awards   federal and state awards dated in the week
"""
from __future__ import annotations

import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from . import config
from .build import _records
from .rounds import date_precision, round_precision

STORE = config.DATA / "issues"
RAISE = ("equity", "undisclosed", "mixed")          # money raised; loans, listed sales and the rest are listed apart
KINDS = ("rounds", "exits", "funds", "first", "awards")
WEEK = timedelta(days=7)


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def covers(issue: date) -> tuple[date, date]:
    """The first and last day of the week an issue covers."""
    return issue - WEEK, issue - timedelta(days=1)


def newest(as_of: str) -> date:
    """The last Monday on or before the date of the data: the week before it is over."""
    return monday(date.fromisoformat(as_of))


# ---- the record as it stands ---------------------------------------------------------------------------------

def _js(v):
    return json.loads(v) if isinstance(v, str) and v else (v or {})


def _iso(d):
    return d.isoformat() if d else None


def facts(con, as_of: str) -> dict:
    """Every dated item an issue can hold, from the database: tracked startups only, dated no later than the data."""
    cos = {c["company_id"]: c for c in _records(con, """SELECT company_id, name, hq_city, industries, first_seen_year FROM analytics.company
                                                       WHERE tracked AND lat IS NOT NULL AND label IN ('VERIFIED', 'LIKELY')""")}

    def who(cid):
        c = cos[cid]
        return {"co": cid, "name": c["name"], "city": c["hq_city"] or "", "ind": (c["industries"] or [None])[0]}

    def late(r):
        return bool(r["date"]) and _iso(r["date"]) > as_of

    said = {e: (d, (_js(x).get("notes") or "") if t == "round" else "") for e, t, d, x in
            con.execute("SELECT event_id, type, event_date, detail FROM clean.event WHERE type IN ('round', 'formd')").fetchall()}
    names = {i["investor_id"]: i["name"] for i in _records(con, "SELECT investor_id, name FROM analytics.investor")}
    part = defaultdict(list)
    for p in _records(con, "SELECT investor_id, round_id, relation FROM analytics.participation WHERE round_id IS NOT NULL"):
        part[p["round_id"]].append((p["investor_id"], p["relation"] == "round_lead"))
    rounds = []
    for r in _records(con, "SELECT * FROM analytics.round ORDER BY date NULLS FIRST, round_id"):
        if r["company_id"] not in cos or late(r):
            continue
        srcs = {}
        for s in _js(r["sources"]):
            srcs.setdefault(s["source_url"], ["formd" if s["type"] == "formd" else "news", s["source_url"], s.get("amount")])
        lead = sorted({i for i, x in part[r["round_id"]] if x})
        rounds.append({**who(r["company_id"]), "date": _iso(r["date"]), "amount": r["amount"], "kind": r["amount_kind"], "stage": r["stage"] or "",
                       "lead": lead, "inv": sorted({i for i, _ in part[r["round_id"]]} - set(lead)), "src": list(srcs.values()),
                       "exact": round_precision(r["date"], [said[e] for e in _js(r["event_ids"]) if e in said])})
    how = {(_iso(d), u): date_precision(_js(x).get("notes") or "") for d, x, u in
           con.execute("SELECT event_date, detail, source_url FROM clean.event WHERE type = 'exit'").fetchall()}
    exits = [{**who(x["company_id"]), "date": _iso(x["date"]), "type": x["exit_type"], "amount": x["amount"], "label": x["label"],
              "src": [["news", x["source_url"], x["amount"]]], "exact": how.get((_iso(x["date"]), x["source_url"]), "day")}
             for x in _records(con, "SELECT * FROM analytics.exit ORDER BY date NULLS FIRST, company_id") if x["company_id"] in cos and not late(x)]
    vague = {(m, _iso(d)) for m, d in con.execute("""SELECT m.entity_id, e.event_date FROM clean.event e JOIN analytics.entity_map m ON m.mention_id = e.mention_id
                                                     WHERE e.type = 'grant' AND e.date_precision = 'year'""").fetchall()}
    awards = [{**who(g["company_id"]), "date": _iso(g["date"]), "amount": g["amount"], "agency": g["agency"] or "State of Texas",
               "src": [["award", g["source_url"], g["amount"]]], "exact": "year" if (g["company_id"], _iso(g["date"])) in vague else "day"}
              for g in _records(con, "SELECT * FROM analytics.grant ORDER BY date NULLS FIRST, grant_id") if g["company_id"] in cos and not late(g)]
    funds = [{"name": f["name"], "city": f["city"] or "", "date": _iso(f["date"]), "amount": f["amount"], "target": f["target"],
              "src": [["formd", f["source_url"], f["amount"]]]}
             for f in _records(con, "SELECT * FROM analytics.fund ORDER BY date, name") if f["date"] and not late(f)]
    return {"as_of": as_of, "formd_through": max((r["date"] for r in rounds if r["date"] and any(s[0] == "formd" for s in r["src"])), default=None),
            "companies": {k: c["name"] for k, c in cos.items()}, "investors": names, "rounds": rounds, "exits": exits, "funds": funds, "awards": awards,
            "first": first_seen(rounds, awards, exits, {k: c["first_seen_year"] for k, c in cos.items()})}


def first_seen(rounds, awards, exits, year) -> list[dict]:
    """The first dated record of each startup, only when nothing else on its record is from an earlier year or day."""
    early, gone = {}, {}
    for via, rows in (("round", rounds), ("award", awards)):
        for r in rows:
            if r["date"] and (r["co"] not in early or r["date"] < early[r["co"]][1]["date"]):
                early[r["co"]] = (via, r)
    for x in exits:
        if x["date"]:
            gone[x["co"]] = min(x["date"], gone.get(x["co"], x["date"]))
    keep = ("co", "name", "city", "ind", "date", "amount", "src", "kind", "agency", "exact")
    return [{**{k: v for k, v in r.items() if k in keep}, "via": via} for cid, (via, r) in early.items()
            if int(r["date"][:4]) <= (year.get(cid) or 0) and gone.get(cid, "9999") >= r["date"]]


def week(F: dict, issue: date) -> dict:
    """What the week of an issue holds, largest sums first."""
    lo, hi = (d.isoformat() for d in covers(issue))
    return {k: sorted(({f: v for f, v in r.items() if f != "exact"} for r in F[k] if r["date"] and lo <= r["date"] <= hi and r.get("exact", "day") == "day"),
                      key=lambda r: (-(r.get("amount") or 0), r["date"], r["name"])) for k in KINDS}


def month_only(F: dict, issue: date) -> list[dict]:
    """The raises whose source gives a month and no day. They stand in the issue of the week in which that month ended,
    apart from the week's own figures, so that no round is left out in silence."""
    lo, hi = covers(issue)
    ends = [d for d in (lo + timedelta(days=n) for n in range(7)) if (d + timedelta(days=1)).day == 1]
    if not ends:
        return []
    m = ends[0].isoformat()[:7]
    return sorted((r for r in F["rounds"] if r["date"] and r["date"][:7] == m and r["exact"] == "month" and r["kind"] in RAISE),
                  key=lambda r: (-(r["amount"] or 0), r["name"]))


def quiet(F: dict, issue: date) -> bool:
    """A quiet week holds fewer raises than three in four of the 52 weeks before it."""
    a, _ = covers(issue)
    n = Counter(monday(date.fromisoformat(r["date"])) for r in F["rounds"] if r["date"] and r["exact"] == "day" and r["kind"] in RAISE)
    return n.get(a, 0) < sorted(n.get(a - WEEK * k, 0) for k in range(1, 53))[13]


# ---- one state of the record against another ---------------------------------------------------------------------

def near(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) <= max(1, .01 * max(abs(a), abs(b)))


def _days(x, y) -> int:
    return abs((date.fromisoformat(x["date"]) - date.fromisoformat(y["date"])).days) if x["date"] and y["date"] else 0


SAME = (lambda x, y: (x["date"], x["amount"], x["kind"]) == (y["date"], y["amount"], y["kind"]),
        lambda x, y: x["date"] == y["date"] and near(x["amount"], y["amount"]),
        lambda x, y: x["date"] == y["date"],
        lambda x, y: near(x["amount"], y["amount"]) and _days(x, y) <= 400,
        lambda x, y: bool(x["date"] and y["date"]) and _days(x, y) <= 45)


def pair(old: list[dict], new: list[dict]) -> tuple[list, list, list]:
    """Match the rounds of one startup in two states of the record: the same date and sum first, then the same date,
    then the same sum within 400 days, then the nearest thing left within 45 days. Returns the pairs, the old left over and the new left over."""
    old, new, out = list(old), list(new), []
    for same in SAME:
        for x in list(old):
            i = next((i for i, y in enumerate(new) if same(x, y)), None)
            if i is not None:
                out.append((x, new.pop(i)))
                old = [o for o in old if o is not x]
    return out, old, new


def moves(x: dict, y: dict) -> list[str]:
    """What differs between the two states of one round, in the order a reader should hear it."""
    out = [k for k in ("kind", "date") if x[k] != y[k]]
    if round(x["amount"] or 0) != round(y["amount"] or 0):
        out.insert(1 if "kind" in out else 0, "amount")
    if "inv" in x and "inv" in y and (x["inv"], x["lead"]) != (y["inv"], y["lead"]):
        out.append("investors")
    return out


def since(issue: dict, F: dict) -> list[dict]:
    """How the record of an issue's week differs today from the issue as it was set. Empty when nothing changed."""
    out, now, by, kept, used = [], week(F, date.fromisoformat(issue["issue"])), defaultdict(list), defaultdict(list), set()
    bare = lambda r: {k: v for k, v in r.items() if k != "exact"}  # noqa: E731
    for r in F["rounds"]:
        by[r["co"]].append(r)
    for r in issue["rounds"] + issue.get("month", []):
        kept[r["co"]].append(r)
    for co, rows in kept.items():
        pairs, gone, _ = pair(rows, by.get(co, []))
        for x, y in pairs:
            used.add((co, y["date"], y["amount"], y["kind"]))
            m = moves(x, y)
            if m:
                out.append({"what": "rounds", "how": m, "old": x, "new": bare(y)})
        out += [{"what": "rounds", "how": ["gone"], "old": x, "new": None} for x in gone]
    out += [{"what": "rounds", "how": ["added"], "old": None, "new": r} for r in now["rounds"] + [bare(r) for r in month_only(F, date.fromisoformat(issue["issue"]))] if (r["co"], r["date"], r["amount"], r["kind"]) not in used]
    keys = {"funds": lambda r: (r["name"], r["src"][0][1]), "exits": lambda r: (r["co"], r["date"], r["type"]), "first": lambda r: r["co"],
            "awards": lambda r: (r["co"], r["date"], r["amount"])}
    for k, key in keys.items():
        a, b = {key(r): r for r in issue[k]}, {key(r): r for r in now[k]}
        out += [{"what": k, "how": ["gone"], "old": a[i], "new": None} for i in a if i not in b]
        out += [{"what": k, "how": ["added"], "old": None, "new": b[i]} for i in b if i not in a]
        if k != "first":
            out += [{"what": k, "how": ["amount"], "old": a[i], "new": b[i]} for i in a if i in b and a[i]["amount"] != b[i]["amount"]]
    return out


def state(F: dict, investors: int) -> dict:
    """The small part of the record that the next issue compares itself with."""
    return {"as_of": F["as_of"], "companies": dict(sorted(F["companies"].items())), "investors": investors,
            "rounds": [[r["co"], r["date"], r["amount"], r["kind"], r["src"][0][1] if r["src"] else None] for r in F["rounds"]]}


def state_of_core(core: dict) -> dict:
    """The same, from an older core.json."""
    cos, rs = ([dict(zip(core[k]["cols"], r)) for r in core[k]["rows"]] for k in ("companies", "rounds"))
    as_of = core["meta"]["as_of"]
    return {"as_of": as_of, "companies": {c["id"]: c["name"] for c in cos if c["label"] < 2}, "investors": len(core["investors"]["rows"]),
            "rounds": [[cos[r["c"]]["id"], r["date"], r["amount"], r["kind"], r["url"]] for r in rs if cos[r["c"]]["label"] < 2 and not (r["date"] and r["date"] > as_of)]}


def counted(when, amount, kind) -> float:
    """What a round adds to the headline: dated equity since the first year of the count."""
    return amount or 0 if kind == "equity" and when and when >= f"{config.START_YEAR}-01-01" else 0


def totals(S: dict) -> dict:
    return {"startups": len(S["companies"]), "investors": S["investors"], "rounds": len(S["rounds"]), "equity": round(sum(counted(*r[1:4]) for r in S["rounds"]))}


def changes(old: dict, new: dict, why: dict | None = None, srcs: dict | None = None) -> dict:
    """What differs between two states of the whole record. A round is
    [startup id, name, how, old date, old sum, old kind, new date, new sum, new kind, source, reason].
    how: amount, kind, date, added, gone; joined (its source now stands behind another round: it had been counted twice);
    moved (the same round under another startup's record); came and left (with the startup itself).
    `srcs` gives, for a startup and a source, the date of the round that source now stands behind. A startup is [id, name, added | gone | renamed, reason]."""
    A, B = defaultdict(list), defaultdict(list)
    for S, to in ((old, A), (new, B)):
        for r in S["rounds"]:
            to[r[0]].append(dict(zip(("co", "date", "amount", "kind", "url"), r)))

    def name(c):
        return new["companies"].get(c) or old["companies"].get(c) or c

    def row(c, how, x, y, note=""):
        f = ("date", "amount", "kind")
        return [c, name(c), how, *(x[k] if x else None for k in f), *(y[k] if y else None for k in f), (y or x)["url"], note]

    out, left, extra, joined = [], [], defaultdict(list), set()
    for co in sorted(set(A) | set(B)):
        pairs, gone, more = pair(A[co], B[co])
        out += [row(co, m[0], x, y) for x, y in pairs if (m := moves(x, y))]
        left += [(co, x) for x in gone]
        for y in more:
            extra[(y["date"], y["amount"], y["url"])].append((co, y))
    for co, x in left:
        same = extra.get((x["date"], x["amount"], x["url"]))
        if same:
            to, y = same.pop(0)
            joined.add(to)
            joined.add(co)
            out.append(row(to, "moved", x, y, f"was under {name(co)}"))
        elif (co, x["url"]) in (srcs or {}):
            out.append(row(co, "joined", x, None, f"now one round with that of {srcs[(co, x['url'])]}"))
        else:
            out.append(row(co, "gone" if co in new["companies"] else "left", x, None))
    out += [row(co, "added" if co in old["companies"] else "came", None, y) for rows in extra.values() for co, y in rows]
    by_name = lambda c: name(c).lower()  # noqa: E731
    fresh, off = sorted(set(new["companies"]) - set(old["companies"]), key=by_name), sorted(set(old["companies"]) - set(new["companies"]), key=by_name)
    kept = {by_name(c) for c in fresh} & {by_name(c) for c in off}                 # the same name under a new address
    joined |= {c for c in fresh + off if by_name(c) in kept}
    return {"from": old["as_of"], "to": new["as_of"], "before": totals(old), "after": totals(new), "rounds": out,
            "startups": [[c, name(c), "renamed" if c in joined else "added", ""] for c in fresh]
            + [[c, name(c), "renamed" if c in joined else "gone", (why or {}).get(name(c), "")] for c in off]}


def digest(ch: dict) -> dict:
    """The counts an issue prints about the record, with the five rounds whose change moved the headline most."""
    step = lambda r: counted(*r[6:9]) - counted(*r[3:6])  # noqa: E731
    big = sorted((r for r in ch["rounds"] if r[2] not in ("moved", "came", "left") and step(r)), key=lambda r: -abs(step(r)))[:5]
    return {**{k: ch[k] for k in ("from", "to", "before", "after")}, "rounds": dict(Counter(r[2] for r in ch["rounds"])),
            "startups": dict(Counter(s[2] for s in ch["startups"])), "largest": big}


def reasons() -> dict:
    """Why a company was taken out, where a person wrote it down."""
    with (config.CURATED / "exclusions.csv").open(newline="") as f:
        return {r["name"]: re.sub(r"\s*\(rule \w+ in DECISIONS \d+\)", "", r["reason"]) for r in csv.DictReader(f)}


# ---- setting an issue ------------------------------------------------------------------------------------------

def load(store: Path = STORE) -> dict[str, dict]:
    return {i["issue"]: i for p in sorted(store.glob("[0-9]*.json")) for i in json.loads(p.read_text())}


def save(issues: dict[str, dict], store: Path = STORE) -> None:
    store.mkdir(parents=True, exist_ok=True)
    by = defaultdict(list)
    for k in sorted(issues):
        by[k[:4]].append(json.dumps(issues[k], separators=(",", ":"), ensure_ascii=False))
    for y, rows in by.items():
        (store / f"{y}.json").write_text("[\n" + ",\n".join(rows) + "\n]\n")


def finding(insights: dict | None, issues: dict, names: dict | None = None) -> dict | None:
    """The first finding, in the order the engine gives them, that no earlier issue has carried; when each has been
    carried, the one carried longest ago."""
    xs = (insights or {}).get("insights", [])
    if not xs:
        return None
    last = {i["finding"]["id"]: k for k, i in sorted(issues.items()) if i.get("finding")}
    x = min(enumerate(xs), key=lambda t: (last.get(t[1]["id"], ""), t[0]))[1]
    return {"id": x["id"], "headline": x["headline"], "finding": x["finding"], "rows": _finding_rows(x, names or {})}


def _finding_rows(x: dict, R: dict) -> list[list]:
    """The records a finding counts: [name, startup id or none, detail, sum, side, in the count or only in the total]."""
    out, named = [], lambda k, i: (R.get(k) or {}).get(i)
    for side in ("a", "b"):
        s = x["sides"].get(side)
        for rid, co, v, flag in (s or {}).get("rows", []):
            fund, rnd, inv = named("funds", rid), named("rounds", rid), " and ".join(named("investors", i) or i for i in rid.split("|")) if x["record_type"] in ("investors", "pairs") else None
            label = named("companies", co) or co
            if fund:
                out.append([fund[0], None, ", ".join(t for t in (fund[1], fund[2]) if t), v if v is not None else fund[3], s["label"], flag])
            else:
                out.append([inv or label, None if inv else co, f"in {label}" if inv else rnd[1] if rnd else "", v, s["label"], flag])
    return out


def compose(F: dict, issue: date, back: bool, issues: dict, insights: dict | None = None, record: dict | None = None, names: dict | None = None) -> dict:
    a, b = covers(issue)
    out = {"issue": issue.isoformat(), "from": a.isoformat(), "to": b.isoformat(), "set": F["as_of"], "back": back, "formd_through": F["formd_through"],
           "quiet": quiet(F, issue), **week(F, issue), "month": [{k: v for k, v in r.items() if k != "exact"} for r in month_only(F, issue)]}
    return out if back else {**out, "finding": finding(insights, issues, names), "record": record}


def set_issues(F: dict, issues: dict, insights: dict | None = None, record: dict | None = None, back_from: date | None = None, names: dict | None = None) -> list[str]:
    """Adds what is missing and returns the dates added. An issue that exists is never touched. Weeks missed since the last
    issue, when a refresh did not run, are filled in and marked as set afterwards."""
    top, added = newest(F["as_of"]), []
    d = monday(back_from) if back_from else min(top, date.fromisoformat(max(issues)) + WEEK) if issues else top
    while d <= top:
        k = d.isoformat()
        if k not in issues:
            issues[k] = compose(F, d, d < top, issues, insights, record, names)
            added.append(k)
        d += WEEK
    return added


def _site(name: str) -> dict:
    return json.loads((config.SITE_DATA / f"{name}.json").read_text())


def _facts(con) -> dict:
    F = facts(con, _site("core")["meta"]["as_of"])
    return {**F, "formd_through": _site("insights").get("form_d_through") or F["formd_through"]}


def command(con, argv: list[str]) -> dict:
    arg = lambda k: argv[argv.index(k) + 1] if k in argv else None  # noqa: E731
    STORE.mkdir(parents=True, exist_ok=True)
    if "--reset" in argv:
        for p in STORE.glob("*.json*"):
            p.unlink()
    held, F, issues = STORE / "state.json.gz", _facts(con), load()
    top, record = newest(F["as_of"]).isoformat(), None
    now = state(F, len(_site("core")["investors"]["rows"]))
    old = state_of_core(json.loads(Path(arg("--against")).read_text())) if arg("--against") else json.loads(gzip.decompress(held.read_bytes())) if held.exists() else None
    if top not in issues and old:
        ch = changes(old, now, reasons(), {(r["co"], u[1]): r["date"] or "no date" for r in F["rounds"] for u in r["src"]})
        (STORE / f"changes-{top}.json").write_text(json.dumps(ch, separators=(",", ":"), ensure_ascii=False))
        record = digest(ch)
    added = set_issues(F, issues, _site("insights"), record, date.fromisoformat(arg("--back")) if arg("--back") else None, _site("insights_records"))
    save(issues)
    if top in added:
        held.write_bytes(gzip.compress(json.dumps(now, separators=(",", ":"), ensure_ascii=False).encode(), mtime=0))
    return {"set": len(added), "newest": top if top in added else f"{top} was set before", **publish(F, issues)}


# ---- what the site reads ------------------------------------------------------------------------------------------

def publish(F: dict, issues: dict, out: Path | None = None, store: Path = STORE) -> dict:
    """One file a year with each issue as set and what is different today, and a small index of all of them."""
    out = out or config.SITE_DATA / "issues"
    out.mkdir(parents=True, exist_ok=True)
    for p in out.glob("*.json"):
        p.unlink()
    index, by, moved = [], defaultdict(list), 0
    for k in sorted(issues):
        i = issues[k]
        diff = since(i, F)
        moved += len(diff)
        by[k[:4]].append({**i, "since": diff})
        raised = [r for r in i["rounds"] if r["kind"] in RAISE]
        index.append([k, i["back"], len(raised), round(sum(r["amount"] or 0 for r in raised if r["kind"] == "equity")), len(i["exits"]), len(i["funds"]), len(diff)])
    for y, rows in by.items():
        rs = [r for i in rows for r in i["rounds"] + i.get("month", []) + [x[s] for x in i["since"] if x["what"] == "rounds" for s in ("old", "new") if x[s]]]
        used = sorted({v for r in rs for v in r["inv"] + r["lead"]})
        (out / f"{y}.json").write_text(json.dumps({"as_of": F["as_of"], "investors": {v: F["investors"].get(v) or v.replace("-", " ").title() for v in used},
                                                   "issues": rows}, separators=(",", ":"), ensure_ascii=False))
    (out / "index.json").write_text(json.dumps({"as_of": F["as_of"], "cols": ["issue", "back", "rounds", "equity", "exits", "funds", "changed"], "rows": index}, separators=(",", ":")))
    for p in store.glob("changes-*.json"):
        (out / p.name).write_text(p.read_text())
    return {"issues": len(issues), "changed_since": moved, "bytes": sum(p.stat().st_size for p in out.glob("*.json"))}


def run(con) -> dict:
    """The build step: compares every issue that was set with the record as it now stands. Sets nothing."""
    return publish(_facts(con), load())
