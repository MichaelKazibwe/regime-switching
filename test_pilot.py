from collections import OrderedDict
from datetime import datetime, timezone
from http.client import HTTPConnection
import json
from types import SimpleNamespace
import threading

import pytest

from pilot_auth import AuthStore
from pilot_server import Pilot, BoundedServer, handler
from strategy_training_data import usable_session

PASSWORD = "Synthetic-test-password-123!"


def test_password_changes_rotate_sessions_and_revoke_old_password(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    store.add_user("tester@example.test", PASSWORD)
    token = store.login("tester@example.test", PASSWORD, "peer")
    session = store.session(token)
    assert session["must_change"]
    store.change_password(session, PASSWORD, PASSWORD + "-new")
    assert store.session(token) is None
    with pytest.raises(PermissionError):
        store.login("tester@example.test", PASSWORD, "peer")
    newer = store.login("tester@example.test", PASSWORD + "-new", "peer")
    assert not store.session(newer)["must_change"]
    store.revoke_user("tester@example.test")
    assert store.session(newer) is None


def test_session_idle_and_absolute_expiry(tmp_path):
    clock = [1000.0]
    store = AuthStore(tmp_path / "auth.sqlite3", clock=lambda: clock[0], idle_seconds=10, absolute_seconds=30)
    store.add_user("tester@example.test", PASSWORD, must_change=False)
    token = store.login("tester@example.test", PASSWORD, "peer")
    clock[0] += 11
    assert store.session(token) is None
    token = store.login("tester@example.test", PASSWORD, "peer")
    for _ in range(3):
        clock[0] += 9
        assert store.session(token)
    clock[0] += 4
    assert store.session(token) is None


def test_durable_login_limit_and_private_backup(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    store.add_user("tester@example.test", PASSWORD)
    for _ in range(10):
        with pytest.raises(PermissionError):
            store.login("tester@example.test", "incorrect-password-123", "peer")
    restarted = AuthStore(tmp_path / "auth.sqlite3")
    with pytest.raises(PermissionError):
        restarted.login("tester@example.test", PASSWORD, "peer")
    backup = tmp_path / "backup.sqlite3"
    restarted.backup(backup)
    assert AuthStore(backup).list_users()[0]["username"] == "tester@example.test"
    assert backup.stat().st_mode & 0o777 == 0o600
    assert PASSWORD.encode() not in backup.read_bytes()


def test_reset_requires_explicit_reactivation(tmp_path):
    store = AuthStore(tmp_path / "auth.sqlite3")
    store.add_user("tester@example.test", PASSWORD)
    store.revoke_user("tester@example.test")
    with pytest.raises(ValueError):
        store.reset_password("tester@example.test", PASSWORD + "-new")
    store.reset_password("tester@example.test", PASSWORD + "-new", reactivate=True)
    assert store.session(store.login("tester@example.test", PASSWORD + "-new", "peer"))["must_change"]


class FakeApplication:
    def __init__(self):
        self.payload = dict(training=dict(run_id="test-version", market_session=str(usable_session(datetime.now(timezone.utc)).date())),
                            plans=[{"id": "shared-research-example"}])
        self.lock = threading.Lock()
        self.results = OrderedDict(saved={"research": True})
        self.refresh_error = None
        self.news = SimpleNamespace(get=lambda: {"status": "UNAVAILABLE", "headlines": []})

    def refresh(self):
        pass

    def calculate(self, body):
        if set(body) != {"id"}:
            raise ValueError("Invalid synthetic fields")
        self.results[body["id"]] = body
        return {"result_id": body["id"], "execution_enabled": False}

    def pdf(self, result_id):
        if result_id not in self.results:
            raise ValueError("Not available in this user scope")
        return b"%PDF-synthetic-test"

    def portfolio_pdf(self, profile_id):
        if profile_id != "shared-research-example":
            raise ValueError("Invalid example")
        return b"%PDF-synthetic-example"


@pytest.fixture
def service(tmp_path):
    server = BoundedServer(("127.0.0.1", 0), handler(None))
    origin = f"http://127.0.0.1:{server.server_port}"
    pilot = Pilot(FakeApplication(), tmp_path, origin, insecure_local=True)
    server.RequestHandlerClass = handler(pilot)
    for name, role in [("alice@example.test", "tester"), ("bob@example.test", "tester"),
                       ("viewer@example.test", "viewer")]:
        pilot.auth.add_user(name, PASSWORD, role=role, must_change=False)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    def request(path, body=None, *, cookie=None, csrf=None, origin_header=origin, host=None, raw=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        headers = {"Host": host or f"127.0.0.1:{server.server_port}"}
        if cookie:
            headers["Cookie"] = cookie
        if csrf:
            headers["X-CSRF-Token"] = csrf
        if body is not None or raw is not None:
            headers.update({"Content-Type": "application/json", "Origin": origin_header})
            data = raw if raw is not None else json.dumps(body)
            connection.request("POST", path, data, headers)
        else:
            connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result
    yield pilot, request
    server.shutdown()
    server.server_close()
    thread.join(5)


def sign_in(request, name="alice@example.test"):
    status, headers, _ = request("/api/login", {"username": name, "password": PASSWORD})
    assert status == 200
    cookie = headers["Set-Cookie"].split(";")[0]
    _, _, body = request("/api/session", cookie=cookie)
    return cookie, json.loads(body)["csrf"]


def test_live_ui_revision_matches_the_document_and_changes_with_assets(service, monkeypatch, tmp_path):
    import re
    import shutil
    import pilot_server

    pilot, request = service
    cookie, _ = sign_in(request)
    for route in ("/", "/classic", "/sovereign"):
        assert request(route)[0] == 303
    assert request("/sovereign", cookie=cookie)[2] == request("/", cookie=cookie)[2]
    assert request("/api/ui-revision", cookie=cookie)[0] == 404
    pilot.live_ui = True
    assert request("/api/ui-revision")[0] == 401
    assets = tmp_path / "pilot-ui"
    shutil.copytree(pilot_server.PILOT_ASSETS, assets)
    monkeypatch.setattr(pilot_server, "PILOT_ASSETS", assets)

    def published():
        status, _, page = request("/", cookie=cookie)
        assert status == 200
        sovereign = re.search(rb'name="pilot-ui-revision" content="([a-f0-9]{64})"', page)[1].decode()
        assert page.replace(b'<meta name="pilot-ui-revision" content="' + sovereign.encode() + b'">', b"") \
            == pilot_server.sovereign_shell()
        status, _, classic = request("/classic", cookie=cookie)
        assert status == 200
        token = re.search(rb'name="pilot-ui-revision" content="([a-f0-9]{64})"', classic)[1].decode()
        revision = json.loads(request("/api/ui-revision", cookie=cookie)[2])
        assert revision["revision"] == token and revision["sovereign"] == sovereign
        return token, sovereign

    first, first_sovereign = published()
    css = assets / "decision-workspace.css"
    css.write_text(css.read_text() + "\n/* Live preview revision test */\n")
    assert first != published()[0]
    sheet = assets / "sovereign.css"
    sheet.write_text(sheet.read_text() + "\n/* Live preview revision test */\n")
    assert first_sovereign != published()[1]


def test_weekly_routes_require_login_and_verified_artifacts(service, monkeypatch, tmp_path):
    _, request = service
    monkeypatch.setenv("PILOT_WEEKLY_ROOT", str(tmp_path / "weekly"))
    for path in ("/api/weekly", "/api/weekly/pdf"):
        assert request(path)[0] == 401
    cookie, _ = sign_in(request, "viewer@example.test")
    assert request("/api/weekly", cookie=cookie)[0] == 503
    root = tmp_path / "weekly"
    root.mkdir()
    (root / "latest.json").write_text('{"research_id":"../escape"}')
    assert request("/api/weekly/pdf", cookie=cookie)[0] == 503


def test_daily_status_retains_failed_update_then_reports_new_version(service, monkeypatch):
    import pilot_daily
    pilot, request = service
    pilot.daily_root = "synthetic"
    cookie, _ = sign_in(request)
    def fail(*_):
        raise ValueError("Invalid new snapshot")
    monkeypatch.setattr(pilot_daily, "refresh", fail)
    status, _, body = request("/api/dashboard-status", cookie=cookie)
    assert status == 200
    assert json.loads(body)["version"] == "test-version"
    assert json.loads(body)["error"]
    def update(app, *_):
        app.payload["training"]["run_id"] = "next-daily-version"
        app.refresh_error = None
        return "revision"
    monkeypatch.setattr(pilot_daily, "refresh", update)
    pilot.daily_checked = 0
    assert json.loads(request("/api/dashboard-status", cookie=cookie)[2])["version"] == "next-daily-version"


def test_macro_monitor_requires_auth_and_source_bound_inputs(service):
    _, request = service
    assert request("/api/macro-alpha")[0] == 401
    assert request("/api/macro-monitor")[0] == 401
    assert request("/api/resilience-outlook")[0] == 401
    cookie, _ = sign_in(request, "viewer@example.test")
    assert request("/api/macro-monitor", cookie=cookie)[0] == 503
    status, _, outlook = request("/api/resilience-outlook", cookie=cookie)
    assert status == 200
    assert json.loads(outlook)["current_probability"] is None


def test_http_origin_cookie_csrf_and_logout(service):
    _, request = service
    assert request("/api/dashboard")[0] == 401
    assert request("/healthz")[0] == 200
    assert request("/api/login", {"username": "alice@example.test", "password": PASSWORD}, origin_header="https://attacker.invalid")[0] == 403
    cookie, csrf = sign_in(request)
    assert request("/api/dashboard", cookie=cookie)[0] == 200
    assert request("/api/dashboard", cookie=cookie, host="attacker.invalid")[0] == 403
    assert request("/api/reallocate", {"id": "private-a"}, cookie=cookie)[0] == 403
    assert request("/api/reallocate", {"id": "private-a"}, cookie=cookie, csrf=csrf)[0] == 200
    assert request("/api/logout", {}, cookie=cookie, csrf=csrf)[0] == 200
    assert request("/api/dashboard", cookie=cookie)[0] == 401


def test_http_user_calculation_isolation_and_roles(service):
    pilot, request = service
    alice, a_csrf = sign_in(request)
    bob, b_csrf = sign_in(request, "bob@example.test")
    assert request("/api/reallocate", {"id": "alice-private"}, cookie=alice, csrf=a_csrf)[0] == 200
    assert request("/api/scenario-pdf", {"result_id": "alice-private"}, cookie=alice, csrf=a_csrf)[0] == 200
    assert request("/api/scenario-pdf", {"result_id": "alice-private"}, cookie=bob, csrf=b_csrf)[0] == 400
    assert "alice-private" not in pilot.application.results
    viewer, v_csrf = sign_in(request, "viewer@example.test")
    assert request("/api/reallocate", {"id": "no-access"}, cookie=viewer, csrf=v_csrf)[0] == 403
    assert request("/api/portfolio-pdf", {"profile_id": "shared-research-example"}, cookie=viewer, csrf=v_csrf)[0] == 200
    pilot.auth.revoke_user("bob@example.test")
    assert request("/api/dashboard", cookie=bob)[0] == 401


def test_http_malformed_json_and_no_order_routes(service):
    _, request = service
    cookie, csrf = sign_in(request)
    assert request("/api/reallocate", raw='{"id":"a","id":"b"}', cookie=cookie, csrf=csrf)[0] == 400
    assert request("/api/reallocate", raw='{"id":NaN}', cookie=cookie, csrf=csrf)[0] == 400
    assert request("/api/orders", {}, cookie=cookie, csrf=csrf)[0] == 404
    assert request("/api/reallocate", raw='x' * 9000, cookie=cookie, csrf=csrf)[0] == 400


def test_production_origin_requires_https_and_secure_host_cookie(tmp_path):
    with pytest.raises(ValueError):
        Pilot(FakeApplication(), tmp_path, "http://example.test")
    secure = Pilot(FakeApplication(), tmp_path, "https://pilot.example.test")
    assert secure.secure and secure.cookie_name.startswith("__Host-")


def test_forwarded_client_ip_is_trusted_only_from_configured_proxy(tmp_path, monkeypatch):
    import pilot_server

    pilot = Pilot(FakeApplication(), tmp_path, "https://pilot.example.test", trusted_proxy="proxy")
    monkeypatch.setattr(pilot_server.socket, "getaddrinfo", lambda *a, **k: [(None, None, None, None, ("172.20.0.2", 0))])
    assert pilot.peer_identity("172.20.0.2", "192.0.2.10, 198.51.100.8") == "198.51.100.8"
    assert pilot.peer_identity("203.0.113.5", "198.51.100.8") == "203.0.113.5"
    assert pilot.peer_identity("172.20.0.2", "invalid") == "172.20.0.2"


def test_pilot_scripts_have_content_bound_csp():
    import base64
    import hashlib
    import re
    from pilot_server import shell, auth_page

    for html in [shell().decode(), auth_page().decode(), auth_page(True).decode()]:
        scripts = re.findall(r"<script>([\s\S]*?)</script>", html)
        assert len(scripts) == 1
        digest = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
        assert "sha256-" + digest in html
        assert "sessionStorage" not in html


def test_duplicate_invitation_preserves_existing_credentials(tmp_path):
    store=AuthStore(tmp_path/'auth.sqlite3')
    store.add_user('test-user',PASSWORD,must_change=False)
    with pytest.raises(ValueError,match='already exists'):
        store.add_user('test-user',PASSWORD+'different')
    assert store.login('test-user',PASSWORD,'synthetic-peer')
    assert len(store.list_users())==1


def test_viewer_cannot_record_research_approval(service):
    _,request=service
    cookie,csrf=sign_in(request,'viewer@example.test')
    assert request('/api/review',{},cookie=cookie,csrf=csrf)[0]==403


def test_workspace_requires_login_and_uses_authenticated_actor(service, monkeypatch):
    pilot, request = service
    assert request('/api/workspace')[0] == 401
    def payload(session, *, allow_retained=False):
        assert allow_retained
        return dict(actor=session['user_id'], role=session['role'], execution_enabled=False)
    monkeypatch.setattr(pilot, 'workspace_payload', payload)
    alice, _ = sign_in(request)
    viewer, _ = sign_in(request, 'viewer@example.test')
    a = json.loads(request('/api/workspace', cookie=alice)[2])
    b = json.loads(request('/api/workspace', cookie=viewer)[2])
    assert a['actor'] != b['actor']
    assert a['role'] == 'tester' and b['role'] == 'viewer'
    assert not a['execution_enabled'] and not b['execution_enabled']


def test_overloaded_server_returns_bounded_service_unavailable():
    class Request:
        sent=b''
        closed=False
        def settimeout(self,_):pass
        def sendall(self,value):self.sent=value
        def close(self):self.closed=True
    server=BoundedServer.__new__(BoundedServer)
    server.slots=threading.BoundedSemaphore(0)
    request=Request()
    server.process_request(request,('127.0.0.1',0))
    assert request.sent.startswith(b'HTTP/1.1 503') and b'Retry-After: 1' in request.sent
    assert request.closed


def test_dashboard_status_completes_while_scenario_is_running(service, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    pilot, request = service
    cookie, csrf = sign_in(request)
    entered, release = threading.Event(), threading.Event()

    def calculate(body):
        entered.set()
        if not release.wait(5):
            raise RuntimeError("Scenario did not get released")
        return {"result_id": body["id"]}

    monkeypatch.setattr(pilot.application, "calculate", calculate)
    with ThreadPoolExecutor() as pool:
        scenario = pool.submit(request, "/api/reallocate", {"id": "test"}, cookie=cookie, csrf=csrf)
        try:
            assert entered.wait(5)
            status = pool.submit(request, "/api/dashboard-status", cookie=cookie)
            assert status.result(timeout=3)[0] == 200
            assert not scenario.done()
        finally:
            release.set()
        assert scenario.result(timeout=3)[0] == 200


def test_weekly_read_retains_verified_revision_only_until_evidence_changes(service, monkeypatch, tmp_path):
    import hashlib
    import weekly_portfolios

    pilot, request = service
    root = tmp_path / "weekly"
    monkeypatch.setenv("PILOT_WEEKLY_ROOT", str(root))
    good = "a" * 64
    directory = root / good
    directory.mkdir(parents=True)
    pointer = root / "latest.json"
    pointer.write_text(json.dumps({"research_id": good}))
    pdf = b"%PDF-verified synthetic research"
    (directory / "dashboard-report.pdf").write_bytes(pdf)
    manifest = {"files": {"dashboard-report.pdf": hashlib.sha256(pdf).hexdigest()}}
    (directory / "manifest.json").write_text(json.dumps(manifest))
    report = {"research_id": good, "market_session": weekly_portfolios.weekly_session(datetime.now(timezone.utc)),
              "candidates": {}, "execution_enabled": False}
    (directory / "recommendations.json").write_text(json.dumps(report))

    def published(location):
        revision = json.loads((location / "latest.json").read_text())["research_id"]
        if revision != good:
            raise ValueError("Synthetic invalid candidate")
        return directory, report

    monkeypatch.setattr(weekly_portfolios, "published", published)
    cookie, _ = sign_in(request)
    status, _, body = request("/api/weekly", cookie=cookie)
    assert status == 200 and not json.loads(body)["retained"]
    global_policies = json.loads(body)["global_research_policies"]
    assert global_policies["policies"]["public_operating_treasury"]["cash_bills"] == "0.85"
    assert global_policies["execution_enabled"] is global_policies["promotion_enabled"] is False

    pointer.write_text(json.dumps({"research_id": "b" * 64}))
    status, _, body = request("/api/weekly", cookie=cookie)
    assert status == 200 and json.loads(body)["retained"] and json.loads(body)["stale"]
    assert request(f"/api/weekly/pdf/{good}", cookie=cookie)[2] == pdf
    with pytest.raises(ValueError, match="invalid candidate"):
        pilot.verified_weekly(root)

    pointer.write_text(json.dumps({"research_id": good}))
    assert not json.loads(request("/api/weekly", cookie=cookie)[2])["retained"]

    pointer.unlink()
    assert json.loads(request("/api/weekly", cookie=cookie)[2])["retained"]
    (directory / "recommendations.json").write_text("{}")
    assert request("/api/weekly", cookie=cookie)[0] == 503


def test_bad_optional_macro_evidence_keeps_core_dashboard_available(service, tmp_path):
    pilot, request = service
    pilot.snapshot_root = tmp_path
    (tmp_path / "macro-alpha.json").write_text('{"forecast":null}')
    cookie, _ = sign_in(request)
    status, _, body = request("/api/dashboard", cookie=cookie)
    assert status == 200
    payload = json.loads(body)
    assert payload["training"]["run_id"] == "test-version"
    assert payload["macro_alpha"]["status"] == "UNAVAILABLE"
    assert payload["macro_alpha"]["execution_enabled"] is False


def test_saved_review_history_is_authenticated_and_actor_scoped(service, monkeypatch):
    from portfolio_workspace import review_target
    from strategy_integrity import fingerprint
    import weekly_portfolios

    _, request = service
    assert request("/api/review")[0] == 401
    research = {"research_id": "a"*64, "market_session": "2026-12-11",
                "candidates": {"short": {"policy": {"label": "Synthetic mandate"}}}}
    monkeypatch.setattr(weekly_portfolios, "published", lambda _: (None,research))
    cookie, csrf = sign_in(request)
    details = dict(research_id=research["research_id"], horizon="short", decision="CHANGES_REQUESTED",
                   rationale="Disposable review evidence",
                   expected_revision=fingerprint(review_target(research,"short")))
    status, _, receipt = request("/api/review", details, cookie=cookie, csrf=csrf)
    assert status == 200
    status, _, history = request("/api/review", cookie=cookie)
    assert status == 200
    assert json.loads(history)["reviews"][0]["review_id"] == json.loads(receipt)["review_id"]
    other, _ = sign_in(request, "bob@example.test")
    assert json.loads(request("/api/review", cookie=other)[2])["reviews"] == []


def test_reporting_requires_login_and_handles_missing_evidence(service, monkeypatch, tmp_path):
    _, request = service
    monkeypatch.setenv("PILOT_WEEKLY_ROOT", str(tmp_path / "missing"))
    assert request("/api/reporting")[0] == 401
    cookie, _ = sign_in(request, "viewer@example.test")
    status, _, body = request("/api/reporting", cookie=cookie)
    assert status == 200
    report = json.loads(body)
    assert set(report["reports"]) == {"investor", "firm", "shareholder"}
    assert report["weekly"] is None and report["models"] == {}
    assert report["execution_enabled"] is False


def test_uganda_fx_requires_authentication_and_csrf(service, monkeypatch):
    _, request = service
    monkeypatch.delenv("PILOT_UGANDA_FX_RATES", raising=False)
    assert request("/api/uganda-fx")[0] == 401
    cookie, csrf = sign_in(request, "viewer@example.test")
    assert json.loads(request("/api/uganda-fx", cookie=cookie)[2])["status"] == "UNCONFIGURED"
    inputs = dict(mode="manual", currency="UGX", amount="3750000", rate="3750")
    assert request("/api/uganda-fx", inputs, cookie=cookie)[0] == 403
    status, _, response = request("/api/uganda-fx", inputs, cookie=cookie, csrf=csrf)
    assert status == 200 and json.loads(response)["estimated_amount"] == "1000.00"
    status, _, response = request("/api/uganda-fx", dict(inputs, rate="0"), cookie=cookie, csrf=csrf)
    assert status == 400 and "supported range" in json.loads(response)["error"]


def test_private_funding_receipt(service):
    _, request = service
    inputs = dict(mandate="private_investor", multi_goal=False, as_of="2026-12-22T00:00:00+00:00",
                  cash_accounts={"USD": {"opening_cash": 100.01, "reserve": 10}},
                  obligations=[dict(due="2027-01-01", amount=10, currency="USD")], settlement_buffer_days=0)
    body = dict(action="preview", inputs=inputs)
    cookie, csrf = sign_in(request)
    def post(data):
        return request("/api/funding", data, cookie=cookie, csrf=csrf)
    assert request("/api/funding", body, cookie=cookie)[0] == 403
    result = json.loads(post(body)[2])
    assert round(sum(map(float, result["plan"]["allocations"]["USD"].values())), 2) == 80.01
    save = dict(body, action="save", revision=result["revision"])
    saved = post(save)
    assert saved[0] == 200 and saved[2] == post(save)[2]
    reopen = dict(action="open", revision=result["revision"])
    assert post(reopen)[2] == saved[2]
    assert json.loads(post({"action": "list"})[2])["records"][0]["revision"] == result["revision"]
    inputs["name"] = "Long-term research"
    named = json.loads(post(body)[2])
    assert post(dict(body, action="save", revision=named["revision"]))[0] == 200
    records = json.loads(post({"action": "list"})[2])["records"]
    assert len(records) == 2 and records[0]["name"] == inputs["name"]
    inputs["cash_accounts"]["USD"]["reserve"] = 20
    assert post(save)[0] == 400
    cookie, csrf = sign_in(request, "bob@example.test")
    assert post(reopen)[0] == 400
    assert json.loads(post({"action": "list"})[2])["records"] == []
    cookie, csrf = sign_in(request, "viewer@example.test")
    assert post(body)[0] == 403


def test_paper_history_session_scope_and_fail_closed(service):
    pilot, request = service
    path = "/api/paper-history"
    assert request(path)[0] == 401
    cookie, _ = sign_in(request)
    assert json.loads(request(path, cookie=cookie)[2])["status"] == "NO_ASSIGNED_PAPER_HISTORY"
    assert request(path + "?account=other", cookie=cookie)[0] == 404
    folder = pilot.state / "paper-history"
    folder.mkdir()
    with pilot.auth.connection() as db:
        actor = db.execute("SELECT id FROM users WHERE username=?", ("alice@example.test",)).fetchone()[0]
    (folder/"bindings.json").write_text(json.dumps({actor: dict(tenant="t", account="a", base_currency="USD")}))
    assert request(path, cookie=cookie)[0] == 503
    bob, _ = sign_in(request, "bob@example.test")
    assert json.loads(request(path, cookie=bob)[2])["status"] == "NO_ASSIGNED_PAPER_HISTORY"
    viewer, _ = sign_in(request, "viewer@example.test")
    assert request(path, cookie=viewer)[0] == 403


def test_publication_session_and_writer_boundary(service):
    _, request = service
    path = "/api/publications"
    assert request(path)[0] == 401
    cookie, csrf = sign_in(request, "viewer@example.test")
    status, headers, body = request(path, cookie=cookie)
    assert status == 200 and not json.loads(body)["write"]
    assert headers["Cache-Control"] == "no-store"
    assert request(path, {"action":"preview"}, cookie=cookie)[0] == 403
    for action in ("generate", "template"):
        assert request(path, {"action":action}, cookie=cookie, csrf=csrf)[0] == 403
