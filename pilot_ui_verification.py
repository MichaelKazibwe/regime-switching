"""Read-only local pilot visual checks. Use only a private, disposable browser context."""

import argparse
import csv
import fcntl
import hashlib
import json
import math
import os
import statistics
from pathlib import Path
import subprocess
import tempfile
import time


BASE = "http://localhost:8501"
CONTRAST = r"""root=>{
 const colors=s=>s.match(/[\d.]+/g)?.map(Number);
 const lum=c=>c.slice(0,3).map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((a,v,i)=>a+v*[.2126,.7152,.0722][i],0)
 const issues=new Map();let total=0;
 for(const el of root.querySelectorAll('*')){
   if(!el.offsetWidth||el.matches('svg *,option,:disabled')||!Array.from(el.childNodes).some(n=>n.nodeType===3&&n.textContent.trim()))continue;
   const s=getComputedStyle(el),fg=colors(s.color);
   let node=el,bg;
   while(node){
     const p=getComputedStyle(node);bg=colors(p.backgroundColor);
     if(p.backgroundImage!=='none'||!bg||bg[3]>0&&bg[3]<1){bg=null;break}
     if(bg[3]!==0)break;
     node=node.parentElement;
   }
   if(!bg||!node||!fg)continue;
   total++;
   const a=lum(fg),b=lum(bg),ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
   const threshold=parseFloat(s.fontSize)>=(Number(s.fontWeight)>=700?18.67:24)?3:4.5;
   if(ratio<threshold){
     const key=el.tagName+'.'+el.className+' in '+el.parentElement.className+' '+s.color+' on '+bg.join(',');
     issues.set(key,ratio.toFixed(2));
   }
 }
 return [total,Object.fromEntries(issues)];
}
"""


def reconcile_reference(payload, csv_path, drawdown):
    """Rebuild the view from dated observations, without using labels as values."""
    data = payload["growth_resilience"]["chart"]
    dates = data["dates"]
    with csv_path.open(newline="") as stream:
        reader = csv.reader(stream)
        name = "drawdown" if drawdown else "return"
        assert next(reader) == [
            "date",
            f"Growth & Resilience {name} decimal",
            f"60/40 US {name} decimal",
        ]
        rows = list(reader)
    assert len(rows) >= 2
    start = dates.index(rows[0][0])
    assert [row[0] for row in rows] == dates[start:]
    for j, key in enumerate(("Growth & Resilience", "60/40 US"), 1):
        multiples = data["series"][key][start:]
        assert len(multiples) == len(rows)
        anchor = multiples[0]
        for obs, row in zip(multiples, rows, strict=True):
            assert len(row) == 3 and math.isfinite(obs) and obs > 0
            if drawdown:
                anchor = max(anchor, obs)
            assert math.isclose(
                float(row[j]), (obs - anchor) / anchor, abs_tol=1e-12, rel_tol=0
            )
    return len(rows)


