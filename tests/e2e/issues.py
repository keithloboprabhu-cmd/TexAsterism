"""Uses the Issues page in a real browser: past addresses, the records behind each number, the text, the printed page, old links.

    python3 tests/e2e/issues.py [--shots DIR]
"""
import argparse
import http.server
import json
import re
import sys
import threading
from functools import partial
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SIZES = ((1440, 900), (1360, 768), (1024, 768), (390, 844))
bad = []


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def check(ok, what):
    if not ok:
        bad.append(what)
        print("PROBLEM", what)


FAULTS = """() => { const m = document.querySelector('#main'), out = [], W = innerWidth, vis = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  if (document.documentElement.scrollWidth > W || m.scrollWidth > m.clientWidth + 1) out.push('scrolls sideways');
  for (const e of m.querySelectorAll('.issue *')) { if (!vis(e) || e.closest('.sheet, svg')) continue; const r = e.getBoundingClientRect(); if (r.width && (r.right > W + 1 || r.left < -1)) out.push('off the side: ' + e.className + ' ' + e.textContent.slice(0, 40));
    if ([...e.childNodes].some(n => n.nodeType === 3 && n.data.trim()) && parseFloat(getComputedStyle(e).fontSize) < 12) out.push('small text: ' + e.textContent.slice(0, 40)); }
  for (const li of m.querySelectorAll('.wk li')) { const k = [...li.children].filter(vis).map(e => e.getBoundingClientRect()).filter(r => r.width && r.height); for (let i = 0; i < k.length; i++) for (let j = i + 1; j < k.length; j++) if (Math.min(k[i].right, k[j].right) - Math.max(k[i].left, k[j].left) > 1 && Math.min(k[i].bottom, k[j].bottom) - Math.max(k[i].top, k[j].top) > 2 && !(W < 860)) out.push('overlap: ' + li.textContent.slice(0, 50)); }
  return [...new Set(out)].slice(0, 6); }"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots")
    shots = ap.parse_args().shots
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT / "site")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}/"
    index = json.loads((ROOT / "site/data/issues/index.json").read_text())
    rows = [dict(zip(index["cols"], r)) for r in index["rows"]]
    top, busy = rows[-1]["issue"], max(rows, key=lambda r: r["rounds"])
    with sync_playwright() as p:
        b = p.chromium.launch()

        def page(w=1440, h=900, theme="dark", **k):
            c = b.new_context(viewport={"width": w, "height": h}, is_mobile=w == 390, has_touch=w == 390, **k)
            c.add_init_script(f"try {{ localStorage.setItem('wc-theme', '{theme}') }} catch (e) {{}}")
            g = c.new_page()
            g.on("pageerror", lambda e: check(False, f"script error: {e}"))
            g.on("request", lambda r: check(r.url.startswith((base, "data:", "blob:")), f"outside request {r.url}"))
            return g

        def go(g, hash_):
            g.goto(base + "#/" + hash_)
            g.wait_for_selector(".issue h1")
            g.wait_for_timeout(250)

        for w, h in SIZES:
            for theme in ("dark", "light"):
                g = page(w, h, theme)
                for v in ("issues", f"issues/{busy['issue']}", "issues/all", "issues/2021-06-07"):
                    go(g, v)
                    for f in g.evaluate(FAULTS):
                        check(False, f"{v} {w} {theme}: {f}")
                    check(not re.search(r"undefined|NaN|null|\[object", g.locator(".issue").inner_text()), f"{v} {w}: a broken value in the text")
                    if shots:
                        Path(shots).mkdir(parents=True, exist_ok=True)
                        g.screenshot(path=f"{shots}/{v.replace('/', '-')}-{w}-{theme}.png")
                g.context.close()

        g = page()
        go(g, "issues")
        check(g.locator(".weeks [aria-current]").get_attribute("href") == f"#/issues/{top}", "Issues does not open on the newest issue")
        check(not g.evaluate("performance.getEntriesByType('resource').some(r => r.name.includes('core.json'))"), "Issues loads the whole record to show a week")
        check(g.locator("a[href*='tonight'].issue, .issue a[href*='tonight']").count() == 0 and "Cite" not in g.locator(".issue").inner_text(), "Issues links to a page that is gone")
        # each number opens exactly as many records as it says
        for v in ("issues", f"issues/{busy['issue']}"):
            go(g, v)
            for i in range(g.locator(".issue button.num").count()):
                t = g.locator(".issue button.num").nth(i)
                said, k = t.inner_text(), t.get_attribute("data-r")
                t.click()
                g.wait_for_selector("dialog[open]")
                check(f"rec={k}" in g.url, f"{said}: the address does not keep the open list")
                n = int(re.sub(r"\D", "", said)) if "$" not in said else None
                shown = g.locator("dialog[open]").inner_text()
                check(n is None or f"{n:,}" in shown or g.locator("dialog[open] li").count() == n, f"{v} {said}: the list does not hold {n}")
                g.keyboard.press("Escape")
                g.wait_for_selector("dialog[open]", state="detached")
        g.goto(base + f"#/issues/{busy['issue']}?rec=rounds")
        g.reload()
        g.wait_for_selector("dialog[open]")
        g.keyboard.press("Escape")
        # past issues: the arrows, the bars, a day inside a week, a week with no issue
        go(g, f"issues/{busy['issue']}")
        i = next(i for i, r in enumerate(rows) if r["issue"] == busy["issue"])
        g.locator("a.turn").first.click()
        g.wait_for_function(f"location.hash === '#/issues/{rows[i - 1]['issue']}'")
        g.wait_for_timeout(300)
        g.evaluate("document.activeElement.blur()")
        g.keyboard.press("ArrowRight")
        g.wait_for_function(f"location.hash === '#/issues/{busy['issue']}'")
        go(g, "issues/2026-07-01")
        check("June 29 to July 5, 2026" in g.locator("h1").inner_text(), "a day does not lead to the issue of its week")
        go(g, "issues/2021-06-07")
        g.locator("a", has_text="Rounds of that week").click()
        g.wait_for_selector(".tally")
        check("a.date=2021-05-31..2021-06-06" in g.url and "a.subject=rounds" in g.url, "a week with no issue does not lead to its rounds")
        # old addresses
        g.goto(base + "#/issues?m=austin")
        g.wait_for_function("location.hash.startsWith('#/pulse')", timeout=5000)
        check("m=austin" in g.url, "an old filtered link lost its filter")
        # the text
        c = page(permissions=["clipboard-read", "clipboard-write"])
        go(c, f"issues/{busy['issue']}")
        c.locator("[data-copy]").click()
        c.wait_for_selector(".cited textarea")
        c.wait_for_function("document.querySelector('.cited [role=status]').textContent")
        got = c.evaluate("navigator.clipboard.readText()")
        names = c.locator(".ibody section").first.locator("a.name").all_inner_texts()
        check(all(n in got for n in names) and f"#/issues/{busy['issue']}" in got, "the copied text leaves out a round or its address")
        # paper: light in the dark theme, more than one page, no controls
        c.emulate_media(media="print")
        check(c.evaluate("getComputedStyle(document.querySelector('h1')).color") == "rgb(0, 0, 0)", "the printed page is not black on white")
        check(c.locator(".acts").is_hidden() and c.locator(".sheet").is_hidden(), "the printed page shows controls")
        check(len(re.findall(rb"/Type\s*/Page\b", c.pdf(format="Letter"))) > 1, "the printed page is cut off after one sheet")
        # a record that changed after the issue was set: the issue keeps its sum and says the new one, on the line and at the end
        x = page(390, 844)

        def altered(route):
            d = json.loads((ROOT / f"site/data/issues/{busy['issue'][:4]}.json").read_text())
            i = next(i for i in d["issues"] if i["issue"] == busy["issue"])
            r = next(r for r in i["rounds"] if r["kind"] == "equity" and r["amount"])
            i["since"] = [{"what": "rounds", "how": ["amount"], "old": r, "new": {**r, "amount": 123e6}}]
            route.fulfill(json=d)
        x.route(f"**/data/issues/{busy['issue'][:4]}.json", altered)
        go(x, f"issues/{busy['issue']}")
        check("→ $123M" in x.locator(".wk .now").inner_text(), "a changed round is not marked on its own line")
        check("Changed since" in x.locator(".issue").inner_text() and "$123M" in x.locator(".wk.fix").first.inner_text(), "the issue does not list what changed since it was set")
        for f in x.evaluate(FAULTS):
            check(False, f"a changed issue: {f}")
        if shots:
            x.locator(".now").scroll_into_view_if_needed()
            x.screenshot(path=f"{shots}/changed-390.png")
        x.unroute("**/*")
        # first load
        s = page()
        s.goto(base + "#/issues")
        s.wait_for_selector(".issue h1")
        ms = s.evaluate("performance.now()")
        check(ms < 1000, f"the first view took {ms:.0f} ms")
        print(json.dumps({"issues_first_view_ms": round(ms)}))
        b.close()
    print(len(bad), "problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
