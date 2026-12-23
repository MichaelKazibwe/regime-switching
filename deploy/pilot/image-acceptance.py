"""Test the exact app container using a separate disposable browser container.

No real users, production volumes, public ports or cloud resources are used.
Docker CLI connection settings are inherited from DOCKER_HOST/DOCKER_CONFIG.
"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time
import uuid


def check_native_encoding():
    """Probe only converter availability, without converting any user input."""
    import ctypes
    import errno
    from pathlib import Path

    library = ctypes.CDLL(None, use_errno=True)
    library.iconv_open.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
    library.iconv_open.restype = ctypes.c_void_p
    library.iconv_close.argtypes = [ctypes.c_void_p]
    invalid = ctypes.c_void_p(-1).value
    checks = {}
    for encoding in ("UTF-8", "CP1255", "CP1258"):
        for target, source in ((encoding, "UTF-8"), ("UTF-8", encoding)):
            handle = library.iconv_open(target.encode(), source.encode())
            if handle != invalid:
                library.iconv_close(handle)
            elif ctypes.get_errno() != errno.EINVAL:
                raise RuntimeError(f"Indeterminate {source} to {target} conversion, errno {ctypes.get_errno()}")
            checks[source + " to " + target] = handle != invalid
            if (handle != invalid) != (encoding == "UTF-8"):
                raise RuntimeError("Unexpected native converter availability: " + encoding)
    if any(Path("/usr/lib").rglob("CP125[58].so")):
        raise RuntimeError("Excluded converter present")
    metadata = Path("/var/lib/dpkg/status.d/libc6").read_text()
    if "Package: libc6" not in metadata or "Version:" not in metadata:
        raise RuntimeError("Missing Debian libc6 scanner inventory")
    return checks


def verify_browser_receipt(receipt, image_id, output):
    verify_image_downloads(receipt, image_id, output)
    for row in receipt["browsers"].values():
        if any(row.get(key) is not True for key in ("profile_restored", "rebalance_compared",
                                                   "fresh_session_restore", "tester_list_isolated", "review_reopened")):
            raise ValueError("Incomplete profile, comparison or recovery checks")


def verify_image_downloads(receipt, image_id, output):
    """Require the same image, 14 views, and downloaded evidence on every engine."""
    import hashlib

    engines = receipt.get("browsers", {})
    if (
        not image_id
        or receipt.get("image_digest") != image_id
        or receipt.get("status") != "PASSED_BROWSER_ACCEPTANCE"
        or receipt.get("execution_enabled") is not False
        or not isinstance(engines, dict)
        or set(engines) != {"chromium", "webkit", "firefox"}
    ):
        raise ValueError("Exact-image browser receipt mismatch")
    expected = set("decision-home proposal-analysis weekly overview portfolio dynamic growth "
                   "engines benchmark macro performance news risk observations".split())
    identities = set()
    for name, row in engines.items():
        artifact = Path(output) / f"{name}-benchmark.json"
        revision = row.get("funding_revision")
        if (
            row.get("page_errors") != []
            or row.get("logout_revoked") is not True
            or row.get("viewer_controls_disabled") is not True
            or len(row.get("sections", [])) != len(expected)
            or set(row["sections"]) != expected
            or not isinstance(revision, str)
            or len(revision) != 64
            or set(revision) - set("0123456789abcdef")
            or artifact.is_symlink() or not artifact.is_file()
            or hashlib.sha256(artifact.read_bytes()).hexdigest() != row.get("benchmark_download_sha256")
        ):
            raise ValueError("Incomplete browser checks or mismatched download")
        identities.add((revision, row["benchmark_download_sha256"]))
    if len(identities) != 1:
        raise ValueError("Browser evidence differs across engines")


def reconcile_exports(output, receipt):
    """Independently replay the browser fixture's downloaded financial illustrations."""
    import csv
    import hashlib
    import io
    from datetime import date, datetime
    from decimal import Decimal

    hashes = {}
    common = set()
    counts = {}

    def read(name):
        path = Path(output) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or linked artifact {name}")
        data = path.read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        return data.decode("utf-8")

    def number(value):
        if isinstance(value, bool):
            raise ValueError("Boolean financial value")
        result = Decimal(str(value))
        if not result.is_finite():
            raise ValueError("Nonfinite financial value")
        return result

    fields = ("median_return", "p05_return", "p95_return", "p95_drawdown", "probability_loss_10pct")
    for engine in ("chromium", "firefox", "webkit"):
        row = receipt["browsers"][engine]
        prefix = engine + "-"
        benchmark = json.loads(read(prefix + "benchmark.json"))
        scenarios = benchmark["scenarios"]
        if (benchmark["execution_enabled"] is not False or benchmark["promotion_enabled"] is not False
                or len(scenarios) < 2 or row["scenario_metric_cases"] != len(scenarios)
                or row["benchmark_scenarios"] != len(scenarios) or row["benchmark_fetches"] != 1
                or any(row.get(key) is not True for key in ("scenario_busy_retry", "grouped_navigation",
                       "command_search", "fixed_reference_preserved", "illustration_scaling"))):
            raise ValueError("Incomplete scenario checks")
        comparison = list(csv.reader(io.StringIO(read(prefix + "comparison.csv")), strict=True))
        if len(comparison) != 3 or comparison[0] != [
            "Scenario", "Illustration USD", "Median return", "P05 return", "P95 return",
            "P95 drawdown magnitude", "Loss greater than 10% frequency", "Benchmark ID"
        ]:
            raise ValueError("Comparison layout changed")
        for cells, key in zip(comparison[1:], (next(reversed(scenarios)), next(iter(scenarios))), strict=True):
            scenario = scenarios[key]
            if (len(cells) != 8 or cells[0] != key or scenario["status"] != "SIMULATED"
                    or number(cells[1]) != 200000 or cells[-1] != benchmark["benchmark_id"]
                    or [number(x) for x in cells[2:-1]] != [number(scenario[k]) for k in fields]):
                raise ValueError("Comparison does not match benchmark")
        fx = json.loads(read(prefix + "currency-report.json"))
        quote = fx["quote"]
        if (fx["execution_enabled"] is not False or fx["fees_included"] is not False
                or fx["settled_amount"] is not None or fx["mode"] != "manual"
                or quote["kind"] != "ENTERED_ASSUMPTION" or quote["pair"] != "UGX_PER_USD"
                or fx["original_currency"] != "UGX" or fx["estimated_currency"] != "USD"
                or number(quote["rate"]) != 3750 or number(fx["original_amount"]) != 3750000
                or number(fx["estimated_amount"]) != number(fx["original_amount"]) / number(quote["rate"])):
            raise ValueError("Currency illustration mismatch")
        macro = csv.DictReader(io.StringIO(read(prefix + "daily-macro.csv")), strict=True)
        last = None
        count = 0
        for obs in macro:
            session = date.fromisoformat(obs["Session"])
            known = datetime.fromisoformat(obs["As known at"])
            if (last and session <= last) or known.tzinfo is None or known.date() < session:
                raise ValueError("Invalid macro chronology")
            last = session
            if obs["Macro valid"] == "true":
                spread = number(obs["DGS10"]) - number(obs["DGS3MO"])
                if abs(spread - number(obs["10y minus 3m percentage points"])) > Decimal("1e-10"):
                    raise ValueError("Yield spread mismatch")
                count += 1
        if not count:
            raise ValueError("No verifiable macro rows in fixture")
        counts[engine] = count
        common.add(tuple(hashes[prefix + suffix] for suffix in ("benchmark.json", "comparison.csv", "daily-macro.csv")))
    if len(common) != 1:
        raise ValueError("Browser exports disagree")
    return dict(image=receipt["image_digest"], sha256=hashes, valid_macro_rows=counts,
                status="RECONCILED_SYNTHETIC_EXPORTS", execution_enabled=False)


