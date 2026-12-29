"""Publish verified daily data to the local VM without rebuilding or restarting it."""

import argparse
import os
from datetime import datetime, timezone
import fcntl
import json
import logging
from pathlib import Path
import subprocess
import tarfile
import tempfile

from pilot_release import snapshot, verify_snapshot, materialize_snapshot
from strategy_dashboard_server import Application
from strategy_integrity import strict_json, fingerprint, file_hash
from strategy_receipts import atomic_json
from strategy_training_data import usable_session

from research_publisher import docker_command, installed_image, filesystem_publish, mirror_preview
FIELDS = ("dashboard_root", "document", "payload", "lab", "results", "news")
LOG = logging.getLogger(__name__)


def revision_directory(root):
    root = Path(root)
    revision = strict_json(root / "latest.json")["revision"]
    if not isinstance(revision, str) or len(revision) != 64 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("Invalid daily revision")
    directory = root / revision
    if directory.is_symlink() or fingerprint(verify_snapshot(directory)) != revision:
        raise ValueError("Daily snapshot revision mismatch")
    return revision, directory


def candidate(directory, state):
    directory, state = Path(directory), Path(state)
    document = materialize_snapshot(directory, state)
    launch = strict_json(directory / "launch.json")
    paths = [directory / launch[k] for k in ("capture", "training_report")]
    if any(p.is_absolute() and not p.resolve().is_relative_to(directory.resolve()) for p in paths):
        raise ValueError("Daily launch paths must be contained")
    app = Application(document, *paths, state / "shared-saved-pdfs")
    if not app.lab["report"]["current_numerical_source_match"]:
        raise ValueError("Daily data requires the installed numerical sources")
    if app.payload["training"]["market_session"] != verify_snapshot(directory)["market_session"]:
        raise ValueError("Daily session mismatch")
    return app


def refresh(application, root, state, active_revision):
    """Caller holds the application lock. Replace every data/PDF binding together."""
    revision, directory = revision_directory(root)
    if revision == active_revision:
        application.refresh_error = None
        return revision
    updated = candidate(directory, state)
    if updated.synthetic != application.synthetic:
        raise ValueError("Synthetic and provider-backed snapshots cannot replace one another")
    if updated.payload["training"]["market_session"] < application.payload["training"]["market_session"]:
        raise ValueError("Daily market-session rollback rejected")
    replacement = {field: getattr(updated, field) for field in FIELDS}
    for field, value in replacement.items():
        setattr(application, field, value)
    application.refresh_error = None
    return revision


class DailyImageMismatch(ValueError):
    """The target image rejected the verified daily source binding."""


def deliver_daily(directory, revision, previous):
    configured = os.environ.get("PILOT_DAILY_PUBLISH_ROOT")
    image = None if configured else installed_image()
    target = str(Path(configured).resolve()) if configured else image
    unchanged = previous.get("target") == target and previous.get("revision") == revision
    if unchanged and previous.get("status") == "PUBLISHED":
        return "PUBLISHED", target
    waiting = "WAITING_FOR_COMPATIBLE_DAILY_IMAGE"
    if (unchanged and previous.get("status") == waiting and image
            and image.startswith("sha256:") and len(image) == 71):
        return waiting, target
    try:
        publish(directory, image=image)
    except DailyImageMismatch:
        return waiting, target
    return "PUBLISHED", target


def publish(directory, image=None):
    if os.environ.get('PILOT_DAILY_PUBLISH_ROOT'):
        return filesystem_publish(directory, os.environ['PILOT_DAILY_PUBLISH_ROOT'], kind='daily')
    DOCKER = docker_command()
    directory = Path(directory).resolve()
    revision = fingerprint(verify_snapshot(directory))
    if image is None:
        image = installed_image()
    with tempfile.TemporaryDirectory(prefix="pilot-daily-") as tmp:
        archive = Path(tmp) / "snapshot.tar"
        with tarfile.open(archive, "w") as tar:
            tar.add(directory, arcname=revision)
        script = f"""
import os, shutil, sys, tarfile, tempfile
from pathlib import Path
from pilot_daily import candidate
from pilot_release import verify_snapshot
from strategy_integrity import fingerprint
from strategy_receipts import atomic_json
root = Path('/daily')
temporary = Path(tempfile.mkdtemp(prefix='.staging-', dir=root))
try:
    tarfile.open(fileobj=sys.stdin.buffer, mode='r|').extractall(temporary, filter='data')
    staged, target = temporary / '{revision}', root / '{revision}'
    if fingerprint(verify_snapshot(staged)) != '{revision}':
        raise ValueError('Daily identity mismatch')
    try:
        candidate(staged, temporary / 'verification')
    except ValueError as error:
        if str(error) == 'Artifact validation source mismatch':
            sys.exit(78)
        raise
    if target.exists():
        if fingerprint(verify_snapshot(target)) != '{revision}':
            raise ValueError('Existing daily identity mismatch')
    else:
        os.rename(staged, target)
    previous = root / 'latest.json'
    if previous.exists():
        from pilot_daily import revision_directory
        _, prior = revision_directory(root)
        if verify_snapshot(target)['market_session'] < verify_snapshot(prior)['market_session']:
            raise ValueError('Daily publication rollback rejected')
    atomic_json(previous, dict(revision='{revision}'))
finally:
    shutil.rmtree(temporary)
"""
        with archive.open("rb") as stream:
            completed = subprocess.run(DOCKER + ["run", "--rm", "-i", "--network", "none", "--read-only",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "10001:10001",
                "--memory", "2g", "--cpus", "2", "--tmpfs", "/tmp:size=256m,mode=1777",
                "--mount", "type=volume,src=regime-pilot-local-daily,dst=/daily", "--entrypoint", "python", image,
                "-c", script], stdin=stream, check=False, timeout=180)
            if completed.returncode == 78:
                raise DailyImageMismatch("Daily snapshot requires a compatible image")
            completed.check_returncode()
    return revision


