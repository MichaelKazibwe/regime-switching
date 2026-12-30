"""Host-only review integration for the existing hourly observation service."""

from datetime import datetime, timezone
from pathlib import Path
import re
from strategy_integrity import strict_json, file_hash
from strategy_receipts import atomic_json
from scheduled_model_review import tick
from weekly_portfolios import verify


def source_pair(root):
    """Match the weekly capture even after the daily publication has advanced."""
    mirror = root / "var/development-preview/weekly-current"
    rid = strict_json(mirror / "latest.json")["research_id"]
    if not isinstance(rid, str) or not re.fullmatch("[a-f0-9]{64}", rid):
        raise ValueError("Malformed weekly identity")
    weekly = mirror / rid
    if weekly.is_symlink():
        raise ValueError("Unsafe weekly root")
    sealed = verify(weekly)
    if sealed["research_id"] != rid:
        raise ValueError("Weekly identity mismatch")
    wanted = sealed["input_evidence"]["bundle_sha256"]
    runs = (root / "var/strategy-operations-integrated-v1/runs").resolve()
    index = root / "var/lifecycle/bundles" / (wanted + ".json")
    if index.exists():
        bundle = Path(strict_json(index)["bundle"])
    else:
        latest = strict_json(root / "var/dashboard-live/latest.json")
        bundle = Path(latest["bundle"])
        if latest["bundle_sha256"] != wanted:
            bundle = next(
                (
                    x
                    for x in sorted(
                        runs.glob("*/dashboard/latest-strategy-run.json"), reverse=True
                    )[:14]
                    if x.resolve().is_relative_to(runs) and file_hash(x) == wanted
                ),
                None,
            )
    if (
        not bundle
        or not bundle.resolve().is_relative_to(runs)
        or file_hash(bundle) != wanted
    ):
        raise ValueError("No matching archived weekly bundle")
    if not index.exists():
        atomic_json(index, dict(bundle=str(bundle)), exclusive=True)
    return bundle, weekly


def review(root, *, now=None):
    now = now or datetime.now(timezone.utc)
    state = root / "var/lifecycle"
    from local_observation_scheduler import resource_ready

    receipt = dict(
        checked_at=now.isoformat(), execution_enabled=False, promotion_enabled=False
    )
    try:
        if not resource_ready(root):
            receipt.update(status="WAITING_FOR_RESOURCES")
        else:
            bundle, weekly = source_pair(root)
            value = tick(bundle, weekly, root=state, now=now)
            receipt.update(
                status=value["status"],
                job=value["job"],
                cutoff=value["cutoff"],
                blockers=value["blockers"],
            )
    except BlockingIOError:
        receipt.update(status="BUSY")
    except Exception as exc:
        receipt.update(
            status="FAILED", error_type=type(exc).__name__, reason=str(exc)[:240]
        )
        atomic_json(state / "operator-alert.json", receipt)
    atomic_json(state / "host-heartbeat.json", receipt)
    return receipt
