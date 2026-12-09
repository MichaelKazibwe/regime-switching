"""Register and score forward policy experiments with no order authority."""

import argparse
from datetime import datetime, timezone
import fcntl
import json
from pathlib import Path

import numpy as np
import pandas as pd

from global_market_calendar import schedule
from portfolio_strategy_experiment import snapshot_inputs, targets
from strategy_integrity import file_hash, fingerprint, strict_json
from strategy_receipts import atomic_json
from weekly_portfolios import verify, weekly_session

PROTOCOL = "REGIME_OVERLAY_SINGLE_DECISION_4W_V1"


def future_closes(now):
    today = pd.Timestamp(now).tz_convert("America/New_York").tz_localize(None).normalize()
    monday = today - pd.Timedelta(days=today.weekday())
    days = schedule("XNYS", monday, monday + pd.Timedelta(weeks=8))
    groups = days.groupby(days.index.to_period("W-FRI")).tail(1)
    closes = [str(day.date()) for day, close in groups["market_close"].items() if close > pd.Timestamp(now)]
    if len(closes) < 5:
        raise ValueError("Five scheduled closes required")
    return closes[0], closes[4]


def register(snapshot, weekly_directory, registry, *, now=None):
    now = now or datetime.now(timezone.utc)
    research = verify(weekly_directory)
    cutoff = weekly_session(now)
    if research["market_session"] != cutoff:
        raise ValueError("Registration requires the latest completed weekly publication")
    launch = strict_json(Path(snapshot) / "launch.json")
    from pilot_release import contained
    if strict_json(contained(Path(snapshot), launch["capture"])).get("synthetic_fixture"):
        raise ValueError("Prospective registration requires genuine market evidence")
    prices, regimes, source = snapshot_inputs(snapshot, cutoff)
    values = prices[["SPY", "IEF"]].to_numpy(dtype=float)
    if len(values) < 26:
        raise ValueError("Insufficient dated returns for a forward target")
    name = fingerprint(dict(protocol=PROTOCOL, research_id=research["research_id"]))
    registry = Path(registry)
    if registry.is_symlink():
        raise ValueError("Registry symlink rejected")
    registry.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = registry / (name + ".json")
    entry, exit_ = future_closes(now)
    allocated = targets(values, dict(enumerate(regimes)), lookback=26)
    with (registry / "registration.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists():
            return load_record(path)
        # Multiple publications of the same close cannot reset the original experiment.
        for previous in sorted(registry.glob("*.json")):
            prior = load_record(previous)
            if prior["decision_cutoff"] == cutoff:
                return prior
        doc = dict(protocol=PROTOCOL, registration_key=name, execution_enabled=False,
                   research_id=research["research_id"], decision_cutoff=cutoff,
                   issued_at=now.isoformat(), proposed_entry=entry, proposed_exit=exit_,
                   source_hashes=source, rule_source_sha256=file_hash(Path(__file__).with_name("portfolio_strategy_experiment.py")),
                   frozen_targets={key: row[-1].tolist() for key, row in allocated.items()},
                   fee_bps=15, cash_yield=0., scheme="BUY_AND_HOLD_ONE_FORWARD_DECISION", symbols=["SPY", "IEF"])
        record = {**doc, "registration_id": fingerprint(doc)}
        atomic_json(path, record)
        return record


def load_record(path):
    path = Path(path)
    if path.is_symlink():
        raise ValueError("Prospective record symlink rejected")
    doc = strict_json(path)
    if (doc["protocol"] != PROTOCOL or doc["execution_enabled"] is not False
            or doc["registration_key"] != path.stem
            or doc["registration_id"] != fingerprint({k: v for k, v in doc.items() if k != "registration_id"})):
        raise ValueError("Prospective registration identity mismatch")
    return doc


def outcome(entry_prices, exit_prices, targets_, fee_bps):
    weights = np.array(targets_, dtype=float)
    multipliers = np.asarray(exit_prices, dtype=float) / np.asarray(entry_prices, dtype=float)
    if (weights.shape != (2,) or not np.isfinite(weights).all() or (weights < 0).any()
            or weights.sum() > 1 + 1e-10 or multipliers.shape != (2,)
            or not np.isfinite(multipliers).all() or (multipliers <= 0).any()):
        raise ValueError("Positive prices and a valid frozen, long-only target required")
    initial_net = 1. / (1. + fee_bps / 10_000 * weights.sum())
    return float(initial_net * (1. - weights.sum() + weights @ multipliers) - 1.)


def score(record_path, snapshot, *, now=None):
    now = now or datetime.now(timezone.utc)
    doc = load_record(record_path)
    if weekly_session(now) < doc["proposed_exit"]:
        return {"status": "AWAITING_COMPLETED_FOUR_WEEK_OUTCOME", "registration_id": doc["registration_id"]}
    from pilot_release import contained
    root = Path(snapshot)
    manifest = strict_json(root / "snapshot-manifest.json")
    launch = strict_json(root / "launch.json")
    capture = contained(root, launch["capture"])
    prices = contained(root, (capture.parent / "prices.csv").relative_to(root).as_posix())
    capture_digest = file_hash(capture)
    if (capture_digest != manifest["files"][capture.relative_to(root).as_posix()]
            or strict_json(capture).get("synthetic_fixture")
            or file_hash(prices) != manifest["files"][prices.relative_to(root).as_posix()]):
        raise ValueError("Scoring requires matching genuine price evidence")
    data = pd.read_csv(prices, index_col=0)
    if not data.index.is_unique:
        raise ValueError("Unique price dates required")
    if any(day not in data.index for day in (doc["proposed_entry"], doc["proposed_exit"])):
        return {"status": "DATED_ENTRY_OR_EXIT_PRICE_UNAVAILABLE", "registration_id": doc["registration_id"]}
    a, b = [data.loc[date, doc["symbols"]].to_numpy(dtype=float) for date in (doc["proposed_entry"], doc["proposed_exit"])]
    if (a <= 0).any() or (b <= 0).any():
        raise ValueError("Positive adjusted prices required")
    return dict(status="SCORED_ONE_FORWARD_DECISION", registration_id=doc["registration_id"],
                entry=doc["proposed_entry"], exit=doc["proposed_exit"], prices_sha256=file_hash(prices),
                returns={name: outcome(a, b, weight, doc["fee_bps"]) for name, weight in doc["frozen_targets"].items()},
                execution_enabled=False)


def track(snapshot, weekly_directory, registry, *, now=None):
    """Preserve the first valid issue and seal each completed research outcome once."""
    now = now or datetime.now(timezone.utc)
    registry = Path(registry)
    issued = register(snapshot, weekly_directory, registry, now=now)
    scores = registry / "scores"
    if scores.is_symlink():
        raise ValueError("Prospective outcome directory symlink rejected")
    scores.mkdir(exist_ok=True, mode=0o700)
    outstanding = scored = 0
    for registration in sorted(registry.glob("*.json")):
        path = scores / registration.name
        if path.is_symlink():
            raise ValueError("Prospective outcome symlink rejected")
        if path.exists():
            recorded = strict_json(path)
            if (recorded["registration_id"] != load_record(registration)["registration_id"]
                    or recorded["execution_enabled"] is not False
                    or recorded["status"] != "SCORED_ONE_FORWARD_DECISION"
                    or recorded["outcome_id"] != fingerprint({k: v for k, v in recorded.items() if k != "outcome_id"})):
                raise ValueError("Stored outcome evidence changed")
            scored += 1
            continue
        result = score(registration, snapshot, now=now)
        if result["status"] == "SCORED_ONE_FORWARD_DECISION":
            atomic_json(path, {**result, "outcome_id": fingerprint(result)})
            scored += 1
        else:
            outstanding += 1
    return dict(status="MONITORING_PROSPECTIVE_EXPERIMENTS", registration_id=issued["registration_id"],
                scored=scored, outstanding=outstanding, execution_enabled=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--register-weekly", type=Path)
    modes.add_argument("--score", type=Path)
    parser.add_argument("--registry", type=Path, default=Path("var/portfolio-prospective-experiments"))
    args = parser.parse_args()
    result = score(args.score, args.snapshot) if args.score else register(args.snapshot, args.register_weekly, args.registry)
    print(json.dumps(result, indent=2))
