"""Bounded invitation-only research pilot; no orders or public recommendations."""

import argparse
import base64
from collections import OrderedDict
from copy import copy, deepcopy
from datetime import datetime, timezone
import fcntl
import hashlib
import hmac
import ipaddress
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import signal
import socket
import tempfile
import threading
import time
from urllib.parse import urlsplit

from pilot_auth import AuthStore
from strategy_dashboard_server import Application
from investor_dashboard import ASSETS
from strategy_integrity import strict_json, file_hash
from strategy_training_data import usable_session

LOG = logging.getLogger("regime.pilot")
PILOT_ASSETS = Path(__file__).resolve().parent / "pilot"


def encode(data):
    return json.dumps(data, allow_nan=False).encode()


def file_stamp(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def reference_with_snapshot(result, payload):
    """Use only the already verified application payload, never newer or guessed marks."""
    import math

    if result.get("status") not in {"RETAINED", "UNAVAILABLE"}:
        return result
    try:
        market = payload["latest_market"]
        training = payload["training"]
        session = market["session"]
        captured = training["captured_at"]
        if (market["kind"] != "HISTORICAL_ADJUSTED_CLOSE_NOT_EXECUTABLE_QUOTES"
                or session != result["expected"] or session != training["market_session"]
                or not captured or datetime.fromisoformat(captured).tzinfo is None
                or (result.get("observation") or {}).get("session") == session):
            return result
        quotes = {}
        for symbol in CloseMonitor.symbols:
            row = market["instruments"][symbol]
            close = row["close"]
            if (type(close) not in (int, float) or not math.isfinite(close) or close <= 0
                    or row["history"][-1] != [session, close]):
                return result
            quotes[symbol] = close
        return {**result, "status": "RETAINED", "observation": {
            "session": session, "quotes": quotes, "fetched_at": captured,
            "source": "VERIFIED_SNAPSHOT"}}
    except (KeyError, ValueError, IndexError, TypeError, AttributeError):
        return result


class CloseMonitor:
    """Local reference quotes. No writes to the model dataset or account ledgers."""

    symbols = ("SPY", "IEF", "GLD")

    def __init__(self):
        self.lock = threading.Lock()
        self.previous = None
        self.cache = None
        self.checked = None

    @staticmethod
    def download(symbols, **options):
        import yfinance as yf
        return yf.download(symbols, **options)

    def read(self, now):
        import math
        from datetime import timedelta

        day = usable_session(now)
        expected = str(day.date())
        with self.lock:
            if self.cache and self.cache["expected"] == expected:
                ttl = 900 if self.cache["status"] == "CURRENT" else 60
                if 0 <= time.monotonic() - self.checked < ttl:
                    return self.cache
            try:
                raw = self.download(list(self.symbols), start=str((day - timedelta(days=14)).date()),
                                    end=str((day + timedelta(days=1)).date()), auto_adjust=True,
                                    threads=False, progress=False, timeout=6)
                close = raw["Close"]
                if (not close.index.is_unique or not close.index.is_monotonic_increasing
                        or not close.columns.is_unique or close.index[-1] != day):
                    raise ValueError("Reference session mismatch")
                quotes = {s: float(close.loc[day, s]) for s in self.symbols}
                if not all(math.isfinite(x) and x > 0 for x in quotes.values()):
                    raise ValueError("Invalid reference price")
                self.previous = dict(session=expected, quotes=quotes, fetched_at=now.isoformat())
                status = "CURRENT"
            except Exception:
                LOG.warning("Reference close unavailable or incomplete, retaining dated observations")
                status = "RETAINED" if self.previous else "UNAVAILABLE"
            self.checked = time.monotonic()
            self.cache = dict(status=status, expected=expected, observation=self.previous,
                              currency="USD", execution_enabled=False)
            return self.cache


def pilot_news(cache):
    """Live preview sources are separate from the sealed historical headline capture."""
    if cache.synthetic:
        return cache.get()
    from concurrent.futures import ThreadPoolExecutor
    import market_news

    with cache.lock:
        if cache.updated is not None and time.monotonic() - cache.updated < 300:
            return cache.value
        sources = dict(market_news.SOURCES)
        sources["Yahoo Finance"] = "https://feeds.finance.yahoo.com/rss/2.0/headline?s=SPY&region=US&lang=en-US"
        market_news.HOSTS.add("feeds.finance.yahoo.com")
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(market_news.fetch_source, sources.items()))
        now = datetime.now(timezone.utc)
        rows, providers = {}, []
        previous = cache.value or {}
        for headlines, meta in responses:
            if meta["source"] == "Yahoo Finance":
                meta["scope"] = "SPY headlines"
            if not headlines:
                # A retained row must have a dated publication and the same feed URL.
                prior = next((p for p in previous.get("sources", [])
                              if p.get("source") == meta["source"] and p.get("url") == meta["url"]), None)
                if prior:
                    for item in previous.get("headlines", []):
                        if item.get("source") != meta["source"]:
                            continue
                        try:
                            age = (now - datetime.fromisoformat(item["published_at"])).total_seconds()
                        except (TypeError, ValueError, KeyError):
                            continue
                        if 0 <= age <= 14 * 86400 and market_news.safe_link(item.get("url", "")):
                            rows.setdefault(item["url"], dict(item, retained=True))
                            meta["status"] = "CACHED_AFTER_REFRESH_FAILURE"
                            meta["original_fetched_at"] = prior.get("original_fetched_at") or previous.get("fetched_at")
            providers.append(meta)
            for item in headlines:
                if datetime.fromisoformat(item["published_at"]) <= now:
                    rows[item["url"]] = item
        items = sorted(rows.values(), key=lambda item: item["published_at"], reverse=True)[:45]
        status = "UNAVAILABLE"
        if items:
            status = "AGED_HEADLINES"
            if any(item.get("retained") for item in items):
                status = "CACHED_AFTER_REFRESH_FAILURE"
            if any(not item.get("aged") and not item.get("retained") for item in items):
                status = "LIVE_HEADLINES"
        cache.value = dict(status=status, fetched_at=now.isoformat(), headlines=items,
                           sources=providers, refresh_seconds=300,
                           use="Information only. No trading signal or order authority.")
        cache.updated = time.monotonic()
        return cache.value


