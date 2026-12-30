"""Private companion editions after established daily and weekly checks."""

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import hashlib
from sovereign_publications import (
    snapshot,
    configure,
    prepare,
    render,
    canonical,
    require,
    VERSION,
)
from strategy_integrity import strict_json, file_hash, fingerprint
from strategy_receipts import atomic_json


def issue(folder, data, kind, now):
    spec = configure(
        dict(kind=kind, edition="Executive" if kind == "daily" else "Professional")
    )
    meta = prepare(data, spec)
    root = folder / kind
    require(not folder.is_symlink() and not root.is_symlink(), "Unsafe archive")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    target = root / meta["id"]
    require(not target.is_symlink(), "Unsafe archive")
    if not target.exists():
        pdf = render(spec, data)
        with tempfile.TemporaryDirectory(dir=root) as scratch:
            tmp = Path(scratch)
            (tmp / "report.pdf").write_bytes(pdf)
            (tmp / "source.json").write_bytes(canonical(data))
            from dataclasses import asdict

            atomic_json(
                tmp / "receipt.json",
                dict(
                    **meta,
                    created=now.isoformat(),
                    actor="pilot_pipeline",
                    version=VERSION,
                    configuration=asdict(spec),
                    sha256=hashlib.sha256(pdf).hexdigest(),
                    validation="RECONCILED_RESEARCH_ONLY",
                    distribution=False,
                    execution_enabled=False,
                ),
            )
            tmp.rename(target)
    from paper_release import safe_file

    receipt = strict_json(safe_file(target, "receipt.json"))
    require(
        receipt["id"] == meta["id"]
        and receipt["snapshot"]
        == meta["snapshot"]
        == file_hash(safe_file(target, "source.json"))
        and file_hash(safe_file(target, "report.pdf")) == receipt["sha256"],
        "Archive checksum mismatch",
    )
    pointer = root / "latest.json"
    if pointer.exists():
        prev = strict_json(pointer)
        require(
            prev["daily"] <= data["training"]["market_session"]
            and prev["weekly"] <= data["weekly"]["market_session"],
            "Publication rollback refused",
        )
    atomic_json(
        pointer,
        dict(
            id=meta["id"],
            daily=data["training"]["market_session"],
            weekly=data["weekly"]["market_session"],
            sha256=receipt["sha256"],
        ),
    )
    return meta["id"]


def publish(daily, weekly, destination, now=None):
    from pilot_daily import candidate
    from pilot_server import lifecycle_summary
    from weekly_portfolios import verify, weekly_session
    from strategy_training_data import usable_session

    now = now or datetime.now(timezone.utc)
    daily, weekly, destination = map(Path, (daily, weekly, destination))
    require(
        not daily.is_symlink() and not weekly.is_symlink(), "Linked publication source"
    )
    w = verify(weekly)
    with tempfile.TemporaryDirectory() as state:
        app = candidate(daily, Path(state))
        require(not app.synthetic, "Research sources required")
        t = app.payload["training"]
    require(
        t["market_session"] == str(usable_session(now).date())
        and w["market_session"] == weekly_session(now),
        "Source sessions expired",
    )
    f = strict_json(daily / "macro-alpha.json")["forecast"]
    require(
        fingerprint({k: v for k, v in f.items() if k != "forecast_id"})
        == f["forecast_id"]
        and all(file_hash(k) == v for k, v in f["source_hashes"].items()),
        "Forecast source changed",
    )
    data = snapshot(w, t, f, lifecycle_summary(w["research_id"]))
    result = {}
    for kind in ("daily", "weekly"):
        key = fingerprint(
            [VERSION, kind, w["research_id"], t["run_id"] if kind == "daily" else None]
        )
        marker = destination / (kind + "-completed.json")
        if marker.is_file() and strict_json(marker)["key"] == key:
            saved = strict_json(marker)
            directory = destination / kind / saved["id"]
            require(
                directory.name == saved["id"]
                and len(directory.name) == 64
                and all(c in "0123456789abcdef" for c in directory.name),
                "Invalid schedule receipt",
            )
            require(
                file_hash(directory / "report.pdf") == saved["sha256"]
                and file_hash(directory / "source.json") == saved["snapshot"],
                "Retained edition changed",
            )
            result[kind] = saved["id"]
            continue
        result[kind] = issue(destination, data, kind, now)
        receipt = strict_json(destination / kind / result[kind] / "receipt.json")
        atomic_json(
            marker,
            dict(
                key=key,
                id=result[kind],
                sha256=receipt["sha256"],
                snapshot=receipt["snapshot"],
            ),
        )
    return dict(status="COMPLETED", editions=result, distribution=False)
