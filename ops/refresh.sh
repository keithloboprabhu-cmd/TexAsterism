#!/usr/bin/env bash
# The weekly rebuild, after new data was collected (`fetch`, `sites`, `news`). No network.
# Exit 0: every check passed and the working copy may replace what is in git. Anything else: it may not.
#   bash ops/refresh.sh [LOGDIR]
set -uo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=pipeline
L=${1:-$(mktemp -d)}; mkdir -p "$L"
say() { echo "== $*"; }

say "build"
git show HEAD:site/data/core.json > "$L/before.json" || exit 1
python3 -m wildcatter build-db > "$L/build.log" 2>&1 || { tail -n 15 "$L/build.log"; exit 1; }

say "follow records whose id changed"
sum() { cat data/moved_ids.csv data/curated/descriptions.csv data/curated/industries_read.csv data/curated/hq_checked.csv | cksum; }
A=$(sum)
python3 tools/old_links.py "$L/before.json" && python3 tools/follow_ids.py || exit 1
if [ "$A" != "$(sum)" ]; then
  python3 -m wildcatter build-db > "$L/build.log" 2>&1 || { tail -n 15 "$L/build.log"; exit 1; }
fi
grep -E "no company for" "$L/build.log"

say "the week's issue"
python3 -m wildcatter issue > "$L/issue.log" 2>&1 || { tail -n 15 "$L/issue.log"; exit 1; }
cut -c1-160 "$L/issue.log"

say "joins for a person to read"
python3 tools/joins.py --out data/queue/joins.csv | tail -n 1

say "checks"
python3 tools/validate_curated.py > "$L/curated.log" 2>&1 & P1=$!
python3 -m pytest -q pipeline/tests > "$L/pytest.log" 2>&1 & P2=$!
python3 ops/truth/recount.py --no-browser > "$L/recount.log" 2>&1 & P3=$!
bad=0
wait $P1 || { bad=1; say "FAILED curated"; tail -n 8 "$L/curated.log"; }
wait $P2 || { bad=1; say "FAILED pytest"; grep -E "^(FAILED|ERROR)|passed|failed" "$L/pytest.log" | cut -c1-300; }
wait $P3 || { bad=1; say "FAILED recount"; tail -n 8 "$L/recount.log"; }
grep MISMATCH "$L/recount.log" | cut -c1-300 && { bad=1; say "FAILED recount: a shown number does not add up"; }
node --test $(git ls-files tests | grep 'mjs$') > "$L/node.log" 2>&1 || { bad=1; say "FAILED node"; grep -E "^not ok|^# (pass|fail)" "$L/node.log" | cut -c1-300; }
if [ -z "${SKIP_BROWSER:-}" ]; then
  python3 tests/e2e/browse.py > "$L/browse.log" 2>&1 || { bad=1; say "FAILED browser"; tail -n 12 "$L/browse.log" | cut -c1-300; }
fi

say "totals"
python3 tools/refresh_gate.py || { bad=1; say "FAILED totals: a person should look"; }
[ $bad = 0 ] && say "all checks passed" || say "not released"
exit $bad