def lifecycle_summary(research_id, root=Path("var/lifecycle")):
    """Expose only public research diagnostics matching this exact weekly revision."""
    from strategy_integrity import fingerprint, strict_json

    try:
        pointer = strict_json(root / "latest.json")
        job = pointer["job"]
        if len(job) != 64 or any(c not in "0123456789abcdef" for c in job):
            return None
        report = strict_json(root / "jobs" / job / "review.json")
        body = report["body"]
        if (report["digest"] != pointer["digest"] or fingerprint(body) != report["digest"]
                or body["job"] != job or body["research_id"] != research_id
                or body["execution_enabled"] is not False or body["promotion_enabled"] is not False):
            return None
        keys = ("models", "drift", "executed_at", "cutoff", "decision", "blockers", "gates_missing")
        return {**{k: body[k] for k in keys}, "calendar": body["inputs"]["slots"]}
    except (OSError, KeyError, TypeError, ValueError):
        return None


def shell(*, live_ui=False):
    research = "\n".join((PILOT_ASSETS / name).read_text() for name in (
        "benchmark.js", "weekly.js", "macro-monitor.js", "workspace.js",
    ))
    script = "\n".join([
        (PILOT_ASSETS / "bootstrap.js").read_text(),
        (PILOT_ASSETS / "workspace-views.js").read_text(),
        "function initializeResearch(pilotResearchPayload, initialWorkspaceView) {",
        (ASSETS / "investor.js").read_text(),
        research,
        """return {view, search: openWorkspaceSearch, instrument(symbol) {
            document.getElementById('asset-search').value = symbol;
            renderAssets();
            assetDetail(symbol);
        }, async review(horizon, revision) {
            document.getElementById('weekly-horizon').value = horizon;
            reviewQueueRevision = revision;
            text('weekly-review-status', '');
            await renderWeeklyResearch(true);
            if (revision && (weeklyRefreshError || weeklyResearch?.research_id !== revision)) {
                text('weekly-review-status', 'The proposal revision changed. Return to Home and refresh the review queue.');
                return;
            }
            document.getElementById('weekly-review-submit').closest('article').scrollIntoView({
                block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
            });
        }}; }""",
        (PILOT_ASSETS / "home.js").read_text(),
        (PILOT_ASSETS / "decision-workspace.js").read_text(),
        (PILOT_ASSETS / "uganda-fx.js").read_text(),
        """} catch(error) {
            document.getElementById('decision-status').textContent = 'Workspace unavailable. Please sign in again.';
        }})();""",
    ])
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    html = (ASSETS / "investor.html").read_text()
    html = html.replace("<body>", "<body data-home-shell>", 1)
    html = html.replace('</nav>', '<button class="nav" data-view="benchmark">Cycle benchmark</button><button class="nav" data-view="weekly">Weekly portfolios</button></nav>', 1)
    html = html.replace('</aside>', '<a href="/" class="button">Sovereign dashboard</a><div id="pilot-account" class="small"></div><button id="pilot-logout" class="button">Sign out</button></aside>', 1)
    html = html.replace('</nav>', '<button class="nav" data-view="decision-home">Home</button><button class="nav" data-view="proposal-analysis">Proposal analysis</button></nav>', 1)
    html = html.replace('<div id="observations-summary" class="macro-grid"></div>',
                        '<div id="observations-summary" class="macro-grid"></div>'
                        '<article class="panel"><h2>Data publication pipeline</h2>'
                        '<div id="operations-pipeline" class="metric-list">Awaiting operational status.</div></article>', 1)
    html = html.replace('</main>', (PILOT_ASSETS / "decision-workspace.html").read_text() + '</main>', 1)
    html = html.replace('</main>', (PILOT_ASSETS / "benchmark.html").read_text() + '</main>', 1)
    html = html.replace('</main>', (PILOT_ASSETS / "weekly.html").read_text() + '</main>', 1)
    html = html.replace('</main>', (PILOT_ASSETS / "macro-monitor.html").read_text() + '</main>', 1)
    document = (html.replace("default-src 'none';", "default-src 'none'; connect-src 'self';")
            .replace("__SCRIPT_HASH__", digest).replace("__STYLE__", (ASSETS / "investor.css").read_text()
                     + "\n" + (PILOT_ASSETS / "pilot.css").read_text()
                     + "\n" + (PILOT_ASSETS / "decision-workspace.css").read_text())
            .replace("__SCRIPT__", script).replace("__DATA__", "{}").encode())
    if not live_ui:
        return document
    revision = hashlib.sha256(document).hexdigest().encode()
    return document.replace(b"</head>", b'<meta name="pilot-ui-revision" content="'+revision+b'"></head>', 1)


def sovereign_shell(*, live_ui=False):
    """Default authenticated UI. Never load the design reference or demo data."""
    from research_notice import RESEARCH_NOTICE
    atlas = (PILOT_ASSETS / "atlas.json").read_text().replace("<", r"\u003c")
    script = '"use strict";\nconst atlasData=' + atlas + ";\n" + "\n".join((PILOT_ASSETS / name).read_text() for name in (
        "sovereign-data.js", "sovereign-services.js", "publication-studio.js", "sovereign.js",
    ))
    # The converter is the same persistent form and controller as in the decision workspace.
    source = (PILOT_ASSETS / "decision-workspace.html").read_text()
    start = source.index('<details id="uganda-fx-panel"')
    panel = source[start:source.index("</details>", start) + len("</details>")]
    panel = panel.replace('class="panel" open', 'class="card pad"').replace('class="button', 'class="btn')
    script += "\n;(function(fetch){\n" + (PILOT_ASSETS / "uganda-fx.js").read_text() + "\n})(currencyRequest);"
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    document = ((PILOT_ASSETS / "sovereign.html").read_text()
            .replace("__SCRIPT_HASH__", digest)
            .replace("__CURRENCY__", panel)
            .replace("__RESEARCH_NOTICE__", RESEARCH_NOTICE)
            .replace("__STYLE__", (PILOT_ASSETS / "sovereign.css").read_text())
            .replace("__SCRIPT__", script).encode())
    if not live_ui:
        return document
    revision = hashlib.sha256(document).hexdigest().encode()
    return document.replace(b"</head>", b'<meta name="pilot-ui-revision" content="'+revision+b'"></head>', 1)


def auth_page(change=False):
    html = (PILOT_ASSETS / "login.html").read_text()
    script = (PILOT_ASSETS / "login.js").read_text()
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return (html.replace("__SCRIPT_HASH__", digest).replace("__SCRIPT__", script)
            .replace("__MODE__", "password" if change else "login").encode())


