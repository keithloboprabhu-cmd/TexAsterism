"""The record at a moment, in Explore: every number against a plain count of core.json, the control by mouse and by keyboard,
the address, reduced motion, and the time a frame takes while it plays. Run by browse.py (--only years)."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAV = """() => { window.F = []; let l = performance.now(); const f = t => { F.push(t - l); l = t; requestAnimationFrame(f); }; requestAnimationFrame(f); }"""


def counts(core, day, metro=None):
    """Startups with a record dated by a day, and the equity dated by it, from the raw rows."""
    cos = [dict(zip(core["companies"]["cols"], r)) for r in core["companies"]["rows"]]
    rows = {k: [dict(zip(core[k]["cols"], r)) for r in core[k]["rows"]] for k in ("rounds", "grants", "exits")}
    first = {}
    for k in rows:
        for r in rows[k]:
            if r["date"]:
                first[r["c"]] = min(r["date"], first.get(r["c"], "9999"))
    ok, n = set(), 0
    for i, c in enumerate(cos):
        if c["label"] > 1 or (metro and core["metros"][c["metro"]]["key"] != metro):
            continue
        e, y = first.get(i), c["first_seen"]
        start = f"{y}-12-31" if y and (not e or int(e[:4]) > y) else e
        if start and start <= day:
            ok.add(i)
    return len(ok), sum(r["amount"] or 0 for r in rows["rounds"] if r["c"] in ok and r["kind"] == "equity" and r["date"] and r["date"] <= day)


def money(n):
    return f"${n / 1e9:.1f}B" if n >= 1e9 else f"${n / 1e6:.0f}M" if n >= 1e8 else f"${n / 1e6:.1f}".removesuffix(".0") + "M"


def run(b, base, check, notes, shots=None):
    core = json.loads((ROOT / "site/data/core.json").read_text())

    def page(w=1440, h=900, theme="dark", **k):
        c = b.new_context(viewport={"width": w, "height": h}, is_mobile=w == 390, has_touch=w == 390, **k)
        c.add_init_script(f"try {{ localStorage.setItem('wc-theme', '{theme}') }} catch (e) {{}}")
        g = c.new_page()
        g.on("pageerror", lambda e: check(False, f"years: script error: {e}"))
        return g

    def go(g, hash_):
        g.goto("about:blank")
        g.goto(base + "#/" + hash_)
        g.wait_for_selector(".years:not([hidden]) output")
        g.wait_for_timeout(500)

    num = lambda t: int(re.sub(r"\D", "", t) or 0)  # noqa: E731
    g = page()
    # an old link to a year, a quarter, and each arrangement: the numbers are those of the day the bar names
    for param, day, said in (("2019", "2019-12-31", "Dec 31, 2019"), ("2016-q2", "2016-06-30", "Jun 30, 2016")):
        for lens in ("", "&lens=map", "&lens=table"):
            for metro in (None, "austin"):
                go(g, f"explore?{f'a.metro={metro}&' if metro else ''}year={param}{lens}")
                n, eq = counts(core, day, metro)
                t = g.locator(".tally").inner_text()
                check(g.locator(".years output").inner_text() == said and f"{n:,} startups" in t and money(eq) in t, f"{param}{lens} {metro}: shows “{t}”, the records dated by then are {n:,} and {money(eq)}")
        go(g, f"explore?year={param}")
        got = sum(num(x) for x in g.locator(".mlabel span").all_inner_texts())
        check(0 < got <= counts(core, day)[0], f"{param}: the metros under the sky hold {got}")
    # the list behind a number holds nothing later
    g.locator('.tally [data-open="eq"]').click()
    g.wait_for_selector(".records[open] li")
    years = [int(y) for y in re.findall(r"[A-Z][a-z]{2} \d{1,2}, (\d{4})", g.locator(".records ol").first.inner_text())]
    check(years and max(years) <= 2016 and "Jun 30, 2016" in g.locator(".records").inner_text(), "a list opened at a moment holds a later round, or does not name the moment")
    g.keyboard.press("Escape")
    # by keyboard: a quarter, a year, the ends, play and pause; the address follows
    go(g, "explore?year=2016-q2")
    g.focus(".years input")
    for key, want in (("ArrowRight", "2016-q3"), ("PageUp", "2017-q3"), ("PageDown", "2016-q3"), ("ArrowLeft", "2016-q2"), ("Home", "2010-q1")):
        g.keyboard.press(key)
        g.wait_for_function("w => new URLSearchParams(location.hash.split('?')[1]).get('year') === w", arg=want, timeout=4000)
    g.keyboard.press(" ")
    g.wait_for_timeout(1500)
    g.keyboard.press(" ")
    at = g.locator(".years output").inner_text()
    g.wait_for_timeout(700)
    check(at == g.locator(".years output").inner_text() and at not in ("Mar 31, 2010", "Today"), "Space does not play and pause")
    check(g.evaluate("document.activeElement.matches('.years input')"), "the keyboard loses its place while it plays")
    g.keyboard.press("End")
    g.wait_for_function("!location.hash.includes('year=')")
    n = sum(1 for r in core["companies"]["rows"] if r[core["companies"]["cols"].index("label")] < 2)
    check(g.locator(".years output").inner_text() == "Today" and f"{n:,} startups" in g.locator(".tally").inner_text(), "the last stop is not today's record")
    # a filter changed at a moment keeps the moment, and so does another arrangement
    go(g, "explore?a.metro=austin&year=2018")
    g.locator('[data-without="metros"]').click()
    g.wait_for_function("!location.hash.includes('metro')")
    check("year=2018" in g.url, "changing a filter loses the moment")
    g.locator('[data-lens="table"]').click()
    g.wait_for_selector(".table tbody tr")
    check("year=2018" in g.url and g.locator(".years").is_visible(), "changing the arrangement loses the moment")
    check(not re.search(r"(2019|202\d)", g.locator(".table tbody").inner_text()), "the table at the end of 2018 shows a later date")
    g.locator(".years [data-stop]").click()
    g.wait_for_function("!location.hash.includes('year=')")
    check(g.locator(".years").is_hidden(), "the way back to today leaves the bar up")
    check(g.locator("[data-stop]").count() == 0 or len(g.locator(".years").inner_text().split()) < 4, "the time control explains itself")
    # reduced motion: it steps, and nothing glides between steps
    r = page(reduced_motion="reduce")
    r.goto(base + "#/explore")
    r.wait_for_selector("[data-play]")
    r.click("[data-play]")
    r.wait_for_timeout(1700)
    moving = r.evaluate("import('./js/stage.js').then(m => m.stage.T.dur)")
    check(r.locator(".years output").inner_text() != "Mar 31, 2010" and moving == 0, "with reduced motion the sky glides, or stands still")
    # frames while it plays
    f = page()
    f.goto(base + "#/explore")
    f.wait_for_selector("[data-play]")
    f.wait_for_timeout(1200)
    f.evaluate(NAV)
    f.click("[data-play]")
    f.wait_for_timeout(5000)
    mid, p95 = f.evaluate("() => { const a = F.slice(5).sort((x, y) => x - y); return [a[a.length >> 1], a[Math.floor(a.length * .95)]]; }")
    notes["years_frame_ms"] = [round(mid, 1), round(p95, 1)]
    check(mid < 25, f"half the frames take over {mid:.0f} ms while the years play")
    if shots:
        for w, h in ((1440, 900), (1360, 768), (1024, 768), (390, 844)):
            for theme in ("dark", "light"):
                s = page(w, h, theme)
                go(s, "explore?year=2019")
                s.screenshot(path=f"{shots}/years-{w}-{theme}.png")
                s.context.close()
