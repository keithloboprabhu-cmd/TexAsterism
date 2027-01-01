"""Open the built site in Chromium: every view, desktop and phone, plus the main interactions.

    python tests/e2e/browse.py [--shots DIR] [--only desk|phone|light|layout|issues|years|use|none]

--only runs one part, so that parts can run side by side. "use" (or "none") is the interactions alone.

Fails on any page error, console error, failed same-origin request, sideways overflow or broken check.
"""
import argparse
import http.server
import json
import re
import sys
import threading
import time
from functools import partial
from pathlib import Path

from playwright.sync_api import Error, Page, sync_playwright

import issue_checks
import moment_checks


def _goto(page, url, _open=Page.goto, **kw):
    """Open an address. The site tidies its address while it loads; on a slow machine Playwright calls that an interruption.
    Being on the way to the very address that was asked for is no fault; anywhere else still is."""
    try:
        return _open(page, url, **kw)
    except Error as e:
        if f'"{url}" is interrupted by another navigation to "{url}"' not in str(e):
            raise
        page.wait_for_load_state("load")


Page.goto = _goto

SITE = Path(__file__).resolve().parents[2] / "site"
ap = argparse.ArgumentParser()
ap.add_argument("--shots")
ap.add_argument("--only", help="desk, phone, light, layout, issues, years, use or none")
a = ap.parse_args()
OUT = Path(a.shots) if a.shots else None
if OUT:
    OUT.mkdir(parents=True, exist_ok=True)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_GET(self):
        if self.path == "/__framed":          # the way hosted previews and embeds show the site: no storage, no origin
            b = b'<!doctype html><iframe sandbox="allow-scripts" src="/index.html" style="width:1300px;height:800px"></iframe>'
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b)
            return
        super().do_GET()

    def log_message(self, *_):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(SITE)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_port}/"
core = json.loads((SITE / "data" / "core.json").read_text())
cols = core["companies"]["cols"]
big = max(core["companies"]["rows"], key=lambda r: r[cols.index("equity")] if r[cols.index("label")] == 0 else 0)
icols = core["investors"]["cols"]
top_inv = max(core["investors"]["rows"], key=lambda r: r[icols.index("n_tx")])
ins = json.loads((SITE / "data" / "insights.json").read_text())
cap = next(r for r in core["investors"]["rows"] if r[icols.index("id")] == "liveoak-ventures") if any(r[icols.index("id")] == "liveoak-ventures" for r in core["investors"]["rows"]) else top_inv
ASK = "explore?ask=Houston+energy+startups+that+raised+over+%245M+since+2024+and+are+profitable"
NEW = ["explore", "issues", "issues/all", "explore?year=2019", "explore?a.metro=austin&year=2016-q2&lens=table", "insights", "insights?m=houston&i=energy-climate", f"insights/{ins['insights'][0]['id']}", f"explore?finding={ins['insights'][0]['id']}", ASK, "explore?a.metro=houston&lens=map", "explore?a.metro=houston&lens=table", "explore?ask=Austin+Series+A+rounds+since+2023&lens=sizes", f"explore?at={big[0]}", f"investor/{top_inv[0]}", "compare/liveoak-ventures,silverton-partners", "funds", "funds?period=2021&turn=first", "programs", "programs?years=5", "watch", f"watch?s={big[0]}&i=liveoak-ventures|{top_inv[0]}&since=2026-01-15", "path", "path/investor:liveoak-ventures,investor:8vc", "match", "match?ask=Austin+software+startup+raising+a+%2410M+Series+A", "tonight/no.such.finding"]
VIEWS = [*NEW, "map", "flow", "investors", "network", "industries", "metros", "pulse", f"startup/{big[0]}"]
READY = "document.body.classList.contains('ready') && document.querySelector('#main').children.length > 0"
problems, notes = [], {}


def check(ok, msg):
    if not ok:
        problems.append(msg)
        print("  FAIL", msg)


def watch(page, tag):
    page.on("pageerror", lambda e: check(False, f"{tag}: page error {str(e)[:300]}"))
    page.on("console", lambda m: check(False, f"{tag}: console {m.text[:300]}") if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: check(False, f"{tag}: asked an outside server, {r.url[:120]}") if r.url.startswith("http") and not r.url.startswith(BASE) else None)
    page.on("response", lambda r: check(False, f"{tag}: HTTP {r.status} {r.url}") if r.url.startswith(BASE) and r.status >= 400 else None)


LIGHT = "try { localStorage.setItem('wc-theme', 'light'); } catch (e) {}"
SHOWN = "e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 1 && r.height > 1 && c.visibility !== 'hidden' && +c.opacity > 0; }"
TINY = "(() => { const shown = " + SHOWN + "; const bad = [...document.querySelectorAll('#main *, .top *')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !e.closest('.sr') && shown(e) && parseFloat(getComputedStyle(e).fontSize) < 12); return bad.slice(0, 3).map(e => e.className + ' ' + e.textContent.trim().slice(0, 30)).join('; '); })()"
CUT = "(() => { const shown = " + SHOWN + "; const bad = [...document.querySelectorAll('#main *')].filter(e => shown(e) && e.children.length === 0 && e.textContent.trim() && !e.closest('.sr') && e.tagName !== 'CANVAS' && getComputedStyle(e).overflow === 'hidden' && e.scrollWidth > e.clientWidth + 1); return bad.slice(0, 3).map(e => e.className + ' ' + e.textContent.trim().slice(0, 30)).join('; '); })()"

