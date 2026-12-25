"""Score the industry classifier on 100 startups labelled by an AI that read each description before seeing the tag."""
import csv
import json

import duckdb

from wildcatter import config

con = duckdb.connect(str(config.DB_PATH), read_only=True)
tags = dict(con.execute("SELECT company_id, industries FROM analytics.company").fetchall())
n = main = ok = none = 0
wrong = []
for r in csv.DictReader((config.LABELS / "classifier_sample.csv").open()):
    t = tags.get(r["company_id"])
    if not t:
        continue
    n += 1
    good = [r["main"], *filter(None, r["also_right"].split("|"))]
    main += t[0] == r["main"]
    ok += t[0] in good
    none += t[0] == "other" and "other" not in good
    if t[0] not in good:
        wrong.append(dict(name=r["name"], shown=t[0], expected=good))
out = dict(n=n, main_tag_exact=round(main / n, 3), main_tag_reasonable=round(ok / n, 3), left_unclassified=none, labelled_by="Claude (AI)", errors=wrong)
(config.LABELS / "classifier_eval.json").write_text(json.dumps(out, indent=1) + "\n")
print({k: v for k, v in out.items() if k != "errors"})
for w in wrong:
    print(w["name"], w["shown"], w["expected"])
