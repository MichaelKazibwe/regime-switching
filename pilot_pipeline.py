"""Bounded Linux/Mac research pipeline with independently reported publication stages."""

from datetime import datetime, timezone
from pathlib import Path
import fcntl
import os
import logging
import subprocess
import sys
from time import perf_counter

# Native numerical libraries read these limits on their first import.
if __name__ == "__main__":
    from observation_process import limit_worker_threads

    limit_worker_threads()

from pilot_collect import collect
from pilot_daily import tick as daily
from scheduled_weekly_portfolios import tick as weekly
from daily_alpha_training import tick as train
from dashboard_runtime import runtime
from strategy_receipts import atomic_json
from strategy_integrity import strict_json, file_hash, fingerprint


def bootstrap_snapshot(root):
    """Relocate a reviewed imported snapshot without creating observation evidence."""
    pointer = root / "var/dashboard-live/latest.json"
    if pointer.is_file():
        return
    from pilot_release import materialize_snapshot

    source = root / "var/pilot-input"
    document = materialize_snapshot(source, root / "var/pilot-pipeline/bootstrap")
    original = strict_json(source / "evidence/original-bundle.json")
    bundle = {
        **original,
        "capture": str(source / "market/capture.json"),
        "training_report": str(source / "training/training-report.json"),
        "benchmark_extension": str(source / "extension"),
        "portfolio_contracts": str(document.parent / "portfolio-contracts.json"),
        "portable_derivation": dict(
            original_bundle_sha256=file_hash(source / "evidence/original-bundle.json"),
            creates_new_observations=False,
        ),
    }
    if original.get("latest_macro_features"):
        raise ValueError(
            "Portable bootstrap requires an explicitly bundled latest-macro feature adapter"
        )
    target = root / "var/pilot-pipeline/portable-bundle.json"
    atomic_json(target, bundle)
    atomic_json(
        pointer,
        dict(
            document=str(document),
            bundle=str(target),
            document_sha256=file_hash(document),
            bundle_sha256=file_hash(target),
            market_session=strict_json(source / "snapshot-manifest.json")[
                "market_session"
            ],
            execution_enabled=False,
        ),
    )


def benchmark(root):
    from cycle_benchmark import run as evaluate

    pointer = strict_json(root / "var/dashboard-live/latest.json")
    key = fingerprint(
        dict(
            bundle=pointer["bundle_sha256"],
            source=file_hash(root / "cycle_benchmark.py"),
        )
    )
    target = root / "var/cycle-benchmark" / ("pipeline-" + key[:20])
    if (target / "benchmark.json").is_file():
        value = strict_json(target / "benchmark.json")
        if any(file_hash(p) != h for p, h in value["source_hashes"].items()):
            raise ValueError("Existing benchmark sources differ")
        atomic_json(
            target.parent / "latest.json",
            dict(
                benchmark=str(target / "benchmark.json"),
                sha256=file_hash(target / "benchmark.json"),
            ),
        )
        return dict(status="ALREADY_COMPLETED")
    value = evaluate(pointer["bundle"], target)
    return dict(status=value["status"], market_session=value["market_session"])


