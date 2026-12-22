import json

import pytest

from release_v1_evidence import check_browser, crosswalk
from strategy_integrity import file_hash


def test_legacy_collision_keeps_distinct_claims():
    rows = crosswalk()
    assert len(rows) == len({(row["source_sha256"], row["legacy_id"]) for row in rows}) == 65
    assert {row["section"] for row in rows if row["legacy_id"] == "R01.2"} == {"V1-09", "V1-28"}


def test_browser_receipt_tracks_source_changes(tmp_path):
    source = tmp_path / "view.js"
    source.write_text("first")
    path = tmp_path / "receipt.json"
    receipt = dict(status="PASSED_BROWSER_ACCEPTANCE", execution_enabled=False,
                   browsers={"chromium": {}}, source_hashes={str(source): file_hash(source)})
    path.write_text(json.dumps(receipt))
    assert check_browser(path)["status"] == "RECORDED_SOURCES_MATCH"
    source.write_text("second")
    assert check_browser(path)["status"] == "STALE"
    path.write_text(json.dumps({**receipt, "execution_enabled": True}))
    with pytest.raises(ValueError):
        check_browser(path)


def test_browser_comparison_rejects_mixed_and_incomplete_runs(tmp_path, monkeypatch):
    from release_v1_evidence import reconcile_browser_runs
    monkeypatch.chdir(tmp_path)
    from pathlib import Path
    sources = {}
    for name in ("pilot_funding.py", "global_mandate_research.py", "global_policy_research.py",
                 "portfolio_mandate_checks.py", "research/global_mandate_research_v1.json",
                 "pilot/weekly.html", "pilot/weekly.js", "pilot_browser_test.py", "pilot_server.py"):
        file = Path(name)
        file.parent.mkdir(exist_ok=True)
        file.write_text("test")
        sources[name] = file_hash(file)
    paths = []
    for engine in ("chromium", "webkit", "firefox"):
        download = Path(engine + "-benchmark.json")
        download.write_text("{}")
        row = dict(sections="decision-home proposal-analysis weekly overview portfolio dynamic growth engines benchmark macro performance news risk observations".split(),
                   page_errors=[], logout_revoked=True, viewer_controls_disabled=True,
                   funding_revision="a"*64, benchmark_download_sha256=file_hash(download))
        receipt = dict(status="PASSED_BROWSER_ACCEPTANCE", execution_enabled=False,
                       browsers={engine: row}, source_hashes=sources)
        path = Path(engine + ".json")
        path.write_text(json.dumps(receipt))
        paths.append(path)
    assert reconcile_browser_runs(paths[:2])["missing"] == ["firefox"]
    assert reconcile_browser_runs(paths)["status"] == "MATCHED_BROWSER_RUNS"
    for patch in (dict(page_errors=["error"]), dict(viewer_controls_disabled=False),
                  dict(sections=[]), dict(funding_revision="b"*64)):
        path.write_text(json.dumps({**receipt, "browsers": {engine: row | patch}}))
        with pytest.raises(ValueError):
            reconcile_browser_runs(paths)
    path.write_text(json.dumps(receipt))
    download.write_text("changed")
    with pytest.raises(ValueError, match="download"):
        reconcile_browser_runs(paths)