def run(app_image, browser_image, fixture, output, *, two_readers=False):
    fixture, output = Path(fixture).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError("New acceptance output directory required")
    output.mkdir(parents=True, mode=0o700)
    docker = shutil.which("docker")
    if not docker:
        raise RuntimeError("Docker CLI required")
    prefix = "regime-review-qa-" + uuid.uuid4().hex[:12]
    volumes = {k: prefix + "-" + k for k in ["inputs", "daily", "weekly", "qa"]}
    containers = []

    def command(args, *, timeout=120):
        return subprocess.run(
            [docker, *args], check=True, text=True, capture_output=True, timeout=timeout
        ).stdout.strip()

    try:
        for volume in volumes.values():
            command(["volume", "create", volume])
        seed = prefix + "-seed"
        containers.append(seed)
        command(
            [
                "create",
                "--name",
                seed,
                "--network",
                "none",
                "--user",
                "0:0",
                *sum(
                    (
                        ["--mount", f"type=volume,src={v},dst=/{k}"]
                        for k, v in volumes.items()
                    ),
                    [],
                ),
                "--entrypoint",
                "python",
                app_image,
                "-c",
                "from pathlib import Path; import os; roots=[Path(p) for p in ['/inputs','/daily','/weekly','/qa']]; [os.chown(p,10001,10001,follow_symlinks=False) for root in roots for p in [root,*root.rglob('*')]]",
            ]
        )
        for local, volume in [
            (fixture / "release/runtime", "inputs"),
            (fixture / "daily-published", "daily"),
            (fixture / "weekly-published", "weekly"),
        ]:
            command(["cp", str(local) + "/.", seed + ":/" + volume])
        command(["start", "-a", seed])
        setup = (
            "from pilot_auth import AuthStore; s=AuthStore('/qa/state/auth.sqlite3'); "
            "[(s.add_user(u,'Synthetic-test-password-123!',role=r,must_change=False)) "
            "for u,r in [('alice@example.test','tester'),('bob@example.test','tester'),('viewer@example.test','viewer')]]"
        )
        command(
            [
                "run",
                "--rm",
                "--network",
                "none",
                "--read-only",
                "--cap-drop",
                "ALL",
                "--security-opt",
                "no-new-privileges",
                "--mount",
                f"type=volume,src={volumes['qa']},dst=/qa",
                "--entrypoint",
                "python",
                app_image,
                "-c",
                setup,
            ]
        )
        app = prefix + "-app"
        containers.append(app)
        image_id = command(["image", "inspect", app_image, "--format", "{{.Id}}"])
        mounts = [
            "--mount",
            f"type=volume,src={volumes['inputs']},dst=/app/var,readonly",
            "--mount",
            f"type=volume,src={volumes['daily']},dst=/app/daily-research,readonly",
            "--mount",
            f"type=volume,src={volumes['weekly']},dst=/app/weekly-research/published,readonly",
        ]
        common = [
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--memory",
            "2g",
            "--cpus",
            "1" if two_readers else "2",
            "--pids-limit",
            "256",
            "--tmpfs",
            "/tmp:size=512m,mode=1777",
            *mounts,
            "--mount",
            f"type=volume,src={volumes['qa']},dst=/qa",
            "-e",
            "PILOT_ALLOW_SYNTHETIC_QA=1",
            "-e",
            "PILOT_PUBLIC_ORIGIN=http://127.0.0.1:8780",
            "-e",
            "HOME=/tmp",
            "-e",
            "XDG_CONFIG_HOME=/tmp/config",
            "-e",
            "XDG_CACHE_HOME=/tmp/cache",
            "-e",
            "PILOT_DAILY_ROOT=/app/daily-research",
            "-e",
            "PILOT_WEEKLY_ROOT=/app/weekly-research/published",
        ]
        if two_readers:
            for thread_var in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
                common.extend(["-e",thread_var+"=1"])
        command(
            [
                "run",
                "-d",
                "--name",
                app,
                "--network",
                "none",
                *common,
                "--entrypoint",
                "python",
                image_id,
                "pilot_server.py",
                "--snapshot",
                "/app/var/pilot-input/launch.json",
                "--state",
                "/qa/state",
                "--origin",
                "http://127.0.0.1:8780",
                "--port",
                "8780",
                "--bind",
                "127.0.0.1",
                "--insecure-local",
                "--benchmark",
                "/app/var/pilot-input/benchmark.json",
            ]
        )
        for attempt in range(120):
            try:
                command(
                    [
                        "exec",
                        app,
                        "python",
                        "-c",
                        "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8780/healthz',timeout=2).read()",
                    ],
                    timeout=10,
                )
                break
            except subprocess.CalledProcessError:
                time.sleep(0.5)
        else:
            logs = subprocess.run([docker, "logs", app], capture_output=True, text=True, timeout=15)
            (output / "app-startup.log").write_text(logs.stdout + logs.stderr)
            raise RuntimeError("Isolated exact-image app failed to start")
        import inspect
        native_script = inspect.getsource(check_native_encoding) + r"""
encoding_checks = check_native_encoding()
import ctypes,json,ssl,hashlib,contextlib,io
from pathlib import Path
from deploy.runtime.verify_native_tls import verify
assert not Path('/usr/local/bin/sqlite3').exists(), 'Unused SQLite shell shipped'
handshakes=io.StringIO()
with contextlib.redirect_stdout(handshakes):verify()
receipt=json.loads(Path('/usr/local/share/regime/openssl-build.json').read_text())
assert ssl.OPENSSL_VERSION.startswith('OpenSSL 3.5.9 ')
assert receipt['quic_included'] is False and receipt['tls_12_13_verified'] is True
assert len(receipt['upstream_backports'])==2
assert not hasattr(ctypes.CDLL('libssl.so.3'),'OSSL_QUIC_client_method')
assert not list(Path('/usr/lib').rglob('libssl.so*'))
assert not list(Path('/usr/lib').rglob('libcrypto.so*'))
libraries={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
 [Path('/usr/local/lib/libssl.so.3'),Path('/usr/local/lib/libcrypto.so.3')]}
print(json.dumps(dict(native_converters=encoding_checks,openssl=ssl.OPENSSL_VERSION,receipt=receipt,libraries=libraries,
                     quic_excluded=True,duplicate_system_ssl_absent=True,tls_checks=handshakes.getvalue())))
"""
        try:
            native = json.loads(command(["exec", app, "python", "-c", native_script]))
        except subprocess.CalledProcessError as error:
            (output / "native-runtime-error.log").write_text(error.stderr or "No runtime diagnostic")
            raise RuntimeError("Exact image runtime check failed. See native-runtime-error.log.") from error
        (output / "native-runtime.json").write_text(json.dumps(native, indent=2))
        performance_script = r"""
import json,time,urllib.request,urllib.error,http.cookiejar,concurrent.futures,math,sys
readers=int(sys.argv[1])
assert readers in (2,4)
origin='http://127.0.0.1:8780'
jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
request=urllib.request.Request(origin+'/api/login',data=json.dumps({'username':'alice@example.test','password':'Synthetic-test-password-123!'}).encode(),headers={'Content-Type':'application/json','Origin':origin})
opener.open(request,timeout=30).read()
cookie='; '.join(c.name+'='+c.value for c in jar)
paths=['/api/dashboard','/api/workspace','/api/weekly','/api/benchmark','/api/macro-monitor','/api/observations']
def measure(path):
 start=time.perf_counter()
 try:
  with urllib.request.urlopen(urllib.request.Request(origin+path,headers={'Cookie':cookie}),timeout=30) as response:
   payload=response.read();status=response.status;json.loads(payload)
 except urllib.error.HTTPError as error:
  return {'path':path,'status':error.code,'seconds':time.perf_counter()-start,'bytes':0}
 except (OSError,ValueError) as error:
  return {'path':path,'status':None,'error':type(error).__name__,'seconds':time.perf_counter()-start,'bytes':0}
 return {'path':path,'status':status,'seconds':time.perf_counter()-start,'bytes':len(payload)}
cold=[measure(path) for path in paths]
with concurrent.futures.ThreadPoolExecutor(max_workers=readers) as pool:rows=list(pool.map(measure,paths*4))
durations=sorted(r['seconds'] for r in rows);p95=durations[math.ceil(.95*len(durations))-1]
passed = all(r['status']==200 and 0<r['bytes']<8*1024*1024 for r in cold+rows) and p95<10
print(json.dumps({'status':'PASSED_LOCAL_PILOT_LOAD_BUDGET' if passed else 'FAILED_LOCAL_PILOT_LOAD_BUDGET','workers':readers,'requests':len(rows),'warm_p95_seconds':p95,'max_payload_bytes':max(r['bytes'] for r in rows),'cold_endpoint_samples':cold,'samples':rows,'wan_qualified':False,'diagnostic_only':readers==2,'scope':f'{readers} concurrent local readers; excludes simultaneous optimizer/export load and broad scalability claims'}))
"""
        performance = json.loads(
            command(["exec", app, "python", "-c", performance_script, "2" if two_readers else "4"], timeout=120)
        )
        (output / "performance.json").write_text(json.dumps(performance, indent=2))
        if performance["status"] != "PASSED_LOCAL_PILOT_LOAD_BUDGET":
            failed = [row for row in performance["cold_endpoint_samples"] + performance["samples"]
                      if row["status"] != 200 or not 0 < row["bytes"] < 8 * 1024 * 1024]
            raise RuntimeError(f"Local load gate failed; p95={performance['warm_p95_seconds']:.2f}s; "
                               f"invalid samples={failed[:12]}")
        browser = prefix + "-browser"
        containers.append(browser)
        flags = sum(
            (
                ["-e", "PILOT_REQUIRE_" + key + "=1"]
                for key in [
                    "MACRO_ALPHA",
                    "MACRO_MONITOR",
                    "WEEKLY",
                    "WORKSPACE",
                    "DAILY",
                    "RESEARCH_REVIEW",
                ]
            ),
            [],
        )
        command(
            [
                "run",
                "--name",
                browser,
                "--network",
                "container:" + app,
                "--shm-size",
                "256m",
                *common,
                *flags,
                "-e",
                "PILOT_QA_IMAGE_DIGEST=" + image_id,
                "--entrypoint",
                "python",
                browser_image,
                "pilot_browser_test.py",
                "--origin",
                "http://127.0.0.1:8780",
                "--output",
                "/qa/browser",
                "--browsers",
                "chromium",
                "webkit",
                "firefox",
            ],
            timeout=1320,
        )
        command(["cp", seed + ":/qa/browser/.", str(output)])
        receipt = json.loads((output / "acceptance.json").read_text())
        verify_browser_receipt(receipt, image_id, output)
        exports = reconcile_exports(output, receipt)
        (output / "financial-exports.json").write_text(json.dumps(exports, indent=2))
        health = command(["inspect", "--format", "{{.State.Health.Status}}", app])
        if health != "healthy":
            raise ValueError(f"Image health check did not pass: {health}")
        (output / "image-health.json").write_text(json.dumps({"image":image_id,"status":health}))
        print(
            json.dumps(
                {"status": receipt["status"], "image": image_id, "disposable": True}
            )
        )
    finally:
        if containers:
            # Preserve screenshots and exports even when a later assertion fails.
            subprocess.run([docker, "cp", seed + ":/qa/browser/.", str(output)],
                           capture_output=True, timeout=60)
        for name in containers:
            logs = subprocess.run(
                [docker, "logs", name], capture_output=True, text=True
            )
            (output / (name.rsplit("-", 1)[-1] + ".log")).write_text(
                logs.stdout + logs.stderr
            )
        if containers:
            subprocess.run([docker, "rm", "-f", *containers], capture_output=True)
        for volume in volumes.values():
            subprocess.run([docker, "volume", "rm", volume], capture_output=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-image", required=True)
    parser.add_argument("--browser-image", required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--two-readers",action="store_true",help="Local diagnostic only. CI retains four readers.")
    args = parser.parse_args()
    run(args.app_image, args.browser_image, args.fixture, args.output, two_readers=args.two_readers)