def run(engine, root):
    from playwright.sync_api import sync_playwright, expect
    from pilot_server import shell

    if not __debug__:
        raise RuntimeError("Visual verification requires enabled Python assertions")
    base = BASE
    phase = "after"
    out = root / phase
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (root / "responsive").mkdir(mode=0o700)
    (root / "test-results").mkdir(mode=0o700)
    account = dict(
        x.split(": ", 1)
        for x in Path("var/development-preview/login.txt").read_text().splitlines()
        if ": " in x
    )
    result = dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        views={},
        errors=[],
        http=[],
        expected=hashlib.sha256(shell()).hexdigest(),
    )
    groups = {
        "decision-home": "home",
        "weekly": "portfolios",
        "dynamic": "portfolios",
        "growth": "portfolios",
        "proposal-analysis": "analysis",
        "benchmark": "analysis",
        "macro": "analysis",
        "news": "intelligence",
        "overview": "research",
        "portfolio": "research",
        "engines": "research",
        "performance": "research",
        "risk": "research",
        "observations": "research",
    }
    with tempfile.TemporaryDirectory() as app_data, sync_playwright() as pw:
        b = getattr(pw, engine).launch(
            headless=True,
            **(
                {"env": {**os.environ, "MOZ_APP_DATA": app_data}}
                if engine == "firefox"
                else {}
            ),
        )
        page = b.new_page(
            viewport=dict(width=1440, height=1000),
            locale="en-US",
            reduced_motion="reduce",
        )
        locate = page.locator
        page.set_default_timeout(12000)
        page.on("pageerror", lambda e: result["errors"].append(type(e).__name__))
        page.on(
            "response",
            lambda r: (
                result["http"].append([r.status, r.url.split("?")[0][:65]])
                if r.status >= 400
                else None
            ),
        )
        try:
            page.goto(base + "/login")
            if page.url != base + "/login":
                raise RuntimeError("Unexpected login origin")
            page.get_by_label("Username", exact=True).fill(account["Username"].strip())
            page.get_by_label("Password", exact=True).fill(account["Password"].strip())
            start = time.perf_counter()
            page.get_by_role("button", name="Sign in", exact=True).click()
            locate("#classic").click(timeout=30000)
            expect(locate("#workspace-search")).to_be_visible(timeout=30000)
            result["served"] = locate("meta[name=pilot-ui-revision]").get_attribute(
                "content"
            )
            def read_evidence(path):
                # Use the signed-in browser's cookie policy on all three engines.
                assert path in {"/api/ui-revision", "/api/dashboard", "/api/workspace", "/api/macro-monitor"}
                return page.evaluate(
                    """async path => {
                        const reply = await fetch(path, {
                            credentials: 'same-origin', cache: 'no-store',
                            redirect: 'error', signal: AbortSignal.timeout(30000)
                        });
                        if (!reply.ok) throw Error(path + ' HTTP ' + reply.status);
                        return reply.json();
                    }""",
                    path,
                )

            result["revision_api"] = read_evidence("/api/ui-revision")["revision"]
            result["match"] = (
                result["expected"] == result["served"] == result["revision_api"]
            )
            print("Source matches", result["match"], flush=True)
            expect(locate("#reporting-metrics dd").first).to_be_visible(timeout=30000)
            result["signInToMetricsMs"] = round((time.perf_counter() - start) * 1000)
            close = locate(".close-monitor strong")
            expect(close).to_be_visible(timeout=30000)
            expect(close).not_to_contain_text("Checking", timeout=30000)
            result["referenceClose"] = close.inner_text()
            if result["referenceClose"].startswith("Market close"):
                for symbol in ("SPY", "IEF", "GLD"):
                    expect(locate(".close-monitor span")).to_contain_text(symbol + " $")
            print("Reference panel", result["referenceClose"], flush=True)
            result["defaultNight"] = locate("body").evaluate(
                "e=>e.classList.contains('night')"
            )
            expect(locate("#decision-title")).to_be_visible(timeout=20000)
            result["metricsSha256"] = hashlib.sha256(
                locate("#reporting-metrics").inner_text().encode()
            ).hexdigest()
            result["proposalSha256"] = hashlib.sha256(
                locate("#decision-brief-facts").inner_text().encode()
            ).hexdigest()
            result["shellBytes"] = len(shell())
            result["contrast"] = {}
            result["flows"] = {}
            result["mobile"] = {}

            def snap(dest):
                page.screenshot(
                    path=dest,
                    mask=[
                        locate("#pilot-account"),
                        locate("input[type=email]"),
                        locate("#decision-saved-reviews"),
                    ],
                    mask_color="#52617d",
                )

            result["briefings"] = {}
            expect(locate("#executive-regime")).not_to_contain_text("Checking", timeout=15000)
            if locate("#regime-compass").is_visible():
                locate("#regime-compass summary").click()
                probabilities = locate("#regime-compass meter").evaluate_all(
                    "meters=>meters.map(m=>m.value)"
                )
                assert probabilities and abs(sum(probabilities) - 1) <= 1e-6
                result["compass_states"] = len(probabilities)
                locate("#regime-compass summary").scroll_into_view_if_needed()
                snap(out / "compass.png")
                locate("#regime-compass summary").click()
                page.evaluate("window.scrollTo(0,0)")
            locate("#open-directory").focus()
            page.keyboard.press("Enter")
            expect(locate("#workspace-directory")).to_be_visible()
            page.keyboard.press("Tab")
            assert locate("#workspace-directory").evaluate(
                "e=>e.contains(document.activeElement)"
            )
            page.keyboard.press("Escape")
            expect(locate("#open-directory")).to_be_focused()
            result["keyboard_directory"] = True
            result["atmospheres"] = {}
            for mode, palette in zip(
                ["Macro", "Wealth", "Research", "Institutional", "Quant"],
                ["atlas", "ivory", "atlas", "midnight", "carbon"], strict=True
            ):
                locate(".mode-list").get_by_text(mode, exact=True).click()
                expect(locate("body")).to_have_attribute("data-atmosphere", palette)
                expect(locate(".si-desk article")).to_have_count(2)
                result["briefings"][mode] = locate(".si-desk button").all_text_contents()
                assert hashlib.sha256(
                    locate("#decision-brief-facts").inner_text().encode()
                ).hexdigest() == result["proposalSha256"]
                snap(out / ("mode-" + mode + ".png"))
            assert len({tuple(v) for v in result["briefings"].values()}) == 5
            locate(".mode-list button").first.click()
            for palette in ["ivory", "carbon", "midnight", "platinum", "atlas"]:
                locate("#open-directory").click()
                locate("#si-atmosphere").select_option(palette)
                page.keyboard.press("Escape")
                expect(locate("body")).to_have_attribute("data-atmosphere", palette)
                assert hashlib.sha256(
                    locate("#decision-brief-facts").inner_text().encode()
                ).hexdigest() == result["proposalSha256"]
                result["atmospheres"][palette] = locate(".sovereign").evaluate(CONTRAST)
                snap(out / ("theme-" + palette + ".png"))
            for level, count in [("Explorer", 1), ("Expert", 3), ("Professional", 2)]:
                locate("#open-directory").click()
                locate("#si-expertise").select_option(level)
                page.keyboard.press("Escape")
                locate("#inspect-view").click()
                expect(locate(".si-inspector p")).to_have_count(count)
                snap(out / ("depth-" + level + ".png"))
                page.keyboard.press("Escape")
            assert not any(v[1] for v in result["atmospheres"].values())

            audit = os.environ.get("REGIME_AXE_PATH")
            if audit:
                axe = Path(audit).read_bytes()
                if hashlib.sha256(axe).hexdigest() != (
                    "880970c081707360e64f34cea25ff91892f5bc95675b0776925b9709dd8a68bb"
                ):
                    raise ValueError("Expected axe-core 4.10.3")
                page.evaluate(axe.decode())
                result["accessibility"] = {}

            def audit_view(name):
                result["accessibility"][name] = page.evaluate(
                    """async () => {
                        const tags = ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'];
                        const report = await axe.run(document, {
                            runOnly:{type:'tag',values:tags}, resultTypes:['violations']
                        });
                        return {violations:report.violations.map(v=>({
                            rule:v.id, nodes:v.nodes.map(n=>n.target)
                        })),passes:report.passes.length,
                        incomplete:report.incomplete.map(v=>v.id)};
                    }"""
                )

            def bookmark(panel, change, identity):
                box = panel.locator(".research-bookmarks")
                summary = box.locator("summary")
                summary.focus()
                page.keyboard.press("Enter")
                expect(box).to_have_attribute("open", "")
                before = identity()
                save = box.get_by_role("button", name="Save investigation")
                save.focus()
                page.keyboard.press("Enter")
                expect(box.get_by_role("status")).to_contain_text("Saved on this browser")
                change()
                assert identity() != before
                box.get_by_role("button", name="Restore", exact=True).press("Enter")
                expect(box.get_by_role("status")).to_contain_text("matching evidence")
                assert identity() == before
                box.get_by_role("button", name="Remove", exact=True).press("Enter")
                expect(box.get_by_role("button", name="Restore", exact=True)).to_be_disabled()
                summary.press("Enter")

            for theme in ["dark", "light"]:
                if (theme == "dark") != locate("body").evaluate(
                    "e=>e.classList.contains('night')"
                ):
                    locate("#theme-toggle").click()
                for view, group in groups.items():
                    locate(f'[data-hub="{group}"]').click()
                    locate(f'[data-view="{view}"]').click()
                    panel = locate(f'[data-panel="{view}"]')
                    expect(panel).to_be_visible(timeout=25000)
                    if view == "decision-home":
                        locate("#open-directory").click()
                        expect(locate("#workspace-directory")).to_be_visible()
                        locate("#density-choice").click()
                        locate("#density-choice").click()
                        page.keyboard.press("Escape")
                        expect(locate("#workspace-directory")).not_to_be_visible()
                        portfolios = read_evidence("/api/workspace")["portfolios"]
                        current = locate("#decision-portfolio").input_value()
                        locate("#capital-dna summary").click()
                        expect(locate("#dna-peer option")).to_have_count(len(portfolios))
                        checked = 0
                        for peer in portfolios:
                            if peer == current:
                                continue
                            locate("#dna-peer").select_option(peer)
                            for basis in ("groups", "holdings", "risk"):
                                locate("#dna-basis").select_option(basis)
                                rows = locate("#dna-result tbody tr").evaluate_all(
                                    """rs=>rs.map(r=>[r.dataset.exposure,
                                    ...Array.from(r.querySelectorAll('td[data-value]'),
                                    c=>Number(c.dataset.value))])"""
                                )
                                for column, key in enumerate((current, peer), 1):
                                    expected = {}
                                    for asset in portfolios[key]["allocations"]:
                                        name = asset["bucket" if basis == "groups" else "symbol"]
                                        value = asset["risk_share" if basis == "risk" else "weight"]
                                        expected[name] = expected.get(name, 0) + value
                                    actual = {row[0]:row[column] for row in rows}
                                    assert len(actual) == len(rows) and expected.keys() <= actual.keys()
                                    assert math.isclose(sum(actual.values()), 1, abs_tol=1e-7)
                                    assert all(math.isclose(v, expected.get(k, 0), abs_tol=1e-12,
                                                            rel_tol=0) for k,v in actual.items())
                                expect(locate("#dna-result caption")).to_have_text(
                                    "Signed variance contribution" if basis == "risk"
                                    else "Proposed allocation"
                                )
                                tracks = locate("#dna-result .dna-track.signed")
                                expect(tracks).to_have_count(2 * len(rows) if basis == "risk" else 0)
                                if basis == "risk":
                                    bounds = tracks.evaluate_all(
                                        """nodes=>nodes.map(node=>{
                                            const bar=node.firstElementChild;
                                            return [Number(node.parentElement.dataset.value),
                                                parseFloat(bar.style.left),parseFloat(bar.style.width)];
                                        })"""
                                    )
                                    scale = max(1, max(abs(v) for v, _, _ in bounds))
                                    for value, start, width in bounds:
                                        assert abs(width - 50 * abs(value) / scale) < 0.0001
                                        assert abs(start + (width if value < 0 else 0) - 50) < 0.0001
                                checked += 1
                        result.setdefault("capital_dna", {})[theme] = checked
                        locate("#capital-dna summary").evaluate(
                            "e=>e.scrollIntoView({block:'start'})"
                        )
                        snap(out / (theme + "-capital-dna.png"))
                        locate("#dna-basis").select_option("changes")
                        expect(locate("#dna-peer")).to_be_disabled()
                        expect(locate("#dna-result")).not_to_contain_text("Waiting")
                        locate("#dna-basis").select_option("groups")
                        locate("#capital-dna summary").click()
                    if view == "weekly":
                        comparison = locate("#matched-comparison")
                        expect(comparison.locator("tbody tr")).to_have_count(
                            4, timeout=25000
                        )
                        with page.expect_download() as exported:
                            comparison.locator("button").click()
                        csv_path = root / (theme + "-comparison.csv")
                        exported.value.save_as(csv_path)
                        assert len(csv_path.read_text().splitlines()) == 5
                        lifecycle = locate("#weekly-model-lifecycle")
                        expect(lifecycle).to_be_visible()
                        if os.environ.get("REGIME_VERIFY_MODEL_REVIEW") == "1":
                            expect(lifecycle).to_contain_text("versioned studies")
                            lifecycle.locator("summary").first.click()
                            result.setdefault("lifecycle", {})[theme] = (
                                lifecycle.text_content()
                            )
                            lifecycle.locator("summary").first.click()
                        for horizon in ("short", "medium", "long", "aggregate"):
                            locate("#weekly-horizon").select_option(horizon)
                            evidence = locate("#weekly-evidence")
                            expect(evidence).to_contain_text("bp versus USD cash proxy")
                            expect(evidence.locator("meter")).to_have_count(3)
                            result.setdefault("cash_comparison", {})[
                                theme + horizon
                            ] = evidence.locator("section").first.text_content()
                    if view == "proposal-analysis":
                        expect(locate("#lookthrough-evidence")).to_be_attached()
                        evidence = read_evidence("/api/workspace")["portfolios"]
                        result["exposure_status"] = {
                            k: v["exposure_evidence"]["status"] for k, v in evidence.items()
                        }
                    if view == "macro":
                        machine = locate("#economic-time-machine")
                        expect(locate("#macro-vintage-date option").first).to_be_attached(timeout=30000)
                        monitor = read_evidence("/api/macro-monitor")
                        expect(machine).to_have_attribute("data-revision", monitor["monitor_id"])
                        quarter = locate("#macro-monitor-quarter").input_value()
                        observed = [r for r in monitor["rows"] if r["quarter"] == quarter]
                        for key in monitor["series"]:
                            locate("#macro-indicator").select_option(key)
                            locate("#macro-filter").select_option("release")
                            dates = [r["date"] for r in observed if
                                     r["series"][key]["update"] == "NEW_OR_REVISED"
                                     and r["series"][key]["status"] == "AVAILABLE"]
                            assert locate("#macro-vintage-date option").all_text_contents() == dates
                            locate("#macro-filter").select_option("all")
                        session = locate("#macro-vintage-date")
                        session.select_option(observed[-1]["date"])
                        bookmark(machine, lambda: session.select_option(observed[0]["date"]),
                                 session.input_value)
                        expect(locate("#macro-vintage")).to_contain_text(observed[-1]["date"])
                        result.setdefault("vintages", {})[theme] = len(observed)
                        machine.evaluate("e=>e.scrollIntoView({block:'start'})")
                        snap(out / (theme + "-vintages.png"))
                    if view == "engines":
                        arena = locate("#strategy-arena")
                        expect(arena).to_be_visible()
                        report = read_evidence("/api/dashboard")["training"]
                        strategies = report["strategies"]
                        expect(locate("#arena-first option")).to_have_count(len(strategies))
                        for index, strategy in enumerate(strategies):
                            locate("#arena-first").select_option(str(index))
                            locate("#arena-second").select_option(str((index + 1) % len(strategies)))
                            expect(locate("#arena-second option:disabled")).to_have_count(1)
                            for key in ["total_return", "volatility", "max_drawdown"]:
                                value = strategy["metrics"][key]
                                expect(arena.locator(f'[data-metric="{key}"] td').first).to_have_text(
                                    f"{value:.2%}"
                                )
                            for key, pos in [("Home", 0), ("End", -1)]:
                                locate("#arena-date").press(key)
                                point = strategy["history"][pos]
                                expect(locate("#arena-point strong")).to_have_text(point[0])
                                expect(locate("#arena-point span").first).to_contain_text(
                                    f"{point[1]:.4f}×"
                                )
                        bookmark(arena, lambda: locate("#arena-date").press("Home"),
                                 locate("#arena-date").input_value)
                        result.setdefault("arena", {})[theme] = len(strategies)
                        snap(out / (theme + "-arena.png"))
                    if view == "observations":
                        expect(locate("#observations-forecast")).to_contain_text(
                            "Prospective baseline Brier", timeout=15000
                        )
                        print(
                            locate("#observations-summary").inner_text()[:100],
                            locate("#observations-forecast").inner_text()[:390],
                            flush=True,
                        )
                    page.wait_for_timeout(440)
                    result["views"][theme + view] = [
                        page.evaluate(
                            "document.documentElement.scrollWidth-innerWidth"
                        ),
                        panel.locator("canvas:visible,svg:visible").count(),
                        panel.evaluate(
                            "e=>Array.from(e.querySelectorAll('select,input')).filter(x=>x.offsetWidth&&getComputedStyle(x).backgroundColor==='rgb(255, 255, 255)').length"
                        ),
                    ]
                    if audit:
                        audit_view(theme + view)
                        result.setdefault("zoom200", {})[theme + view] = page.evaluate(
                            """() => {
                                const root=document.documentElement;
                                const old=root.style.zoom;
                                try {
                                    root.style.zoom='2';
                                    return Math.max(0,root.scrollWidth-root.clientWidth);
                                } finally {root.style.zoom=old;}
                            }"""
                        )
                    result["contrast"][theme + view] = panel.evaluate(CONTRAST)
                    if engine == "chromium":
                        snap(out / (theme + "-" + view + ".png"))
                    if engine == "chromium":
                        page.set_viewport_size(dict(width=360, height=800))
                        page.wait_for_timeout(75)
                        result["mobile"][theme + view] = page.evaluate(
                            "document.documentElement.scrollWidth-innerWidth"
                        )
                        page.set_viewport_size(dict(width=1440, height=1000))
                locate("[data-hub=home]").click()
            if result["match"]:

                def verify(key, fn):
                    try:
                        fn()
                        result["flows"][key] = True
                    except Exception as e:
                        result["flows"][key] = type(e).__name__

                def chart():
                    if locate("#load-reference").is_visible():
                        locate("#load-reference").click()
                    expect(locate("#reference-panel")).to_be_visible(timeout=12000)
                    locate("#ref-range").select_option("1Y")
                    locate("#ref-mode").select_option("loss")
                    locate("#ref-chart").press("Home")
                    expect(locate("#ref-readout")).to_contain_text("0.00%")
                    with page.expect_download() as dl:
                        locate("#ref-export").click()
                    payload = read_evidence("/api/dashboard")
                    result["drawdownRows"] = reconcile_reference(
                        payload, dl.value.path(), True
                    )
                    if engine == "chromium":
                        locate("#executive-history").screenshot(
                            path=out / "reference.png"
                        )
                    locate("#ref-mode").select_option("return")
                    locate("#ref-range").select_option("ALL")
                    with page.expect_download() as dl:
                        locate("#ref-export").click()
                    result["returnRows"] = reconcile_reference(
                        payload, dl.value.path(), False
                    )
                    assert result["returnRows"] == len(
                        payload["growth_resilience"]["chart"]["dates"]
                    )

                    data = payload["growth_resilience"]["chart"]
                    for measure, n in (("rolling", 21), ("volatility", 63)):
                        locate("#ref-mode").select_option(measure)
                        locate("#ref-window").select_option(str(n))
                        with page.expect_download() as dl:
                            locate("#ref-export").click()
                        with dl.value.path().open() as stream:
                            entries = list(csv.reader(stream))[1:]
                        assert [row[0] for row in entries] == data["dates"][n:]
                        for col, key in enumerate(
                            ("Growth & Resilience", "60/40 US"), 1
                        ):
                            v = data["series"][key]
                            changes = [b / a - 1 for a, b in zip(v, v[1:])]
                            for i, row in enumerate(entries):
                                window = changes[i : i + n]
                                expected = (
                                    math.prod(1 + x for x in window) - 1
                                    if measure == "rolling"
                                    else statistics.stdev(window) * math.sqrt(252)
                                )
                                assert math.isclose(
                                    float(row[col]), expected, abs_tol=1e-10
                                )
                        result[measure + "Rows"] = len(entries)
                    with page.expect_download() as dl:
                        locate("#ref-image").click()
                    assert dl.value.path().read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
                    locate("#ref-mode").select_option("return")

                verify("comparison", chart)

                def currency():
                    locate("#workspace-currency").click()
                    locate("#uganda-fx-amount").fill("3750000")
                    locate("#uganda-fx-rate").fill("3750")
                    locate("#uganda-fx-submit").click()
                    expect(locate("#uganda-fx-result")).to_contain_text("USD 1000.00")
                    with page.expect_download() as dl:
                        locate("#uganda-fx-download").click()
                    assert (
                        json.load(open(dl.value.path()))["estimated_amount"]
                        == "1000.00"
                    )

                verify("currency", currency)

                def assets():
                    locate("[data-hub=research]").click()
                    expect(locate("#full-universe")).to_be_visible()
                    count = locate(".asset-tile").count()
                    locate("#full-universe").check()
                    assert locate(".asset-tile").count() >= count
                    locate("[data-view=portfolio]").click()
                    locate("#held-only").uncheck()
                    locate("#sort-symbol").click()
                    expect(locate("#sort-symbol").locator("..")).to_have_attribute(
                        "aria-sort", "ascending"
                    )
                    with page.expect_download() as dl:
                        locate("#download-csv").click()
                    assert dl.value.path().stat().st_size > 30
                    locate("[data-hub=home]").click()

                verify("holdings", assets)
                locate("[data-hub=home]").click()

                def choices():
                    for value in locate("#decision-portfolio option").evaluate_all(
                        "os=>os.map(o=>o.value)"
                    ):
                        locate("#decision-portfolio").select_option(value)
                        expect(locate("#proposal-strip strong")).to_have_count(4)
                    for value in ["firm", "government", "investor", "analyst"]:
                        locate("#decision-audience").select_option(value)
                    locate(".rail-toggle").click()
                    expect(locate(".rail-toggle")).to_have_attribute(
                        "aria-expanded", "false"
                    )
                    locate(".rail-toggle").click()

                verify("perspectives", choices)

                page.evaluate("window.scrollTo(0,0)")
                page.reload()
                expect(locate("#reporting-metrics dd").first).to_be_visible(
                    timeout=30000
                )
                result["lightPersisted"] = locate("body").evaluate(
                    "e=>!e.classList.contains('night')"
                )
                locate("#theme-toggle").click()
                result["widths"] = {}
                for w, h in [
                    (1920, 1080),
                    (1680, 1050),
                    (1440, 900),
                    (1366, 768),
                    (1280, 800),
                    (1024, 768),
                    (820, 1180),
                    (768, 1024),
                    (430, 932),
                    (390, 844),
                    (360, 800),
                ]:
                    page.set_viewport_size(dict(width=w, height=h))
                    page.wait_for_timeout(160)
                    result["widths"][w] = page.evaluate(
                        "document.documentElement.scrollWidth-innerWidth"
                    )
                    if engine == "chromium":
                        snap(root / "responsive" / f"{w}.png")
        finally:
            (root / "test-results" / f"{phase}-{engine}.json").write_text(
                json.dumps(result, indent=2)
            )
            print(len(result["views"]), result["errors"], result["http"][:4])
            if locate("#pilot-logout").is_visible():
                locate("#pilot-logout").click()
            b.close()
    checks = [
        result["match"],
        result["defaultNight"],
        result.get("lightPersisted"),
        not result["errors"],
        not result["http"],
        len(result["views"]) == 2 * len(groups),
        len(result["flows"]) == 4,
        all(v is True for v in result["flows"].values()),
        len(result.get("widths", {})) == 11 and not any(result["widths"].values()),
        not any(result["mobile"].values()),
        not any(
            v[0] or (k.startswith("dark") and v[2]) for k, v in result["views"].items()
        ),
        not any(issues for count, issues in result["contrast"].values()),
    ]
    if audit:
        checks.extend([
            len(result["accessibility"]) == 2 * len(groups),
            not any(v["violations"] for v in result["accessibility"].values()),
            not any(result["zoom200"].values()),
        ])
    if not all(checks):
        raise RuntimeError("Review local visual checks in " + str(root))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["chromium", "firefox", "webkit"])
    args = parser.parse_args()
    os.environ.setdefault(
        "PLAYWRIGHT_BROWSERS_PATH", str(Path("var/v1-qa-webkit").resolve())
    )
    from local_v1_check import STATE, sample, safe

    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "qa.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not safe(sample()):
            raise SystemExit(75)
        path = Path(tempfile.mkdtemp(prefix="ui-" + args.engine + "-", dir=STATE))
        print(path, flush=True)
        run(args.engine, path)