with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    for dev, size, theme in [x for x in (("desk", (1440, 900), "dark"), ("phone", (390, 844), "dark"), ("light", (1440, 900), "light")) if a.only in (None, x[0])]:
        ctx = b.new_context(viewport={"width": size[0], "height": size[1]}, color_scheme="light" if theme == "dark" else "dark", device_scale_factor=1, has_touch=dev == "phone", is_mobile=dev == "phone")
        if theme == "light":
            ctx.add_init_script(LIGHT)
        page = ctx.new_page()
        where = {"v": ""}
        watch(page, dev)
        for v in VIEWS if dev != "light" else [*NEW, "map", "flow", "industries", "metros", f"startup/{big[0]}"]:
            t = time.time()
            page.goto(BASE + "#/" + v)
            page.wait_for_selector("body.ready", timeout=30000)
            page.wait_for_function(READY, timeout=30000)
            if v == "explore" and f"{dev}_first_view_s" not in notes:
                notes[f"{dev}_first_view_s"] = round(time.time() - t, 2)
            if v == "map":
                page.wait_for_selector(".mapwrap[data-ready]", timeout=40000)
                # Software rendering can be slow on a cold start, so wait for points to be on the canvas, then insist on it.
                for k in range(12):
                    page.wait_for_timeout(1000)
                    n = page.evaluate("window.__wcmap && window.__wcmap.loaded() ? window.__wcmap.queryRenderedFeatures({layers: ['co', 'cz']}).length : 0")
                    if n > 50:
                        break
                notes[f"{dev}_map_points_drawn"], notes[f"{dev}_map_drawn_after_s"] = n, k + 1
                check(n > 50, f"{dev} map: only {n} startup points drawn after 12 seconds")
            page.wait_for_timeout(700)
            over = page.evaluate("document.querySelector('#main').scrollWidth - document.querySelector('#main').clientWidth")
            check(over <= 1, f"{dev} {v}: main scrolls sideways by {over}px")
            lum = page.evaluate("(() => { const m = getComputedStyle(document.body).backgroundColor.match(/\\d+/g).map(Number); return (m[0] + m[1] + m[2]) / 3; })()")
            check((lum > 128) == (theme == "light"), f"{dev} {v}: the page is {'light' if lum > 128 else 'dark'}; it must be dark unless light was chosen here")
            empty = page.evaluate("document.querySelector('#main').innerText.trim().length")
            check(empty > 60, f"{dev} {v}: almost no text")
            bad = page.evaluate(r"(document.querySelector('#main').innerText.match(/\b(undefined|NaN|null|Infinity)\b/) || [])[0]")
            check(not bad, f"{dev} {v}: shows '{bad}'")
            tiny = page.evaluate(TINY)
            check(not tiny, f"{dev} {v}: text under 12px: {tiny}")
            cut = page.evaluate(CUT) if v in NEW else None
            check(not cut, f"{dev} {v}: cut off: {cut}")
            if OUT:
                n = f"{dev}-{re.sub('[^a-z0-9]+', '_', v)[:44]}"
                page.screenshot(path=str(OUT / f"{n}.jpg"), type="jpeg", quality=62)
                h = page.evaluate("document.querySelector('#main').scrollHeight")
                if h > size[1] * 1.3:      # second and third screens
                    for k in (1, 2):
                        page.evaluate(f"document.querySelector('#main').scrollTop = {k} * (document.querySelector('#main').clientHeight - 40)")
                        page.wait_for_timeout(350)
                        page.screenshot(path=str(OUT / f"{n}-{k + 1}.jpg"), type="jpeg", quality=62)
        ctx.close()
    # ---- the front door at every width, in both themes ---------------------------------------------
    for wide in (1440, 1360, 1024, 390) if a.only in (None, "layout") else ():
        for theme in ("dark", "light"):
            ctx = b.new_context(viewport={"width": wide, "height": 844 if wide == 390 else 768}, color_scheme="dark", reduced_motion="reduce", is_mobile=wide == 390, has_touch=wide == 390)
            if theme == "light":
                ctx.add_init_script(LIGHT)
            page = ctx.new_page()
            watch(page, f"{wide} {theme}")
            for v in NEW:
                page.goto(BASE + "#/" + v)
                page.wait_for_function(READY, timeout=30000)
                page.wait_for_timeout(250)
                over = page.evaluate("Math.max(document.querySelector('#main').scrollWidth - document.querySelector('#main').clientWidth, document.documentElement.scrollWidth - innerWidth)")
                check(over <= 1, f"{wide} {theme} {v}: scrolls sideways by {over}px")
                if wide == 390:
                    small = page.evaluate("[...document.querySelectorAll('.dest a, .part, .btn, .lenses button, .icon-btn, .ask')].filter(e => e.offsetParent && (e.getBoundingClientRect().height < 41.9 || (e.getBoundingClientRect().width < 44 && !e.closest('ol')))).map(e => e.className + e.textContent.trim().slice(0, 20)).slice(0, 4).join('; ')")
                    check(not small, f"phone {v}: small targets: {small}")
            ctx.close()
    # ---- the weekly issues, and the record at a moment ---------------------------------------------
    for part, checks in (("issues", issue_checks), ("years", moment_checks)):
        if a.only in (None, part):
            checks.run(b, BASE, check, notes, OUT)
    if a.only not in (None, "none", "use"):
        b.close()
        print(json.dumps(notes))
        print(f"{len(problems)} problem(s)")
        sys.exit(1 if problems else 0)
    # ---- the front page: Explore, with nothing else on it ------------------------------------------
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark", accept_downloads=True)
    page = ctx.new_page()
    watch(page, "use")
    plain = lambda t: " ".join(t.replace("\u00a0", " ").split())
    moved = json.loads((SITE / "data" / "moved.json").read_text())      # a link to a record that was joined to another
    for kind in ("startup", "investor"):
        was, now = next(iter(moved[kind].items()))
        page.goto(f"{BASE}#/{kind}/{was}")
        page.wait_for_function("h => location.hash === h", arg=f"#/{kind}/{now}")
        page.wait_for_selector("h1")
    page.goto(BASE)
    page.wait_for_function(READY, timeout=40000)
    c = ins["counts"]
    check(page.url.split("#")[0] == BASE and page.locator(".explore .part").count() == 7, "the site does not open on Explore with its filters")
    check([t.strip() for t in page.locator(".part").all_inner_texts()] == ["Startups", "Metro", "Industry", "Equity raised", "Date", "Investor", "More"], "the filters are not the ones asked for")
    check(page.is_hidden(".result") and len(page.inner_text(".explore .bar").split()) < 20, "the front page opens with a line of text")
    check([t.strip() for t in page.locator(".dest a").all_inner_texts()] == ["Explore", "Investors", "Insights", "This week"], "the main menu is not Explore, Investors, Insights, This week")
    # a filter pressed while the records are still loading opens once they are here
    early = b.new_page(viewport={"width": 1280, "height": 800})
    held = []                              # the records are kept back until the filter has been pressed
    early.route("**/data/core.json", lambda r: held.append(r))
    early.goto(BASE)
    early.click('.dawn .part[data-k="metros"]')
    for r in held:
        r.continue_()
    early.unroute("**/data/core.json")
    early.wait_for_selector('.editor[open] input[value="houston"]', timeout=15000)
    early.close()
    # ---- findings ------------------------------------------------------------------------------------
    page.goto(BASE + "#/insights")
    page.wait_for_selector(".findings li[data-id]")
    check(page.locator(".findings li[data-id]").count() == len(ins["insights"]) == c["shipped"], "the findings listed are not the ones in the data")
    for x in ins["insights"]:
        t = plain(page.evaluate("id => document.querySelector(`[data-id=\"${id}\"]`).textContent", x["id"]))
        check(plain(x["headline"]) in t and len(x["headline"]) <= 90, f"{x['id']}: the headline is not the one in the data")
        check(all(plain(p_) in t for p_ in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", x["finding"])), f"{x['id']}: part of the finding is missing")
        check(all(plain(ins["alternatives"][k]) in t for k in x["alternatives"]), f"{x['id']}: a doubt is missing from its evidence")
        about = {r[1] for k in ("a", "b") for r in ((x["sides"].get(k) or {}).get("rows") or [])} & set(x["records"]["companies"])
        check(len(about) < 2 or page.locator(f'[data-id="{x["id"]}"] a[href*="finding="]').count() == 1, f"{x['id']}: no way to its startups in the sky")
    check(f"{c['comparisons_tried']:,} comparisons tested, {c['comparisons_shipped']:,} held up. {c['single_facts_shipped']:,} single facts" in plain(page.inner_text(".findings header")), "the findings do not say how many were tried")
    page.click('.findings header [data-side="rej"]')
    page.wait_for_selector(".records[open] li")
    check(f"{c['rejected']:,}" in page.get_attribute(".records input", "placeholder") and "rec=rej" in page.url and page.locator(".records .rgroup").count() >= 2, "the stopped questions are not listed by the test that stopped them")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    X0 = ins["insights"][0]
    side = X0["sides"]["a"]
    page.click(f'[data-id="{X0["id"]}"] summary')
    page.click(f'[data-id="{X0["id"]}"] p [data-side="a"]')
    page.wait_for_selector(".records[open] li")
    check(f"{side['n']:,}" in page.get_attribute(".records input", "placeholder"), "a finding opens a different number of records than it says")
    flagged = [r for r in side["rows"] if r[3] == 1]
    if flagged:
        check(page.locator(".records .rgroup").count() == 2 and int(re.sub(r"\D", "", page.inner_text(".records .rgroup em >> nth=0"))) == len(flagged), "a list behind 'n of m' does not mark and count the n")
    url = page.url
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    page.goto(BASE + "#/watch")
    page.goto(url)
    page.wait_for_function("document.querySelector('.records[open] li') && location.hash.includes('rec=')")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    check("#/insights" in page.url, "closing a list opened by its link leaves the page")
    # an old link to one finding opens that finding; one that no longer holds says so
    page.goto(BASE + f"#/tonight/{ins['insights'][-1]['id']}?count=1")
    page.wait_for_function("id => location.hash === '#/insights/' + id && document.querySelector(`[data-id=\"${id}\"] details`)?.open", arg=ins["insights"][-1]["id"])
    page.goto(BASE + "#/tonight/no.such.finding")
    page.wait_for_selector(".findings [data-gone]:not([hidden])")
    check("no longer holds" in page.inner_text(".findings [data-gone]"), "an unknown finding address does not say the finding is gone")
    page.goto(BASE + f"#/explore?finding={X0['id']}")
    page.wait_for_selector(".claim a")
    check(plain(X0["headline"]) in plain(page.inner_text(".claim")), "a finding in the sky does not say which it is")
    few = b.new_context(viewport={"width": 1280, "height": 800}).new_page()         # a week with none
    watch(few, "no findings")
    few.route("**/data/insights.json", lambda r: r.fulfill(json={**ins, "insights": [], "counts": {**c, "shipped": 0}}))
    few.goto(BASE + "#/insights")
    few.wait_for_selector(".findings .gone:not([data-gone])")
    few.context.close()
    # the page above the findings: its numbers counted here on their own, then for one metro and industry
    def year_of(metro=None, ind=None):
        cs, rs, end = core["companies"], core["rounds"], core["meta"]["formd_through"]
        ci, ri = {k: n for n, k in enumerate(cs["cols"])}, {k: n for n, k in enumerate(rs["cols"])}
        mk, ik = [m["key"] for m in core["metros"]], [i["key"] for i in core["industries"]]
        ok = lambda co: co[ci["label"]] < 2 and (not metro or co[ci["metro"]] >= 0 and mk[co[ci["metro"]]] == metro) and (not ind or ik.index(ind) in co[ci["inds"]])
        day = lambda y: f"{int(end[:4]) - y}{end[4:]}"
        eq = [r for r in rs["rows"] if r[ri["kind"]] == "equity" and r[ri["amount"]] and r[ri["date"]] and ok(cs["rows"][r[ri["c"]]])]
        return [sum(1 for r in eq if day(y + 1) < r[ri["date"]] <= day(y)) for y in (0, 1)]
    for q, want_ in (("", year_of()), ("?m=houston&i=energy-climate", year_of("houston", "energy-climate"))):
        page.goto(BASE + "#/explore")
        page.goto(BASE + "#/insights" + q)
        page.wait_for_selector(".insights .lead [data-rec=now]")
        got = [int(re.sub(r"\D", "", page.inner_text(f".lead [data-rec={k}]"))) for k in ("now", "was")]
        check(got == want_, f"insights{q}: the rounds of the two years are {got}, counted here {want_}")
    page.click(".insights [data-rec='l-quietmoney']")
    page.wait_for_selector(".records[open] li")
    check(page.locator(".records li a[href^='#/startup/']").count() == int(re.sub(r"\D", "", page.text_content(".insights [data-rec='l-quietmoney']"))), "a list on Insights opens a different number of startups than it says")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    page.select_option(".scope [data-w=metro]", "austin")
    page.wait_for_function("location.hash === '#/insights?m=austin&i=energy-climate' && document.activeElement.dataset.w === 'metro'")
    page.go_back()
    page.wait_for_function("document.querySelector('.scope [data-w=metro]').value === 'houston'")
    page.goto(BASE + "#/story/outside-money")
    page.wait_for_function("location.hash === '#/insights'")
    page.click(".seg [data-cut=metros]")
    check("Austin" in page.inner_text(".moves"), "the year's rounds do not break down by metro")
    check(page.locator("[data-cite], .cite").count() == 0, "a Cite button is left")
    # ---- Explore: one request, three arrangements -----------------------------------------------------
    YEAR = core["meta"]["as_of"][:4]
    want = sum(1 for r in core["companies"]["rows"] if r[cols.index("label")] < 2)
    n_of = lambda sel: int(page.inner_text(sel).split()[0].replace(",", ""))
    page.goto(BASE + "#/explore")
    page.wait_for_selector(".explore .part")
    page.keyboard.press("/")
    page.fill(".command input", "Houston energy startups that raised over $5M since 2024 and are profitable")
    page.wait_for_function("document.querySelector('.command li')?.textContent.startsWith('Ask: ')")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelectorAll('.request .left').length === 5 && !document.querySelector('.wait')", timeout=15000)
    check("profitable" in page.inner_text(".notes b"), "the part of a request that was not read is not named")
    left = [int(re.sub(r"\D", "", t)) for t in page.evaluate("[...document.querySelectorAll('.request .left')].map(e => e.textContent)")]
    check(left == sorted(left, reverse=True) and left[0] == want, f"the counts under the parts do not narrow: {left}")
    n = n_of('[data-open="rows"]')
    check(n == left[-1], "the answer is not the count under the last part")
    page.keyboard.press("3")
    page.wait_for_selector(".explore .table tbody tr")
    check(page.locator(".explore .table tbody tr").count() == n and n_of('[data-open="rows"]') == n, "the table holds a different set from the sky")
    page.click(".rowlink >> nth=0")
    page.wait_for_selector(".card h2")
    who = page.inner_text(".card h2")
    page.keyboard.press("2")
    page.wait_for_timeout(900)
    check(page.inner_text(".card h2") == who and n_of('[data-open="rows"]') == n, "the selection is lost between the table and the map")
    page.go_back()
    page.wait_for_selector(".explore .table tbody tr")
    with page.expect_download() as d:
        page.click("[data-csv]")
    check(len(Path(d.value.path()).read_text().splitlines()) == n + 1, "the CSV holds a different number of rows")
    page.goto(BASE + "#/explore?a.metro=houston")
    page.wait_for_selector(".set .part")
    page.click('.part[data-k="inds"]')
    page.check('.editor input[value="energy-climate"]')
    page.wait_for_timeout(300)
    check("a.industry=energy-climate" in page.url, "adding a part does not change the address")
    page.keyboard.press("Escape")
    check(page.locator(".editor[open]").count() == 0, "Escape does not close the editor")
    page.click('.set [data-without="metros"]')
    page.wait_for_function("!location.hash.includes('a.metro=') && location.hash.includes('a.industry=')")
    page.click("[data-clear]")
    page.wait_for_function("location.hash === '#/explore' && !document.querySelector('.set')")
    page.click('.part[data-k="add"]')
    page.click('[data-add="stages"]')
    page.check('.editor input[value="seed"]')
    page.wait_for_function("location.hash.includes('a.stage=seed')")
    page.keyboard.press("Escape")
    page.goto(BASE + "#/explore?a.metro=lubbock&a.industry=fintech")
    page.wait_for_selector(".nothing:not([hidden])")
    check("Fintech" in page.inner_text(".nothing"), "an empty answer does not name the part that emptied it")
    page.goto(BASE + "#/explore?a.industry=space&a.metro=austin")
    page.wait_for_timeout(900)
    check("Lines join the matches" in page.inner_text(".cap"), "the sky draws no figure for a small answer")
    page.goto(BASE + "#/explore?a.industry=ai-software")
    page.wait_for_timeout(900)
    check("Lines join" not in page.inner_text(".cap"), "the sky draws a figure through too many stars")
    page.goto(BASE + "#/explore")
    page.wait_for_selector(".stage-canvas")
    page.focus(".stage-canvas")
    page.keyboard.press("n")
    page.keyboard.press("ArrowLeft")
    check(page.is_visible(".stage-tip"), "the arrow keys do not reach a star")
    page.keyboard.press("Enter")
    page.wait_for_selector(".card h2")
    page.click('[data-lens="sky"]')
    page.click("[data-shut]")
    page.click("[data-play]")
    page.wait_for_timeout(1700)
    check(YEAR not in page.inner_text(".years output"), "Replay does not replay the sky")
    for was, now in (("coverage", "#/explore"), ("about", "#/explore"), ("data", "#/explore"), ("tonight", "#/explore"), ("tonight/all", "#/insights"), ("sky?m=houston&i=space", "a.metro=houston&a.industry=space"), ("startups?i=fintech&y=2022-2024", "lens=table"), (f"sky?pin={top_inv[0]}", "pin="), ("overview", "#/explore")):
        page.goto(BASE + "#/" + was)
        page.wait_for_function("w => location.hash.includes(w)", arg=now)
    # ---- the dossier ---------------------------------------------------------------------------------
    page.goto(BASE + f"#/investor/{cap[0]}")
    page.wait_for_selector(".dossier")
    rc = core["rounds"]["cols"]
    i = core["investors"]["rows"].index(cap)
    ok = [r for r in core["rounds"]["rows"] if i in r[rc.index("investors")] and core["companies"]["rows"][r[0]][cols.index("label")] < 2 and (not r[1] or r[1] <= core["meta"]["as_of"])]
    led = [r for r in ok if i in r[rc.index("leads")]]
    check(f"{len(ok)} round" in page.inner_text(".who .lead") and (not led or f"lead in {len(led)}" in page.inner_text(".who .lead")), "the dossier miscounts named or led rounds")
    dated = sum(1 for r in ok if r[1])
    check(page.locator(".cols .d").count() == dated or dated > 120, "the year chart does not hold one mark for each dated round")
    named = [r for r in ok if r[rc.index("leads")]]
    check(not named or f"lead in {len(led)} of the {len(named)} that name a lead" in plain(page.inner_text(".who .lead")), "the dossier does not give the lead rate over the rounds that name a lead")
    check(not re.search(r"\d+% [a-z]+ & [a-z]", page.inner_text(".dbody")), "the dossier prints a sector name in lower case")
    page.click(".who [data-r] >> nth=1")
    page.wait_for_selector(".records[open] li")
    check("rec=" in page.url, "a dossier list has no address of its own")
    check(page.locator(".records li").count() == min(100, len(ok)), "a dossier count opens a different number of records")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")

    # ---- the rebuild: one check for each fault that was found in it ----------------------------------
    num = lambda t: int(re.sub(r"\D", "", t) or 0)
    # Explore
    for q in ("is the market good", "Oklahoma", "zzqx blorp"):
        page.goto(BASE + "#/explore?ask=" + q.replace(" ", "+"))
        page.wait_for_selector(".declined")
        check(page.locator('[data-open="rows"]').count() == 0 and page.locator(".request .left").count() <= 1, f"“{q}” is answered with every startup")
    page.goto(BASE + "#/explore?ask=robot+companies+in+Dallas")
    page.wait_for_function("document.querySelectorAll('.request .left').length === 3 && !document.querySelector('.wait')", timeout=15000)
    check("Robotics" in page.inner_text(".request") and page.locator(".notes b").count() == 0, "“robot companies in Dallas” drops “robot”")
    for q, noun in (("Austin seed rounds in 2025", "rounds"), ("startups backed by LiveOak Ventures and Silverton Partners", "startups")):
        page.goto(BASE + "#/explore?ask=" + q.replace(" ", "+"))
        page.wait_for_function("document.querySelectorAll('.request .left').length >= 2 && !document.querySelector('.wait')", timeout=15000)
        page.wait_for_function("n => document.querySelector('.notes')?.textContent.includes(n)", arg=noun, timeout=15000)
        first = num(page.evaluate("document.querySelector('.request .left').textContent"))
        notes_t = page.evaluate("document.querySelector('.notes').textContent")
        of = [int(m.replace(",", "")) for m in re.findall(r"of (?:the )?([\d,]+) (?:tracked )?" + noun, notes_t)]
        check(of and all(v == first for v in of), f"“{q}”: the note counts out of {of}, the sentence out of {first}")
    page.goto(BASE + "#/explore")
    page.wait_for_selector("[data-play]")
    page.goto(BASE + "#/explore?a.metro=austin&rec=eq")
    page.wait_for_selector(".records[open] li")
    check("of a kind no source states, and is not counted" in page.inner_text(".records .rnote"), "the equity total does not say what it leaves out")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    page.click("[data-play]")
    page.wait_for_timeout(2400)
    page.click("[data-ink]")
    page.wait_for_function("location.hash.includes('ink=1')")
    page.wait_for_timeout(900)
    yr = re.search(r"year=(\d{4})", page.url)
    check(bool(yr) and page.is_visible(".years") and yr.group(1) in page.inner_text(".years output"), "after Years then Colors the sky stands at a year that the page does not name")
    page.reload()
    page.wait_for_selector("[data-play]")
    page.wait_for_timeout(900)
    check(not yr or (page.is_visible(".years") and yr.group(1) in page.inner_text(".years output")), "a reloaded page stands at a year without showing it")
    page.click(".years [data-stop]")
    page.wait_for_function("!location.hash.includes('year=')")
    check(page.is_hidden(".years"), "Today leaves the year bar up")
    # a star opened from the keyboard: Escape gives the place back, and Back does not reopen it
    page.goto(BASE + "#/explore?a.metro=houston")
    page.wait_for_selector(".stage-canvas")
    page.wait_for_timeout(1200)
    page.focus(".stage-canvas")
    page.keyboard.press("n")
    page.keyboard.press("Enter")
    page.wait_for_selector(".card h2")
    page.wait_for_timeout(500)
    page.keyboard.press("Escape")
    page.wait_for_selector(".explore .card", state="hidden")
    page.wait_for_timeout(400)
    check(page.evaluate("document.activeElement === document.querySelector('.stage-canvas')"), "closing a star opened from the keyboard loses the place in the sky")
    page.go_back()
    page.wait_for_timeout(700)
    check(page.locator(".explore .card:visible").count() == 0, "Escape then Back reopens the star")
    # matches outshine the rest; names keep clear of the controls and of the axis title
    page.goto(BASE + "#/explore?ask=Austin+fintech+since+2024")
    page.wait_for_function("document.querySelectorAll('.request .left').length === 4 && !document.querySelector('.wait')", timeout=15000)
    page.wait_for_timeout(2500)
    lum2 = page.evaluate("(async () => { const { SKY } = await import('/js/sky.js'); const v = SKY.stars.filter(s => s.a > .01 && !s.hush), L = s => s.a * s.r * s.r; return [Math.min(...v.filter(s => s.on).map(L)), Math.max(...v.filter(s => !s.on).map(L))]; })()")
    check(lum2[0] > lum2[1], f"after a request a star outside the answer outshines one in it ({lum2[1]:.2f} against {lum2[0]:.2f})")
    page.goto(BASE + "#/explore?ask=Houston+energy+startups+that+raised+over+%245M+since+2024")
    page.wait_for_function("document.querySelectorAll('.request .left').length === 5 && !document.querySelector('.wait')", timeout=15000)
    page.wait_for_timeout(2500)
    hit = page.evaluate("(async () => { const { stage } = await import('/js/stage.js'); const c = stage.canvas.getBoundingClientRect(), z = document.querySelector('.zoomer').getBoundingClientRect(), T = stage.T, r = [z.left - c.left, z.top - c.top, z.right - c.left, z.bottom - c.top], ax = [T.W - 100, 0, T.W, 46]; return (T.taken || []).filter(b => b[3] - b[1] < 22 && b[2] - b[0] < 230).filter(b => [r, ax].some(q => b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1])).length; })()")
    check(hit == 0, "a star's name runs under the zoom buttons or into the axis title")
    page.click('[data-lens="map"]')
    page.wait_for_timeout(2500)
    page.goto(BASE + "#/explore?lens=map")
    page.wait_for_selector(".stage-canvas")
    page.wait_for_timeout(3000)
    white = page.evaluate("(() => { const c = document.querySelector('.stage-canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 238 && d[i + 1] > 238 && d[i + 2] > 232) n++; return n / (d.length / 4); })()")
    check(white < .0008, f"the dark map burns cities to white: {white:.4%} of it is white")
    # an amount is linked to the source it came from; the other source is a second link
    rs_all = json.loads((SITE / "data" / "round_sources.json").read_text())
    two = next(((k, v) for k, v in rs_all.items() if len(v[2]) > 1 and v[2][0][2] and v[2][1][2] and abs(v[2][0][2] - v[2][1][2]) / max(v[2][0][2], v[2][1][2]) > .05 and v[0]), None)
    if two:
        co, date = two[0].split("|")
        page.goto(BASE + f"#/explore?at={co}&rec=card-eq")
        page.wait_for_selector(".records[open] li")
        page.wait_for_timeout(800)
        row = page.evaluate("d => { const li = [...document.querySelectorAll('.records li')].find(l => l.querySelector('.ramt a.also')); if (!li) return null; const a = li.querySelectorAll('.ramt a'); return [li.querySelector('.ramt').firstChild.textContent, a[0].href, a[1].href, a[1].textContent]; }", date)
        check(bool(row) and row[1] != row[2] and "which says" in row[3], "a round with two sources that disagree shows one link, so the amount can differ from what its link says")
        page.keyboard.press("Escape")
    # investors side by side
    page.goto(BASE + "#/compare/liveoak-ventures,silverton-partners")
    page.wait_for_selector(".cmp .crow")
    ix = {r[icols.index("id")]: k for k, r in enumerate(core["investors"]["rows"])}
    lk = core["links"]["rows"]
    mine = lambda v: {l[1] for l in lk if l[0] == ix.get(v) and core["companies"]["rows"][l[1]][cols.index("label")] < 2}
    both = mine("liveoak-ventures") & mine("silverton-partners")
    check(num(page.inner_text(".who .lead [data-rec]")) == len(both), f"the comparison says {page.inner_text('.who .lead [data-rec]')} shared, the data holds {len(both)}")
    check(page.locator(".shared li").count() == min(40, len(both)) and all(core["companies"]["rows"][k][1] in page.inner_text(".shared") for k in list(both)[:5]), "the comparison does not list the shared startups by name")
    check(page.locator(".cmp .chead a").count() == 2 and "that name a lead" in page.inner_text(".cmp"), "the comparison does not set the same measures side by side")
    # ---- round sizes, counted again here from the raw rows -------------------------------------------
    CR, RR, RC = core["companies"]["rows"], core["rounds"]["rows"], {k: n for n, k in enumerate(core["rounds"]["cols"])}
    IND = [i["key"] for i in core["industries"]]
    at_co = {r[0]: n for n, r in enumerate(CR)}

    def like(stage, ind, y0, y1):          # tracked equity rounds of one stated stage, industry and span of years
        return [r for r in RR if r[RC["kind"]] == "equity" and r[RC["amount"]] and r[1] and f"{y0}" <= r[1][:4] <= f"{y1}" and r[1] <= core["meta"]["as_of"] and r[RC["stage"]] == stage and CR[r[0]][cols.index("label")] < 2 and (ind is None or IND.index(ind) in CR[r[0]][cols.index("inds")])]

    page.goto(BASE + "#/explore?a.subject=rounds&a.metro=austin&a.stage=series-a&a.industry=ai-software&a.date=2023-01-01..&lens=sizes")
    page.wait_for_selector(".sizes [data-open=size-all]")
    peers = like("series-a", "ai-software", 2023, 2026)
    check(num(page.inner_text("[data-open=size-all]")) == len(peers) >= 20, "round sizes counts a different number of rounds from the data")
    check(page.locator(".strip circle").count() == len(peers), "the figure of round sizes does not hold one point for each round")
    amounts = sorted(r[RC["amount"]] for r in peers)
    middle = (amounts[(len(amounts) - 1) // 2] + amounts[len(amounts) // 2]) / 2
    shown = float(re.sub(r"[^\d.]", "", page.inner_text("[data-open=size-median]")))
    check(abs(shown * 1e6 - middle) < 6e4, f"the median reads {shown}M, the data gives {middle / 1e6:.2f}M")
    for k in ("all", "median", "half", "mine"):
        page.click(f"[data-open=size-{k}]")
        page.wait_for_selector(".records[open] li")
        rows = page.locator(".records li:not(.rgroup)").count()
        check(rows == (num(page.inner_text(f"[data-open=size-{k}]")) if k in ("all", "mine") else rows) and rows > 0, f"the number for {k} opens {rows} rounds")
        page.keyboard.press("Escape")
        page.wait_for_function("!location.hash.includes('rec=')")
    page.select_option('[data-size="ind"]', "agtech")
    page.wait_for_function("document.querySelector('.sizes').textContent.includes('too few to compare') || document.querySelector('.sizes').textContent.includes('No tracked round fits')")
    check(page.locator(".sizes .slist li").count() == len(like("series-a", "agtech", 2023, 2026)) and page.locator(".strip, [data-open=size-median]").count() == 0, "under 20 rounds are still given a median, or are not listed")
    few_co = next(r for r in RR if r[RC["kind"]] == "equity" and r[RC["amount"]] and r[1] and CR[r[0]][0] == "saronic" and r[RC["stage"]] == "series-b") if "saronic" in at_co else None
    if few_co:
        page.goto(BASE + "#/startup/saronic")
        page.wait_for_selector(".benches .bench")
        k = len(like("series-b", IND[CR[few_co[0]][cols.index("inds")][0]], int(few_co[1][:4]) - 1, int(few_co[1][:4]) + 1)) - 1
        box_t = plain(next(t for t in page.locator(".bench").all_inner_texts() if t.startswith("Series B")))
        check(((f"{k} other" in box_t or f"No other" in box_t) and "too few to compare" in box_t) if k < 20 else f"of the {k} other" in box_t, f"a startup's page compares its round with the wrong number of rounds: {box_t[:90]}")
        page.click(".bench .num >> nth=0")
        page.wait_for_selector(".records[open] li")
        page.keyboard.press("Escape")
        page.wait_for_function("!location.hash.includes('rec=')")
    page.keyboard.press("/")
    page.fill(".command input", "median Austin seed rounds in fintech")
    page.wait_for_function("document.querySelector('.command li')?.textContent.startsWith('Round sizes')")
    page.keyboard.press("Enter")
    page.wait_for_selector(".sizes .pickline")
    check("a.stage=seed" in page.url and "lens=sizes" in page.url, "the search box does not open round sizes")
    # ---- investors in rounds like yours ----------------------------------------------------------------
    page.goto(BASE + "#/investors")
    page.click("#subnav a >> text=For your raise")
    page.wait_for_selector(".match .ask-line input")
    page.fill(".match .ask-line input", "We are a Houston energy startup raising a $5M seed round")
    page.keyboard.press("Enter")
    page.wait_for_selector(".mlist li")
    hou = [m["key"] for m in core["metros"]].index("houston")
    fit = [r for r in like("seed", "energy-climate", 1990, 2100) if CR[r[0]][cols.index("metro")] == hou and 2.5e6 <= r[RC["amount"]] <= 1e7]
    names = {}
    for r in fit:
        for i in r[RC["investors"]]:
            names.setdefault(core["investors"]["rows"][i][1], set()).add(CR[r[0]][1])
    check(num(page.inner_text(".match .dbody h2").split(" investor")[0]) == len(names), f"the match names a different number of investors from the data ({len(names)})")
    for li in page.locator(".mlist li").all()[:12]:
        who, cs = li.locator(".mwho > a").inner_text(), set(li.locator(".mcos a:not(.src)").all_inner_texts())
        check(names.get(who) == cs, f"the startups beside {who} are not the ones that put it there")
    t = page.inner_text(".match")
    check(page.locator(".sorts button").count() == 2 and ("no investor" in t or "not state" in t), "the match cannot be reordered, or does not speak of rounds it could not check")
    check(not re.search(r"\bscore\b|\bbest\b|%", t), "the match shows a score, a percentage or a best")
    page.click(".mlist .mn .num >> nth=0")
    page.wait_for_selector(".records[open] li")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    page.select_option('[data-w="stages"]', "")
    page.wait_for_function("location.hash.includes('metro=houston') && !location.hash.includes('stage=')")
    check(page.locator(".mlist li").count() > 0, "taking the stage out of a match empties it")
    page.goto(BASE + "#/match?ask=I+need+money")
    page.wait_for_selector(".match .lead.small")
    check(page.locator(".mlist li").count() == 0 and "could be read in that" in page.inner_text(".who"), "a line with nothing readable in it still names investors")
    page.keyboard.press("Control+k")
    page.fill(".command input", "raising $3M seed for fintech in Dallas")
    page.wait_for_function("document.querySelector('.command li')?.textContent.startsWith('Investors in rounds like')")
    page.keyboard.press("Enter")
    page.wait_for_function("location.hash.startsWith('#/match') && document.querySelector('[data-w=metros]')?.value === 'dfw'")
    # ---- paths through shared rounds -------------------------------------------------------------------
    INVS = core["investors"]["rows"]
    joined = [r for r in RR if r[RC["investors"]] and r[RC["kind"]] != "grant" and CR[r[0]][cols.index("label")] < 2 and not (r[1] and r[1] > core["meta"]["as_of"])]

    def steps_between(x, y):               # the fewest shared rounds between two investors, walked over the raw rows
        seen, edge, n = {x}, {x}, 0
        while edge and y not in seen:
            edge = {i for r in joined if edge & set(r[RC["investors"]]) for i in r[RC["investors"]]} - seen
            seen |= edge
            n += 1
        return n if y in seen else None

    page.goto(BASE + f"#/investor/{cap[0]}")
    page.click(".acts a >> text=Path to")
    page.wait_for_selector(".ends input[name=b]")
    check(page.input_value(".ends input[name=a]") == cap[1], "a path started from an investor's page does not start at that investor")
    page.fill(".ends input[name=b]", "8VC")
    page.keyboard.press("Enter")
    page.wait_for_selector(".chain .hop")
    want_n = steps_between(ix[cap[0]], ix["8vc"]) if "8vc" in ix else None
    check(want_n is None or page.locator(".chain .hop").count() == want_n, f"the path has {page.locator('.chain .hop').count()} steps, the data allows {want_n}")
    check(page.locator(".chain .hop .src").count() == page.locator(".chain .hop").count(), "a step of a path has no source")
    check(page.inner_text(".path").count("does not mean two people know each other") == 1, "the path does not say once that a shared round proves no acquaintance")
    page.wait_for_timeout(1200)
    drawn = page.evaluate("(async () => { const { stage } = await import('/js/stage.js'); return stage.T.extras.filter(x => x.kind === 'investor' && x.a1 > 0).length; })()")
    check(want_n is None or drawn == want_n + 1, f"the path draws {drawn} investors")
    page.click(".path [data-rec]")
    page.wait_for_selector(".records[open] li")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    alone = next(v for k, v in enumerate(INVS) if not any(k in r[RC["investors"]] for r in joined))
    page.goto(BASE + f"#/path/investor:{alone[0]},investor:{cap[0]}")
    page.wait_for_function("document.querySelector('.path .lead')?.textContent.includes('No chain')")
    check(page.locator(".chain").count() == 0 and "named in no tracked round" in page.inner_text(".path .dbody"), "a pair with no path is not told so")
    page.keyboard.press("Control+k")
    page.fill(".command input", "path from LiveOak to Saronic")
    page.wait_for_function("document.querySelector('.command li')?.textContent.startsWith('Path: ')")
    page.keyboard.press("Enter")
    page.wait_for_function("location.hash.includes('startup:saronic') && document.querySelector('.chain .startup')")
    # ---- the watchlist ----------------------------------------------------------------------------------
    page.goto(BASE + "#/watch")
    page.wait_for_selector(".watch h1")
    check("Star a startup or investor" in page.inner_text(".watch .lead >> nth=0"), "an empty watchlist does not say so")
    page.goto(BASE + f"#/startup/{big[0]}")
    page.click(".starrow [data-star]")
    page.wait_for_selector('.starrow [data-star][aria-pressed="true"]')
    page.goto(BASE + f"#/investor/{cap[0]}")
    page.click(".acts [data-star]")
    page.wait_for_selector('.acts [data-star][aria-pressed="true"]')
    page.click(".acts .seelist")
    page.wait_for_selector(".watch .mlist li")
    check(page.locator(".watch .mlist li").count() == 2 and "Nothing new yet" in page.inner_text(".watch .lead >> nth=0"), "two starred names do not make a list of two")
    # an earlier visit: the same list as it would have been kept on older data, before this year's facts
    page.evaluate("""async y => { const W = await import('/js/watch.js'); const l = JSON.parse(localStorage.getItem('asterism-watch')); for (const x of l) { x.base = null; x.now = { d: y + '-01-01', f: W.facts(x.k, x.id).filter(f => !f.date || f.date <= y + '-01-01').map(f => f.key) }; } localStorage.setItem('asterism-watch', JSON.stringify(l)); }""", YEAR)
    page.reload()
    page.wait_for_selector(".watch .mlist li")
    since = [r for r in RR if r[1] and f"{YEAR}-01-01" < r[1] <= core["meta"]["as_of"]]
    mine_n = {big[1]: len([r for r in since if CR[r[0]][0] == big[0]]) + sum(1 for k in ("grants", "exits") for r in core[k]["rows"] if CR[r[0]][0] == big[0] and (r[core[k]["cols"].index("date")] or "") > f"{YEAR}-01-01"),
              cap[1]: len([r for r in since if ix[cap[0]] in r[RC["investors"]] and CR[r[0]][cols.index("label")] < 2])}
    for li in page.locator(".watch .mlist li").all():
        who = li.locator(".mwho > a").inner_text()
        got_n = num(li.locator(".mcos .num").inner_text()) if li.locator(".mcos .num").count() else li.locator(".mcos > span:not(.soft)").count()
        check(got_n == mine_n[who], f"the watchlist shows {got_n} new facts for {who}, the data holds {mine_n[who]}")
    was_t = page.inner_text(".watch .dbody")
    page.reload()
    page.wait_for_selector(".watch .mlist li")
    check(page.inner_text(".watch .dbody") == was_t, "a reload on the same data loses what is new")
    page.goto(BASE + "#/explore")
    page.wait_for_selector('.under-stage a[href="#/watch"]')
    page.goto(BASE + "#/watch")
    page.click(".watch [data-link]")
    page.wait_for_selector(".cited textarea")
    link = page.input_value(".cited textarea")
    check(f"since={core['meta']['as_of']}" in link and big[0] in link and cap[0] in link, f"the watchlist's link does not carry it: {link}")
    shy = b.new_context(viewport={"width": 1280, "height": 800})           # a browser that refuses storage
    shy.add_init_script("Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('refused', 'SecurityError'); } });")
    sp = shy.new_page()
    watch(sp, "no storage")
    sp.goto(link.replace(core["meta"]["as_of"], f"{YEAR}-01-01"))
    sp.wait_for_selector(".watch .mlist li")
    check(sp.locator(".watch .mlist li").count() == 2 and "from a link" in sp.inner_text(".watch h1"), "a watchlist does not open from its link where storage is refused")
    check("does not allow saving" in sp.inner_text(".watch .who"), "a refused store is not mentioned")
    sp.click("[data-keep]")
    sp.wait_for_function("document.querySelector('.watch h1')?.textContent === 'Watchlist' && document.querySelectorAll('.watch .mlist li').length === 2")
    shy.close()
    page.click("[data-drop] >> nth=0")
    page.wait_for_function("document.querySelectorAll('.watch .mlist li').length === 1")
    page.keyboard.press("Control+k")
    page.fill(".command input", "watchlist")
    page.wait_for_timeout(300)
    check(page.inner_text(".command li >> nth=0").startswith("Watchlist"), "the search box does not find the watchlist")
    page.keyboard.press("Escape")
    # ---- funds that filed to raise, and program outcomes -------------------------------------------------
    FC, FR = core["funds"]["cols"], core["funds"]["rows"]
    fd = FC.index("date")
    newest = max(r[fd] for r in FR)
    year_back = f"{int(newest[:4]) - 1}{newest[4:]}"
    page.goto(BASE + "#/investors")
    page.click(".ways a >> text=New funds")
    page.wait_for_selector(".flist li")
    groups = [num(page.inner_text(f".who [data-rec={k}]")) if page.locator(f".who [data-rec={k}]").count() else 0 for k in ("all", "single", "first", "later", "unstated")]
    check(groups[0] + groups[1] == sum(1 for r in FR if year_back < r[fd] <= newest) and sum(groups[2:]) == groups[0], f"the fund page counts {groups}, which is not every filing of the twelve months once")
    check(page.locator(".radar svg path").count() == groups[0], "the figure of fund filings does not hold one mark for each")
    check(page.locator(".flist .src").count() == page.locator(".flist li").count(), "a fund filing has no link to its source")
    for k, at_ in (("single", 1), ("first", 2)):
        page.click(f".who [data-rec={k}]")
        page.wait_for_selector(".records[open] li")
        check(page.locator(".records li").count() == min(100, groups[at_]), f"the number for {k} fund filings opens a different number")
        page.keyboard.press("Escape")
        page.wait_for_function("!location.hash.includes('rec=')")
    page.select_option('[data-f="turn"]', "first")
    page.wait_for_function("location.hash.includes('turn=first')")
    try:                                   # the address changes before the list is drawn again
        page.wait_for_function("n => document.querySelectorAll('.flist li').length === n", arg=min(40, groups[2]), timeout=5000)
    except Exception:
        check(False, f"the first funds alone are {page.locator('.flist li').count()}, not {min(40, groups[2])}")
    page.click(".funds .acts a >> text=Program outcomes")
    page.wait_for_selector(".plist li")
    MC, MR = core["memberships"]["cols"], core["memberships"]["rows"]
    name0 = page.inner_text(".plist .pn b >> nth=0")
    key0 = next(q["key"] for q in core["programs"] if q["name"] == name0)
    yr_of = {}
    for r in MR:
        if r[MC.index("program")] == key0 and r[MC.index("year")]:
            c0 = r[MC.index("c")]
            yr_of[c0] = min(yr_of.get(c0, 9999), r[MC.index("year")])
    done = {c0: y for c0, y in yr_of.items() if 2009 <= y <= int(YEAR) - 4 and CR[c0][cols.index("label")] != 2}
    after = sum(any(r[0] == c0 and r[RC["kind"]] in ("equity", "undisclosed", "mixed") and r[1] and y < int(r[1][:4]) <= y + 3 for r in RR) for c0, y in done.items())
    line = plain(page.inner_text(".plist .pc p >> nth=0"))
    check(line == f"{after:,} of {len(done):,}", f"{name0}: the page says {line}, the data gives {after} of {len(done)}")
    check(page.locator(".plist li >> nth=0").locator(".marks i").count() == len(done), "a program does not show one mark for each member")
    check("Not evidence that a program led to a raise" in page.inner_text(".programs") and "%" not in page.inner_text(".programs"), "program outcomes read as a claim")
    page.click(".plist .pc .num >> nth=0")
    page.wait_for_selector(".records[open] li")
    check(page.locator(".records li:not(.rgroup)").count() == min(100, after), "a program's raises open a different number of startups")
    page.keyboard.press("Escape")
    page.wait_for_function("!location.hash.includes('rec=')")
    page.select_option("[data-y]", "1")
    page.wait_for_function("location.hash.includes('years=1')")
    for typed_, says, to in (("fund radar", "Texas funds", "#/funds"), ("program outcomes", "Program outcomes", "#/programs"), ("round sizes", "Round sizes", "lens=sizes")):
        page.keyboard.press("Control+k")
        page.fill(".command input", typed_)
        page.wait_for_function("t => document.querySelector('.command li[data-i]')?.textContent.startsWith(t)", arg=says)
        page.keyboard.press("Enter")
        page.wait_for_function("w => location.hash.includes(w)", arg=to)
    check(page.locator(".dest a").count() == 4, "the main menu has grown")
    # the phone
    ph_ctx = b.new_context(viewport={"width": 360, "height": 740}, is_mobile=True, has_touch=True)
    ph = ph_ctx.new_page()
    watch(ph, "phone 360")
    ph.goto(BASE)
    ph.wait_for_function(READY)
    ph.wait_for_selector('.explore:not(.dawn) .part[data-k="backed"]')
    row = ph.evaluate("(() => { const r = document.querySelector('.request'), y = [...r.querySelectorAll('.part')].map(e => Math.round(e.getBoundingClientRect().top)); return [Math.max(...y) - Math.min(...y), r.scrollWidth > r.clientWidth, getComputedStyle(r).overflowX]; })()")
    check(row[0] < 3 and (not row[1] or row[2] == "auto"), f"on the phone the filters break into rows or cannot be scrolled: {row}")
    ph.goto(BASE + "#/explore?ask=Austin+fintech+since+2024")
    ph.wait_for_function("document.querySelectorAll('.request .left').length === 4 && !document.querySelector('.wait')", timeout=15000)
    used = ph.evaluate("document.querySelector('.stagewrap').getBoundingClientRect().top - document.querySelector('.request').getBoundingClientRect().top")
    notes["phone_explore_controls_px"] = round(used)
    check(used <= 200, f"on a 740px phone Explore spends {used:.0f}px on controls before the sky")
    ids = sorted(core["companies"]["rows"], key=lambda r: -r[cols.index("n_rounds")] if r[cols.index("label")] < 2 else 0)[:10]
    ph.set_viewport_size({"width": 390, "height": 844})
    for r in [*ids, next(x for x in core["companies"]["rows"] if x[0] == "saronic")] if any(x[0] == "saronic" for x in core["companies"]["rows"]) else ids:
        ph.goto(BASE + f"#/startup/{r[0]}")
        ph.wait_for_selector(".profile h1")
        ph.wait_for_timeout(350)
        over = ph.evaluate("Math.max(document.querySelector('#main').scrollWidth, document.documentElement.scrollWidth) - innerWidth")
        check(over <= 1, f"phone: the page of {r[1]} scrolls sideways by {over}px")
    ph_ctx.close()
    page.goto(BASE + "#/map")
    page.wait_for_selector(".mapwrap[data-ready]", timeout=40000)
    shown = int(page.inner_text('.map-readout [data-o="c"]').split()[0].replace(",", ""))
    check(shown == want, f"map headline {shown} is not the {want} verified and likely startups in the data")
    page.click('.map-readout [data-o="c"]')
    page.wait_for_selector(".ledger .rec")
    n = int(page.inner_text(".ledger-tools span").split()[0].replace(",", ""))
    check(n == shown, f"ledger opens {n} records for a headline of {shown}")
    with page.expect_download() as d:
        page.click(".ledger [data-csv]")
    check(len(Path(d.value.path()).read_text().splitlines()) == n + 1, "CSV row count differs from the ledger")
    page.keyboard.press("Escape")
    check(page.is_hidden("#ledger"), "Escape does not close the ledger")
    page.click('[data-f="m"]')
    page.check('.pop input[value="houston"]')
    page.wait_for_timeout(500)
    check("m=houston" in page.url, "metro filter is not in the URL")
    hou = int(page.inner_text('.map-readout [data-o="c"]').split()[0].replace(",", ""))
    check(0 < hou < shown, "metro filter does not change the headline")
    page.goto(BASE + "#/startups?m=houston&i=energy-climate")
    page.wait_for_selector(".explore .table tbody tr")
    url = page.url
    p2 = ctx.new_page()
    p2.goto(url)
    p2.wait_for_selector(".explore .table tbody tr")
    check(p2.inner_text(".tally") == page.inner_text(".tally"), "a shared link shows different numbers")
    p2.close()
    page.keyboard.press("/")
    page.keyboard.type(str(big[1])[:9])
    page.wait_for_selector(".command li[data-i]")
    page.wait_for_timeout(300)
    page.keyboard.press("Enter")
    page.wait_for_selector(".card h2")
    check(big[1][:6].lower() in page.inner_text(".card h2").lower(), "search does not open the company")
    # a fast typist on a slow line: nothing typed is lost, and Enter waits for the names
    slow = b.new_page()
    for f in ("**/js/command.js", "**/data/core.json"):
        slow.route(f, lambda r: (time.sleep(.6), r.continue_()))
    slow.goto(BASE)
    slow.wait_for_selector(".dawn .part")
    slow.keyboard.press("/")
    slow.keyboard.type(str(big[1]))
    slow.keyboard.press("Enter")
    slow.wait_for_selector(".card h2")
    check(big[1][:6].lower() in slow.inner_text(".card h2").lower(), "letters typed before the search box opened are lost")
    slow.close()
    page.keyboard.press("/")
    page.fill(".command input", "zzqx")
    page.wait_for_timeout(300)
    check(page.locator(".command li[data-i]").count() == 0, "a search for nonsense returns results")
    page.fill(".command input", "saronic")
    page.wait_for_timeout(300)
    check(all("saronic" in t.lower() for t in page.locator(".command li[data-i]").all_inner_texts()), "a search returns names that do not match")
    page.keyboard.press("Escape")
    page.goto(BASE + "#/map")
    page.wait_for_selector(".mapwrap[data-ready]")
    page.click(".play")
    page.wait_for_timeout(2600)
    check(page.inner_text(".yr") != str(core["meta"]["as_of"][:4]), "Play does not move the year")
    page.goto(BASE + "#/metros?embed=1&chart=metro-trend")
    page.wait_for_selector("#chart-metro-trend svg")
    check(page.is_hidden(".top"), "embed mode still shows the menu")
    page.goto(BASE + "#/industries")
    page.wait_for_selector(".ilist li")
    page.click("#chart-industries [data-t]")
    check(page.locator("#chart-industries .tbl tbody tr").count() >= 10, "table twin is empty")
    page.goto(BASE + "#/momentum")                          # retired: its address is now the rounds, newest first
    page.wait_for_selector(".explore .table tbody tr")
    check("a.subject=rounds" in page.url and "sort=date.d" in page.url, "the old Momentum address goes nowhere")
    page.goto(BASE + "#/network")
    page.wait_for_selector(".tbl tbody tr .share")
    check(page.locator(".tbl tbody tr").count() > 5, "co-investors lists few investors")
    page.goto(BASE + "#/flow")
    page.wait_for_selector(".matrix button")
    check(page.locator(".matrix").count() == 2, "capital flow should show two matrices")
    page.goto(BASE + "#/map")
    page.wait_for_selector(".atlas-list li[data-i]", timeout=30000)
    page.wait_for_selector(".mapwrap[data-ready]")
    located = page.locator(".atlas-list li [data-go]")
    check(located.count() > 5, "the list beside the map shows few startups with a street address")
    located.first.click()
    page.wait_for_timeout(900)
    check(page.evaluate("window.__wcmap.getZoom()") > 14, "Locate does not zoom to the address")
    check(page.locator(".ptag").count() > 0, "close zoom shows no names on exact points")
    check(not page.is_visible(".map-readout .stats"), "the totals still cover the map when zoomed in")
    if OUT:
        page.screenshot(path=str(OUT / "street.jpg"), type="jpeg", quality=75)
    page.evaluate("window.__wcmap.fitBounds([[-106.7, 25.8], [-93.4, 36.6]], {animate: false})")
    page.wait_for_timeout(600)
    before = page.inner_text(".atlas-list h2")
    page.evaluate("window.__wcmap.jumpTo({center: [-97.74, 30.27], zoom: 10.5})")
    page.wait_for_timeout(800)
    check(page.inner_text(".atlas-list h2") != before, "the list does not follow the map")
    if OUT:
        page.screenshot(path=str(OUT / "austin.jpg"), type="jpeg", quality=75)
    page.keyboard.press("Control+k")
    page.keyboard.type("capital flow")
    page.keyboard.press("Enter")
    page.wait_for_selector(".arcs")
    check("#/flow" in page.url, "command bar does not open a view")
    # a mid-width window
    mid = b.new_context(viewport={"width": 1100, "height": 760}).new_page()
    watch(mid, "mid")
    for v in ("map", "investors", "industries"):
        mid.goto(BASE + "#/" + v)
        mid.wait_for_selector("body.ready")
        mid.wait_for_timeout(1500)
        over = mid.evaluate("document.querySelector('#main').scrollWidth - document.querySelector('#main').clientWidth")
        check(over <= 1, f"mid {v}: main scrolls sideways by {over}px")
        if OUT:
            mid.screenshot(path=str(OUT / f"mid-{v}.jpg"), type="jpeg", quality=70)
    phone = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True).new_page()
    watch(phone, "phone-nav")
    phone.goto(BASE + "#/investors"); phone.wait_for_selector("#filters-toggle"); phone.click("#filters-toggle")
    for k in "ymisvc":
        phone.click(f'[data-f="{k}"]'); box = phone.locator(".pop").bounding_box()
        check(box and box["y"] >= 0 and box["y"] + box["height"] <= phone.viewport_size["height"], f"phone: the {k} filter menu opens off the screen")
        phone.click(f'[data-f="{k}"]')
    phone.click('[data-f="i"]')
    phone.click('[data-f="i"]')
    phone.goto(BASE + "#/map")
    phone.wait_for_selector(".atlas-list li[data-i]", timeout=30000)
    check(phone.locator(".dest a:visible").count() == 4, "phone: the bar should show four destinations")
    small = phone.evaluate("[...document.querySelectorAll('.dest a')].filter(e => { const r = e.getBoundingClientRect(); return r.width < 44 || r.height < 44; }).length")
    check(small == 0, f"phone: {small} bottom-bar targets are smaller than 44px")
    rm = b.new_context(viewport={"width": 1200, "height": 800}, reduced_motion="reduce").new_page()
    watch(rm, "reduced")
    rm.goto(BASE + "#/flow")
    rm.wait_for_selector(".arcs")
    check(rm.locator(".pulse").count() == 0, "arcs still move with reduced motion on")
    fr = b.new_context(viewport={"width": 1320, "height": 840}).new_page()
    watch(fr, "framed")
    said = []
    fr.on("console", lambda m: said.append(f"{m.type}: {m.text[:200]}"))
    fr.on("requestfailed", lambda r: said.append(f"failed: {r.url[-80:]} {r.failure}"))
    fr.goto(BASE + "__framed")
    inner = fr.frame_locator("iframe")
    try:
        inner.locator(".explore:not(.dawn) .part").first.wait_for(timeout=30000)
        inner.locator('.dest a[href*="explore"]').click()
        inner.locator('[data-lens="table"]').click()
        inner.locator(".rowlink").first.click()
        inner.locator(".card .acts a").click()
        inner.locator(".profile h1").wait_for(timeout=15000)
    except Exception as e:
        check(False, f"framed: {str(e)[:200]}")
        print("\n".join(["framed console:", *said[:40]]))
        print(fr.frames[-1].evaluate("""async () => { const t = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r('timeout'), ms))]);
            const raf = await t(new Promise(r => requestAnimationFrame(() => r('raf ok'))), 2000);
            let w; try { w = await t(new Promise(r => { const k = new Worker(URL.createObjectURL(new Blob(['postMessage("worker ok")']))); k.onmessage = e => r(e.data); k.onerror = e => r('worker error ' + e.message); }), 2000); } catch (e) { w = 'throws ' + e; }
            return [raf, w, window.__wcmap && window.__wcmap.isStyleLoaded(), window.__wcmap && window.__wcmap.loaded()]; }"""))
        for f in fr.frames:
            print(f.url, f.evaluate("[document.body.className, document.querySelector('#main')?.innerText.slice(0,200), !!window.maplibregl, document.querySelector('.mapwrap')?.dataset.ready, document.querySelectorAll('canvas').length]"))
    if OUT:
        fr.screenshot(path=str(OUT / "framed.jpg"), type="jpeg", quality=60)
    b.close()
print(json.dumps(notes))
print(f"{len(problems)} problem(s)")
if OUT:
    (OUT / "report.txt").write_text(json.dumps(notes) + "\n" + "\n".join(problems) + f"\n{len(problems)} problem(s)\n")
sys.exit(1 if problems else 0)
