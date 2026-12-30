"""Real-browser frontend acceptance for disposable local QA accounts only."""

import argparse
import csv
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import urlopen

from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json


@contextmanager
def local_service(snapshot, benchmark, output, origin):
    from pilot_auth import AuthStore

    parsed = urlsplit(origin)
    if parsed.hostname != "127.0.0.1" or parsed.scheme != "http" or parsed.username or not parsed.port:
        raise ValueError("Disposable QA service must be loopback only")
    state = Path(str(Path(output).resolve()) + "-state")
    if state.exists():
        raise ValueError("Use a unique disposable QA state directory")
    store = AuthStore(state / "auth.sqlite3")
    for username, role in [("alice@example.test", "tester"), ("bob@example.test", "tester"),
                           ("viewer@example.test", "viewer")]:
        store.add_user(username, "Synthetic-test-password-123!", role=role, must_change=False)
    with (state / "server.log").open("w") as log:
        command = [sys.executable, "pilot_server.py", "--snapshot", str(Path(snapshot).resolve()),
                   "--state", str(state), "--origin", origin, "--port", str(parsed.port), "--insecure-local"]
        if benchmark:
            command += ["--benchmark", str(Path(benchmark).resolve())]
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError("Disposable QA service failed; inspect its private server log")
                try:
                    with urlopen(origin + "/healthz", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.2)
            else:
                raise RuntimeError("Disposable QA service did not become alive")
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def run(origin, output, *, browsers=("chromium", "firefox", "webkit")):
    from playwright.sync_api import sync_playwright, expect

    if not origin.startswith("http://127.0.0.1:"):
        raise ValueError("This disposable-credential test driver is for loopback QA only")
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    # Firefox on macOS needs canonical temp/cache paths rather than /var or /tmp aliases.
    temporary = Path(tempfile.gettempdir()).resolve() / "regime-pilot-browser-tmp"
    temporary.mkdir(exist_ok=True, mode=0o700)
    os.environ["TMPDIR"] = str(temporary)
    if os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"]).resolve())
    evidence = {}
    with tempfile.TemporaryDirectory(dir=temporary, prefix="regime-mozilla-") as app_data, sync_playwright() as playwright:
        for name in browsers:
            # The disposable container shares a single peer and a 60-second
            # request budget with the preceding load probe and browser engines.
            if os.environ.get("PILOT_QA_IMAGE_DIGEST"):
                time.sleep(61)
            # A separate Mozilla app-data root avoids macOS 27 personal profile access.
            options = {"env": {**os.environ, "MOZ_APP_DATA": app_data}} if name == "firefox" else {}
            browser = getattr(playwright, name).launch(headless=True, **options)
            context = browser.new_context(locale="en-US", viewport=dict(width=1440, height=1000), accept_downloads=True,
                                          reduced_motion="reduce")
            page = context.new_page()
            errors = []
            dashboard_requests = []
            page.on("response", lambda response: print(
                name, "weekly request HTTP", response.status, flush=True
            ) if response.url.endswith("/api/weekly") else None)
            page.on("request", lambda request: dashboard_requests.append(request.url) if request.url.endswith("/api/dashboard") else None)
            benchmark_requests = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: benchmark_requests.append(request.url) if request.url.endswith('/api/benchmark') else None)
            page.set_default_timeout(30000)
            def navigate(section):
                groups = {'decision-home':'home', 'weekly':'portfolios', 'dynamic':'portfolios',
                          'growth':'portfolios', 'proposal-analysis':'analysis', 'benchmark':'analysis',
                          'macro':'analysis', 'news':'intelligence', 'overview':'research',
                          'portfolio':'research', 'engines':'research', 'performance':'research', 'risk':'research', 'observations':'research'}
                page.locator(f'[data-hub="{groups[section]}"]').click()
                page.locator(f'[data-view="{section}"]').click()
            page.goto(origin + "/login")
            expect(page.get_by_role("heading", name="Sign in", exact=True)).to_be_visible()
            page.get_by_label("Username", exact=True).fill("alice@example.test")
            page.get_by_label("Password", exact=True).fill("Synthetic-test-password-123!")
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.locator("#classic").click(timeout=90000)
            expect(page.locator('#workspace-search')).to_be_visible(timeout=90000)
            expect(page.locator("#pilot-account")).to_contain_text("alice@example.test", timeout=90000)
            expect(page.locator('[data-panel="decision-home"]')).to_be_visible()
            assert not dashboard_requests, "Home should load without the research payload"
            expect(page.locator("#theme-toggle")).to_have_attribute("aria-pressed", "true")
            expect(page.locator("body")).to_have_class(__import__("re").compile("night"))
            page.get_by_role("button", name="Day mode", exact=True).click()
            expect(page.locator("#theme-toggle")).to_have_attribute("aria-pressed", "false")
            expect(page.locator("#load-reference")).to_be_visible()
            assert not dashboard_requests, "Changing theme must leave reference research lazy"
            expect(page.locator('#uganda-fx-form')).to_be_visible()
            page.locator('#uganda-fx-amount').fill('3750000')
            page.locator('#uganda-fx-rate').fill('3750')
            page.locator('#uganda-fx-submit').click()
            expect(page.locator('#uganda-fx-result')).to_contain_text('USD 1000.00')
            with page.expect_download() as downloaded:
                page.locator('#uganda-fx-download').click()
            report_path = root / f'{name}-currency-report.json'
            downloaded.value.save_as(report_path)
            report = strict_json(report_path)
            assert report['estimated_amount'] == '1000.00'
            assert report['quote']['kind'] == 'ENTERED_ASSUMPTION'
            assert report['settled_amount'] is None and not report['execution_enabled']
            page.locator('#uganda-fx-mode').select_option('stress')
            for key, value in {'portfolio-return':'5', 'benchmark-return':'0',
                               'fx-change':'-8', 'liability':'3750000'}.items():
                page.locator(f'#uganda-fx-{key}').fill(value)
            page.locator('#uganda-fx-submit').click()
            expect(page.locator('#uganda-fx-result')).to_contain_text('-3.4000%')
            expect(page.locator('#uganda-fx-result')).to_contain_text('USD 1086.96')
            page.locator('#uganda-fx-panel > summary').click()
            if os.environ.get("PILOT_REQUIRE_WEEKLY") == "1":
                response = page.request.get(origin + "/api/reporting")
                assert response.ok
                reporting = response.json()
                assert reporting["execution_enabled"] is False
                assert reporting["weekly"]["review_status"] == "REVIEW_REQUIRED"
                assert reporting["collection_time"] and reporting["market_close"]
                expect(page.locator("#reporting-model option")).to_have_count(4)
                audience = page.locator("#reporting-audience")
                audience.select_option("firm")
                expect(page.locator("#reporting-metrics")).to_contain_text("Target Cash")
                audience.select_option("shareholder")
                expect(page.locator("#reporting-calendar")).to_contain_text("runway")
                expect(page.locator("#reporting-research")).to_be_hidden()
                audience.select_option("investor")
                expect(page.locator("#reporting-research")).to_be_visible()
            if os.environ.get("PILOT_REQUIRE_DAILY") == "1":
                navigate('weekly')
                # Keep the actual refresh timer running. Advancing virtual time while
                # startup fetches are pending can skip a cycle or abort navigation.
                expect(page.locator('[data-panel="weekly"]')).to_be_visible()
                expect(page.locator('#weekly-status')).to_contain_text('Week closed', timeout=30000)
                page.evaluate("document.documentElement.dataset.qaBeforeRefresh = 'yes'")
                changed = []
                def daily_status(route):
                    changed.append(True)
                    route.fulfill(json=dict(version="synthetic-new-daily-run", market_session="2026-11-13", stale=False, error=None))
                page.route('**/api/dashboard-status', daily_status, times=1)
                # The replacement document must actually finish loading. A response
                # event alone cannot establish that the visible page was replaced.
                expect(page.locator("html:not([data-qa-before-refresh]) #weekly-status")).to_contain_text(
                    "Week closed", timeout=95000)
                assert changed == [True]
                page.wait_for_load_state("load")
                assert page.evaluate("performance.getEntriesByType('navigation')[0]?.type") == "reload"
                expect(page.locator('#pilot-account')).to_contain_text('alice@example.test', timeout=90000)
                expect(page.locator('[data-panel="weekly"]')).to_be_visible()
            if os.environ.get('PILOT_REQUIRE_MACRO_ALPHA') == '1':
                navigate('macro')
                alpha = page.request.get(origin + '/api/macro-alpha').json()
                expect(page.locator('#macro-alpha-global')).to_contain_text('stale snapshot' if alpha['stale'] else 'testing', timeout=30000)
                f = alpha['forecast']
                assert f['monitoring_enabled'] and not f['portfolio_activation_enabled'] and not f['execution_enabled']
                assert abs(sum(f['prediction']['probabilities']) - 1) < 1e-9
                assert set(f['components']).isdisjoint(f['missing_components'])
                for path in ['/api/dashboard', '/api/benchmark', '/api/observations', '/api/weekly']:
                    assert page.request.get(origin + path).json()['macro_alpha']['forecast']['forecast_id'] == f['forecast_id']
                page.locator('#macro-alpha-global').click()
                expect(page.locator('#macro-alpha-panel')).to_be_visible()
                expect(page.locator('#macro-alpha-probabilities tr')).to_have_count(4)
                expect(page.locator('#macro-alpha-inputs tr')).to_have_count(4)
                expect(page.locator('#macro-alpha-outcomes')).to_contain_text('pending' if alpha.get('monitoring') else 'Prospective receipt unavailable')
            navigate("overview")
            assert dashboard_requests, "Opening research should load the research payload"
            sections = page.locator("[data-view]").evaluate_all("nodes=>nodes.map(n=>n.dataset.view)")
            visited = []
            funding_revision = None
            navigation_ms = []
            for section in sections:
                started = time.perf_counter()
                navigate(section)
                expect(page.locator(f'[data-panel="{section}"]')).to_be_visible()
                navigation_ms.append(round((time.perf_counter() - started) * 1000, 2))
                expect(page.locator("#page-title")).not_to_have_text("")
                visited.append(section)
            page.get_by_role('button', name='Open UGX / USD converter').click()
            expect(page.locator('#uganda-fx-form')).to_be_visible()
            expect(page.locator('#uganda-fx-panel > summary')).to_be_focused()
            if os.environ.get("PILOT_REQUIRE_WORKSPACE") == "1":
                navigate('decision-home')
                expect(page.locator('#decision-title')).not_to_have_text('Current proposal')
                expect(page.locator('#workspace-health')).to_be_hidden()
                current = page.request.get(origin + '/api/workspace').json()
                assert not current['execution_enabled']
                aggregate = current['portfolios']['aggregate']
                comparison = aggregate['policy_comparison']
                assert comparison['review_revision'] == aggregate['review_revision']
                page.get_by_role('button', name='Compare with policy').click()
                expect(page.locator('#policy-comparison')).to_be_visible()
                expect(page.locator('#policy-version')).to_contain_text(comparison['research_id'][:12])
                expect(page.locator('#policy-scenarios tr')).to_have_count(len(comparison['cost_cases'][0]['scenarios']) if comparison['cost_cases'] else 0)
                page.locator('#policy-audience').select_option('government')
                expect(page.locator('#policy-audience-note')).to_contain_text('liability schedule')
                page.locator('#decision-analysis-home').click()
                expect(page.locator('#decision-audience')).to_have_value('government')
                expect(page.locator('#decision-perspective')).to_contain_text('liabilities by currency')
                page.locator('#public-portfolio-value').fill('10000')
                page.locator('#public-obligations').fill('20000')
                page.locator('#public-window').select_option('90')
                expect(page.locator('#audience-public-result')).to_contain_text('Next 90 days')
                expect(page.locator('#audience-public-result')).to_contain_text('Cash shortfall')
                page.locator('#decision-audience').select_option('firm')
                page.locator('#firm-cash-floor').fill('100')
                expect(page.locator('#audience-firm-results')).to_contain_text('Exception')
                page.locator('#firm-cash-floor').fill('0')
                expect(page.locator('#audience-firm-results')).to_contain_text('Within entered limit')
                page.locator('#decision-audience').select_option('analyst')
                expect(page.locator('#audience-replay table')).to_be_visible()
                page.locator('#decision-audience').select_option('investor')
                page.locator('#decision-capital').fill('0')
                expect(page.locator('#decision-dollar-stress')).to_contain_text('Enter a whole USD amount')
                page.locator('#decision-capital').fill('10000')
                expect(page.locator('#decision-dollar-stress')).to_contain_text('Illustrative change')
                page.locator('#investor-cash-need').fill('20000')
                page.locator('#investor-loss-budget').fill('10000')
                expect(page.locator('#audience-investor-results')).to_contain_text('falls short')
                expect(page.locator('#audience-investor-results')).to_contain_text('is within')
                scenario = next(iter(aggregate['shocks']))
                page.locator('#investor-scenario').select_option(scenario)
                expect(page.locator('#decision-dollar-stress')).to_contain_text(scenario)
                page.locator('#decision-resilience-open').press('Enter')
                expect(page.locator('#resilience-title')).to_be_focused()
                navigate('decision-home')
                page.locator('#decision-resilience-open').press('Space')
                expect(page.locator('#resilience-title')).to_be_focused()
                expect(page.locator('#resilience-version')).to_contain_text(aggregate['resilience']['result_id'][:12])
                expect(page.locator('#resilience-scenarios tr')).to_have_count(len(aggregate['resilience']['scenarios']))
                page.locator('#resilience-cash').fill('10001')
                page.locator('#resilience-loss').fill('10000')
                page.locator('#resilience-calculate').click()
                expect(page.locator('#resilience-decision')).to_contain_text('are infeasible')
                page.locator('#resilience-cash').fill('0')
                page.locator('#resilience-calculate').click()
                expect(page.locator('#resilience-decision')).to_contain_text('Current weights meet both limits')
                summary = page.locator('#resilience-decision-summary')
                expect(summary).to_contain_text('Starting capital')
                expect(summary).to_contain_text('Post-cost portfolio value')
                expect(summary).to_contain_text('Worst named stress')
                page.locator('#resilience-audience').select_option('analyst')
                expect(page.locator('#resilience-attribution li')).to_have_count(len(next(iter(aggregate['resilience']['shocks'].values()))))
                page.locator('#resilience-audience').select_option('government')
                page.locator('#resilience-add-payment').click()
                payment = page.locator('#resilience-payments .audience-fields').first
                payment.locator('[data-payment=date]').fill(aggregate['context']['price_as_of'])
                payment.locator('[data-payment=amount]').fill('20000')
                expect(page.locator('#resilience-funding-status')).to_contain_text('First uncovered payment in USD')
                expect(page.locator('#resilience-oversight-export')).to_be_enabled()
                page.locator('#resilience-funding-reserve').fill('5000')
                expect(page.locator('#resilience-funding-status')).to_contain_text('Additional opening USD cash required')
                with page.expect_download() as cash_evidence:
                    page.locator('#resilience-oversight-export').click()
                funding = json.loads(cash_evidence.value.path().read_text())
                assert funding['minimum_usd_reserve'] == 5000
                assert abs(funding['additional_opening_usd_cash'] - (25000 - funding['initial_usd_cash'])) < .01
                page.locator('#resilience-add-balance').click()
                accounts = page.locator('#resilience-payments .audience-fields')
                accounts.nth(1).locator('[data-payment=amount]').fill('1000')
                accounts.nth(1).locator('[data-payment=reserve]').fill('300')
                page.locator('#resilience-add-maturity').click()
                maturity = accounts.nth(2)
                maturity.locator('[data-payment=currency]').select_option('EUR')
                maturity.locator('[data-payment=date]').fill(aggregate['context']['price_as_of'])
                maturity.locator('[data-payment=amount]').fill('400')
                page.locator('#resilience-add-payment').click()
                euro = accounts.nth(3)
                euro.locator('[data-payment=currency]').select_option('EUR')
                euro.locator('[data-payment=date]').fill((date.fromisoformat(aggregate['context']['price_as_of'])+timedelta(days=1)).isoformat())
                euro.locator('[data-payment=amount]').fill('900')
                page.locator('#resilience-funding-extra-date').fill(aggregate['context']['price_as_of'])
                page.locator('#resilience-funding-extra').fill('100')
                with page.expect_download() as cash_evidence:
                    page.locator('#resilience-oversight-export').click()
                funding = json.loads(cash_evidence.value.path().read_text())
                assert funding['accounts']['EUR']['additional_opening_cash'] == 0
                assert funding['stress']['accounts']['EUR']['additional_opening_cash'] == 200
                assert abs(funding['stress']['accounts']['USD']['additional_opening_cash'] -
                           funding['additional_opening_usd_cash'] - 100) < .01
                page.locator('#decision-analysis-home').click()
                brief = page.locator('#decision-brief')
                brief.get_by_text('Allocation rationale and risk attribution', exact=True).click()
                expect(brief.locator('#decision-attribution')).to_contain_text('variance')
                brief.get_by_text('Sources, assumptions and revision', exact=True).click()
                expect(brief.locator('#decision-evidence')).to_contain_text('Model identity')
                for key, portfolio in current['portfolios'].items():
                    page.locator('#decision-portfolio').select_option(key)
                    expect(page.locator('#decision-title')).to_have_text(portfolio['title'])
                    expect(page.locator('#decision-dates')).to_contain_text(portfolio['context']['price_as_of'])
                    expect(brief.locator('a')).to_have_attribute('href', '/api/weekly/pdf/' + portfolio['context']['revision'])
                    expect(page.locator('#decision-metrics .decision-metric').first.locator('strong')).to_have_text(str(portfolio['asset_count']))
                    assert page.locator('[data-panel="decision-home"]').get_attribute('data-context-id') == portfolio['context']['context_id']
                    page.locator('#decision-analyze').click()
                    expect(page.locator('[data-panel="proposal-analysis"]')).to_be_visible()
                    assert page.locator('[data-panel="proposal-analysis"]').get_attribute('data-context-id') == portfolio['context']['context_id']
                    for period in ('4','13','52','156'):
                        page.locator('#decision-period').select_option(period)
                        scenario = portfolio['projections']['periods'][period]
                        expected = ' / '.join(f"{scenario[k]*100:.2f}%" for k in ('p05_return','median_return','p95_return'))
                        expect(page.locator('#decision-projection .decision-metric').first.locator('strong')).to_have_text(expected)
                    page.locator('#decision-analysis-home').click()
                page.screenshot(path=str(root / f'{name}-decision-home.png'), full_page=True)
                page.locator('#decision-review').click()
                expect(page.locator('[data-panel="weekly"]')).to_be_visible()
                expect(page.locator('#weekly-horizon')).to_have_value(key)
                page.set_viewport_size(dict(width=390,height=844))
                navigate('decision-home')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(root / f'{name}-decision-mobile.png'), full_page=True)
                if os.environ.get('PILOT_REQUIRE_DAILY') == '1':
                    retained_context = page.locator('[data-panel="decision-home"]').get_attribute('data-context-id')
                    def unavailable_workspace(route):
                        route.fulfill(status=503, json={'error':'Synthetic update failure'})
                    page.route('**/api/workspace', unavailable_workspace)
                    expect(page.locator('#decision-status')).to_contain_text('retaining the last verified proposal', timeout=85000)
                    assert page.locator('[data-panel="decision-home"]').get_attribute('data-context-id') == retained_context
                    page.unroute('**/api/workspace', unavailable_workspace)
                    with page.expect_response(lambda response: response.url.endswith('/api/workspace')) as recovered:
                        page.locator('#decision-queue-refresh').click()
                    assert recovered.value.status == 200
                    expect(page.locator('#decision-status')).not_to_contain_text('Update failed', timeout=30000)
                    expect(page.locator('.decision-queue-card')).to_have_count(4)
                page.set_viewport_size(dict(width=1440,height=1000))
            if os.environ.get("PILOT_REQUIRE_WEEKLY") == "1":
                navigate('weekly')
                expect(page.locator('#weekly-status')).to_contain_text('Week closed')
                weekly = page.request.get(origin + '/api/weekly').json()
                policies = page.locator('details').filter(has=page.get_by_text('Global mandate research', exact=True))
                policies.locator(':scope > summary').click()
                expect(policies).to_contain_text('Private growth', ignore_case=True)
                expect(policies).to_contain_text('Cash and bills 85%')
                expect(policies).to_contain_text('target 55% · range 40%–70%')
                expect(policies).to_contain_text('United states 28%', ignore_case=True)
                assert weekly['global_research_policies']['execution_enabled'] is False
                page.locator('#paper-history summary').click()
                expect(page.locator('#paper-history-status')).to_contain_text('No paper account')
                expect(page.locator('#paper-history-export')).to_be_disabled()
                page.locator('#paper-history summary').click()
                page.locator('#funding-panel summary').click()
                page.locator('#funding-name').fill('Research reserve')
                page.locator('#funding-objective').select_option('growth')
                page.locator('#funding-base').select_option('UGX')
                page.locator('#funding-months').fill('120')
                page.locator('#funding-loss').fill('12.25')
                page.locator('#funding-date').fill('2026-12-22')
                page.locator('#funding-cash').fill('USD, 1200, 100')
                page.locator('#funding-due').fill('USD, 2027-01-05, 100')
                page.locator('#funding-form button').click()
                expect(page.locator('#funding-results')).to_contain_text('USD 650.00')
                page.locator('#funding-save').click()
                expect(page.locator('#funding-status')).to_contain_text('Saved')
                revision = page.locator('#funding-id').input_value()
                page.locator('#funding-cash').fill('USD, 100, 100')
                expect(page.locator('#funding-export')).to_be_disabled()
                page.locator('#funding-id').fill('')
                page.locator('#funding-list').click()
                page.locator('#funding-history').select_option(revision)
                page.locator('#funding-open').click()
                expect(page.locator('#funding-results')).to_contain_text('USD 650.00')
                with page.expect_download() as downloaded:
                    page.locator('#funding-export').click()
                receipt = strict_json(downloaded.value.path())
                assert receipt['revision'] == revision
                assert receipt['plan']['allocations']['USD']['global_equities'] == '650.00'
                assert receipt['execution_enabled'] is False and receipt['promotion_enabled'] is False
                funding_revision = revision
                page.locator('#funding-panel').screenshot(path=str(root / f'{name}-funding.png'))
                page.locator('#funding-pin').click()
                page.locator('#funding-copy').click()
                page.locator('#funding-tags').fill('Review, Example')
                expect(page.locator('#funding-name')).to_have_value('Copy of Research reserve')
                expect(page.locator('#funding-save')).to_be_disabled()
                page.locator('#funding-cash').fill('USD, 1200.00000000000001, 100')
                page.locator('#funding-form button').click()
                expect(page.locator('#funding-status')).to_contain_text('plain amounts')
                page.locator('#funding-cash').fill('USD, 1300, 100')
                page.locator('#funding-form button').click()
                expect(page.locator('#funding-results')).to_contain_text('USD 715.00')
                page.locator('#funding-save').click()
                expect(page.locator('#funding-status')).to_contain_text('Saved')
                assert page.locator('#funding-id').input_value() != revision
                expect(page.locator('#funding-comparison')).to_contain_text('65.00')
                expect(page.locator('#funding-comparison')).to_contain_text('Rebalancing unavailable')
                page.locator('#funding-pin').click()
                page.locator('#funding-method').select_option('closest_policy')
                page.locator('#funding-global_equities-max').fill('57')
                page.locator('#funding-form button').click()
                expect(page.locator('#funding-results')).to_contain_text('USD 627.00')
                page.locator('#funding-method').select_option('manual')
                page.locator('#funding-global_equities-weight').fill('60')
                page.locator('#funding-cash_bills-weight').fill('8')
                page.locator('#funding-form button').click()
                expect(page.locator('#funding-results')).to_contain_text('USD 660.00')
                expect(page.locator('#funding-comparison')).to_contain_text('Capital shifted once · USD 55.00')
                expect(page.locator('#funding-comparison')).to_contain_text('Reduce Global equities · USD 55.00', ignore_case=True)
                expect(page.locator('#funding-comparison')).to_contain_text('Increase Cash bills · USD 55.00', ignore_case=True)
                page.locator('#funding-comparison').screenshot(path=str(root / f'{name}-rebalance.png'))
                page.locator('#funding-save').click()
                expect(page.locator('#funding-status')).to_contain_text('Saved')
                page.locator('#funding-tags').fill('')
                page.locator('#funding-open').click()
                expect(page.locator('#funding-tags')).to_have_value('Review, Example')
                expect(page.locator('#funding-global_equities-weight')).to_have_value('60')
                page.locator('#funding-unpin').click()
                page.locator('#funding-id').fill(revision)
                page.locator('#funding-open').click()
                expect(page.locator('#funding-results')).to_contain_text('USD 650.00')
                if "investment_foundations" in weekly:
                    foundations = page.locator('#weekly-investment-foundations')
                    foundations.locator(':scope > summary').click()
                    expect(foundations.get_by_role('row')).to_have_count(8)
                    expect(foundations.get_by_role('rowheader', name='Growth & Resilience', exact=True)).to_be_visible()
                    expect(foundations).to_contain_text('Client policy, independent review and execution approval are separate')
                    if "surplus_candidate" in weekly["investment_foundations"]:
                        expect(foundations).to_contain_text('Discretionary sleeve')
                        expect(foundations).to_contain_text('surplus optimizer inputs unavailable',ignore_case=True)
                    if "institutional_review" in weekly["investment_foundations"]:
                        expect(foundations).to_contain_text('Institutional capacity and risk budgets')
                if "growth_policy_research" in weekly:
                    page.locator('#weekly-horizon').select_option('long')
                    growth_shadow = page.locator('#weekly-growth-policy-research')
                    growth_shadow.locator('summary').click()
                    expect(growth_shadow).to_contain_text('Reconstructed Growth & Resilience')
                    expect(growth_shadow).to_contain_text('Global balanced proxy')
                    comparisons = weekly["growth_policy_research"].get("comparisons", {})
                    if "paired_uncertainty" in comparisons.get("zero_yield_sensitivity", {}).get("15", {}).get(
                        "Reconstructed Growth & Resilience", {}
                    ):
                        expect(growth_shadow).to_contain_text('95% historical intervals')
                        expect(growth_shadow).to_contain_text('63 sessions')
                strategy_controls = weekly['strategy_controls']
                assert set(strategy_controls) == {'economic_balance','defensive_growth','inflation_resilience','tail_aware_ensemble'}
                control_panel = page.locator('#weekly-strategy-controls')
                control_panel.locator('summary').click()
                for row in strategy_controls.values():
                    expect(control_panel).to_contain_text(row['role'])
                    expect(control_panel).to_contain_text(row['rule'])
                    for line in row['details']:
                        expect(control_panel).to_contain_text(line)
                for key in ('short', 'medium', 'long', 'aggregate'):
                    page.locator('#weekly-horizon').select_option(key)
                    mandate = page.locator('#weekly-evidence details').filter(has_text='Portfolio mandate checks')
                    expect(mandate).to_have_count(1)
                    mandate.locator('summary').click()
                    for text in weekly['candidates'][key]['mandate_checks']['display_lines']:
                        expect(mandate).to_contain_text(text)
                    benchmarks = page.locator('#weekly-evidence details').filter(has_text='Dated cash and mandate benchmarks')
                    expect(benchmarks).to_have_count(1)
                    benchmarks.locator('summary').click()
                    for text in weekly['candidates'][key]['mandate_benchmarks']['display_lines']:
                        expect(benchmarks).to_contain_text(text)
                    rows = weekly['candidates'][key]['allocations']
                    expect(page.locator('#weekly-holdings tr')).to_have_count(len(rows))
                    for index, row in enumerate(rows):
                        cells = page.locator('#weekly-holdings tr').nth(index).locator('td')
                        expect(cells.nth(0)).to_have_text(row['symbol'])
                        expect(cells.nth(1)).to_have_text(f"{row['weight'] * 100:.2f}%")
                    expect(page.locator('#weekly-projections tr')).to_have_count(4)
                    median = weekly['candidates'][key]['projections']['52']['median_return']
                    expect(page.locator('#weekly-projections tr').nth(2).locator('td').nth(2)).to_have_text(f'{median * 100:.2f}%')
                expect(page.locator('#weekly-comparison tr')).to_have_count(4)
                expect(page.locator('#weekly-strategy-mix')).to_contain_text('Data-optimized')
                for sleeve, weight in weekly['candidates']['aggregate']['strategy_mix'].items():
                    expect(page.locator('#weekly-strategy-mix')).to_contain_text(f'{weight * 100:.2f}%')
                page.locator('#weekly-capital').fill('200000')
                expect(page.locator('#weekly-projections tr').nth(2).locator('td').nth(4)).to_have_text(f'${200000 * (1 + median):,.0f}')
                page.route('**/api/weekly', lambda route: route.fulfill(status=503, json={'error':'Unavailable QA refresh'}))
                page.evaluate('()=>{window.qaOriginalNow=Date.now;Date.now=()=>window.qaOriginalNow()+61001;}')
                page.locator('#weekly-capital').fill('200001')
                expect(page.locator('#weekly-status')).to_contain_text('Refresh failed · retained published snapshot')
                expect(page.locator('#weekly-holdings tr')).to_have_count(len(weekly['candidates']['aggregate']['allocations']))
                page.unroute('**/api/weekly')
                page.locator('#weekly-capital').fill('200000')
                expect(page.locator('#weekly-status')).not_to_contain_text('Refresh failed')
                page.evaluate('()=>{Date.now=window.qaOriginalNow;delete window.qaOriginalNow;}')
                with page.expect_download() as event:
                    page.locator('#weekly-pdf').click()
                event.value.save_as(root / f'{name}-weekly.pdf')
                assert (root / f'{name}-weekly.pdf').read_bytes().startswith(b'%PDF-')
                page.screenshot(path=str(root / f'{name}-weekly-desktop.png'), full_page=True)
                page.set_viewport_size(dict(width=390, height=844))
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                page.screenshot(path=str(root / f'{name}-weekly-mobile.png'), full_page=True)
                page.set_viewport_size(dict(width=1440, height=1000))
            navigate('benchmark')
            if os.environ.get('PILOT_REQUIRE_RESEARCH_REVIEW') == '1':
                navigate('decision-home')
                cards = page.locator('.decision-queue-card')
                expect(cards).to_have_count(4)
                pdf_route = cards.first.get_by_role('link').get_attribute('href')
                pinned_report = page.request.get(origin + pdf_route)
                assert pinned_report.ok and pinned_report.body().startswith(b'%PDF-')
                assert page.request.get(origin + '/api/weekly/pdf/' + '0' * 64).status == 409
                cards.first.get_by_role('button', name='Review proposal').or_(
                    cards.first.get_by_role('button', name='Update review')
                ).click()
                expect(page.locator('#weekly-review-submit')).to_be_enabled()
                page.locator('#weekly-review-rationale').fill('Synthetic reviewer requests validation of risk assumptions')
                page.locator('#weekly-review-submit').click()
                expect(page.locator('#weekly-review-status')).to_contain_text('Recorded',timeout=30000)
                navigate('decision-home')
                page.locator('#decision-queue-filter').select_option('reviewed')
                expect(cards).to_have_count(1)
                expect(cards.first).to_contain_text('Changes Requested')
            if os.environ.get("PILOT_REQUIRE_MACRO_MONITOR") == "1":
                navigate('macro')
                expect(page.locator('#macro-monitor-status')).to_contain_text('Market session', timeout=90000)
                monitor = page.request.get(origin + '/api/macro-monitor').json()
                assert monitor['execution_enabled'] is False
                for quarter in monitor['quarters']:
                    page.locator('#macro-monitor-quarter').select_option(quarter['quarter'])
                    rows = [r for r in monitor['rows'] if r['quarter'] == quarter['quarter']]
                    expect(page.locator('#macro-monitor-daily tr')).to_have_count(len(rows))
                    expect(page.locator('#macro-monitor-daily tr').first.locator('td').first).to_have_text(rows[-1]['date'])
                    actual = page.locator('#macro-monitor-quarterly tr').filter(has=page.get_by_role('button', name=quarter['quarter'], exact=True))
                    mean = quarter['daily_context_means']['CPIAUCSL']
                    expect(actual.locator('td').nth(5)).to_have_text(f'{mean:.2f}' if mean is not None else 'Unavailable')
                    daily_cpi = rows[-1]['series']['CPIAUCSL']['value']
                    expect(page.locator('#macro-monitor-daily tr').first.locator('td').nth(3)).to_contain_text(f'{daily_cpi:.2f}' if daily_cpi is not None else 'Unavailable')
                page.locator('#macro-monitor-quarter').select_option(monitor['quarters'][0]['quarter'])
                assert not page.locator('.macro-monitor-archive').evaluate('node=>node.open')
                with page.expect_download() as event:
                    page.locator('#macro-monitor-csv').click()
                event.value.save_as(root / f'{name}-daily-macro.csv')
                with (root / f'{name}-daily-macro.csv').open() as stream:
                    exported = list(csv.reader(stream))
                assert len(exported) - 1 == monitor['quarters'][0]['observed_sessions']
                page.screenshot(path=str(root / f'{name}-macro-desktop.png'), full_page=True)
                page.set_viewport_size(dict(width=390, height=844))
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
                page.screenshot(path=str(root / f'{name}-macro-mobile.png'), full_page=True)
                page.set_viewport_size(dict(width=1440, height=1000))
            navigate('benchmark')
            expect(page.locator("#benchmark-note")).to_contain_text("Research reference", timeout=90000)
            expect(page.locator("#portfolio-identity")).to_contain_text("Cycle-diversified")
            expect(page.locator("#benchmark-weights tr")).to_have_count(len(page.request.get(origin + "/api/benchmark").json()["latest"]["weights"]) + 1)
            for option in page.locator("#benchmark-scenario option").evaluate_all("nodes=>nodes.map(n=>n.value)"):
                page.locator("#benchmark-scenario").select_option(option)
                expect(page.locator("#benchmark-scenario-note")).to_contain_text("Conditional one-year")
            with page.expect_download() as event:
                page.locator("#benchmark-download").click()
            download = event.value
            download.save_as(root / f"{name}-benchmark.json")
            report = json.loads((root / f"{name}-benchmark.json").read_text())
            assert report["execution_enabled"] is False
            assert page.locator('[data-hub]').count() == 5
            assert set(sections) == {'decision-home','proposal-analysis','weekly','dynamic','growth','benchmark','macro','news','overview','portfolio','engines','performance','risk','observations'}
            fixed_allocation = page.locator('#benchmark-weights tr').evaluate_all(
                "rows=>rows.map(r=>[...r.cells].slice(0,3).map(c=>c.textContent))")
            medians = set()
            for scenario_name, scenario in report['scenarios'].items():
                page.locator('#benchmark-scenario').select_option(scenario_name)
                for metric, key in [('median', 'median_return'), ('downside', 'p05_return'),
                                    ('upside', 'p95_return'), ('drawdown', 'p95_drawdown'),
                                    ('loss', 'probability_loss_10pct')]:
                    expected = page.evaluate("v=>new Intl.NumberFormat(undefined,{style:'percent',maximumFractionDigits:1}).format(v)", scenario[key])
                    expect(page.locator(f'#benchmark-metrics [data-metric="{metric}"] strong')).to_have_text(expected)
                medians.add(page.locator('#benchmark-metrics [data-metric="median"] strong').inner_text())
            assert len(medians) > 1
            assert fixed_allocation == page.locator('#benchmark-weights tr').evaluate_all(
                "rows=>rows.map(r=>[...r.cells].slice(0,3).map(c=>c.textContent))")
            page.locator('#benchmark-capital').fill('200000')
            last_scenario = list(report['scenarios'].values())[-1]
            expected = page.evaluate("v=>new Intl.NumberFormat('en-US',{style:'currency',currency:'USD',maximumFractionDigits:0}).format(v)", 200000 * (1 + last_scenario['median_return']))
            expect(page.locator('#benchmark-metrics [data-metric="ending"] strong')).to_have_text(expected)
            page.locator('#benchmark-compare').select_option(next(iter(report['scenarios'])))
            expect(page.locator('#benchmark-comparison')).to_contain_text('percentage points')
            page.locator('#benchmark-mode-return').click()
            expect(page.locator('#benchmark-mode-return')).to_have_attribute('aria-pressed', 'true')
            page.locator('#benchmark-chart').focus()
            page.keyboard.press('ArrowRight')
            expect(page.locator('#benchmark-crosshair')).to_contain_text('Month')
            with page.expect_download() as comparison_download:
                page.locator('#benchmark-comparison-download').click()
            comparison_path = root / f'{name}-comparison.csv'
            comparison_download.value.save_as(comparison_path)
            with comparison_path.open() as stream:
                comparison_rows = list(csv.DictReader(stream))
            assert len(comparison_rows) == 2
            assert float(comparison_rows[0]['Median return']) == last_scenario['median_return']
            assert float(comparison_rows[0]['Illustration USD']) == 200000
            page.locator('.brand').click()
            expect(page.locator('[data-panel="decision-home"]')).to_be_visible()
            expect(page.locator('.brand')).to_have_attribute('href','#decision-home')
            page.locator('#workspace-search').click()
            page.locator('#workspace-search-input').fill('risk')
            page.locator('.command-result').first.click()
            expect(page.locator('[data-panel="risk"]')).to_be_visible()
            for merged in ['assumptions']:
                page.locator(f'[data-merged="{merged}"] > summary').click()
                expect(page.locator(f'[data-merged="{merged}"]')).to_have_attribute('open', '')
            navigate('observations')
            expect(page.locator('#observations-status')).to_contain_text('evidence as of')
            with page.expect_response('**/api/observations') as monitor:
                page.locator('#observations-refresh').click()
            assert monitor.value.ok
            assert monitor.value.json()['evidence_source'] in {'LIVE_TELEMETRY', 'SEALED_SNAPSHOT', 'LOCAL_RUNTIME'}
            navigate('benchmark')
            page.screenshot(path=str(root / f"{name}-benchmark-desktop.png"), full_page=True)
            navigate('portfolio')
            expect(page.locator("#held-only")).to_be_checked()
            page.locator("#held-only").uncheck()
            expect(page.locator("#held-only")).not_to_be_checked()
            page.locator("#asset-search").fill("SPY")
            expect(page.locator("#asset-rows")).to_contain_text("SPY")
            page.locator("#asset-search").fill("NO-SUCH-ASSET")
            expect(page.locator("#asset-rows")).to_contain_text("No instruments match")
            page.locator("#asset-search").fill("")
            navigate('overview')
            median_before = page.locator("#median-value").inner_text()
            page.locator("#capital").fill("250000")
            page.locator("#capital").dispatch_event("change")
            expect(page.locator("#capital")).to_have_value("250000")
            expect(page.locator("#median-value")).not_to_have_text(median_before)
            with page.expect_download() as event:
                page.locator("#download-pdf").click()
            event.value.save_as(root / f"{name}-saved-plan.pdf")
            assert (root / f"{name}-saved-plan.pdf").read_bytes().startswith(b"%PDF-")
            page.get_by_role("button", name="Night mode").click()
            expect(page.locator("body")).to_have_class(__import__("re").compile("night"))
            page.screenshot(path=str(root / f"{name}-overview-night.png"), full_page=True)
            page.get_by_role("button", name="Day mode").click()
            page.set_viewport_size(dict(width=390, height=844))
            for section in sections:
                navigate(section)
                expect(page.locator(f'[data-panel="{section}"]')).to_be_visible()
                if not page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"):
                    overflow = page.evaluate("""()=>({viewport:innerWidth,width:document.documentElement.scrollWidth,
                      elements:[...document.querySelectorAll('main *')].map(n=>({id:n.id,tag:n.tagName,
                      cls:typeof n.className==='string'?n.className:'',right:n.getBoundingClientRect().right,
                      width:n.getBoundingClientRect().width})).filter(n=>n.width>0&&n.right>innerWidth+2).slice(0,40)})""")
                    atomic_json(root / f"{name}-{section}-overflow.json", overflow)
                    page.screenshot(path=str(root / f"{name}-{section}-overflow.png"), full_page=True)
                    raise AssertionError("Mobile overflow: " + section)
            navigate("benchmark")
            expect(page.locator('[data-panel="benchmark"]')).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
            assert page.locator('#benchmark-chart').bounding_box()['height'] >= 240
            assert page.locator('.market-tile strong').evaluate_all('nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+1)')
            page.screenshot(path=str(root / f"{name}-benchmark-mobile.png"), full_page=True)
            navigate("macro")
            expect(page.locator("#lab-strategy")).to_be_visible()
            busy_requests = []
            def busy_once(route):
                busy_requests.append(route.request.post_data_json)
                route.fulfill(status=409, json={"error": "A calculation is active; retry shortly"})
            page.route("**/api/reallocate", busy_once, times=1)
            for i in range(4):
                page.locator(f"#lab-prob-{i}").fill("25")
            expect(page.locator("#lab-retry")).to_be_visible()
            expect(page.locator("#lab-pdf")).to_be_disabled()
            with page.expect_request(lambda request: request.url.endswith('/api/reallocate')) as retry:
                page.locator("#lab-retry").click()
            assert retry.value.post_data_json == busy_requests[0]
            expect(page.locator("#lab-retry")).to_be_hidden()
            try:
                expect(page.locator("#lab-preset")).to_have_value("custom", timeout=90000)
                expect(page.locator("#lab-simulation-metrics")).to_contain_text("Paths ending in loss")
                expect(page.locator("#lab-simulation-metrics")).to_contain_text("Average loss among losing paths")
            except AssertionError as error:
                raise AssertionError(page.locator('#lab-status').inner_text()) from error
            page.route("**/api/scenario-pdf", busy_once, times=1)
            page.locator("#lab-pdf").click()
            expect(page.locator("#lab-status")).to_contain_text("report service is busy")
            with page.expect_download() as event:
                with page.expect_response(lambda response: response.url.endswith('/api/scenario-pdf')) as pdf_response:
                    page.locator("#lab-pdf").click()
                response = pdf_response.value
                assert response.status == 200, dict(status=response.status, error=response.text(), lab_status=page.locator('#lab-status').inner_text())
            event.value.save_as(root / f"{name}-scenario.pdf")
            assert (root / f"{name}-scenario.pdf").read_bytes().startswith(b"%PDF-")
            page.locator("#pilot-logout").click()
            expect(page).to_have_url(origin + "/login")
            assert page.request.get(origin + "/api/dashboard").status == 401
            page.get_by_label("Username", exact=True).fill("viewer@example.test")
            page.get_by_label("Password", exact=True).fill("Synthetic-test-password-123!")
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.locator("#classic").click(timeout=90000)
            expect(page.locator("#workspace-search")).to_be_visible(timeout=90000)
            assert page.request.get(origin + "/api/paper-history").status == 403
            expect(page.locator("#paper-history")).to_be_hidden()
            navigate("macro")
            expect(page.locator("#lab-prob-0")).to_be_disabled()
            expect(page.locator("#lab-quarters")).to_be_disabled()
            if os.environ.get('PILOT_REQUIRE_RESEARCH_REVIEW') == '1':
                expect(page.locator('#weekly-review-submit')).to_be_disabled()
            page.locator("#pilot-logout").click()
            expect(page).to_have_url(origin + "/login")
            if funding_revision:
                for user in ("bob", "alice"):
                    context.close()
                    context = browser.new_context(locale="en-US", reduced_motion="reduce")
                    page = context.new_page()
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.goto(origin + "/login")
                    page.get_by_label("Username", exact=True).fill(user + "@example.test")
                    page.get_by_label("Password", exact=True).fill("Synthetic-test-password-123!")
                    page.get_by_role("button", name="Sign in", exact=True).click()
                    page.locator("#classic").click(timeout=90000)
                    expect(page.locator("#pilot-account")).to_contain_text(user + "@example.test")
                    if user == "alice" and os.environ.get("PILOT_REQUIRE_RESEARCH_REVIEW") == "1":
                        page.locator("#decision-queue-filter").select_option("reviewed")
                        expect(page.locator(".decision-queue-card")).to_have_count(1)
                        expect(page.locator(".decision-queue-card")).to_contain_text("Changes Requested")
                    navigate("weekly")
                    page.locator("#funding-panel summary").click()
                    page.locator("#funding-list").click()
                    expect(page.locator("#funding-status")).to_contain_text("saved versions")
                    if user == "bob":
                        expect(page.locator("#funding-history option")).to_have_count(1)
                    else:
                        page.locator("#funding-history").select_option(funding_revision)
                        page.locator("#funding-open").click()
                        expect(page.locator("#funding-results")).to_contain_text("USD 650.00")
                        expect(page.locator("#funding-name")).to_have_value("Research reserve")
                        expect(page.locator("#funding-objective")).to_have_value("growth")
                        expect(page.locator("#funding-base")).to_have_value("UGX")
                        expect(page.locator("#funding-months")).to_have_value("120")
                        expect(page.locator("#funding-loss")).to_have_value("12.25")
                        page.locator("#funding-panel").screenshot(path=str(root / f"{name}-restored.png"))
                    page.locator("#pilot-logout").click()
                    expect(page).to_have_url(origin + "/login")
            assert not errors, errors
            assert len(benchmark_requests) == 1
            evidence[name] = dict(sections=visited, funding_revision=funding_revision, viewport_desktop=[1440, 1000], viewport_mobile=[390, 844],
                                  benchmark_scenarios=len(report["scenarios"]), page_errors=errors,
                                  profile_restored=bool(funding_revision), rebalance_compared=bool(funding_revision),
                                  fresh_session_restore=bool(funding_revision), tester_list_isolated=bool(funding_revision),
                                  review_reopened=bool(funding_revision and os.environ.get("PILOT_REQUIRE_RESEARCH_REVIEW") == "1"),
                                  logout_revoked=True, viewer_controls_disabled=True, scenario_busy_retry=True,
                                  scenario_metric_cases=len(report['scenarios']),
                                  grouped_navigation=True, command_search=True,
                                  fixed_reference_preserved=True, illustration_scaling=True,
                                  tester_navigation_ms=navigation_ms, benchmark_fetches=len(benchmark_requests),
                                  benchmark_download_sha256=file_hash(root / f"{name}-benchmark.json"))
            atomic_json(root / f"{name}-acceptance.json", dict(status="PASSED_ENGINE_ACCEPTANCE", **evidence[name]))
            context.close()
            browser.close()
    receipt = dict(status="PASSED_BROWSER_ACCEPTANCE", checked_at=datetime.now(timezone.utc).isoformat(),
                   browsers=evidence, execution_enabled=False,
                   source_hashes={p: file_hash(p) for p in ["pilot_server.py", "pilot_auth.py", "pilot_browser_test.py",
                                                           "pilot/bootstrap.js", "pilot/login.js", "pilot/benchmark.js", "pilot/pilot.css",
                                                           "pilot/sovereign.html", "pilot/sovereign.css", "pilot/sovereign.js",
                                                           "pilot/sovereign-data.js", "pilot/sovereign-services.js", "pilot/atlas.json",
                                                           "pilot/workspace.js", "pilot/home.js", "pilot/workspace-views.js", "pilot/weekly.js", "pilot/macro-monitor.js",
                                                           "portfolio_workspace.py", "pilot/decision-workspace.js",
                                                           "uganda_fx.py", "pilot/uganda-fx.js", "dashboard_runtime.py",
                                                           "investor_analytics.py",
                                                           "pilot/decision-workspace.html", "pilot/decision-workspace.css",
                                                           "pilot/weekly.html", "pilot/macro-monitor.html", "dashboard/investor.js",
                                                           "dashboard/investor.html", "dashboard/investor.css"]})
    if os.environ.get("PILOT_REQUIRE_WEEKLY") == "1":
        for source in ("pilot_history.py", "managed_performance.py", "managed_accounts.py", "pilot_funding.py", "global_mandate_research.py", "global_policy_research.py",
                       "portfolio_mandate_checks.py", "research/global_mandate_research_v1.json"):
            receipt["source_hashes"][source] = file_hash(source)
    if Path('pilot-release.json').is_file():
        release = strict_json('pilot-release.json')
        receipt['source_release_id'] = release['release_id']
        receipt['source_commit'] = release['source_commit']
    receipt['image_digest'] = os.environ.get('PILOT_QA_IMAGE_DIGEST')
    atomic_json(root / "acceptance.json", receipt)
    print(json.dumps(dict(status=receipt["status"], browsers=list(evidence))))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="http://127.0.0.1:8780")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--browsers", nargs="+", default=["chromium", "firefox", "webkit"])
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--benchmark", type=Path)
    args = parser.parse_args()
    if args.snapshot:
        with local_service(args.snapshot, args.benchmark, args.output, args.origin):
            run(args.origin, args.output, browsers=tuple(args.browsers))
    else:
        run(args.origin, args.output, browsers=tuple(args.browsers))
