"""Bounded weekly research generation and atomic, verified local-VM publication."""

import argparse
import os
from datetime import datetime, timezone
import fcntl
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from strategy_integrity import strict_json, file_hash, fingerprint
from strategy_receipts import atomic_json
from observation_process import run_bounded, install_cancellation
from weekly_portfolios import weekly_session, SOURCES, verify

from research_publisher import docker_command, installed_image, filesystem_publish, mirror_preview

ROOT = Path(__file__).resolve().parent


class WeeklyImageMismatch(ValueError):
    """The target image cannot verify this source-bound weekly revision."""


def publish(directory, image=None):
    """Never expose partial artifacts; require the installed image to verify source hashes."""
    if os.environ.get('PILOT_WEEKLY_PUBLISH_ROOT'):
        return filesystem_publish(directory, os.environ['PILOT_WEEKLY_PUBLISH_ROOT'], kind='weekly')
    DOCKER = docker_command()
    directory = Path(directory).resolve()
    data = verify(directory)
    revision = data["research_id"]
    if image is None:
        image = installed_image()
    with tempfile.TemporaryDirectory(prefix="weekly-publish-") as tmp:
        archive = Path(tmp) / "artifacts.tar"
        with tarfile.open(archive, "w") as tar:
            for name in ("manifest.json", "recommendations.json", "dashboard-report.pdf"):
                tar.add(directory / name, arcname=f"{revision}/{name}", recursive=False)
        # This dedicated volume contains only public-to-invited-users research, never auth state.
        script = f"""
import os, shutil, sys, tarfile, tempfile
from pathlib import Path
from weekly_portfolios import SOURCES, verify
from strategy_integrity import strict_json, file_hash
from research_publisher import prior_weekly_session
from strategy_receipts import atomic_json
root = Path('/weekly/published')
root.mkdir(parents=True, exist_ok=True)
temporary = Path(tempfile.mkdtemp(prefix='.staging-', dir=root))
try:
    tarfile.open(fileobj=sys.stdin.buffer, mode='r|').extractall(temporary, filter='data')
    staged, target = temporary / '{revision}', root / '{revision}'
    bound = strict_json(staged / 'manifest.json')['source_hashes']
    if set(bound) != set(SOURCES) or any(file_hash(name) != digest for name, digest in bound.items()):
        sys.exit(78)
    data = verify(staged)
    previous = root / 'latest.json'
    if previous.is_file():
        if prior_weekly_session(root) > data['market_session']:
            raise ValueError('Weekly session rollback forbidden')
    if target.exists():
        verify(target)
    else:
        os.rename(staged, target)
    atomic_json(root / 'latest.json', dict(research_id='{revision}'))
finally:
    shutil.rmtree(temporary)
"""
        with archive.open("rb") as stream:
            result = subprocess.run(DOCKER + ["run", "--rm", "-i", "--network", "none", "--read-only",
                "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user", "10001:10001",
                "--mount", "type=volume,src=regime-pilot-local-weekly,dst=/weekly", "--entrypoint", "python", image,
                "-c", script], stdin=stream, check=False, timeout=90)
            if result.returncode == 78:
                raise WeeklyImageMismatch("Target image sources do not match the verified weekly revision")
            result.check_returncode()
    return revision


