"""Private on-demand lifecycle tick. Read sealed inputs only. No training or trading."""

from datetime import datetime, date, timedelta, timezone
from pathlib import Path
import argparse
import subprocess
import time
from strategy_receipts import atomic_json
from strategy_integrity import strict_json, file_hash, fingerprint
from model_lifecycle import locked, blockers, gate_failures, history, record
from model_diagnostics import drift, forecast_score, warnings
from completion_research import inputs
from weekly_portfolios import weekly_session

CONFIG = Path("docs/lifecycle/RECALIBRATION_SCHEDULE.yaml")
ROOT = Path("var/lifecycle")
SOURCES = (
    "scheduled_model_review.py",
    "model_lifecycle.py",
    "model_diagnostics.py",
    "completion_research.py",
)


def period(day, cadence):
    if cadence == "daily":
        return day, day + timedelta(days=1)
    if cadence == "weekly":
        first = day - timedelta(days=day.weekday())
        return first, first + timedelta(days=7)
    n = {"monthly": 1, "quarterly": 3, "semiannual": 6, "annual": 12}[cadence]
    month = (day.month - 1) // n * n + 1
    return date(day.year, month, 1), date(
        day.year + (month + n > 12), (month + n - 1) % 12 + 1, 1
    )


def snapshot(bundle, weekly, policy, now):
    sealed, h, _, _ = inputs(bundle, weekly)
    training = strict_json(strict_json(bundle)["training_report"])
    if (
        training["execution_enabled"] is not False
        or training["capture_sha256"] != sealed["input_evidence"]["capture_sha256"]
        or max(training["market_session"], sealed["market_session"])
        > now.date().isoformat()
    ):
        raise ValueError("Unsafe training lineage")
    if h.index.has_duplicates or not h.index.is_monotonic_increasing or len(h) != 156:
        raise ValueError("Invalid weekly panel")
    ref = h.iloc[:104]
    current = h.iloc[104:]
    shifts = {s: drift(ref[s], current[s]) for s in h}
    # Consecutive, disjoint current periods prevent reruns from creating persistence.
    for s in h:
        trail = []
        for i in range(0, 52, 13):
            m = drift(ref[s], current[s].iloc[i : i + 13])
            trail.append(
                warnings({"psi": m["psi"]}, policy, trail, current.index[i + 12].date())
            )
        shifts[s]["persistent_alert"] = bool(trail[-1]["emitted"])
    scores = forecast_score(h.values, policy["half_lives"])
    from model_diagnostics import variance_scale_review

    scale_review = variance_scale_review(h.values)
    for row in scale_review["rows"]:
        row["origin"] = h.index[row["index"] - 1].date().isoformat()
        row["outcome"] = h.index[row["index"]].date().isoformat()
    stale = sealed["market_session"] != weekly_session(now)
    reason = blockers(
        dict(
            version_preserved=True,
            point_in_time=not stale,
            resources=True,
            review_documented=True,
        ),
        0,
        policy["minimum_new_weeks"],
    )
    if stale:
        reason.append("stale_weekly_data")
    models = []
    for k, v in sealed["candidates"].items():
        rows = v["mandate_benchmarks"]["rows"]
        if any(b["status"] != "HISTORICAL_DIAGNOSTIC" for b in rows[:3]):
            raise ValueError("Unmatched benchmarks")
        r = rows[0]["result"]
        models.append(
            dict(
                model_id="weekly_" + k,
                family="allocation",
                version=sealed["research_id"],
                sample=r["weeks"],
                cutoff=sealed["market_session"],
                net=r["total_return"],
                cash_gap=r["total_return"] - rows[1]["result"]["total_return"],
                benchmark_gap=r["total_return"] - rows[2]["result"]["total_return"],
                volatility=r["annualized_volatility"],
                drawdown=r["max_drawdown"],
                fees=r["trading_costs"],
                turnover=r["risky_dollars_traded_per_initial_dollar"],
                expected_shortfall=r["weekly_expected_shortfall"],
                target_cash=v["group_weights"]["cash"],
            )
        )
    clf = training["classifier"]
    gate = clf["latest_gate"]
    models.append(
        dict(
            model_id="macro_classifier",
            family="classification",
            version=sealed["input_evidence"]["training_sha256"],
            sample=gate["mature_predictions"],
            cutoff=training["market_session"],
            training_date=clf["latest_refit_date"],
            last_label=clf["latest_training_last_label_date"],
            horizon=clf["horizon_sessions"],
            brier=gate["brier_model"],
            baseline=gate["brier_baseline"],
        )
    )
    for half, row in scores.items():
        models.append(
            dict(
                model_id="basket_variance_" + half,
                family="variance",
                version=fingerprint(
                    dict(
                        half=half,
                        data=sealed["research_id"],
                        source=file_hash("model_diagnostics.py"),
                    )
                ),
                cutoff=sealed["market_session"],
                sample=52,
                training_size=104,
                half_life=half,
                **{k: v for k, v in row.items() if k != "losses"},
            )
        )
    return dict(
        models=models,
        research_id=sealed["research_id"],
        cutoff=sealed["market_session"],
        drift=shifts,
        forecast_paths=scores,
        variance_scale_review=scale_review,
        blockers=reason,
        gates_missing=gate_failures({}),
        decision="RETAIN_INCUMBENT",
        promotion_enabled=False,
        execution_enabled=False,
    )


