"""Read-only, operator-provisioned paper history. No account selection by URL."""

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from managed_accounts import AccountScope
from managed_performance import performance
from strategy_integrity import file_hash, strict_json, fingerprint


def private_history(state, actor):
    root = Path(state) / "paper-history"
    mapping = root / "bindings.json"
    if root.is_symlink() or mapping.is_symlink():
        raise ValueError("Invalid history directory")
    unavailable = dict(status="NO_ASSIGNED_PAPER_HISTORY", execution_enabled=False)
    if not mapping.exists():
        return unavailable
    bindings = strict_json(mapping)
    if not isinstance(bindings, dict):
        raise ValueError("Invalid account assignments")
    if actor not in bindings:
        return unavailable
    binding = bindings[actor]
    if not isinstance(binding, dict) or set(binding) - {"reference_sha256"} != {
        "tenant",
        "account",
        "base_currency",
    }:
        raise ValueError("Invalid paper assignment")
    scope = AccountScope(binding["tenant"], binding["account"]).validate()
    path = root / "managed.sqlite3"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Paper history unavailable")
    manifest = root / "managed-backup.json"
    if manifest.is_symlink() or any(
        Path(str(path) + suffix).exists() for suffix in ("-wal", "-journal")
    ):
        raise ValueError("A standalone sealed backup is required")
    evidence = strict_json(manifest)
    if (
        evidence["execution_enabled"] is not False
        or file_hash(path) != evidence["sha256"]
    ):
        raise ValueError("Paper history backup mismatch")
    references = None
    if "reference_sha256" in binding:
        digest = binding["reference_sha256"]
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or set(digest) - set("0123456789abcdef")
        ):
            raise ValueError("Invalid reference digest")
        source = root / (digest + ".json")
        if source.is_symlink() or not source.is_file():
            raise ValueError("Missing sealed reference observations")
        record = strict_json(source)
        if (
            not isinstance(record, dict)
            or set(record)
            != {"tenant", "account", "base_currency", "backup_sha256", "series"}
            or fingerprint(record) != digest
            or record["backup_sha256"] != evidence["sha256"]
            or any(
                record[key] != binding[key]
                for key in ("tenant", "account", "base_currency")
            )
            or not isinstance(record["series"], dict)
            or not record["series"]
        ):
            raise ValueError("Reference identity or backup mismatch")
        references = record["series"]
    with closing(
        sqlite3.connect(
            path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True, timeout=2
        )
    ) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        if not db.execute(
            "SELECT 1 FROM accounts WHERE tenant=? AND account=?",
            (scope.tenant, scope.account),
        ).fetchone():
            raise ValueError("Assigned account unavailable")
        report = performance(
            db, scope, binding["base_currency"], datetime.now(timezone.utc), references
        )
    if mapping.is_symlink() or strict_json(mapping).get(actor) != binding:
        raise ValueError("Account assignment changed while reading")
    if file_hash(path) != evidence["sha256"]:
        raise ValueError("Paper history changed while reading")
    return report
