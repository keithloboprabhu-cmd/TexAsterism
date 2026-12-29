"""Open the built site in Chromium: every view, desktop and phone, plus the main interactions.

    python tests/e2e/browse.py [--shots DIR]

Fails on any page error, console error, failed same-origin request, sideways overflow or broken check.
"""
import argparse
import http.server
import json
import sys
import threading
import time
from functools import partial
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[2] / "site"
ap = argparse.ArgumentParser()
ap.add_argument("--shots")
ap.add_argument("--only", help="desk, phone, light or none")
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
VIEWS = ["sky", "map", "insights", "flow", "investors", "startups", "network", "industries", "metros", "momentum", "pulse", "stories", "story/outside-money", "story/defense-and-space",
         "story/semiconductors", "story/three-metros", "story/overlooked-regions", f"startup/{big[0]}", f"investor/{top_inv[0]}"]
problems, notes = [], {}


def check(ok, msg):
    if not ok:
        problems.append(msg)
        print("  FAIL", msg)


def watch(page, tag):
    page.on("pageerror", lambda e: check(False, f"{tag}: page error {str(e)[:300]}"))
    page.on("console", lambda m: check(False, f"{tag}: console {m.text[:300]}") if m.type == "error" and "openfreemap" not in m.text.lower() and "Failed to load resource" not in m.text else None)
    page.on("response", lambda r: check(False, f"{tag}: HTTP {r.status} {r.url}") if r.url.startswith(BASE) and r.status >= 400 else None)