def record_publication(root, result, *, publish_vm):
    """Commit the verified publication before refreshing separate telemetry."""
    heartbeat = root / "heartbeat.json"
    if not publish_vm:
        atomic_json(heartbeat, result)
        return result
    result["telemetry_status"] = "PENDING"
    atomic_json(heartbeat, result)
    from research_publisher import publish_runtime
    from dashboard_runtime import runtime

    try:
        publish_runtime(runtime())
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        LOG.warning("Daily research published; monitor telemetry refresh failed (%s)", type(error).__name__)
        result["telemetry_status"] = "FAILED"
    else:
        result["telemetry_status"] = "PUBLISHED"
    atomic_json(heartbeat, result)
    return result


def _tick(root=Path("var/pilot-daily"), now=None, publish_vm=False):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / "publish.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(status="ALREADY_RUNNING")
        expected = str(usable_session(now or datetime.now(timezone.utc)).date())
        pointer = strict_json("var/dashboard-live/latest.json")
        if pointer["market_session"] != expected:
            result = dict(status="WAITING_FOR_VERIFIED_DAILY_CAPTURE", expected_session=expected,
                          retained_session=pointer["market_session"])
            atomic_json(root / "heartbeat.json", result)
            return result
        from macro_forecast_store import build as macro_build
        from macro_alpha import record as macro_record
        bundle = strict_json(pointer['bundle'])
        alpha = macro_build(bundle['capture'], bundle['training_report'])
        macro_record(alpha, strict_json(Path(bundle['training_report']).parent / 'features.json'),
                     Path(os.environ.get('PILOT_MACRO_ALPHA_STATE_ROOT','var/macro-alpha')), now=now)
        from forecast_coverage import evaluate as evaluate_coverage
        import pandas as pd
        observed_prices=pd.read_csv(Path(bundle['capture']).parent/'prices.csv',index_col=0,parse_dates=True)
        atomic_json(Path('var/forecast-coverage/latest-summary.json'),
                    evaluate_coverage('var/forecast-coverage',observed_prices,as_of=now or datetime.now(timezone.utc)))
        benchmark_pointer = Path("var/cycle-benchmark/latest.json")
        benchmark = None
        if benchmark_pointer.is_file():
            bound = strict_json(benchmark_pointer)
            benchmark = Path(bound["benchmark"])
            if file_hash(benchmark) != bound["sha256"]:
                raise ValueError("Cycle benchmark pointer hash mismatch")
            evidence = strict_json(benchmark)
            if any(file_hash(p) != h for p, h in evidence["source_hashes"].items()):
                raise ValueError("Cycle benchmark sources are stale")
        key = fingerprint(dict(document=pointer["document_sha256"], bundle=pointer["bundle_sha256"],
                               benchmark=file_hash(benchmark) if benchmark else None,
                               macro_monitor_source=file_hash("macro_monitor.py"),
                               macro_alpha_source=file_hash("macro_alpha.py"),
                               macro_alpha_forecast=alpha["forecast_id"],
                               coverage=fingerprint({k:v for k,v in strict_json("var/forecast-coverage/latest-summary.json").items() if k != "as_of"})))
        directory = root / "snapshots" / key
        if not directory.exists():
            directory.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="prepare-", dir=directory.parent) as tmp:
                staged = Path(tmp) / "snapshot"
                snapshot(Path.cwd(), staged, "var/dashboard-live/latest.json", benchmark=benchmark)
                staged.rename(directory)
        manifest = verify_snapshot(directory)
        if manifest["market_session"] != expected:
            raise ValueError("Published pointer and daily snapshot session differ")
        revision = fingerprint(manifest)
        if publish_vm:
            mirror_preview(directory, kind="daily")
        previous = strict_json(root / "heartbeat.json") if (root / "heartbeat.json").exists() else {}
        status, target = deliver_daily(directory, revision, previous) if publish_vm else ("PREPARED", None)
        result = dict(status=status, target=target, market_session=expected,
                      revision=revision, directory=str(directory.resolve()),
                      checked_at=datetime.now(timezone.utc).isoformat(), execution_enabled=False)
        return record_publication(root, result, publish_vm=publish_vm)


def tick(root=Path("var/pilot-daily"), now=None, publish_vm=False):
    try:
        return _tick(root, now=now, publish_vm=publish_vm)
    except Exception as error:
        root = Path(root)
        previous = strict_json(root / 'heartbeat.json') if (root / 'heartbeat.json').is_file() else {}
        record = dict(status='FAILED', checked_at=datetime.now(timezone.utc).isoformat(),
                      error_type=type(error).__name__, execution_enabled=False,
                      retained_revision=previous.get('revision') or previous.get('retained_revision'))
        atomic_json(root / 'heartbeat.json', record)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish-vm", action="store_true")
    args = parser.parse_args()
    print(json.dumps(tick(publish_vm=args.publish_vm)))
