"""Score the matcher against the labelled pairs. PYTHONPATH=pipeline python tools/er_eval.py

Scores are recomputed with today's rules, so the file doubles as a regression test. Each stratum is weighted by its size in the
data: recall on the raw sample would be flattering or harsh depending on how many hard pairs were drawn.
"""
import csv
import json
from collections import defaultdict

import duckdb

from wildcatter import config
from wildcatter.names import squash
from wildcatter.resolve import ACCEPT, INVESTOR_GENERIC, _distinctive, load_investor_aliases, prepare, score_investor_pair, score_pair

con = duckdb.connect(str(config.DB_PATH), read_only=True)
recs = {r["id"]: r for r in prepare(con.execute("SELECT * FROM clean.mention").df())}
al = load_investor_aliases()


def core(x):
    t = x["norm"].split(" ")
    while len(t) > 1 and t[-1] in INVESTOR_GENERIC:
        t.pop()
    y = dict(x, core=" ".join(t), sqcore=squash(" ".join(t)))
    y["dist"] = _distinctive(y["core"])
    if y["norm"] in al:
        y["norm"] = al[y["norm"]]
        y["sq"] = squash(y["norm"])
    return y


def run(name):
    tally, wrong, n, unsure, by = defaultdict(lambda: [0, 0, 0, 0]), [], 0, 0, defaultdict(lambda: [0, 0, 0, 0])
    for r in csv.DictReader((config.LABELS / name).open()):
        unsure += r["label"] == "?"
        a, b = recs.get(r["a"]), recs.get(r["b"])
        if r["label"] not in ("0", "1") or not a or not b:
            continue
        s = score_investor_pair(core(a), core(b))[0] if r["kind"] == "investor" else score_pair(a, b)[0]
        y, p = r["label"] == "1", s >= ACCEPT
        k = 0 if y and p else 1 if p else 2 if y else 3
        tally[(r["kind"], r["stratum"], int(r["stratum_size"]))][k] += 1
        by[r["kind"]][k] += 1
        n += 1
        if k in (1, 2):
            wrong.append(dict(n=int(r["n"]), error="wrong merge" if k == 1 else "missed match", a=a["name"], b=b["name"], score=round(s, 2)))
    W = [sum(size * t[i] / sum(t) for (_, _, size), t in tally.items()) for i in range(4)]
    R = [sum(t[i] for t in by.values()) for i in range(4)]
    return n, unsure, by, wrong, W, R


n, unsure, by, wrong, W, R = run("er_pairs.csv")
out = dict(pairs=n, unsure=unsure, precision=round(R[0] / (R[0] + R[1]), 4), recall=round(R[0] / (R[0] + R[2]), 4), weighted_precision=round(W[0] / (W[0] + W[1]), 4),
           weighted_recall=round(W[0] / (W[0] + W[2]), 4), by_kind={k: dict(tp=t[0], fp=t[1], fn=t[2], tn=t[3]) for k, t in by.items()}, labelled_by="Claude (AI)",
           note="Labels were made by an AI reading both records without seeing the score; no person has checked them. Pairs it could not settle are left out. "
                "The rules were corrected after an early look at this sample, so a second, fresh sample was drawn afterwards and is reported beside it.", errors=wrong)
n2, _, _, wrong2, _, R2 = run("er_pairs_2.csv")
out["fresh"] = dict(pairs=n2, precision=round(R2[0] / (R2[0] + R2[1]), 4), recall=round(R2[0] / (R2[0] + R2[2]), 4), errors=wrong2,
                    first_run=dict(precision=0.962, recall=0.8172, note="Measured the moment the sample was labelled, before any rule changed in response"))
(config.LABELS / "er_eval.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps({k: v for k, v in out.items() if k not in ("errors", "note", "fresh")}))
print("fresh", {k: v for k, v in out["fresh"].items() if k not in ("errors", "first_run")})
for w in wrong + wrong2:
    print(w)