def tick(root=Path("var/weekly-portfolios"), now=None, publish_vm=False):
    now = now or datetime.now(timezone.utc)
    session = weekly_session(now)
    pointer = strict_json("var/dashboard-live/latest.json")
    if pointer.get("market_session", "") < session:
        return dict(status="WAITING_FOR_VERIFIED_WEEKLY_DATA", market_session=session)
    if file_hash(pointer["bundle"]) != pointer["bundle_sha256"]:
        raise ValueError("Published source bundle mismatch")
    lookthrough_root = os.environ.get("PILOT_LOOKTHROUGH_ROOT")
    mandate_path = os.environ.get("PILOT_PORTFOLIO_MANDATE_INPUTS")
    mandate_hash = file_hash(mandate_path) if mandate_path else None
    strategy_path = os.environ.get("PILOT_STRATEGY_CHALLENGE")
    strategy_hash = file_hash(strategy_path) if strategy_path else None
    shadow_path = os.environ.get("PILOT_INVESTMENT_SHADOW_POLICY")
    shadow_hash = file_hash(shadow_path) if shadow_path else None
    strategic_research = os.environ.get("PILOT_STRATEGIC_RESEARCH") == "1"
    holdings_hashes = None
    if lookthrough_root:
        from portfolio_exposures import reviewed_evidence
        holdings_hashes = reviewed_evidence(lookthrough_root, now)["source_hashes"]
    key = fingerprint(dict(session=session, bundle_sha256=pointer["bundle_sha256"], document_sha256=pointer["document_sha256"],
                           sources={s: file_hash(s) for s in SOURCES}, holdings_evidence=holdings_hashes, mandate_inputs=mandate_hash, strategy_challenge=strategy_hash, shadow_policy=shadow_hash, strategic_research=strategic_research))
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(status="ALREADY_RUNNING", market_session=session)
        latest = strict_json(root / "latest.json") if (root / "latest.json").exists() else {}
        same_input = latest.get("key") == key
        existing = same_input and (
            latest.get("status") in {"COMPLETED_REVIEW_ONLY", "WAITING_FOR_COMPATIBLE_WEEKLY_IMAGE"}
            or latest.get("failure_class") == "PUBLICATION"
        )
        if existing:
            directory = Path(latest["directory"])
            verify(directory)
            if not publish_vm:
                return dict(status="ALREADY_COMPLETED", market_session=session, directory=str(directory))
            mirror_preview(directory, kind="weekly")
            configured = os.environ.get("PILOT_WEEKLY_PUBLISH_ROOT")
            target = str(Path(configured).resolve()) if configured else installed_image()
            same_target = latest.get("target") == target
            if same_target and latest.get("status") == "WAITING_FOR_COMPATIBLE_WEEKLY_IMAGE":
                return latest
            publication_attempts = latest.get("publication_attempts",0) if same_target else 0
            if latest.get("status") == "FAILED" and publication_attempts >= 2:
                return dict(status="RETRY_LIMIT_REACHED", market_session=session, stage="PUBLICATION")
            record = {**latest, "status": "RUNNING", "stage": "PUBLICATION",
                      "publication_attempts": publication_attempts if latest.get("status")=="FAILED" else 0}
            return _publish_record(directory, root, record, target)
        if same_input and latest.get("attempt", 0) >= 2:
            return dict(status="RETRY_LIMIT_REACHED", market_session=session)
        attempt = latest.get("attempt", 0) + 1 if same_input else 1
        directory = root / "runs" / f"{session}-{key[:12]}-{attempt}"
        record = dict(key=key, attempt=attempt, market_session=session, directory=str(directory.resolve()), status="RUNNING")
        atomic_json(root / "latest.json", record)
        try:
            record['stage'] = 'GENERATION'
            command = [sys.executable, "weekly_portfolios.py", "--bundle", pointer["bundle"],
                       "--output", str(directory)]
            if lookthrough_root:
                command += ["--lookthrough-root", str(Path(lookthrough_root).resolve())]
            if mandate_path:
                command.extend(["--mandate-inputs", str(Path(mandate_path).resolve())])
            if strategy_path:
                command.extend(["--strategy-evidence",str(Path(strategy_path).resolve())])
            if shadow_path:
                command.extend(["--shadow-policy",str(Path(shadow_path).resolve())])
            if strategic_research:
                command.append("--strategic-research")
            with (root / "worker.log").open("ab") as log:
                code = run_bounded(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=1800)
            if code.returncode != 0:
                raise RuntimeError("Weekly research failed; inspect worker.log")
            record['stage'] = 'VERIFY_ARTIFACTS'
            verify(directory)
            if publish_vm:
                mirror_preview(directory, kind="weekly")
                record['stage'] = 'PUBLICATION'
                configured = os.environ.get("PILOT_WEEKLY_PUBLISH_ROOT")
                target = str(Path(configured).resolve()) if configured else installed_image()
                return _publish_record(directory, root, record, target)
            record.update(status="COMPLETED_REVIEW_ONLY", stage="COMPLETE")
            return record
        except Exception as error:
            record.update(status="FAILED", error_type=type(error).__name__,
                          failure_class="PUBLICATION" if record['stage'] == 'PUBLICATION' else 'GENERATION_OR_INTEGRITY')
            raise
        finally:
            record['finished_at'] = datetime.now(timezone.utc).isoformat()
            atomic_json(root / 'latest.json', record)


def _publish_record(directory, root, record, target):
    """Retain the verified candidate and retry only publication after an image change."""
    record.update(target=target, publication_attempts=record.get("publication_attempts",0)+1)
    record.pop("error_type",None)
    record.pop("failure_class",None)
    try:
        publish(directory, image=target)
        record.update(status="COMPLETED_REVIEW_ONLY", stage="COMPLETE")
    except WeeklyImageMismatch:
        record.update(status="WAITING_FOR_COMPATIBLE_WEEKLY_IMAGE", stage="PUBLICATION",
                      failure_class="PUBLICATION")
    except Exception as error:
        record.update(status="FAILED", stage="PUBLICATION", error_type=type(error).__name__,
                      failure_class="PUBLICATION")
        raise
    finally:
        record["finished_at"] = datetime.now(timezone.utc).isoformat()
        atomic_json(root / "latest.json", record)
    return record



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish-vm", action="store_true")
    args = parser.parse_args()
    install_cancellation()
    print(tick(publish_vm=args.publish_vm))
