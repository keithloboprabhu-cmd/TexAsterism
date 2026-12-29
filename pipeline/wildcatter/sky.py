"""The front door's own small file: every star of the default sky, and nothing else.

core.json holds everything and takes most of a second to arrive on an ordinary line. The first screen needs only a
name, a metro, a sum, a month and a status for each tracked startup, so this step writes those to sky.json from
core.json. No number is worked out here that core.json does not already hold; the page loads core.json afterwards.

Stars are sorted by metro from west to east and, inside a metro, by longitude. The order is the horizontal position:
the page needs no coordinate for a startup inside a metro.
"""
from __future__ import annotations

import csv
import json
import re

from . import config


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def table(t: dict) -> list[dict]:
    return [dict(zip(t["cols"], row)) for row in t["rows"]]


def build(core: dict, insights: dict | None = None) -> dict:
    metros, cos = core["metros"], table(core["companies"])
    has_round = {r["c"] for r in table(core["rounds"])}
    kept = [(i, c) for i, c in enumerate(cos) if c["label"] < 2 and c["lon"] is not None]
    kept.sort(key=lambda x: (metros[x[1]["metro"]]["lon"], x[1]["metro"], x[1]["lon"], x[1]["id"]))
    cities = sorted({c["city"] or "" for _, c in kept})
    at = {c: i for i, c in enumerate(cities)}
    cols = {k: [] for k in ("name", "id", "metro", "city", "equity", "last", "status", "inds", "label", "round")}
    outside = {}
    for n, (i, c) in enumerate(kept):
        cols["name"].append(c["name"])
        cols["id"].append(0 if slug(c["name"]) == c["id"] else c["id"])
        cols["metro"].append(c["metro"])
        cols["city"].append(at[c["city"] or ""])
        cols["equity"].append(round(c["equity"] or 0))
        cols["last"].append(int(c["last"][:4] + c["last"][5:7]) if c["last"] else 0)
        cols["status"].append(c["status"])
        cols["inds"].append(c["inds"])
        cols["label"].append(c["label"])
        cols["round"].append(1 if i in has_round else 0)
        if metros[c["metro"]]["key"] == "rest-of-texas":
            outside[n] = round(c["lon"], 2)
    # where the fund managers named in a finding are based, so they can stand under their own metro
    wanted = {f for x in (insights or {}).get("insights", []) for f in x["records"].get("funds", [])}
    funds = {}
    for f in table(core["funds"]):
        m = re.search(r"/data/(\d+)/", f["url"] or "")
        if m and m.group(1) in wanted and f["metro"] is not None and f["metro"] >= 0:
            funds.setdefault(m.group(1), f["metro"])
    return {"as_of": core["meta"]["as_of"], "statuses": core["meta"]["vocab"]["statuses"], "metros": metros,
            "industries": core["industries"], "cities": cities, "n": len(kept), "stars": cols, "outside": outside, "funds": funds}


def rejected(path) -> list[list]:
    """The questions that did not hold, each with the test that stopped it, from the engine's own log. Nothing is recomputed."""
    if not path.exists():
        return []
    num = lambda v: None if v in ("", None) else float(v)
    with path.open(newline="") as f:
        return [[r["id"], r["kind"], r["scope_type"], r["scope"], r["window_months"] or None, num(r["n_a"]), num(r["n_b"]),
                 r["stopped_by"], r["reason"]] for r in csv.DictReader(f)]


def round_sources(shards: list[dict]) -> dict:
    """Rounds that rest on more than one source, or whose amount comes from another source than the first link.
    Key: company id | date. Value: the amount shown, how it was taken, then [kind, url, amount as that source states it]."""
    out = {}
    for shard in shards:
        for cid, d in shard.items():
            for r in d.get("rounds", []):
                src = [["formd" if x.get("type") == "formd" or "sec.gov" in (x.get("url") or x.get("source_url") or "") else "news",
                        x.get("url") or x.get("source_url"), x.get("amount")] for x in r.get("sources", []) if x.get("url") or x.get("source_url")]
                seen, uniq = set(), []
                for x in src:
                    if x[1] not in seen:
                        seen.add(x[1])
                        uniq.append(x)
                if len(uniq) > 1 and r.get("date"):
                    out[f"{cid}|{r['date']}"] = [r.get("amount"), r.get("basis"), uniq]
    return out


def run(con=None) -> dict:
    out = config.SITE_DATA
    core = json.loads((out / "core.json").read_text())
    ins = out / "insights.json"
    sky = build(core, json.loads(ins.read_text()) if ins.exists() else None)
    (out / "sky.json").write_text(json.dumps(sky, separators=(",", ":"), ensure_ascii=False))
    rej = rejected(config.ROOT / "ops" / "insights" / "rejected.csv")
    (out / "rejected.json").write_text(json.dumps({"cols": ["id", "kind", "scope_type", "scope", "months", "n_a", "n_b", "stopped_by", "reason"], "rows": rej}, separators=(",", ":"), ensure_ascii=False))
    srcs = round_sources([json.loads(p.read_text()) for p in sorted((out / "company").glob("*.json"))])
    (out / "round_sources.json").write_text(json.dumps(srcs, separators=(",", ":"), ensure_ascii=False))
    return {"stars": sky["n"], "bytes": (out / "sky.json").stat().st_size, "rejected": len(rej), "rounds_with_two_sources": len(srcs)}