def test_exact_image_requires_three_matching_downloads(tmp_path):
    import runpy
    verify = runpy.run_path("deploy/pilot/image-acceptance.py")["verify_browser_receipt"]
    engines = {}
    for name in ("chromium", "webkit", "firefox"):
        artifact = tmp_path / f"{name}-benchmark.json"
        artifact.write_text("{}")
        engines[name] = dict(page_errors=[], logout_revoked=True, viewer_controls_disabled=True,
                             profile_restored=True, rebalance_compared=True, fresh_session_restore=True,
                             tester_list_isolated=True, review_reopened=True,
                             sections="decision-home proposal-analysis weekly overview portfolio dynamic growth engines benchmark macro performance news risk observations".split(),
                             funding_revision="a"*64, benchmark_download_sha256=file_hash(artifact))
    receipt = dict(image_digest="image", status="PASSED_BROWSER_ACCEPTANCE", execution_enabled=False, browsers=engines)
    verify(receipt, "image", tmp_path)
    for patch in (dict(image_digest="other"),dict(browsers={"webkit":engines["webkit"]}),dict(execution_enabled=True)):
        with pytest.raises(ValueError):
            verify(receipt|patch, "image", tmp_path)
    for key in ("profile_restored", "rebalance_compared", "fresh_session_restore",
                "tester_list_isolated", "review_reopened"):
        engines["firefox"][key] = False
        with pytest.raises(ValueError):
            verify(receipt, "image", tmp_path)
        engines["firefox"][key] = True
    engines["firefox"]["funding_revision"]="b"*64
    with pytest.raises(ValueError,match="differs"):
        verify(receipt,"image",tmp_path)
    artifact.write_text("changed")
    with pytest.raises(ValueError,match="download"):
        verify(receipt,"image",tmp_path)


def test_reconcile_browser_financial_exports(tmp_path):
    import runpy
    replay = runpy.run_path("deploy/pilot/image-acceptance.py")["reconcile_exports"]
    scenario = dict(status="SIMULATED", median_return=0.1, p05_return=-0.2,
                    p95_return=0.4, p95_drawdown=0.3, probability_loss_10pct=0.12)
    benchmark = dict(scenarios={"a": scenario, "b": scenario}, execution_enabled=False,
                     promotion_enabled=False, benchmark_id="fixed")
    comparison = ("Scenario,Illustration USD,Median return,P05 return,P95 return,"
                  "P95 drawdown magnitude,Loss greater than 10% frequency,Benchmark ID\n"
                  "b,200000,0.1,-0.2,0.4,0.3,0.12,fixed\na,200000,0.1,-0.2,0.4,0.3,0.12,fixed")
    fx = dict(execution_enabled=False, fees_included=False, settled_amount=None, mode="manual",
              quote=dict(kind="ENTERED_ASSUMPTION", pair="UGX_PER_USD", rate="3750"),
              original_currency="UGX", estimated_currency="USD",
              original_amount="3750000", estimated_amount="1000.00")
    macro = ("Session,As known at,DGS10,DGS3MO,10y minus 3m percentage points,Macro valid\n"
             "2026-01-02,2026-01-02T18:00:00+00:00,4,4.2,-0.2,true")
    browsers = {}
    files = {"benchmark.json": json.dumps(benchmark), "comparison.csv": comparison,
             "daily-macro.csv": macro, "currency-report.json": json.dumps(fx)}
    for engine in ("chromium", "firefox", "webkit"):
        browsers[engine] = dict(scenario_metric_cases=2, benchmark_scenarios=2, benchmark_fetches=1,
                                scenario_busy_retry=True, grouped_navigation=True, command_search=True,
                                fixed_reference_preserved=True, illustration_scaling=True)
        for name, value in files.items():
            (tmp_path / f"{engine}-{name}").write_text(value)
    receipt = dict(image_digest="image", browsers=browsers)
    assert len(replay(tmp_path, receipt)["sha256"]) == 12
    for name, altered in (
        ("comparison.csv", comparison.replace("0.12", "0.13")),
        ("comparison.csv", comparison.replace("a,200000", "b,200000")),
        ("currency-report.json", json.dumps(fx).replace("UGX_PER_USD", "USD_PER_UGX")),
        ("currency-report.json", json.dumps(fx | {"estimated_amount": "1000.01"})),
        ("daily-macro.csv", macro.replace("-0.2", "0.2")),
        ("daily-macro.csv", macro.replace("02T", "01T")),
        ("daily-macro.csv", macro.replace("18:00", "19:00")),
        ("benchmark.json", json.dumps(benchmark | {"promotion_enabled": True})),
    ):
        path = tmp_path / f"webkit-{name}"
        path.write_text(altered)
        with pytest.raises(ValueError):
            replay(tmp_path, receipt)
        path.write_text(files[name])
