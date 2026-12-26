"""Command line entry point: `python -m wildcatter <stage>`.

Stages (run in this order by `all`):
  geo       rebuild Texas geography extracts from Census files
  fetch     download bulk sources into data/raw and refresh data/extracts (network)
  sites     re-run every investor / program page parser (network)
  load      extracts + curated CSVs -> clean layer
  resolve   entity resolution
  build     analytics layer (definitions, labels, reconciliation)
  export    write site/data
`build-db` = load + resolve + build + export (no network; what CI runs).
"""
from __future__ import annotations

import json
import sys

from . import build as build_mod
from . import db, export as export_mod, geo, resolve
from .sources import curated, sbir


def load(con):
    out = {"sbir": sbir.load(con)}
    try:
        from .sources import formd
        if formd.EXTRACT.exists():
            out["formd"] = formd.load(con)
    except ImportError:
        pass
    from .sources import adv
    if adv.EXTRACT.exists():
        out["adv"] = adv.load(con)
    out["curated"] = curated.load(con)
    if adv.EXTRACT.exists():
        out["adv_elsewhere"] = adv.load_elsewhere(con)
    return out


def main(argv=None) -> int:
    argv = argv or sys.argv[1:]
    stage = argv[0] if argv else "build-db"
    if stage == "geo":
        geo.build()
        return 0
    if stage == "fetch":
        when = sbir.download()
        print("sbir", len(sbir.build_extract(when)))
        from .sources import formd
        formd.download()
        print("formd", len(formd.build_extract()))
        from .sources import adv
        adv.download()
        print("adv", len(adv.build_extract()))
        return 0
    if stage == "sites":
        from .sources import sites
        return sites.main(["--all"])
    con = db.connect()
    steps = {"load": [load], "resolve": [lambda c: {k: resolve.run(c, k) for k in ("company", "investor")}],
             "build": [build_mod.build], "export": [export_mod.export]}
    order = ["load", "resolve", "build", "export"]
    todo = order if stage in ("build-db", "all") else [stage]
    for s in todo:
        for fn in steps[s]:
            print(s, json.dumps(fn(con), default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
