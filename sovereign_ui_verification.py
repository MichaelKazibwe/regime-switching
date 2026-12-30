"""Local, sequential visual acceptance. Requires the development preview and reference server."""

from pathlib import Path
from playwright.sync_api import sync_playwright
import json
import os
import time
import hashlib

from PIL import Image, ImageChops


def main():
    os.umask(0o077)
    root = Path("var/adoption")
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(Path("var/v1-qa-webkit").resolve())
    base = "http://localhost:8501"
    engine = os.environ.get("BROWSER", "chromium")
    with sync_playwright() as pw:
        b = getattr(pw, engine).launch()
        root.mkdir(parents=True, exist_ok=True)
        page = b.new_page(reduced_motion="reduce")
        page.goto("http://127.0.0.1:8765")
        pages = page.evaluate("Object.keys(pages)")
        modes = page.evaluate("modes")
        order = {
            k: next(
                (n for n, m in modes.items() if m["home"] == k),
                next(
                    (
                        n
                        for n, m in modes.items()
                        if any(k in g[1] for g in m["groups"])
                    ),
                    "Macro",
                ),
            )
            for k in pages
        }
        (root / "routes.json").write_text(json.dumps(order))
        for w, h in [(1440, 900), (1280, 800), (768, 1024), (390, 844)]:
            page.set_viewport_size(dict(width=w, height=h))
            for k, m in order.items():
                page.evaluate("([m,k])=>{changeMode(m);go(k)}", [m, k])
                page.screenshot(
                    path=root / "golden" / f"{w}-{k}.png", animations="disabled"
                )
            print(w, flush=True)
        for m in modes:
            for t in page.evaluate("Object.keys(themes)"):
                page.evaluate("([m,t])=>{changeMode(m);theme=t;render()}", [m, t])
                page.screenshot(
                    path=root / "golden" / f"{m}-{t}.png", animations="disabled"
                )

        fixture = page.evaluate("({holdings,regime,stats,candidates})")
        page.close()

        def wait_until(expression, timeout=12000):
            deadline = time.monotonic() + timeout / 1000
            while not p.evaluate(expression):
                if time.monotonic() > deadline:
                    raise TimeoutError(expression)
                p.wait_for_timeout(100)

        p = b.new_page(reduced_motion="reduce")
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)[:150]))
        p.on(
            "response",
            lambda r: errors.append(str(r.status) + r.url) if r.status >= 400 else None,
        )
        p.set_default_timeout(12000)
        p.on(
            "console",
            lambda msg: errors.append(msg.text[:150]) if msg.type == "error" else None,
        )
        start = time.perf_counter()
        p.goto(base + "/")
        assert p.url.startswith(base + "/login")
        a = dict(
            s.split(": ", 1)
            for s in Path("var/development-preview/login.txt").read_text().splitlines()
            if ": " in s
        )
        for label in ("Username", "Password"):
            p.get_by_label(label, exact=True).fill(a[label])
        p.get_by_role("button", name="Sign in", exact=True).click()
        try:
            p.wait_for_selector("#main .grid", timeout=45000)
            print(p.url, errors, p.locator(".date").inner_text(), flush=True)
            ready = time.perf_counter() - start
            assert p.url == base + "/"
            wait_until("!pending", timeout=60000)
            assert p.evaluate(
                "workspaceSnapshot?.revision===w.research_id && reportSnapshot?.market_session===session && !!operationsSnapshot?.scheduler"
            )
            p.evaluate("go('atlas')")
            assert p.locator("#region option").count() == 177
            wait_until("document.querySelector('.mapcanvas')._countries?.length===177")
            canvas = p.locator(".mapcanvas")
            box = canvas.bounding_box()
            scale = min((box["width"] - 4) / 360, (box["height"] - 4) / 180)
            canvas.click(
                position={
                    "x": box["width"] / 2 + 32.5 * scale,
                    "y": box["height"] / 2 - 1.5 * scale,
                }
            )
            assert p.input_value("#region") == "Uganda"
            assert "6.33%" in p.inner_text("main")
            p.click("#atlas-zoom")
            assert p.inner_text("#atlas-zoom") == "World view"
            p.screenshot(path=root / "uganda-zoom.png")
            p.click("#atlas-zoom")
            p.screenshot(path=root / "uganda.png")
            p.select_option("#region", label="United States")
            p.evaluate("go('portfolio')")
            assert "Adaptive aggregate" in p.inner_text("main")
            assert p.locator("main table").count() >= 5
            assert "Archived planning portfolios" in p.inner_text("main")
            p.click("#uganda-fx-panel summary")
            p.fill("#uganda-fx-amount", "400000")
            p.fill("#uganda-fx-rate", "4000")
            p.click("#uganda-fx-submit")
            p.wait_for_selector("#uganda-fx-result dd")
            assert "USD 100.00" in p.inner_text("#uganda-fx-result")
            p.click("#uganda-fx-panel summary")
            p.evaluate("go('markets')")
            assert "SPY" in p.inner_text("main")
            p.evaluate("go('workspace')")
            assert p.locator('main a[href^="/classic#"]').count() == 14
            p.click("#classic")
            p.wait_for_selector("#workspace-search", timeout=45000)
            p.click('a[href="/"]')
            wait_until("typeof ready!=='undefined' && ready && !pending", timeout=60000)
            print(
                "Root, Uganda, mandate, prices and specialist routes passed", flush=True
            )
            order = json.loads((root / "routes.json").read_text())
            modes = p.evaluate("modes")
            assert len(order) == len(p.evaluate("Object.keys(pages)")) == 19
            assert p.evaluate("holdings.length && regime.length===4 && stats.length>0")
            results = {}

            def snap(key, folder=engine):
                f = root / folder / (key + ".png")
                p.screenshot(path=f, animations="disabled")
                a = Image.open(root / "golden" / f.name).convert("RGB")
                c = Image.open(f).convert("RGB")
                assert a.size == c.size
                d = ImageChops.difference(a, c)
                count = sum(d.convert("L").histogram()[1:])
                pair = Image.new("RGB", (2 * c.width, c.height))
                pair.paste(a)
                pair.paste(c, (a.width, 0))
                (root / "pairs").mkdir(exist_ok=True)
                if folder == "chromium":
                    pair.save(root / "pairs" / f.name)
                results[key] = [
                    round(count / (a.width * a.height), 4),
                    p.evaluate("document.documentElement.scrollWidth-innerWidth"),
                ]

            for w, h in [(1440, 900), (1280, 800), (768, 1024), (390, 844)]:
                p.set_viewport_size(dict(width=w, height=h))
                for k, m in order.items():
                    p.evaluate("([m,k])=>{changeMode(m);go(k)}", [m, k])
                    assert p.locator("h1").count() == 1, k
                    snap(f"{w}-{k}")
                print(w, errors[:4], flush=True)
            for m in modes:
                for theme in p.evaluate("Object.keys(themes)"):
                    p.evaluate("([m,t])=>{changeMode(m);theme=t;render()}", [m, theme])
                    snap(f"{m}-{theme}")
            p.set_viewport_size(dict(width=1440, height=900))
            for k, m in order.items():
                p.evaluate("([m,k])=>{changeMode(m);go(k)}", [m, k])
                for v in p.locator("[data-tab]").evaluate_all(
                    "xs=>xs.map(x=>x.dataset.value)"
                ):
                    p.locator('[data-tab][data-value="' + v + '"]').first.click()
                for selector in ["#asset-select", "#region", "#sort"]:
                    if p.locator(selector).count():
                        for j in range(p.locator(selector + " option").count()):
                            p.select_option(selector, index=j)
                        p.select_option(selector, index=0)
                assert not any(
                    i in p.inner_text("main") for i in ["NaN", "undefined", "null%"]
                ), k
            p.select_option("#depth", "Expert")
            p.select_option("#theme", "Arctic Platinum")
            p.evaluate("go('strategies')")
            wait_until("document.querySelector('[data-chart=scatter]')._points?.length")
            pt = p.evaluate("document.querySelector('[data-chart=scatter]')._points[0]")
            p.locator("[data-chart=scatter]").click(
                position={"x": pt["x"], "y": pt["y"]}
            )
            assert p.is_visible("#inspector")
            p.keyboard.press("Escape")
            p.select_option("#depth", "Professional")
            p.locator("[data-mode=Wealth]").first.click()
            for k, v in [
                ("rate", "0"),
                ("monthly", "100"),
                ("capital", "200"),
                ("years", "2"),
            ]:
                p.fill("#plan-" + k, v)
            assert p.inner_text("#wealth-total") == "$2,600"
            p.fill("#plan-rate", "-5")
            assert p.inner_text("#wealth-total") != "$2,600"
            p.keyboard.press("Control+k")
            p.fill("#query", "allocation")
            p.fill("#query", "Capital Architecture")
            p.locator("#results button").first.click()
            for tab in ["Risk", "Flow", "DNA", "Capital"]:
                p.locator('[data-value="' + tab + '"]').click()
            p.locator("[data-act=inspect]").click()
            assert p.locator("#inspector").is_visible()
            p.keyboard.press("Escape")
            p.locator("[data-act=focus]").click()
            p.keyboard.press("Escape")
            p.locator("[data-act=save]").click()
            p.reload()
            p.wait_for_selector("[data-act=save]")
            assert "Saved" in p.inner_text("[data-act=save]")
            p.locator("[data-act=save]").click()
            p.evaluate("go('reports')")
            with p.expect_download() as dl:
                p.locator("a[download]").click()
            assert dl.value.path().read_bytes().startswith(b"%PDF")
            p.click(".top-search")
            assert p.is_visible("#query")
            p.keyboard.press("Escape")
            p.evaluate("go('scenario')")
            assert p.locator("input[type=range]:disabled").count() == 3
            p.go_back()
            wait_until("page==='reports'")
            p.go_forward()
            wait_until("page==='scenario'")
            wait_until("!pending", timeout=60000)
            p.route("**/api/weekly", lambda route: route.fulfill(json={}))
            p.evaluate("async ()=>{await refreshResearch();go('portfolio')}")
            assert p.is_visible("[data-refresh]")
            p.unroute("**/api/weekly")
            p.click("[data-refresh]")
            wait_until("!pending && holdings.length>0", timeout=45000)
            audit = Path("var/sovereign/evidence/axe.min.js")
            assert (
                hashlib.sha256(audit.read_bytes()).hexdigest()
                == "880970c081707360e64f34cea25ff91892f5bc95675b0776925b9709dd8a68bb"
            )
            findings = {}
            p.evaluate(audit.read_text())
            for k, m in order.items():
                p.evaluate("([m,k])=>{changeMode(m);go(k)}", [m, k])
                for palette in p.evaluate("Object.keys(themes)"):
                    p.evaluate("t=>{theme=t;render()}", palette)
                    problems = p.evaluate(
                        "async ()=>{const r=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']},resultTypes:['violations']});return r.violations.map(v=>[v.id,v.nodes.slice(0,5).map(n=>n.target[0]),v.nodes[0].failureSummary])}"
                    )
                    if problems:
                        findings[k + "-" + palette] = problems

            (root / "accessibility.json").write_text(json.dumps(findings, indent=2))
            print("axe", list(findings), flush=True)
            p.evaluate("()=>{view={};sort='CAGR'}")
            # Test context only. Replace shared chart inputs after authenticated checks.
            p.evaluate(
                "f=>{holdings=f.holdings;regime=f.regime;stats=f.stats;candidates=f.candidates;view={};sort='CAGR';selectedAsset='';plan={capital:100000,monthly:500,rate:6,years:10}}",
                fixture,
            )
            live = results
            results = {}
            for k, m in order.items():
                p.evaluate("([m,k])=>{changeMode(m);go(k)}", [m, k])
                snap(f"1440-{k}", "controlled")
            (root / "controlled.json").write_text(json.dumps(results, indent=2))
            results = live
            assert not findings and not any(v[1] for v in results.values())
            print(
                "overflows",
                [(k, v) for k, v in results.items() if v[1]],
                errors[:5],
                flush=True,
            )
            (root / (engine + "-results.json")).write_text(
                json.dumps(
                    dict(seconds=ready, screens=results, errors=errors), indent=2
                )
            )
            assert not errors
        finally:
            print("errors", errors[:4], p.url, flush=True)
            if p.locator("#logout").count():
                p.locator("#logout").click()
                p.wait_for_url(base + "/login")
            b.close()


if __name__ == "__main__":
    main()
