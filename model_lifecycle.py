"""Append-only model review records. Never mutates an approved deployment."""

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import re
from strategy_receipts import atomic_json
from strategy_integrity import fingerprint, strict_json

GATES = (
    "data_integrity",
    "reproducibility",
    "numerical_correctness",
    "leakage_clear",
    "historical_validation",
    "prospective_evidence",
    "economic_value",
    "risk_compliance",
    "cost_sensitivity",
    "parameter_stability",
    "operational_reliability",
    "independent_approval",
)
CHECKS = (
    "version_preserved",
    "labels_mature",
    "point_in_time",
    "data_quality",
    "training_eligible",
    "holdout_clean",
    "resources",
    "within_scope",
    "freeze_clear",
    "review_documented",
)
TRANSITIONS = {
    "DEVELOPMENT": ("INITIAL_VALIDATION", "CHALLENGER_TRAINING"),
    "INITIAL_VALIDATION": ("VALIDATED_CANDIDATE", "REJECTED"),
    "VALIDATED_CANDIDATE": ("PENDING_APPROVAL",),
    "PENDING_APPROVAL": ("APPROVED_INCUMBENT", "REJECTED"),
    "APPROVED_INCUMBENT": ("ACTIVE_MONITORING", "SUSPENDED"),
    "ACTIVE_MONITORING": ("RECALIBRATION_REVIEW", "SUSPENDED"),
    "RECALIBRATION_REVIEW": ("ACTIVE_MONITORING", "SUSPENDED"),
    "CHALLENGER_TRAINING": ("CHALLENGER_VALIDATION", "REJECTED"),
    "CHALLENGER_VALIDATION": ("PROSPECTIVE_SHADOW", "REJECTED"),
    "PROSPECTIVE_SHADOW": ("PENDING_PROMOTION", "REJECTED", "SUSPENDED"),
    "PENDING_PROMOTION": ("PROMOTED", "REJECTED", "PROSPECTIVE_SHADOW"),
    "PROMOTED": ("ACTIVE_MONITORING", "SUSPENDED"),
    "SUSPENDED": ("ROLLED_BACK", "RETIRED"),
    "ROLLED_BACK": ("RETIRED",),
    "REJECTED": ("RETIRED",),
    "RETIRED": (),
}


def blockers(checks, count, minimum):
    if type(count) is not int or count < 0 or type(minimum) is not int or minimum < 1:
        raise ValueError("Integer sample requirement needed")
    return [k for k in CHECKS if checks.get(k) is not True] + (
        ["new_observations"] if count < minimum else []
    )


def gate_failures(evidence):
    return [k for k in GATES if evidence.get(k) is not True]


@contextmanager
def locked(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (root / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def history(root):
    events = []
    previous = None
    for i, path in enumerate(sorted((root / "events").glob("*.json"))):
        event = strict_json(path)
        if (
            path.name != f"{i:08d}.json"
            or event["previous"] != previous
            or event["id"] != fingerprint({k: v for k, v in event.items() if k != "id"})
        ):
            raise ValueError("Broken event chain")
        artifact = strict_json(root / "versions" / (event["version"] + ".json"))
        if (
            fingerprint(artifact) != event["version"]
            or artifact["model_id"] != event["model_id"]
        ):
            raise ValueError("Changed model artifact")
        events.append(event)
        previous = event["id"]
    return events


def record(
    root, artifact, state, reason, *, gates=None, approval_verifier=None, fallback=None
):
    """Verifier must be supplied by a trusted host. No CLI or web approval route."""
    model = artifact["model_id"]
    if (
        not re.fullmatch("[a-z0-9_-]+", model)
        or not reason.strip()
        or state not in TRANSITIONS
    ):
        raise ValueError("Invalid lifecycle record")
    version = fingerprint(artifact)
    with locked(root):
        events = history(root)
        heads = {e["version"]: e for e in events}
        prior = heads.get(version)
        if (not prior and state != "DEVELOPMENT") or (
            prior and state not in TRANSITIONS[prior["state"]]
        ):
            raise ValueError("Invalid transition")
        if state in ("APPROVED_INCUMBENT", "PROMOTED", "ROLLED_BACK", "RETIRED"):
            if (
                approval_verifier is None
                or approval_verifier(model, version, state, fallback, gates) is not True
            ):
                raise PermissionError("Independent authorisation required")
            if state in ("APPROVED_INCUMBENT", "PROMOTED") and gate_failures(
                gates or {}
            ):
                raise PermissionError("Incomplete gates")
            if state == "ROLLED_BACK":
                candidate = heads.get(fallback)
                if (
                    not candidate
                    or candidate["model_id"] != model
                    or candidate["state"]
                    not in ("APPROVED_INCUMBENT", "PROMOTED", "ACTIVE_MONITORING")
                    or (gates or {}).get("funding_and_risk_verified") is not True
                ):
                    raise PermissionError("No verified fallback")
        path = root / "versions" / (version + ".json")
        if not path.exists():
            atomic_json(path, artifact, exclusive=True)
        if strict_json(path) != artifact:
            raise ValueError("Artifact collision")
        event = dict(
            model_id=model,
            version=version,
            state=state,
            reason=reason,
            previous=events[-1]["id"] if events else None,
            recorded_at=datetime.now(timezone.utc).isoformat(),
            fallback=fallback,
            gates=gates or {},
            execution_enabled=False,
        )
        event["id"] = fingerprint(event)
        atomic_json(root / "events" / f"{len(events):08d}.json", event, exclusive=True)
        return event
