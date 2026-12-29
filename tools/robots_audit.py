"""Test every source page in data/curated against its site's robots.txt, as the site states it today.

    PYTHONPATH=pipeline python3 tools/robots_audit.py [folder ...]     # writes ops/research/robots_audit.csv

One request per site. Rules are read the way RFC 9309 says: the longest matching rule wins, `*` and `$` work,
and on a tie Allow wins. A robots.txt we are refused (401 or 403) means stay out.
"""
import collections, concurrent.futures as cf, csv, glob, os, re, sys
from urllib.parse import urlsplit
import requests
from wildcatter import config
from wildcatter.fetch import Fetcher

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def groups(text):
    out, agents, rules = [], [], []
    for line in text.splitlines():
        k, _, v = line.split("#", 1)[0].partition(":")
        k, v = k.strip().lower(), v.strip()
        if k == "user-agent":
            if rules:
                out.append((agents, rules)); agents, rules = [], []
            agents.append(v.lower())
        elif k in ("allow", "disallow") and agents:
            rules.append((k == "allow", v))
    if agents:
        out.append((agents, rules))
    return out


def rule_for(text, path, agent="wildcatter"):
    """The rule that decides `path`: (allowed, rule text). No matching rule means allowed."""
    gs = groups(text)
    mine = [r for a, rs in gs for r in rs if any(x != "*" and x and x in agent for x in a)] or [r for a, rs in gs for r in rs if "*" in a]
    best = (True, "")
    for ok, pat in mine:
        if not pat:
            continue
        rx = "".join(".*" if c == "*" else re.escape(c) for c in pat.rstrip("$")) + ("$" if pat.endswith("$") else "")
        if re.match(rx, path) and (len(pat) > len(best[1]) or (len(pat) == len(best[1]) and ok)):
            best = (ok, pat)
    return best


def main(folders):
    use = collections.defaultdict(collections.Counter)
    for base in folders:
        for p in glob.glob(os.path.join(base, "data/curated/**/*.csv"), recursive=True):
            for r in csv.DictReader(open(p, encoding="utf-8", newline="")):
                for k, v in r.items():
                    if k and "url" in k and k not in ("company_url", "investor_url") and v and v.startswith("http"):
                        use[v][os.path.relpath(p, os.path.join(base, "data/curated"))] += 1
    sites = sorted({f"{urlsplit(u).scheme}://{urlsplit(u).netloc}" for u in use})
    ua = Fetcher().ua

    def robots(site):
        for _ in range(2):
            try:
                r = requests.get(site + "/robots.txt", timeout=15, headers={"User-Agent": ua})
                return r.status_code, r.text if r.status_code == 200 and "<html" not in r.text[:300].lower() else ""
            except requests.RequestException as e:
                err = type(e).__name__
        return err, ""
    with cf.ThreadPoolExecutor(24) as ex:
        got = dict(zip(sites, ex.map(robots, sites)))
    rows, n = [], collections.Counter()
    for u, files in sorted(use.items()):
        s = urlsplit(u); status, text = got[f"{s.scheme}://{s.netloc}"]
        ok, rule = rule_for(text, (s.path or "/") + ("?" + s.query if s.query else ""))
        verdict = "refused robots.txt" if status in (401, 403) else "no answer" if isinstance(status, str) else "disallowed" if not ok else "allowed"
        n[verdict] += 1
        if verdict != "allowed":
            rows.append({"verdict": verdict, "url": u, "rule": rule or status, "rows": sum(files.values()), "files": "|".join(files)})
    rows.sort(key=lambda r: (r["verdict"], r["url"]))
    with open(os.path.join(ROOT, "ops/research/robots_audit.csv"), "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, ["verdict", "url", "rule", "rows", "files"], lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(len(use), "pages on", len(sites), "sites:", dict(n))
    by = collections.defaultdict(lambda: [0, 0, set()])
    for r in rows:
        b = by[(r["verdict"], urlsplit(r["url"]).netloc, str(r["rule"]))]; b[0] += 1; b[1] += r["rows"]; b[2] |= set(r["files"].split("|"))
    for (v, host, rule), (pages, nrows, files) in sorted(by.items()):
        print(f"{v:20} {host:38} rule {rule[:34]:34} pages {pages:4} rows {nrows:5}  {', '.join(sorted(files))[:90]}")


if __name__ == "__main__":
    main(sys.argv[1:] or [ROOT])
