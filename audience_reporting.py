"""Private reporting from sealed daily prices and published research weights."""

from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from global_market_calendar import schedule
from strategy_integrity import strict_json

REPORTS = {
    "investor": [
        ["Trading days", "Model return, drawdown and cash after a verified close"],
        ["Monthly", "Net account return versus the mandate benchmark, drivers and actions"],
        ["Quarterly", "Review goals, spending needs and risk tolerance"],
    ],
    "firm": [
        ["Trading days and exceptions", "Freshness, model exposures and breached limits"],
        ["Weekly", "Committee proposals, stress tests, costs and recorded reviews"],
        ["Monthly", "Reconciled net returns, benchmark and attribution"],
        ["Quarterly", "Mandate, model validation and unresolved exceptions"],
    ],
    "shareholder": [
        ["Material events", "Authorized company updates"],
        ["Monthly during an active raise", "Approved milestone update"],
        ["Quarterly", "Adoption, commercial traction, runway, milestones and risks"],
        ["Annually", "Financial statements and governance review"],
    ],
}

LIMITATIONS = {
    "investor": "Account performance and goal progress require reconciled holdings, cash flows, fees and a defined goal and benchmark.",
    "firm": "Institutional limits, liquidity, factor exposures and attribution require reviewed mandate and holdings evidence.",
    "shareholder": "Business reports require company records and an authorized release. Portfolio research is separate from company financial performance.",
}


def model_mark(candidate, prices, sessions, start):
    rows = candidate["allocations"]
    weights = {row["symbol"]: row["weight"] for row in rows}
    if (len(weights) != len(rows) or not all(math.isfinite(w) and w >= 0 for w in weights.values())
            or not math.isclose(sum(weights.values()), 1, abs_tol=1e-8)):
        raise ValueError("Invalid model weights")
    cash = weights.pop("USD_CASH", 0)
    weights = {symbol: weight for symbol, weight in weights.items() if weight > 0}
    allocation = candidate["group_weights"]
    result = dict(label=candidate["policy"]["label"], initial_cash=cash,
                  initial_exposures=allocation, currency="USD", day_return=None,
                  since_reference_return=None, drawdown=None, marked_cash=None,
                  status="AWAITING_REFERENCE_CLOSE")
    if start is None:
        return result
    dates = sessions.loc[start:].index
    if not dates.isin(prices.index).all() or not set(weights) <= set(prices.columns):
        return dict(result, status="MISSING_OBSERVATIONS")
    marks = prices.loc[dates, list(weights)].to_numpy(dtype=float)
    if not np.isfinite(marks).all() or (marks <= 0).any():
        return dict(result, status="MISSING_OBSERVATIONS")
    wealth = cash + (marks / marks[0]) @ np.array(list(weights.values()))
    current = float(wealth[-1])
    return dict(result, status="OBSERVED_MODEL_MARK" if len(wealth) > 1 else "REFERENCE_CLOSE_ONLY",
                reference_session=str(start.date()), marked_cash=cash / current,
                day_return=float(current / wealth[-2] - 1) if len(wealth) > 1 else None,
                since_reference_return=current - 1 if len(wealth) > 1 else None,
                drawdown=current / float(wealth.max()) - 1 if len(wealth) > 1 else None)


def reporting_prices(root, training):
    root = Path(root).resolve()
    capture = (root / strict_json(root / "launch.json")["capture"]).resolve()
    if not capture.is_relative_to(root):
        raise ValueError("Invalid snapshot capture")
    data = capture.read_bytes()
    if sha256(data).hexdigest() != training["capture_sha256"]:
        raise ValueError("Invalid daily capture digest")
    manifest = json.loads(data)
    path = capture.parent / "prices.csv"
    if path.is_symlink():
        raise ValueError("Invalid daily prices path")
    data = path.read_bytes()
    if sha256(data).hexdigest() != manifest["files"][path.name]:
        raise ValueError("Invalid daily price digest")
    prices = pd.read_csv(BytesIO(data), index_col=0, parse_dates=True)
    return prices, manifest.get("captured_at")


def reporting_snapshot(app, revision, expected, weekly, *, now, price_evidence=None):
    training = app.payload["training"]
    market = training["market_session"]
    synthetic = getattr(app, "synthetic", False)
    issues = []
    if market != expected:
        issues.append("The latest verified snapshot differs from the expected completed market session.")
    if app.refresh_error:
        issues.append("The daily update failed verification. The last verified snapshot is retained.")
    result = dict(
        expected_market_session=expected, market_session=market, data_revision=revision or training["run_id"],
        checked_at=now.isoformat(), evidence_kind="SYNTHETIC_QA" if synthetic else "RESEARCH_MODEL",
        reports=REPORTS, limitations=LIMITATIONS, execution_enabled=False, exceptions=issues,
        collection_time=None, market_close=None, weekly=None, models={},
    )
    market_dates = schedule("XNYS", market, market)
    if not market_dates.empty:
        result["market_close"] = market_dates.iloc[0].market_close.isoformat()
    prices, result["collection_time"] = price_evidence or (None, None)
    if weekly is None:
        issues.append("There is no verified weekly allocation for the daily marks.")
        return result
    generated = datetime.fromisoformat(weekly["generated_at"])
    result["weekly"] = dict(revision=weekly["research_id"], allocation_session=weekly["market_session"],
                            prepared_at=generated.isoformat(), review_status="REVIEW_REQUIRED")
    if generated.tzinfo is None or generated > now or weekly["market_session"] > market or prices is None:
        issues.append("The allocation and daily input dates cannot be reconciled.")
        return result
    # Candidate rows document the preparation timestamp. This is a monitored
    # model reference, with no inference about when a client could trade.
    first_date = generated.date().isoformat()
    relative = (pd.Timestamp(market) - pd.Timestamp(first_date)).days
    sessions = schedule("XNYS", first_date, market) if 0 <= relative <= 366 else pd.DataFrame()
    eligible = sessions.loc[sessions.market_close > generated] if not sessions.empty else sessions
    start = eligible.index[0] if not eligible.empty else None
    result["models"] = {
        key: model_mark(candidate, prices, sessions, start)
        for key, candidate in weekly["candidates"].items()
    }
    if any(row["status"] == "MISSING_OBSERVATIONS" for row in result["models"].values()):
        issues.append("One or more model marks lack a complete series of verified prices.")
    return result
