"""Freeze and reconcile an incumbent weekly revision without changing allocations."""

import argparse
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path

from portfolio_benchmarks import load_cash_vintages
from portfolio_contract import extended_prices
from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json
from weekly_portfolios import build, verify


def _comparison(rows):
    by_label = {row["label"]: row for row in rows}
    if len(by_label) != len(rows):
        raise ValueError("Duplicate benchmark labels")
    pair = [by_label.get(label) for label in ("Candidate", "USD cash proxy")]
    if any(row is None or row["status"] != "HISTORICAL_DIAGNOSTIC" for row in pair):
        return {"status": "UNAVAILABLE_MATCHED_CASH"}
    totals = [Decimal(str(row["result"]["total_return"])) for row in pair]
    displayed = [(value * 100).quantize(Decimal(".01"), rounding=ROUND_HALF_EVEN) for value in totals]
    return {
        "status": "VERIFIED_ARCHIVED_COMPARISON",
        "candidate_return_decimal": str(totals[0]),
        "cash_return_decimal": str(totals[1]),
        "candidate_display_percent": str(displayed[0]),
        "cash_display_percent": str(displayed[1]),
        "spread_basis_points": str((totals[0] - totals[1]) * 10000),
        "display_spread_basis_points": int((displayed[0] - displayed[1]) * 100),
    }


def reproduce_revision(report, bundle):
    """Rebuild the common historical controls from the archived input bundle."""
    inputs = strict_json(bundle)
    capture = Path(inputs["capture"])
    paths = {"bundle": bundle, "capture": capture, "training": inputs["training_report"]}
    for kind, path in paths.items():
        if file_hash(path) != report["input_evidence"][f"{kind}_sha256"]:
            raise ValueError(f"{kind} evidence mismatch")
    metadata = strict_json(capture)
    manifest = capture.parent / "macro-manifest.json"
    if file_hash(manifest) != metadata["files"][manifest.name]:
        raise ValueError("Cash-rate vintage manifest mismatch")
    vintages = load_cash_vintages(metadata, strict_json(manifest), capture.parent)
    fresh = build(extended_prices(capture, inputs["benchmark_extension"]), report["market_session"],
                  cash_vintages=vintages)
    checks = {}
    for key, old in report["candidates"].items():
        new = fresh["candidates"][key]
        checks[key] = {
            "allocations_match": new["allocations"] == old["allocations"],
            "benchmark_rows_match": new["mandate_benchmarks"]["rows"] == old["mandate_benchmarks"]["rows"],
            "zero_yield_replay_match": new["replay"] == old["replay"],
        }
    rates_match = fresh["benchmark_cash_observations"] == report["benchmark_cash_observations"]
    matched = rates_match and all(all(row.values()) for row in checks.values())
    return {"status": "MATCHED" if matched else "MISMATCH", "checks": checks,
            "cash_observations_match": rates_match}


def freeze_revision(revision, *, reference_pdf=None, replay_bundle=None):
    """Use the existing weekly seal and optionally bind the supplied PDF byte for byte."""
    revision = Path(revision)
    evidence_files = ("manifest.json", "recommendations.json", "dashboard-report.pdf")
    hashes = {name: file_hash(revision / name) for name in evidence_files}
    report = verify(revision)
    if any(file_hash(revision / name) != hashes[name] for name in evidence_files):
        raise ValueError("Weekly evidence changed during verification")
    if reference_pdf is not None and file_hash(reference_pdf) != hashes["dashboard-report.pdf"]:
        raise ValueError("Reference PDF does not match the sealed weekly revision")
    candidates = {}
    for key, candidate in report["candidates"].items():
        benchmarks = candidate["mandate_benchmarks"]
        candidates[key] = {
            "allocations": candidate["allocations"],
            "benchmark_cash_status": benchmarks["cash_status"],
            "benchmark_method": benchmarks["method"],
            "benchmark_rows": benchmarks["rows"],
            "cash_comparison": _comparison(benchmarks["rows"]),
        }
    return {
        "schema_version": 1,
        "status": "RESEARCH_BASELINE_ONLY",
        "execution_enabled": False,
        "promotion_enabled": False,
        "research_id": report["research_id"],
        "market_session": report["market_session"],
        "first_week": report["first_week"],
        "weekly_observations": report["weekly_observations"],
        "weekly_artifact_sha256": hashes,
        "input_evidence": report["input_evidence"],
        "reference_pdf_matched": reference_pdf is not None,
        "historical_reproduction": reproduce_revision(report, replay_bundle) if replay_bundle else None,
        "candidates": candidates,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--reference-pdf", type=Path)
    parser.add_argument("--replay-bundle", type=Path)
    args = parser.parse_args()
    result = freeze_revision(args.revision, reference_pdf=args.reference_pdf, replay_bundle=args.replay_bundle)
    atomic_json(args.output, result, exclusive=True)
    if result["historical_reproduction"] and result["historical_reproduction"]["status"] != "MATCHED":
        raise SystemExit(1)
