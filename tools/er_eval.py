#!/usr/bin/env python3
"""Entity-resolution evaluation.

    python tools/er_eval.py sample   # draw blinded pairs -> data/labels/er_pairs.csv (+ er_key.csv)
    python tools/er_eval.py score    # read the labels and print precision / recall

Candidate pairs are every pair the matcher compares (same blocking key). Three strata are sampled:
merged (score >= ACCEPT), near miss (REVIEW..ACCEPT) and rejected (below REVIEW). Precision and recall
are weighted back to stratum sizes. Recall is relative to the candidate pairs only: pairs that never
share a blocking key are invisible to it, so true recall is lower.
"""
import csv
import random
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from wildcatter import db, resolve  # noqa: E402

PAIRS, KEY = ROOT / "data" / "labels" / "er_pairs.csv", ROOT / "data" / "labels" / "er_key.csv"
QUOTA = {"merged": 300, "near": 150, "rejected": 150}


def candidates():
    con = db.connect(read_only=True)
    df = con.execute("SELECT * FROM clean.mention WHERE kind = 'company'").df()
    recs = resolve.prepare(df)
    remote = {"portfolio:" + r[0] for r in con.execute(
        "SELECT json_extract_string(extra,'$.slug') FROM clean.mention WHERE source='investor_list' AND coalesce(state,'')<>'TX'").fetchall()}
    for r in recs:
        r["remote"] = r["source"] in remote
    resolve.drop_shared_domains(recs, {r[0] for r in con.execute(
        "SELECT domain FROM clean.mention WHERE source='investor_list' AND domain IS NOT NULL").fetchall()})
    urls = dict(zip(df["mention_id"], df["source_url"]))
    webs = dict(zip(df["mention_id"], df["website"]))
    seen = set()
    for idx in resolve.blocks(recs).values():
        if not 2 <= len(idx) <= resolve.MAX_BLOCK:
            continue
        for i, j in combinations(idx, 2):
            if (i, j) not in seen:
                seen.add((i, j))
                yield recs[i], recs[j], resolve.score_pair(recs[i], recs[j])[0], urls, webs


def sample():
    strata = {k: [] for k in QUOTA}
    for a, b, s, urls, webs in candidates():
        strata["merged" if s >= resolve.ACCEPT else "near" if s >= resolve.REVIEW else "rejected"].append((a, b, s, urls, webs))
    rng = random.Random(505)
    picked = []
    for name, rows in strata.items():
        rows.sort(key=lambda t: (t[0]["id"], t[1]["id"]))
        for t in rng.sample(rows, min(QUOTA[name], len(rows))):
            picked.append((name, len(rows), t))
    rng.shuffle(picked)

    def side(r, urls, webs):
        w = webs.get(r["id"])
        return [r["name"], r["city"] or "", r["state"] or "", w if isinstance(w, str) else "", r["source"], urls.get(r["id"]) or ""]

    with PAIRS.open("w", newline="") as p, KEY.open("w", newline="") as k:
        pw, kw = csv.writer(p), csv.writer(k)
        pw.writerow(["pair", "name_a", "city_a", "state_a", "web_a", "source_a", "url_a",
                     "name_b", "city_b", "state_b", "web_b", "source_b", "url_b", "label", "note"])
        kw.writerow(["pair", "stratum", "stratum_size", "score"])
        for n, (name, size, (a, b, s, urls, webs)) in enumerate(picked, 1):
            pw.writerow([n, *side(a, urls, webs), *side(b, urls, webs), "", ""])
            kw.writerow([n, name, size, round(s, 3)])
    print({k: len(v) for k, v in strata.items()}, "sampled", len(picked))


def score():
    labels = {r["pair"]: r["label"].strip().lower() for r in csv.DictReader(PAIRS.open())}
    rows = list(csv.DictReader(KEY.open()))
    stats = {}
    for r in rows:
        lab = labels.get(r["pair"])
        if lab not in ("same", "different"):
            continue
        s = stats.setdefault(r["stratum"], [0, 0, int(r["stratum_size"])])
        s[0] += lab == "same"
        s[1] += 1
    est = {k: (same / n * size, n, same) for k, (same, n, size) in stats.items()}
    tp = est["merged"][0]
    total_same = sum(v[0] for v in est.values())
    precision = est["merged"][2] / est["merged"][1]
    out = {"labelled": sum(v[1] for v in est.values()), "precision": round(precision, 4), "recall": round(tp / total_same, 4),
           "by_stratum": {k: {"labelled": v[1], "same": v[2], "stratum_size": stats[k][2]} for k, v in est.items()}}
    print(out)
    return out


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1]]()
