"""Open the built site in Chromium: every view, desktop and phone, plus the main interactions.

    python tests/e2e/browse.py [--shots DIR] [--only desk|phone|light|layout|use|none]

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

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[2] / "site"
ap = argparse.ArgumentParser()
ap.add_argument("--shots")
ap.add_argument("--only", help="desk, phone, light, layout, use or none")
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
NEW = ["tonight", f"tonight/{ins['insights'][0]['id']}?count=1", "tonight/all", "explore", ASK, "explore?a.metro=houston&lens=map", "explore?a.metro=houston&lens=table", f"explore?at={big[0]}", f"investor/{top_inv[0]}"]
VIEWS = [*NEW, "map", "insights", "flow", "investors", "network", "industries", "metros", "momentum", "pulse", "stories", "story/outside-money", "story/defense-and-space",
         "story/semiconductors", "story/three-metros", "story/overlooked-regions", "coverage", "about", f"startup/{big[0]}"]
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


SHOWN = "e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 1 && r.height > 1 && c.visibility !== 'hidden' && +c.opacity > 0; }"
TINY = "(() => { const shown = " + SHOWN + "; const bad = [...document.querySelectorAll('#main *, .top *')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !e.closest('.sr') && shown(e) && parseFloat(getComputedStyle(e).fontSize) < 12); return bad.slice(0, 3).map(e => e.className + ' ' + e.textContent.trim().slice(0, 30)).join('; '); })()"
CUT = "(() => { const shown = " + SHOWN + "; const bad = [...document.querySelectorAll('#main *')].filter(e => shown(e) && e.children.length === 0 && e.textContent.trim() && !e.closest('.sr') && e.tagName !== 'CANVAS' && getComputedStyle(e).overflow === 'hidden' && e.scrollWidth > e.clientWidth + 1); return bad.slice(0, 3).map(e => e.className + ' ' + e.textContent.trim().slice(0, 30)).join('; '); })()"

with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    for dev, size, theme in [x for x in (("desk", (1440, 900), "dark"), ("phone", (390, 844), "dark"), ("light", (1440, 900), "light")) if a.only in (None, x[0])]:
        ctx = b.new_context(viewport={"width": size[0], "height": size[1]}, color_scheme=theme, device_scale_factor=1, has_touch=dev == "phone", is_mobile=dev == "phone")
        page = ctx.new_page()
        where = {"v": ""}
        watch(page, dev)
        for v in VIEWS if dev != "light" else [*NEW, "map", "flow", "industries", "metros", f"startup/{big[0]}"]:
            t = time.time()
            page.goto(BASE + "#/" + v)
            page.wait_for_selector("body.ready", timeout=30000)
            page.wait_for_function(READY, timeout=30000)
            if v == "tonight" and f"{dev}_first_view_s" not in notes:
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
                if h > size[1] * 1.3 and not v.startswith("story/"):      # second and third screens
                    for k in (1, 2):
                        page.evaluate(f"document.querySelector('#main').scrollTop = {k} * (document.querySelector('#main').clientHeight - 40)")
                        page.wait_for_timeout(350)
                        page.screenshot(path=str(OUT / f"{n}-{k + 1}.jpg"), type="jpeg", quality=62)
                elif v.startswith("story/"):
                    page.evaluate("document.querySelectorAll('.step')[1].scrollIntoView({block:'center'})")
                    page.wait_for_timeout(600)
                    page.screenshot(path=str(OUT / f"{n}-2.jpg"), type="jpeg", quality=62)
        ctx.close()
    # ---- the front door at every width, in both themes ---------------------------------------------
    for wide in (1440, 1360, 1024, 390) if a.only in (None, "layout") else ():
        for theme in ("dark", "light"):
            ctx = b.new_context(viewport={"width": wide, "height": 844 if wide == 390 else 768}, color_scheme=theme, reduced_motion="reduce", is_mobile=wide == 390, has_touch=wide == 390)
            page = ctx.new_page()
            watch(page, f"{wide} {theme}")
            for v in NEW:
                page.goto(BASE + "#/" + v)
                page.wait_for_function(READY, timeout=30000)
                page.wait_for_timeout(250)
                over = page.evaluate("Math.max(document.querySelector('#main').scrollWidth - document.querySelector('#main').clientWidth, document.documentElement.scrollWidth - innerWidth)")
                check(over <= 1, f"{wide} {theme} {v}: scrolls sideways by {over}px")
                if wide == 390:
                    small = page.evaluate("[...document.querySelectorAll('.dest a, .pager a, .btn, .lenses button, .icon-btn, .ask')].filter(e => e.offsetParent && (e.getBoundingClientRect().height < 41.9 || (e.getBoundingClientRect().width < 44 && !e.closest('ol')))).map(e => e.className + e.textContent.trim().slice(0, 20)).slice(0, 4).join('; ')")
                    check(not small, f"phone {v}: small targets: {small}")
            ctx.close()
    if a.only not in (None, "none", "use"):
        b.close()
        print(json.dumps(notes))
        print(f"{len(problems)} problem(s)")
        sys.exit(1 if problems else 0)
    # ---- Tonight ------------------------------------------------------------------------------------
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark", accept_downloads=True)
    page = ctx.new_page()
    watch(page, "use")
    plain = lambda t: " ".join(t.replace("\u00a0", " ").split())
    page.goto(BASE)
    page.wait_for_function(READY, timeout=40000)
    plates = page.locator(".pager ol a").count() - 1
    check(3 <= plates <= 5, f"Tonight has {plates} findings, not three to five")
    said = {plain(x["finding"]): x for x in ins["insights"]}
    for k in range(plates):
        check(plain(page.inner_text(".say")) in said, f"Tonight's finding {k + 1} is not word for word the one in the data")
        x = said.get(plain(page.inner_text(".say")))
        check(not x or not x["label"] or x["label"] in page.inner_text(".kind"), "a single fact is not labelled as one")
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(200)
    c = ins["counts"]
    check(all(f"{n:,}" in page.inner_text(".say") for n in (c["tried"], c["shipped"], c["rejected"])), "the last page does not give the counts tried, held and stopped")
    page.goto(BASE + f"#/tonight/{ins['insights'][0]['id']}?count=1")
    page.wait_for_selector(".evidence")
    check(all(plain(ins["alternatives"][k]) in plain(page.inner_text(".evidence")) for k in ins["insights"][0]["alternatives"]), "an opened finding hides a doubt")
    side = ins["insights"][0]["sides"]["a"]
    page.click('.evidence [data-side="a"]')
    page.wait_for_selector(".records[open] li")
    check(f"{side['n']:,}" in page.get_attribute(".records input", "placeholder"), "a finding opens a different number of records than it says")
    page.keyboard.press("Escape")
    for few in (0, 1):                     # a quiet week, and a week with one finding
        q = b.new_context(viewport={"width": 1280, "height": 800}).new_page()
        watch(q, f"{few} findings")
        body = {**ins, "insights": ins["insights"][:few], "counts": {**c, "shipped": few}}
        q.route("**/data/insights.json", lambda r: r.fulfill(json=body))
        q.goto(BASE)
        q.wait_for_function(READY)
        check(("Nothing cleared the bar" in q.inner_text(".say")) == (few == 0), f"Tonight reads wrong with {few} findings")
        q.context.close()
    # ---- Explore: one request, three arrangements -----------------------------------------------------
    YEAR = core["meta"]["as_of"][:4]
    want = sum(1 for r in core["companies"]["rows"] if r[cols.index("label")] < 2)
    n_of = lambda sel: int(page.inner_text(sel).split()[0].replace(",", ""))
    page.goto(BASE + "#/explore")
    page.wait_for_selector('[data-open="rows"]')
    check(n_of('[data-open="rows"]') == want, "the sky's count is not the verified and likely startups in the data")
    page.fill(".ask-line input", "Houston energy startups that raised over $5M since 2024 and are profitable")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelectorAll('.sentence .left').length === 5 && !document.querySelector('.wait')", timeout=15000)
    check("profitable" in page.inner_text(".notes b"), "the part of a request that was not read is not named")
    left = [int(re.sub(r"\D", "", t.split()[0])) for t in page.locator(".sentence .left").all_inner_texts()]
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
    page.wait_for_selector(".sentence")
    page.click('.part[data-k="add"]')
    page.click('[data-add="inds"]')
    page.check('.editor input[value="energy-climate"]')
    page.wait_for_timeout(300)
    check("a.industry=energy-climate" in page.url, "adding a part does not change the address")
    page.keyboard.press("Escape")
    check(page.locator(".editor[open]").count() == 0, "Escape does not close the editor")
    page.goto(BASE + "#/explore?a.metro=lubbock&a.industry=fintech")
    page.wait_for_selector(".nothing:not([hidden])")
    check("Fintech" in page.inner_text(".nothing"), "an empty answer does not name the part that emptied it")
    page.goto(BASE + "#/explore?a.industry=space&a.metro=austin")
    page.wait_for_timeout(900)
    check("Lines join the stars" in page.inner_text(".cap"), "the sky draws no figure for a small answer")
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
    for was, now in (("sky?m=houston&i=space", "a.metro=houston&a.industry=space"), ("startups?i=fintech&y=2022-2024", "lens=table"), (f"sky?pin={top_inv[0]}", "pin="), ("overview", "tonight")):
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
    page.click(".who [data-r] >> nth=1")
    check(page.locator(".records li").count() == min(100, len(ok)), "a dossier count opens a different number of records")
    page.keyboard.press("Escape")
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
    page.wait_for_selector(".tree button")
    page.click("#chart-treemap [data-t]")
    check(page.locator("#chart-treemap .tbl tbody tr").count() >= 10, "table twin is empty")
    page.goto(BASE + "#/momentum")
    page.wait_for_selector("[data-w]")
    first = page.inner_text(".mom .tbl tbody tr")
    page.eval_on_selector('[data-w="grants"]', "e => { e.value = 60; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    page.eval_on_selector('[data-w="size"]', "e => { e.value = 0; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    check(page.inner_text(".mom .tbl tbody tr") != first, "moving the weights does not re-rank")
    page.goto(BASE + "#/insights")
    page.wait_for_selector(".insight")
    check(page.locator(".insight").count() >= 8, "the briefing has few statements")
    page.click(".insight footer .linkbtn >> nth=0")
    page.wait_for_selector(".ledger .rec")
    said = int(page.inner_text(".insight footer .linkbtn >> nth=0").split()[2].replace(",", ""))
    check(int(page.inner_text(".ledger-tools span").split()[0].replace(",", "")) == said, "a briefing statement opens a different number of records than it says")
    page.keyboard.press("Escape")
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
    check(phone.locator(".dest a:visible").count() == 5, "phone: the bar should show five destinations")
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
        inner.locator(".say h1").wait_for(timeout=30000)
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
