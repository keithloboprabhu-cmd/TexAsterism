"""The opening: plays once a visit on the front page, a click or key ends it, and it never stands in the way."""


def run(b, base, check, watch, notes):
    def fresh(**k):
        c = b.real_context(viewport={"width": 1280, "height": 800}, **k)
        g = c.new_page()
        watch(g, "opening")
        return g
    gone = "!document.getElementById('opening')"
    g = fresh()
    g.goto(base)
    check(g.locator("#opening").count() == 1, "the opening does not play on a first visit")
    g.wait_for_function(gone, timeout=12000)
    notes["opening_over_ms"] = round(g.evaluate("performance.now()"))
    g.wait_for_selector(".explore .cap")
    check(g.evaluate("getComputedStyle(document.querySelector('.brand')).visibility") == "visible", "the logo is missing after the opening")
    g.reload()
    check(g.locator("#opening").count() == 0, "the opening plays twice in one visit")
    g.wait_for_selector(".explore .cap")
    g.click(".brand")                                                       # the logo plays it again
    g.wait_for_selector("#opening", state="attached", timeout=5000)
    g.keyboard.press("Escape")
    g.wait_for_function(gone, timeout=1500)
    here = g.url
    g.click(".brand")
    g.wait_for_selector("#opening", state="attached", timeout=5000)
    g.mouse.click(1180, 30)                                                 # ends the opening, and presses nothing beneath it
    g.wait_for_function(gone, timeout=1500)
    check(g.url == here and g.locator("dialog[open]").count() == 0, "a click on the opening reached the page under it")
    for tail, k in (("#/explore?a.industry=space", {}), ("#/insights", {}), ("", {"reduced_motion": "reduce"})):
        h = fresh(**k)
        h.goto(base + tail)
        check(h.locator("#opening").count() == 0, f"the opening plays where it should not: {tail or 'reduced motion'}")
        h.context.close()
    g.context.close()