def tick(bundle, weekly, *, root=ROOT, now=None, event="", config=CONFIG):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Timezone required")
    now = now.astimezone(timezone.utc)
    with locked(root):
        start = time.monotonic()
        policy = strict_json(config)
        source = {k: file_hash(k) for k in SOURCES}
        slots = {
            k: [x.isoformat() for x in period(now.date(), k)]
            for k in policy["cadences"]
        }
        key = dict(
            slots=slots,
            config=fingerprint(policy),
            source=source,
            event=event.strip(),
            bundle=file_hash(bundle),
            weekly=file_hash(weekly / "manifest.json"),
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
        )
        job = fingerprint(key)
        folder = root / "jobs" / job
        output = folder / "review.json"
        if output.exists():
            report = strict_json(output)
            if (
                report["digest"] != fingerprint(report["body"])
                or report["body"]["job"] != job
            ):
                raise ValueError("Review integrity failure")
            persisted = {item["version"] for item in history(root / "registry")}
            if any(m["registry_id"] not in persisted for m in report["body"]["models"]):
                raise ValueError("Missing model lineage")
            if not (root / "latest.json").exists():
                atomic_json(
                    root / "latest.json",
                    dict(job=job, digest=report["digest"]),
                    exclusive=True,
                )
            return report["body"]
        attempts = len(list(folder.glob("failure-*.json")))
        if attempts >= policy["retry_limit"] + 1:
            raise RuntimeError("Retry budget exhausted")
        info = dict(
            job=job,
            inputs=key,
            executed_at=now.isoformat(),
            attempt=attempts + 1,
            retry_limit=policy["retry_limit"],
            review_scope=policy["cadences"],
        )
        try:
            from local_observation_scheduler import resource_ready

            if not resource_ready(Path.cwd()):
                raise BlockingIOError("Resource gate")
            value = snapshot(bundle, weekly, policy, now)
            if (
                file_hash(bundle) != key["bundle"]
                or file_hash(weekly / "manifest.json") != key["weekly"]
                or any(file_hash(k) != v for k, v in source.items())
            ):
                raise ValueError("Inputs changed")
            registry = root / "registry"
            known = {e["version"]: e for e in history(registry)}
            for model in value["models"]:
                artifact = dict(
                    **model,
                    config_hash=key["config"],
                    data_hash=key["bundle"],
                    source=source,
                    commit=key["commit"],
                    research_id=value["research_id"],
                    execution_enabled=False,
                )
                ident = fingerprint(artifact)
                if ident not in known:
                    known[ident] = record(
                        registry,
                        artifact,
                        "DEVELOPMENT",
                        "Research evidence registered",
                    )
                if known[ident]["state"] == "DEVELOPMENT":
                    known[ident] = record(
                        registry,
                        artifact,
                        "INITIAL_VALIDATION",
                        "Review only. No approval inferred.",
                    )
                model.update(registry_id=ident, state=known[ident]["state"])
            result = dict(
                **info,
                **value,
                runtime_seconds=time.monotonic() - start,
                status="MONITORED_RECALIBRATION_BLOCKED",
            )
            report = dict(body=result, digest=fingerprint(result))
            atomic_json(output, report, exclusive=True)
            atomic_json(root / "latest.json", dict(job=job, digest=report["digest"]))
            return result
        except Exception as exc:
            failure = dict(
                **info,
                runtime_seconds=time.monotonic() - start,
                status="FAILED",
                error=type(exc).__name__,
                reason=str(exc)[:300],
                execution_enabled=False,
            )
            atomic_json(
                folder / f"failure-{attempts + 1}.json", failure, exclusive=True
            )
            atomic_json(root / "operator-alert.json", failure)
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--weekly", required=True, type=Path)
    parser.add_argument("--event", default="")
    result = tick(**vars(parser.parse_args()))
    print(result["status"], result["job"])