def run(root=Path.cwd()):
    root = Path(root).resolve()
    state = root / "var/pilot-pipeline"
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / "pipeline.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return dict(status="ALREADY_RUNNING")
        result = dict(
            status="RUNNING",
            started_at=datetime.now(timezone.utc).isoformat(),
            stages={},
            execution_enabled=False,
        )
        started = perf_counter()
        try:
            for name, action in [
                ("collection", lambda: collect(root)),
                (
                    "bootstrap",
                    lambda: bootstrap_snapshot(root) or {"status": "AVAILABLE"},
                ),
                ("benchmark", lambda: benchmark(root)),
                ("alpha_training", lambda: train(root)),
                ("daily", lambda: daily(root / "var/pilot-daily", publish_vm=True)),
                (
                    "weekly",
                    lambda: weekly(root / "var/weekly-portfolios", publish_vm=True),
                ),
            ]:
                result["stage"] = name
                atomic_json(state / "heartbeat.json", result)
                stage_started = perf_counter()
                try:
                    stage = action()
                except Exception:
                    result["stages"][name] = dict(status="FAILED", duration_seconds=round(perf_counter() - stage_started, 3))
                    raise
                result["stages"][name] = {**stage, "duration_seconds": round(perf_counter() - stage_started, 3)}
                if name == "collection" and stage.get("status") in {
                    "WAITING_FOR_OBSERVATION_LOCK", "WAITING_FOR_RESOURCES"
                }:
                    break
                if result["stages"][name].get("status") in {
                    "FAILED",
                    "RETRY_LIMIT_REACHED",
                    "RETRY_BUDGET_EXHAUSTED",
                }:
                    raise RuntimeError(
                        "Research stage failed or exhausted retries: " + name
                    )
            snapshot = result["stages"].get("daily", {}).get("directory")
            weekly_directory = result["stages"].get("weekly", {}).get("directory")
            if snapshot and weekly_directory:
                from portfolio_prospective_experiment import track

                stage_started = perf_counter()
                try:
                    tracking = track(snapshot, weekly_directory, root / "var/portfolio-prospective-experiments")
                except (OSError, ValueError, KeyError, TypeError):
                    logging.exception("Prospective strategy evidence could not be updated")
                    tracking = dict(status="UNAVAILABLE_OR_UNVERIFIED")
                result["stages"]["strategy_experiment"] = {
                    **tracking, "duration_seconds": round(perf_counter() - stage_started, 3),
                }
                daily_ok = result["stages"]["daily"]["status"] == "PUBLISHED"
                weekly_ok = result["stages"]["weekly"]["status"] in {"ALREADY_COMPLETED", "COMPLETED_REVIEW_ONLY"}
                mirror = root / "var/development-preview"
                marker = mirror / "enable-verified-mirror"
                if (daily_ok and weekly_ok) or (marker.is_file() and not marker.is_symlink() and not mirror.is_symlink()):
                    try:
                        from publication_schedule import publish
                        daily_input, weekly_input = snapshot, weekly_directory
                        if not (daily_ok and weekly_ok):
                            from pilot_daily import revision_directory
                            from weekly_portfolios import published
                            _, daily_input = revision_directory(mirror / "daily-current")
                            weekly_input, _ = published(mirror / "weekly-current")
                        editions = publish(daily_input, weekly_input, root / "var/sovereign-scheduled")
                        editions["source"] = "PUBLISHED" if daily_ok and weekly_ok else "VERIFIED_PRIVATE_MIRROR"
                    except Exception as error:
                        logging.exception("Private companion publications unavailable")
                        editions = dict(status="WAITING_FOR_VERIFIED_PUBLICATIONS",
                                        error_type=type(error).__name__, distribution=False)
                    result["stages"]["sovereign_publications"] = editions
            waiting = [
                name
                for name, value in result["stages"].items()
                if value.get("status", "").startswith(("WAITING", "ALREADY_RUNNING"))
            ]
            result["status"] = "WAITING" if waiting else "COMPLETED"
            result["waiting_stages"] = waiting
            if result["status"] == "COMPLETED" and sys.platform == "darwin":
                from pilot_image_retention import run_local
                try:
                    run_local(root)
                except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
                    logging.exception("Skipped pilot image retirement after maintenance check failed")
        except Exception as error:
            result.update(status="FAILED", error_type=type(error).__name__)
            raise
        finally:
            result["finished_at"] = datetime.now(timezone.utc).isoformat()
            result["duration_seconds"] = round(perf_counter() - started, 3)
            atomic_json(state / "heartbeat.json", result)
            target = Path(
                os.environ.get("PILOT_TELEMETRY_ROOT", root / "var/pilot-telemetry")
            )
            evidence = runtime(root / "var")
            atomic_json(target / "current.json", evidence)
            if not os.environ.get("PILOT_TELEMETRY_ROOT"):
                from research_publisher import publish_runtime
                try:
                    publish_runtime(evidence)
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
                    logging.exception("Could not publish pipeline telemetry to the pilot")
        return result


if __name__ == "__main__":
    import json

    print(json.dumps(run(), indent=2))
