"""Command line entry point: `python -m wildcatter <stage>`.

Stages (run in this order by `all`):
  geo       rebuild Texas geography extracts from Census files
  fetch     download bulk sources into data/raw and refresh data/extracts (network)
  sites     re-run every investor / program page parser (network)
  load      extracts + curated CSVs -> clean layer
  resolve   entity resolution
  build     analytics layer (definitions, labels, reconciliation)
  export    write site/data
  insights  gated statements for the site (site/data/insights.json) and the rejected log (ops/insights)
  places    street-level business addresses from filings and websites (network; run after fetch)
  hq        read where companies say they are based from their own sites (network, resumable; run after build-db)
  sky       the front door's small file, site/data/sky.json (from core.json, no database)
  issues    the weekly issues that were set, each with what has changed on the record since (site/data/issues)
  issue     set this week's issue from the present build and freeze it in data/issues (see issues.py; not part of build-db)
  insights-shuffle  rerun the insight engine on shuffled labels and write ops/insights/shuffle.md (slow; not part of build-db)
`build-db` = load + resolve + build + export + insights + sky + issues + coverage (no network; what CI runs).
"""
from __future__ import annotations

import json
import sys

from . import build as build_mod
from . import coverage, db, export as export_mod, geo, hq_web, insights, issues, resolve, sky
from .fetch import utc_today
from .sources import curated, sbir


def load(con):
    from .sources import federal_recent, formd
    out = {}
    for name, mod in (("sbir", sbir), ("formd", formd), ("federal_recent", federal_recent)):
        if mod.EXTRACT.exists():
            out[name] = mod.load(con)
    out["curated"] = curated.load(con)
    if hq_web.OUT.exists():
        out["company_site"] = hq_web.load(con)
    return out


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    stage = argv[0] if argv else "build-db"
    if stage == "geo":
        geo.build()
        return 0
    if stage == "fetch":
        want = set(argv[1:]) or {"sbir", "formd", "formd_recent", "federal_recent", "adv"}
        failed = 0
        for name in sorted(want):
            try:
                if name == "sbir":
                    print("sbir", len(sbir.build_extract(sbir.download())))
                elif name == "formd":
                    from .sources import formd
                    formd.build_extract(utc_today())
                elif name == "formd_recent":        # after formd: only what the quarterly file does not hold yet
                    from .sources import formd_recent
                    formd_recent.refresh(utc_today())
                elif name == "adv":
                    from .sources import adv
                    print("adv", len(adv.build_extract(utc_today())))
                elif name == "federal_recent":
                    from .sources import federal_recent
                    print("federal_recent", len(federal_recent.build_extract(utc_today())))
            except Exception as e:  # a source that is down must not block the others
                failed += 1
                print(f"{name}: FAILED {type(e).__name__}: {e}")
        return 1 if failed else 0
    if stage == "places":
        from . import places, places_web
        places.build()
        places_web.build()
        places.build_curated()
        return 0
    if stage == "hq":
        from . import hq_crawl
        hq_crawl.crawl()
        hq_web.build()
        return 0
    if stage == "news":
        from . import news_queue
        return news_queue.run()
    if stage == "sites":
        from .sources import sites
        return sites.main(argv[1:] or ["--all"])
    if stage == "insights-shuffle":
        print(json.dumps(insights.write_shuffle(db.connect(read_only=True), int(argv[1]) if len(argv) > 1 else 20)))
        return 0
    if stage == "issue":
        print("issue", json.dumps(issues.command(db.connect(read_only=True), argv[1:])))
        return 0
    con = db.connect()
    steps = {"load": [load], "resolve": [lambda c: {k: resolve.run(c, k) for k in ("company", "investor")}],
             "build": [build_mod.build], "export": [export_mod.export], "insights": [insights.run], "sky": [sky.run], 
             "issues": [issues.run], "coverage": [coverage.run]}
    order = ["load", "resolve", "build", "export", "insights", "sky", "issues", "coverage"]
    todo = order if stage in ("build-db", "all") else [stage]
    for s in todo:
        for fn in steps[s]:
            print(s, json.dumps(fn(con), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