with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
    for dev, size, theme in () if a.only == "none" else (("desk", (1440, 900), "dark"), ("phone", (390, 844), "dark"), ("light", (1440, 900), "light")):
        ctx = b.new_context(viewport={"width": size[0], "height": size[1]}, color_scheme=theme, device_scale_factor=1, has_touch=dev == "phone", is_mobile=dev == "phone")
        page = ctx.new_page()
        where = {"v": ""}
        watch(page, dev)
        for v in VIEWS if dev != "light" else ["sky", "map", "flow", "industries", "metros", f"startup/{big[0]}"]:
            t = time.time()
            page.goto(BASE + "#/" + v)
            page.wait_for_selector("body.ready", timeout=30000)
            page.wait_for_function("document.querySelector('#main').children.length > 0", timeout=30000)
            if v == "sky":
                notes[f"{dev}_first_view_s"] = round(time.time() - t, 2)
                page.wait_for_selector(f'.night[data-year="{core["meta"]["as_of"][:4]}"]', timeout=30000)   # the opening replay has finished
                page.wait_for_timeout(900)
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
            if OUT:
                n = f"{dev}-{v.replace('/', '_')[:40]}"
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
    # ---- interactions ------------------------------------------------------------------------------
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, color_scheme="dark", accept_downloads=True)
    page = ctx.new_page()
    watch(page, "use")
    page.goto(BASE)
    YEAR = core["meta"]["as_of"][:4]
    page.wait_for_selector(f'.night[data-year="{YEAR}"]', timeout=40000)
    page.wait_for_timeout(600)
    want = sum(1 for r in core["companies"]["rows"] if r[cols.index("label")] < 2)
    stars = int(page.inner_text('.night .stats [data-o="c"] b').replace(",", ""))
    check(stars == want, f"the sky shows {stars} startups, the data has {want} verified and likely")
    apart = page.inner_text('.night-apart button'); page.click('.night-apart button'); page.wait_for_selector("text=Announced money, kind not stated")
    check(apart.startswith("$") and apart.endswith("B"), "money whose kind no source states is not shown beside equity"); page.keyboard.press("Escape"); page.wait_for_timeout(300)
    page.click('.night .stats [data-o="c"]')
    page.wait_for_selector(".ledger .rec")
    check(int(page.inner_text(".ledger-tools span").split()[0].replace(",", "")) == stars, "the sky's table twin has a different count")
    page.keyboard.press("Escape")
    check(page.locator(".night-list [data-v]").count() > 5, "the sky lists few constellations")
    page.click(".night-list [data-v] >> nth=0")
    check(page.get_attribute(".night-list [data-v] >> nth=0", "aria-pressed") == "true", "choosing a constellation does not pin it")
    if OUT:
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / "constellation.jpg"), type="jpeg", quality=78)
    page.click('.night [data-tab="raise"]')
    check(page.locator(".night-list [data-c]").count() > 3, "the sky shows no latest raises")
    page.click(".night-list [data-c] >> nth=0")
    check(page.is_visible(".night-card a.primary"), "opening a raise does not show the startup's card")
    page.click(".night .play")
    page.wait_for_timeout(1700)
    check(page.inner_text(".night .yr") != YEAR, "Play does not replay the sky")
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
    page.wait_for_selector(".tbl tbody tr")
    url = page.url
    p2 = ctx.new_page()
    p2.goto(url)
    p2.wait_for_selector(".tbl tbody tr")
    check(p2.inner_text(".kpi .n") == page.inner_text(".kpi .n"), "a shared link shows different numbers")
    p2.close()
    page.keyboard.press("/")
    page.keyboard.type(str(big[1])[:9])
    page.wait_for_selector("#q-results li[data-i]")
    page.keyboard.press("Enter")
    page.wait_for_selector(".profile h1")
    check(big[1][:6].lower() in page.inner_text(".profile h1").lower(), "search does not open the company")
    page.goto(BASE + "#/map")
    page.wait_for_selector(".mapwrap[data-ready]")
    page.click(".play")
    page.wait_for_timeout(2600)
    check(page.inner_text(".yr") != str(core["meta"]["as_of"][:4]), "Play does not move the year")
    page.goto(BASE + "#/metros?embed=1&chart=metro-trend")
    page.wait_for_selector("#chart-metro-trend svg")
    check(page.is_hidden(".rail"), "embed mode still shows the menu")
    page.goto(BASE + "#/industries")
    page.wait_for_selector(".tree button")
    page.click("#chart-treemap [data-t]")
    check(page.locator("#chart-treemap .tbl tbody tr").count() >= 10, "table twin is empty")
    page.goto(BASE + "#/momentum")
    page.wait_for_selector("[data-w]")
    check(page.evaluate("(w => w.scrollWidth <= w.clientWidth)(document.querySelector('.mom .tbl-wrap'))"), "the Momentum table is cut off at the right")
    check("Does it work" not in page.inner_text("#main") and page.locator(".lede").count() == 0, "Momentum shows the introduction the owner removed")
    for gone in ("coverage", "about"):         # removed pages: old links land on the sky, and nothing points to them
        check(page.locator(f'a[href*="#/{gone}"]').count() == 0, f"the menu still lists {gone}")
        old = ctx.new_page(); watch(old, gone); old.goto(BASE + "#/" + gone); old.wait_for_selector(".night", timeout=40000); old.close()
    first = page.inner_text(".mom .tbl tbody tr")
    page.eval_on_selector('[data-w="grants"]', "e => { e.value = 60; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    page.eval_on_selector('[data-w="size"]', "e => { e.value = 0; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    check(page.inner_text(".mom .tbl tbody tr") != first, "moving the weights does not re-rank")
    # ---- the sky's horizon filters, and the map's list follows the map --------------------------------
    page.goto(BASE + "#/sky")
    page.wait_for_selector('.sky-metros [data-m="houston"]')
    page.click('.sky-metros [data-m="houston"]')
    page.wait_for_timeout(500)
    check("m=houston" in page.url, "picking a metro on the horizon does not filter")
    # filters that leave a readable number of stars draw a figure; larger sets say why they do not
    page.goto(BASE + "#/sky?i=space"); page.wait_for_selector(".night-note")
    check("Lines join tracked startups in Space" in page.inner_text(".night-note"), "the sky does not draw a figure for a small industry")
    page.goto(BASE + "#/sky?i=ai-software"); page.wait_for_function("document.querySelector('.night-note')?.textContent.includes('too many to join')")
    page.goto(BASE + "#/sky?i=energy-climate&m=dallas-fort-worth&v=central-texas-angel-network&y=2018-2024"); page.wait_for_selector("[data-clear]")
    check(page.evaluate("document.querySelector('[data-clear]').getBoundingClientRect().right <= document.querySelector('#theme').getBoundingClientRect().left"), "the filter bar runs under the theme button")
    page.fill("#q", "zzqx"); page.wait_for_timeout(200)
    check(page.locator("#q-results li[data-i]").count() == 0, "a search for nonsense returns results")
    page.fill("#q", "saronic"); page.wait_for_timeout(200)
    check(all("saronic" in t.lower() for t in page.locator("#q-results li[data-i]").all_inner_texts()), "a search returns names that do not match")
    page.fill("#q", "")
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
    # a mid-width window folds the sidebar to icons
    mid = b.new_context(viewport={"width": 1100, "height": 760}).new_page()
    watch(mid, "mid")
    for v in ("map", "startups", "sky"):
        mid.goto(BASE + "#/" + v)
        mid.wait_for_selector("body.ready")
        mid.wait_for_timeout(1500)
        over = mid.evaluate("document.querySelector('#main').scrollWidth - document.querySelector('#main').clientWidth")
        check(over <= 1, f"mid {v}: main scrolls sideways by {over}px")
        if OUT:
            mid.screenshot(path=str(OUT / f"mid-{v}.jpg"), type="jpeg", quality=70)
    phone = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True).new_page()
    watch(phone, "phone-nav")
    phone.goto(BASE + "#/startups"); phone.wait_for_selector("#filters-toggle"); phone.click("#filters-toggle")
    for k in "ymisvc":
        phone.click(f'[data-f="{k}"]'); box = phone.locator(".pop").bounding_box()
        check(box and box["y"] >= 0 and box["y"] + box["height"] <= phone.viewport_size["height"], f"phone: the {k} filter menu opens off the screen")
        phone.click(f'[data-f="{k}"]')
    phone.click('[data-f="i"]')
    phone.click('[data-f="i"]')
    phone.goto(BASE + "#/map")
    phone.wait_for_selector(".atlas-list li[data-i]", timeout=30000)
    check(phone.locator(".rail a:visible").count() == 4, "phone: the bar should show four views and More")
    phone.click(".rail .more")
    check(phone.locator(".rail a:visible").count() == 12, "phone: More does not show every view")
    if OUT:
        phone.screenshot(path=str(OUT / "phone-more.jpg"), type="jpeg", quality=70)
    phone.keyboard.press("Escape")
    small = phone.evaluate("[...document.querySelectorAll('.rail a:not(.sec), .rail .more')].filter(e => { const r = e.getBoundingClientRect(); return r.width < 44 || r.height < 44; }).length")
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
        inner.locator(".night-list [data-v]").first.wait_for(timeout=30000)
        inner.locator('a[href*="startups"]').first.click()
        inner.locator(".tbl tbody tr a.name").first.click()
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