class Pilot:
    def __init__(self, application, state, origin, *, insecure_local=False, benchmark=None, trusted_proxy=None):
        parsed = urlsplit(origin)
        if (parsed.path not in {"", "/"} or parsed.query or parsed.fragment or parsed.username
                or parsed.password or not parsed.hostname
                or (parsed.scheme != "https" and not (
                    insecure_local and parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost"}))):
            raise ValueError("Use an HTTPS public origin; HTTP is permitted only for explicit loopback tests")
        self.origin = origin.rstrip("/")
        self.host = parsed.netloc
        self.secure = parsed.scheme == "https"
        self.cookie_name = "__Host-regime_session" if self.secure else "regime_test_session"
        self.application, self.state = application, Path(state)
        self.state.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.auth = AuthStore(self.state / "auth.sqlite3")
        self.users, self.rate = OrderedDict(), OrderedDict()
        self.rate_lock = threading.Lock()
        self.benchmark = Path(benchmark) if benchmark else None
        self.trusted_proxy = trusted_proxy
        self.daily_root = os.environ.get("PILOT_DAILY_ROOT")
        self.daily_revision = None
        self.daily_checked = 0.
        self.snapshot_root = None
        self.live_ui = False
        self.close_monitor = CloseMonitor()
        self.macro_monitor_cache = None
        self.macro_monitor_lock = threading.Lock()
        self.recession_lock = threading.Lock()
        self.recession_cache = None
        self.refresh_lock = threading.Lock()
        self.scenario_lock = threading.Lock()
        self.weekly_lock = threading.Lock()
        self.weekly_cache = None
        self.workspace_cache = None
        self.experiment_lock = threading.Lock()
        self.experiment_cache = None

    def evidence_root(self, revision):
        return Path(self.daily_root) / revision if self.daily_root and revision else self.snapshot_root

    def verified_macro_monitor(self, app, revision):
        key = (app.payload["training"]["run_id"], revision)
        with self.macro_monitor_lock:
            if self.macro_monitor_cache is None or self.macro_monitor_cache[0] != key:
                from macro_monitor import snapshot_payload

                root = self.evidence_root(revision)
                if root is None:
                    raise ValueError("Portable daily macro evidence unavailable")
                self.macro_monitor_cache = key, snapshot_payload(root)
            return self.macro_monitor_cache[1]

    def macro_monitor_payload(self):
        app, revision = self.current()
        result = self.verified_macro_monitor(app, revision)
        return {**result, "macro_alpha": self.macro_alpha_payload(revision), "stale": app.payload["training"]["market_session"] != str(usable_session(datetime.now(timezone.utc)).date()),
                "update_error": app.refresh_error}

    def current(self):
        with self.application.lock:
            return copy(self.application), self.daily_revision

    def refresh(self):
        if not self.refresh_lock.acquire(blocking=False):
            return
        try:
            if self.daily_root and time.monotonic() - self.daily_checked < 60:
                return
            candidate, active_revision = self.current()
            previous_payload = candidate.payload
            revision = active_revision
            if self.daily_root:
                self.daily_checked = time.monotonic()
                try:
                    from pilot_daily import refresh
                    revision = refresh(candidate, self.daily_root, self.state, active_revision)
                except (OSError, ValueError, KeyError, TypeError):
                    candidate.refresh_error = "Daily update unavailable or invalid; retaining the last verified snapshot."
            else:
                candidate.refresh()
            with self.application.lock:
                if candidate.payload is not previous_payload:
                    from pilot_daily import FIELDS
                    for field in FIELDS:
                        setattr(self.application, field, getattr(candidate, field))
                self.application.refresh_error = candidate.refresh_error
                self.daily_revision = revision
        finally:
            self.refresh_lock.release()

    def peer_identity(self, peer, forwarded):
        if self.trusted_proxy and forwarded:
            try:
                trusted = {r[4][0] for r in socket.getaddrinfo(self.trusted_proxy, None, type=socket.SOCK_STREAM)}
                if peer in trusted:
                    return str(ipaddress.ip_address(forwarded.split(",")[-1].strip()))
            except (OSError, ValueError):
                pass
        return peer

    def throttle(self, key, *, limit=180, now=None):
        now = time.monotonic() if now is None else now
        with self.rate_lock:
            count, start = self.rate.get(key, (0, now))
            if now - start >= 60:
                count, start = 0, now
            self.rate[key] = (count + 1, start)
            self.rate.move_to_end(key)
            while len(self.rate) > 4096:
                self.rate.popitem(last=False)
            return count < limit

    def user_application(self, session, app, revision):
        key = session["user_id"]
        version = (app.payload["training"]["run_id"], revision)
        cached = self.users.get(key)
        if cached is None or cached[0] != version:
            personal = copy(app)
            personal.results = deepcopy(app.results)
            personal.output = self.state / "scenarios" / key
            personal.output.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.users[key] = (version, personal)
        self.users.move_to_end(key)
        while len(self.users) > 64:
            self.users.popitem(last=False)
        return self.users[key][1]

    def verified_weekly(self, root, *, allow_retained=False):
        try:
            return (*self.current_weekly(root), False)
        except (OSError, ValueError, TypeError, KeyError):
            if not allow_retained or self.weekly_cache is None:
                raise
            key, data, manifest = self.weekly_cache
            cached_root, revision, stamps = key
            if (root != cached_root
                    or tuple(file_stamp(path) for path in self.weekly_evidence_paths(root / revision)) != stamps[1:]):
                raise
            return root / revision, data, manifest, key, True

    @staticmethod
    def weekly_evidence_paths(directory):
        from weekly_portfolios import SOURCES

        artifacts = ("manifest.json", "recommendations.json", "dashboard-report.pdf")
        return (directory, *(directory / name for name in artifacts), *map(Path, sorted(SOURCES)))

    def current_weekly(self, root):
        from weekly_portfolios import published

        pointer = root / "latest.json"
        revision = strict_json(pointer)["research_id"]
        if not isinstance(revision, str) or len(revision) != 64 or any(c not in "0123456789abcdef" for c in revision):
            raise ValueError("Invalid weekly research revision")
        directory = root / revision
        if directory.is_symlink():
            raise ValueError("Symlink weekly release rejected")
        paths = (pointer, *self.weekly_evidence_paths(directory))
        key = (root, revision, tuple(file_stamp(path) for path in paths))
        if self.weekly_cache is None or self.weekly_cache[0] != key:
            verified_directory, data = published(root)
            if verified_directory != directory or tuple(file_stamp(path) for path in paths) != key[2]:
                raise ValueError("Weekly publication changed during verification")
            manifest = strict_json(directory / "manifest.json")
            if tuple(file_stamp(path) for path in paths) != key[2]:
                raise ValueError("Weekly manifest changed during verification")
            self.weekly_cache = key, data, manifest
        return directory, self.weekly_cache[1], self.weekly_cache[2], key

    def workspace_payload(self, session, *, allow_retained=False):
        from weekly_portfolios import weekly_session
        from portfolio_workspace import archive_directories, workspace
        from review_workflow import history

        app, revision = self.current()
        root = Path(os.environ.get("PILOT_WEEKLY_ROOT", "var/weekly-portfolios/published"))
        market_session = app.payload["training"]["market_session"]
        with self.weekly_lock:
            _, research, manifest, weekly_key, retained = self.verified_weekly(root, allow_retained=allow_retained)
            archive = archive_directories(root)
            paths = list(archive)
            paths.extend(entry / name for entry in archive if not entry.is_symlink()
                         for name in ("manifest.json", "recommendations.json", "dashboard-report.pdf"))
            archive_key = tuple((path, file_stamp(path)) for path in paths)
            key = (weekly_key, market_session, archive_key)
            if self.workspace_cache is None or self.workspace_cache[0] != key:
                context = workspace(research, manifest["source_hashes"], market_session, archive_root=root)
                if archive_directories(root) != archive or tuple((path, file_stamp(path)) for path in paths) != archive_key:
                    raise ValueError("Weekly archive changed during verification")
                self.workspace_cache = key, context
            result = dict(self.workspace_cache[1])
        now = datetime.now(timezone.utc)
        expected = str(usable_session(now).date())
        expected_week = weekly_session(now)
        result["retained"] = retained
        result["stale"] = retained or research["market_session"] != expected_week or market_session != expected
        result["update_error"] = ("Weekly update unavailable; showing the last verified revision."
                                  if retained else app.refresh_error)
        result["publication"] = dict(
            market_session=market_session, expected_market_session=expected,
            weekly_session=research["market_session"], expected_weekly_session=expected_week,
            revision=revision or app.payload["training"]["run_id"], pipeline=self.pipeline_status(),
        )
        reviews = history(self.state/"reviews"/session["user_id"], reviewer=session["user_id"])
        result["review_history"] = [
            {k:r[k] for k in ("review_id", "recommendation_id", "recommendation_revision",
                              "decision", "rationale", "recorded_at")} for r in reviews]
        result["role"] = session["role"]
        return result

    def recession_evidence(self, root, workspace, cutoff_stamp):
        from portfolio_recession_model import evidence

        if root is None:
            return None
        files = ("snapshot-manifest.json", "launch.json", "market/DGS10.csv", "market/DGS3MO.csv",
                 "market/UNRATE.csv", "market/prices.csv")
        with self.recession_lock:
            stamps = tuple(file_stamp(root / name) for name in files)
            key = root, workspace["revision"], workspace["publication"]["market_session"], stamps, cutoff_stamp
            if self.recession_cache is None or self.recession_cache[0] != key:
                result = evidence(root, workspace["publication"]["weekly_session"], workspace["portfolios"], cutoff_stamp)
                if (result["market_session"] != workspace["publication"]["market_session"]
                        or tuple(file_stamp(root / name) for name in files) != stamps):
                    raise ValueError("Recession evidence changed during verification")
                self.recession_cache = key, result
            return self.recession_cache[1]

    def strategy_experiment(self, research_id):
        from portfolio_strategy_experiment import from_snapshot
        from portfolio_holdings_diagnostics import publication_holdings
        from portfolio_mandate_sensitivity import evaluate_mandates

        _, revision = self.current()
        root = self.evidence_root(revision)
        weekly_root = Path(os.environ.get("PILOT_WEEKLY_ROOT", "var/weekly-portfolios/published"))
        with self.weekly_lock:
            _, research, _, weekly_key, _ = self.verified_weekly(weekly_root)
        if research_id != research["research_id"]:
            return 409, {"error": "The weekly revision changed. Refresh Home and reopen the experiment."}
        if root is None:
            return 503, {"error": "No sealed market and regime snapshot is available."}
        files = ("snapshot-manifest.json", "launch.json", "market/capture.json",
                 "market/prices.csv", "training/training-report.json", "training/features.json",
                 "extension/capture.json", "extension/XLV-adjusted.csv")
        with self.experiment_lock:
            key = (root, weekly_key, tuple(file_stamp(root / name) for name in files))
            if self.experiment_cache is None or self.experiment_cache[0] != key:
                try:
                    result = from_snapshot(root, research["market_session"])
                except (OSError, ValueError, KeyError, TypeError):
                    return 503, {"error": "The sealed inputs do not cover a complete, aligned experiment window."}
                try:
                    stability = evaluate_mandates(root, research)
                except (OSError, ValueError, KeyError, TypeError):
                    stability = {"status": "UNAVAILABLE_OR_UNVERIFIED"}
                if tuple(file_stamp(root / name) for name in files) != key[2]:
                    return 503, {"error": "Experiment inputs changed during verification. Try again shortly."}
                self.experiment_cache = key, result, stability
            _, result, stability = self.experiment_cache
        try:
            holdings = publication_holdings(research, os.environ.get("PILOT_LOOKTHROUGH_ROOT"))
        except (OSError, ValueError, KeyError, TypeError):
            holdings = {"status": "UNAVAILABLE_OR_UNVERIFIED"}
        tracking = self.pipeline_status().get("stages", {}).get("strategy_experiment", {})
        return 200, {**result, "research_id": research_id, "holdings_diagnostics": holdings,
                     "prospective_tracking": tracking, "mandate_sensitivity": stability}

    def telemetry_path(self):
        configured = os.environ.get("PILOT_TELEMETRY_ROOT")
        if configured:
            return Path(configured) / "current.json"
        if self.daily_root:
            return Path(self.daily_root) / "telemetry.json"
        return None

    def pipeline_status(self):
        from dashboard_runtime import pipeline_summary

        try:
            telemetry = self.telemetry_path()
            if telemetry:
                return pipeline_summary(strict_json(telemetry).get("pipeline"))
            return pipeline_summary(strict_json(Path("var/pilot-pipeline/heartbeat.json")))
        except (OSError, ValueError, TypeError, AttributeError):
            return pipeline_summary(None)

    def macro_alpha_payload(self, revision):
        unavailable = dict(status="UNAVAILABLE", monitoring_enabled=True, execution_enabled=False)
        root = self.evidence_root(revision)
        if not root or not (root / "macro-alpha.json").is_file():
            return unavailable
        try:
            data = strict_json(root / "macro-alpha.json")
            forecast = data["forecast"]
            from strategy_integrity import fingerprint
            if (fingerprint({k:v for k,v in forecast.items() if k != "forecast_id"}) != forecast["forecast_id"]
                    or any(file_hash(p) != h for p,h in forecast["source_hashes"].items())
                    or forecast["execution_enabled"] is not False or forecast["portfolio_activation_enabled"] is not False):
                raise ValueError("Macro alpha evidence mismatch")
            return {**data, "stale": forecast["market_session"] != str(usable_session(datetime.now(timezone.utc)).date())}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {**unavailable, "reason": "Experimental macro forecast evidence could not be verified"}

    def benchmark_payload(self, revision):
        root = self.evidence_root(revision)
        benchmark = root / "benchmark.json" if root and (root / "benchmark.json").is_file() else self.benchmark
        if benchmark is None or not benchmark.is_file():
            return dict(status="UNAVAILABLE", reason="No source-bound cycle benchmark is installed")
        result = strict_json(benchmark)
        if (result.get("status") != "RESEARCH_BENCHMARK"
                or result.get("execution_enabled") is not False
                or result.get("promotion_enabled") is not False
                or any(file_hash(p) != h for p, h in result["source_hashes"].items())):
            raise ValueError("Benchmark evidence mismatch")
        return result


class BoundedServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, *, workers=8):
        self.slots = threading.BoundedSemaphore(workers)
        super().__init__(address, handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            try:
                request.settimeout(0.25)
                body = b'{"error":"Service busy; retry shortly"}'
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\n"
                                b"Connection: close\r\nRetry-After: 1\r\nContent-Length: "
                                + str(len(body)).encode() + b"\r\n\r\n" + body)
            except OSError:
                pass
            finally:
                request.close()
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def handler(pilot):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RegimePilot"
        sys_version = ""

        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *args):
            pass

        def send(self, body, status=200, kind="application/json", cookie=None):
            self.send_response(status)
            for name, value in {"Content-Type": kind, "Content-Length": str(len(body)),
                                "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                                "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                                "Permissions-Policy": "camera=(), microphone=(), geolocation=()"}.items():
                self.send_header(name, value)
            if pilot.secure:
                self.send_header("Strict-Transport-Security", "max-age=31536000")
            if cookie is not None:
                self.send_header("Set-Cookie", cookie)
                if "Max-Age=0" in cookie and pilot.secure:
                    self.send_header("Clear-Site-Data", '"cache", "cookies", "storage"')
            self.end_headers()
            try:
                if self.command != "HEAD":
                    self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def json(self, data, status=200, cookie=None):
            self.send(encode(data), status, cookie=cookie)

        def allowed_origin(self):
            return (self.headers.get("Host") == pilot.host
                    and self.headers.get("Origin", pilot.origin) == pilot.origin
                    and self.headers.get("Sec-Fetch-Site", "same-origin") in {"same-origin", "none"})

        def session(self):
            cookie = SimpleCookie()
            try:
                cookie.load(self.headers.get("Cookie", ""))
            except Exception:
                return None, ""
            token = cookie[pilot.cookie_name].value if pilot.cookie_name in cookie else ""
            return pilot.auth.session(token), token

        def cookie(self, token, *, expire=False):
            return (f"{pilot.cookie_name}={token}; Path=/; HttpOnly; SameSite=Strict; "
                    f"Max-Age={0 if expire else pilot.auth.absolute}" + ("; Secure" if pilot.secure else ""))

        def request_json(self):
            if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                raise ValueError("Bounded JSON is required")
            if len(self.headers.get_all("Content-Length", [])) != 1:
                raise ValueError("One content length required")
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 8192:
                raise ValueError("Request size is invalid")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise ValueError("Incomplete request")
            def pairs(values):
                result = {}
                for k, v in values:
                    if k in result:
                        raise ValueError("Duplicate JSON fields")
                    result[k] = v
                return result
            value = json.loads(raw, object_pairs_hook=pairs,
                               parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite input")))
            if not isinstance(value, dict):
                raise ValueError("An object is required")
            return value

        def do_GET(self):
            if not self.allowed_origin():
                self.json({"error": "Unrecognized origin"}, 403)
                return
            if not pilot.throttle(pilot.peer_identity(self.client_address[0], self.headers.get("X-Forwarded-For"))):
                LOG.warning("Pilot GET request limit reached")
                self.json({"error": "Request limit reached; retry shortly"}, 429)
                return
            if self.path == "/healthz":
                self.json({"status": "alive", "execution_enabled": False})
                return
            if self.path == "/favicon.ico":
                self.send(b"", status=204, kind="image/x-icon")
                return
            if self.path in {"/login", "/password"}:
                self.send(auth_page(self.path == "/password"), kind="text/html; charset=utf-8")
                return
            session, _ = self.session()
            if session is None:
                if self.path in {"/", "/sovereign", "/classic"}:
                    self.send_response(303)
                    self.send_header("Location", "/login" if self.path == "/" else "/login#" + self.path[1:])
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                else:
                    self.json({"error": "Sign in required"}, 401)
                return
            if self.path == "/api/session":
                self.json({k: session[k] for k in ["username", "role", "csrf", "must_change"]})
                return
            if session["must_change"]:
                self.json({"error": "Change your temporary password first"}, 403)
                return
            try:
                app, revision = pilot.current()
                if self.path == "/classic":
                    self.send(shell(live_ui=pilot.live_ui), kind="text/html; charset=utf-8")
                elif self.path in {"/", "/sovereign"}:
                    self.send(sovereign_shell(live_ui=pilot.live_ui), kind="text/html; charset=utf-8")
                elif self.path == "/api/ui-revision" and pilot.live_ui:
                    # Each shell stamps the hash of the unstamped document it served.
                    self.json({"revision": hashlib.sha256(shell()).hexdigest(),
                               "sovereign": hashlib.sha256(sovereign_shell()).hexdigest()})
                elif self.path == "/api/reference-close" and pilot.live_ui and not pilot.secure:
                    if app.synthetic:
                        self.json({"status": "UNAVAILABLE", "execution_enabled": False})
                    else:
                        self.json(reference_with_snapshot(pilot.close_monitor.read(datetime.now(timezone.utc)), app.payload))
                elif self.path.startswith("/api/strategy-experiment/"):
                    status, payload = pilot.strategy_experiment(self.path.rsplit("/", 1)[-1])
                    self.json(payload, status)
                elif self.path == "/api/news":
                    self.json(pilot_news(app.news) if not pilot.secure else app.news.get())
                elif self.path == "/api/resilience-outlook":
                    from portfolio_resilience import outlook

                    pilot.refresh()
                    app, revision = pilot.current()
                    market_session = app.payload["training"]["market_session"]
                    try:
                        monitor = pilot.verified_macro_monitor(app, revision)
                    except (ValueError, KeyError, OSError):
                        monitor = None
                    if monitor and monitor["market_session"] != market_session:
                        monitor = None
                    output = outlook(monitor, market_session)
                    root = pilot.evidence_root(revision)
                    if root and monitor:
                        try:
                            workspace = pilot.workspace_payload(session)
                            if workspace["publication"]["market_session"] == market_session:
                                output["research"] = pilot.recession_evidence(root, workspace, output["observation_cutoff"])
                        except (OSError, ValueError, KeyError, TypeError):
                            output["research"] = None
                    if output.get("research"):
                        entry = output["research"]["forecast"]["diagnostics"]
                        estimates = [entry[str(h)]["qualified_estimate"] for h in (0, 3, 6, 12)]
                        current, *future = estimates
                        output["current_probability"] = current
                        if all(v is not None for v in future) and future == sorted(future):
                            output["overlap_probability"] = dict(zip(("3", "6", "12"), future, strict=True))
                        if current is not None or any(v is not None for v in output["overlap_probability"].values()):
                            output["status"] = "QUALIFIED_POINT_ESTIMATES"
                    self.json(output)
                elif self.path == "/api/paper-history":
                    if session["role"] != "tester":
                        self.json({"error": "Research editor access required"}, 403)
                        return
                    from pilot_history import private_history

                    self.json(private_history(pilot.state, session["user_id"]))
                elif self.path == "/api/review":
                    from review_workflow import history

                    rows = history(pilot.state / "reviews" / session["user_id"], reviewer=session["user_id"])
                    self.json({"reviews": [
                        {key: row[key] for key in ("review_id", "recommendation_id", "recommendation_revision",
                                                    "decision", "rationale", "recorded_at")} for row in rows
                    ], "execution_enabled": False})
                elif self.path == "/api/workspace":
                    pilot.refresh()
                    self.json(pilot.workspace_payload(session, allow_retained=True))
                elif self.path == "/api/uganda-fx":
                    from uganda_fx import quote_status

                    self.json(quote_status(os.environ.get("PILOT_UGANDA_FX_RATES"), datetime.now(timezone.utc)))
                elif self.path == "/api/reporting":
                    from audience_reporting import reporting_prices, reporting_snapshot

                    pilot.refresh()
                    app, revision = pilot.current()
                    now = datetime.now(timezone.utc)
                    expected = str(usable_session(now).date())
                    root = Path(os.environ.get("PILOT_WEEKLY_ROOT", "var/weekly-portfolios/published"))
                    try:
                        with pilot.weekly_lock:
                            _, weekly, _, _, _ = pilot.verified_weekly(root)
                    except (OSError, ValueError, TypeError, KeyError):
                        weekly = None
                    evidence = None
                    daily_root = pilot.evidence_root(revision)
                    if daily_root is not None:
                        try:
                            evidence = reporting_prices(daily_root, app.payload["training"])
                        except (OSError, ValueError, TypeError, KeyError):
                            LOG.warning("Daily reporting price evidence unavailable")
                    self.json(reporting_snapshot(app, revision, expected, weekly, now=now,
                                                 price_evidence=evidence))
                elif self.path == "/api/observations":
                    from dashboard_runtime import observation_runtime
                    pilot.refresh()
                    app, revision = pilot.current()
                    source = pilot.evidence_root(revision)
                    source = source / "monitoring-runtime.json" if source else None
                    local = Path("var") if pilot.live_ui and not pilot.secure and not app.synthetic else None
                    self.json({**observation_runtime(pilot.telemetry_path(), source, local_operations=local),
                               "macro_alpha": pilot.macro_alpha_payload(revision)})
                elif self.path == "/api/publications":
                    from publication_service import catalogue
                    self.json(catalogue(pilot.state, session))
                elif self.path == "/api/benchmark":
                    self.json({**pilot.benchmark_payload(revision), "macro_alpha": pilot.macro_alpha_payload(revision)})
                elif self.path == '/api/forecast-calibration':
                    root = pilot.evidence_root(revision)
                    source=root/'forecast-coverage.json' if root else None
                    self.json(strict_json(source) if source and source.is_file() else dict(status='WAITING_FOR_ISSUED_FORECASTS',calibrated_intervals_established=False))
                elif self.path == "/api/instrument-capabilities":
                    from global_asset_registry import capability_matrix
                    self.json(capability_matrix())
                elif self.path == "/api/macro-alpha":
                    pilot.refresh()
                    self.json(pilot.macro_alpha_payload(pilot.current()[1]))
                elif self.path == "/api/macro-monitor":
                    pilot.refresh()
                    self.json(pilot.macro_monitor_payload())
                elif self.path in {"/api/weekly", "/api/weekly/pdf"} or self.path.startswith("/api/weekly/pdf/"):
                    from weekly_portfolios import weekly_session

                    root = Path(os.environ.get("PILOT_WEEKLY_ROOT", "var/weekly-portfolios/published"))
                    with pilot.weekly_lock:
                        directory, verified, manifest, _, retained = pilot.verified_weekly(root, allow_retained=True)
                    if self.path != "/api/weekly":
                        if self.path not in {"/api/weekly/pdf", f"/api/weekly/pdf/{verified['research_id']}"}:
                            self.json({"error": "Report revision changed. Refresh Home to get the matching report."}, 409)
                            return
                        pdf = (directory / "dashboard-report.pdf").read_bytes()
                        if hashlib.sha256(pdf).hexdigest() != manifest["files"]["dashboard-report.pdf"]:
                            raise ValueError("Weekly report changed during delivery")
                        self.send(pdf, kind="application/pdf")
                    else:
                        from global_mandate_research import load_research_policies
                        from strategy_integrity import fingerprint
                        from portfolio_workspace import review_target

                        try:
                            global_policies = load_research_policies()
                        except (OSError, ValueError, KeyError, TypeError):
                            global_policies = {"status": "UNAVAILABLE_POLICY_CONFIGURATION"}
                        self.json({
                            **verified,
                            "global_research_policies": global_policies,
                            "model_review": lifecycle_summary(verified["research_id"]),
                            "stale": retained or verified["market_session"] != weekly_session(datetime.now(timezone.utc)),
                            "retained": retained,
                            "review_revisions": {
                                key: fingerprint(review_target(verified, key))
                                for key in verified["candidates"]
                            },
                            "macro_alpha": pilot.macro_alpha_payload(revision),
                        })
                elif self.path in {"/api/dashboard", "/api/dashboard-status", "/readyz"}:
                    pilot.refresh()
                    app, revision = pilot.current()
                    if self.path == "/api/dashboard":
                        from investor_analytics import dashboard_scenario_context

                        self.json({**app.payload, "context": dashboard_scenario_context(app.payload.get("context", {})),
                                   "macro_alpha": pilot.macro_alpha_payload(revision)})
                    else:
                        market_session = app.payload["training"]["market_session"]
                        expected = str(usable_session(datetime.now(timezone.utc)).date())
                        stale = market_session != expected
                        readiness = None
                        if self.path == '/readyz':
                            from pilot_readiness import inspect_features
                            root = pilot.evidence_root(revision)
                            readiness = inspect_features(root, weekly_root=os.environ.get('PILOT_WEEKLY_ROOT'), benchmark=pilot.benchmark)
                        self.json(dict(version=app.payload["training"]["run_id"],
                                       market_session=market_session, stale=stale,
                                       error=app.refresh_error, readiness=readiness, execution_enabled=False,
                                       expected_market_session=expected, pipeline=pilot.pipeline_status()),
                                  503 if self.path == "/readyz" and (stale or app.refresh_error or not readiness['ready']) else 200)
                else:
                    self.json({"error": "Not found"}, 404)
            except Exception:
                LOG.exception("Pilot read failed: %s", self.path if self.path in {"/api/dashboard", "/api/benchmark", "/api/observations", "/api/news"} else "other")
                self.json({"error": "Verified data is temporarily unavailable"}, 503)

        def do_HEAD(self):
            self.do_GET()

        def do_POST(self):
            if not self.allowed_origin() or self.headers.get("Origin") != pilot.origin:
                self.json({"error": "Same-origin request required"}, 403)
                return
            peer = pilot.peer_identity(self.client_address[0], self.headers.get("X-Forwarded-For"))
            if not pilot.throttle(peer, limit=180):
                self.json({"error": "Request limit reached"}, 429)
                return
            try:
                body = self.request_json()
                if self.path == "/api/login":
                    if set(body) != {"username", "password"}:
                        raise ValueError("Invalid sign in")
                    token = pilot.auth.login(body["username"], body["password"], peer)
                    session = pilot.auth.session(token)
                    self.json({"next": "/password" if session["must_change"] else "/"}, cookie=self.cookie(token))
                    return
                session, token = self.session()
                if session is None:
                    self.json({"error": "Sign in required"}, 401)
                    return
                if not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), session["csrf"]):
                    self.json({"error": "Refresh your session before retrying"}, 403)
                    return
                if self.path == "/api/logout":
                    if body:
                        raise ValueError("No logout fields expected")
                    pilot.auth.logout(token)
                    self.json({"status": "signed_out"}, cookie=self.cookie("", expire=True))
                    return
                if self.path == "/api/password":
                    if set(body) != {"old_password", "new_password"}:
                        raise ValueError("Invalid password change")
                    pilot.auth.change_password(session, **body)
                    self.json({"status": "changed_sign_in_again"}, cookie=self.cookie("", expire=True))
                    return
                if session["must_change"]:
                    self.json({"error": "Change your temporary password first"}, 403)
                    return
                if self.path == "/api/publications":
                    from publication_service import request
                    from sovereign_publications import snapshot
                    from weekly_portfolios import weekly_session

                    def publication_source():
                        pilot.refresh()
                        active, revision = pilot.current()
                        if active.synthetic:
                            raise ValueError("Verified research required")
                        training = active.payload["training"]
                        root = Path(os.environ.get("PILOT_WEEKLY_ROOT", "var/weekly-portfolios/published"))
                        with pilot.weekly_lock:
                            _, weekly, _, _, retained = pilot.verified_weekly(root, allow_retained=True)
                        now = datetime.now(timezone.utc)
                        stale = (retained or weekly["market_session"] != weekly_session(now)
                                 or training["market_session"] != str(usable_session(now).date()))
                        return snapshot(weekly, training, pilot.macro_alpha_payload(revision).get("forecast"),
                                        lifecycle_summary(weekly["research_id"]), stale)

                    try:
                        result, status = request(pilot.state, session, body, publication_source)
                    except PermissionError:
                        result, status = {"error": "Editor permissions required."}, 403
                    except (ValueError, KeyError, TypeError, IndexError, OSError, ArithmeticError):
                        result, status = {"error": "Check title length, verified source availability and archive integrity. No edition issued."}, 422
                    self.json(result, status)
                    return
                if self.path == "/api/funding":
                    from pilot_funding import funding_request

                    if session["role"] != "tester":
                        self.json({"error": "Research editor access required"}, 403)
                        return
                    self.json(funding_request(pilot.state / "funding" / session["user_id"], body))
                    return
                if self.path == "/api/uganda-fx":
                    from uganda_fx import calculate_fx

                    try:
                        result = calculate_fx(body, os.environ.get("PILOT_UGANDA_FX_RATES"),
                                              now=datetime.now(timezone.utc))
                    except ValueError as error:
                        self.json({"error": str(error)}, 400)
                        return
                    self.json(result)
                    return
                if self.path in {"/api/resilience-candidate", "/api/resilience-review"}:
                    from portfolio_resilience_optimizer import solve

                    reviewing = self.path == "/api/resilience-review"
                    if reviewing and session["role"] != "tester":
                        self.json({"error": "Research reviewer role required"}, 403)
                        return
                    fields = {"horizon", "result_id", "capital", "cash", "loss", "cost_bps"}
                    decision_fields = {"candidate_id", "decision", "rationale"} if reviewing else set()
                    if not fields | decision_fields <= set(body) or set(body) - fields - decision_fields - {"limits"}:
                        raise ValueError("Exact candidate inputs required")
                    pilot.refresh()
                    proposal = pilot.workspace_payload(session)["portfolios"].get(body["horizon"])
                    if not proposal or proposal["resilience"]["result_id"] != body["result_id"]:
                        self.json({"error": "Portfolio evidence changed. Refresh Home and try again."}, 409)
                        return
                    result = solve(proposal, body["capital"], body["cash"], body["loss"], body["cost_bps"],
                                   body.get("limits"))
                    if reviewing:
                        from review_workflow import record_decision
                        from strategy_integrity import fingerprint

                        if result.get("candidate_id") != body["candidate_id"] or result["status"] != "FEASIBLE":
                            self.json({"error": "Candidate evidence changed. Calculate it again before recording a decision."}, 409)
                            return
                        target = dict(recommendation_id="resilience:"+result["candidate_id"],
                                      mandate={"model": proposal["mandate"], "inputs": {
                                          k: body[k] for k in sorted(fields | {"limits"}) if k in body}},
                                      as_of=proposal["context"]["price_as_of"],
                                      release={"release_id": proposal["context"]["revision"]},
                                      allocation=result["weights"],
                                      resilience_evidence={"candidate": result, "stress": proposal["resilience"]})
                        result = record_decision(pilot.state/"reviews"/session["user_id"], target,
                                                 reviewer=session["user_id"], decision=body["decision"],
                                                 rationale=body["rationale"], expected_revision=fingerprint(target))
                    self.json(result)
                    return
                if self.path == '/api/review':
                    if session['role'] != 'tester':
                        self.json({'error':'Research reviewer role required'},403)
                        return
                    if set(body) != {'research_id','horizon','decision','rationale','expected_revision'}:
                        raise ValueError('Exact research review fields required')
                    from weekly_portfolios import published
                    from review_workflow import record_decision
                    _, research = published(Path(os.environ.get('PILOT_WEEKLY_ROOT','var/weekly-portfolios/published')))
                    if research['research_id'] != body['research_id'] or body['horizon'] not in research['candidates']:
                        raise ValueError('Research revision changed; refresh before review')
                    from portfolio_workspace import review_target
                    target = review_target(research,body['horizon'])
                    decision = record_decision(pilot.state/'reviews'/session['user_id'],target,
                        reviewer=session['user_id'],decision=body['decision'],rationale=body['rationale'],expected_revision=body['expected_revision'])
                    self.json(decision)
                    return
                if self.path not in {"/api/reallocate", "/api/scenario-pdf", "/api/portfolio-pdf"}:
                    self.json({"error": "Not found"}, 404)
                    return
                if self.path == "/api/reallocate" and session["role"] != "tester":
                    self.json({"error": "This account has read-only access"}, 403)
                    return
                if not pilot.scenario_lock.acquire(blocking=False):
                    self.json({"error": "A calculation is active; retry shortly"}, 409)
                    return
                try:
                    pilot.refresh()
                    app, revision = pilot.current()
                    personal = pilot.user_application(session, app, revision)
                    if self.path == "/api/reallocate":
                        self.json(personal.calculate(body))
                    elif self.path == "/api/scenario-pdf":
                        if set(body) != {"result_id"}:
                            raise ValueError("Only result_id is accepted")
                        with tempfile.TemporaryDirectory(prefix="pdf-", dir=personal.output) as temporary:
                            transient = copy(personal)
                            transient.output = Path(temporary)
                            pdf = transient.pdf(body["result_id"])
                        self.send(pdf, kind="application/pdf")
                    else:
                        if set(body) != {"profile_id"}:
                            raise ValueError("Only profile_id is accepted")
                        self.send(personal.portfolio_pdf(body["profile_id"]), kind="application/pdf")
                finally:
                    pilot.scenario_lock.release()
            except PermissionError:
                self.json({"error": "Invalid credentials or temporary login limit"}, 401)
            except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                self.json({"error": "Request could not be accepted; check inputs and data freshness"}, 400)
            except Exception:
                LOG.exception("Pilot calculation failed")
                self.json({"error": "Service temporarily unavailable"}, 503)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--state", type=Path, default=Path("var/pilot"))
    parser.add_argument("--origin", default=os.environ.get("PILOT_PUBLIC_ORIGIN"))
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--benchmark", type=Path)
    parser.add_argument("--insecure-local", action="store_true")
    parser.add_argument("--live-ui", action="store_true", help="Refresh browser tabs when loopback preview assets change")
    args = parser.parse_args()
    if (not args.origin or not 1 <= args.port <= 65535
            or (args.insecure_local and args.bind not in {"127.0.0.1", "localhost"})):
        parser.error("Origin/port required; insecure tests must bind only to loopback")
    if args.live_ui and not args.insecure_local:
        parser.error("--live-ui requires --insecure-local")
    os.umask(0o077)
    args.state.mkdir(parents=True, exist_ok=True, mode=0o700)
    owner = open(args.state / "service.lock", "a+")
    try:
        fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        owner.close()
        raise ValueError("Another pilot process owns this state directory") from None
    logging.basicConfig(level=logging.INFO)
    daily_root = os.environ.get("PILOT_DAILY_ROOT")
    daily_error = None
    if daily_root:
        from pilot_daily import revision_directory

        try:
            _, directory = revision_directory(daily_root)
            args.snapshot = directory / "launch.json"
        except (OSError, ValueError, KeyError, TypeError):
            daily_error = "Daily publication unavailable or invalid; using the verified startup snapshot."
            LOG.warning(daily_error)
    snapshot = strict_json(args.snapshot)
    from pilot_release import verify_snapshot, verify_context, materialize_snapshot
    document = None
    if (args.snapshot.parent / "snapshot-manifest.json").exists():
        verify_snapshot(args.snapshot.parent)
        document = materialize_snapshot(args.snapshot.parent, args.state)
    elif not args.insecure_local:
        raise ValueError("A verified portable snapshot is required for the deployed pilot")
    if not args.insecure_local:
        verify_context(Path.cwd())
    def resolve(value):
        path = Path(value)
        return path if path.is_absolute() else args.snapshot.parent / path
    application = Application(document or resolve(snapshot["document"]), resolve(snapshot["capture"]), resolve(snapshot["training_report"]),
                              args.state / "shared-saved-pdfs")
    if daily_error:
        application.refresh_error = daily_error
    pilot = Pilot(application, args.state, args.origin, insecure_local=args.insecure_local,
                  benchmark=args.benchmark, trusted_proxy=os.environ.get("PILOT_TRUSTED_PROXY"))
    pilot.snapshot_root = args.snapshot.parent if (args.snapshot.parent / "snapshot-manifest.json").is_file() else None
    pilot.live_ui = args.live_ui
    server = BoundedServer((args.bind, args.port), handler(pilot))
    def stop(*_):
        threading.Thread(target=server.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    LOG.info("Invited research pilot listening; no trading or public recommendation routes")
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
        owner.close()


if __name__ == "__main__":
    main()
