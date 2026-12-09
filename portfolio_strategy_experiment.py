"""Fixed protocol for a parallel, non-executable regime-overlay experiment."""

from datetime import datetime
import math
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from strategy_integrity import file_hash, fingerprint, strict_json

BASE = np.array([.60, .40])
TILTS = {"inflationary_growth": .10, "disinflationary_growth": .10,
         "deflationary_slowdown": -.10, "stagflation": -.10}
# All three strategies use the same dated market observations and cost assumptions.
CASES = (
    dict(name="Frictionless control", fee_bps=0, spread_bps=(0, 0), cash_yield=0.),
    dict(name="Published cost reference", fee_bps=15, spread_bps=(0, 0), cash_yield=0.),
    dict(name="Illustrative stressed implementation", fee_bps=30, spread_bps=(10, 15), cash_yield=.03),
)


def targets(returns, regimes, lookback):
    """Use only the history and valid macro state known at each signal date."""
    n = len(returns)
    streams = {key: np.zeros((n, 2)) for key in ("policy", "risk_control", "regime_overlay")}
    streams["policy"][:] = BASE
    for i in range(lookback-1, n):
        history = returns[i-lookback+1:i+1]
        tilt = TILTS.get(regimes.get(i), 0.)
        for name, mix in (("risk_control", BASE), ("regime_overlay", BASE + [tilt, -tilt])):
            annualized = np.std(history @ mix, ddof=1) * math.sqrt(52)
            scale = min(1., .10 / annualized) if annualized > 0 else 1.
            streams[name][i] = mix * scale
    return streams


def replay(returns, weights, *, first, delay, case):
    """Signals fill after the specified weekly close; later returns earn the new weights."""
    assets = np.zeros(2)
    cash = 1.
    gross_turnover = fees = interest = 0.
    series = [1.]
    rates = (case["fee_bps"] + np.array(case["spread_bps"])) / 10_000
    cash_rate = (1 + case["cash_yield"])**(1/52)-1
    for i in range(first, len(returns)):
        assets *= 1 + returns[i]
        earned = cash * cash_rate
        interest += earned
        cash += earned
        pretrade = float(assets.sum() + cash)
        target = weights[i-delay]
        nav = pretrade
        for _ in range(12):
            nav = pretrade - float(np.abs(target * nav - assets) @ rates)
        traded = np.abs(target * nav - assets)
        fees += pretrade - nav
        gross_turnover += float(traded.sum())
        assets = target * nav
        cash = float(nav - assets.sum())
        series.append(nav)
    nav = np.array(series)
    weekly_returns = nav[1:]/nav[:-1]-1
    return dict(total_return=float(nav[-1]-1), worst_week=float(np.min(weekly_returns)),
                max_drawdown=float(np.min(nav/np.maximum.accumulate(nav)-1)),
                annualized_volatility=float(np.std(weekly_returns, ddof=1)*math.sqrt(52)),
                traded_per_initial_dollar=gross_turnover, cost_per_initial_dollar=fees,
                simulated_cash_interest_per_initial_dollar=interest, weekly_returns=weekly_returns.tolist())


def evaluate(weekly, regimes):
    """Parallel historical diagnostic. The replay window is not an untouched holdout."""
    values = weekly[["SPY", "IEF"]].to_numpy(dtype=float)
    if len(values) < 70 or not np.isfinite(values).all() or (values <= -1).any():
        raise ValueError("At least 70 synchronized complete weekly asset returns are required")
    if len(regimes) != len(values):
        raise ValueError("Regime dates must align with market observations")
    known = {i: state for i, state in enumerate(regimes) if state in TILTS}
    first = 53
    runs = []
    for lookback, delay in ((26, 1), (52, 1), (26, 2)):
        streams = targets(values, known, lookback)
        for case in CASES:
            result = {name: replay(values, stream, first=first, delay=delay, case=case)
                      for name, stream in streams.items()}
            series = {name: np.array(metrics.pop("weekly_returns")) for name, metrics in result.items()}
            excess = series["regime_overlay"] - series["risk_control"]
            overlay_quarters = np.prod(np.lib.stride_tricks.sliding_window_view(1 + series["regime_overlay"], 13), axis=1)
            control_quarters = np.prod(np.lib.stride_tricks.sliding_window_view(1 + series["risk_control"], 13), axis=1)
            quarter_delta = overlay_quarters - control_quarters
            worst = int(np.argmin(quarter_delta))
            relative = dict(
                overlay_tracking_error_vs_control=float(np.std(excess, ddof=1)*math.sqrt(52)),
                worst_13w_overlay_minus_control=float(quarter_delta[worst]),
                worst_13w_end=weekly.index[first+worst+12].date().isoformat(),
            )
            window = range(first-delay, len(values)-delay)
            runs.append(dict(lookback=lookback, delay=delay, cost_case=case, strategies=result, relative=relative,
                             usable_signal_weeks=sum(i in known for i in window),
                             missing_signal_weeks=sum(i not in known for i in window)))
    return dict(first_fill=weekly.index[first].date().isoformat(),
                last_close=weekly.index[-1].date().isoformat(), weeks=len(values)-first,
                runs=runs)


def snapshot_inputs(root, cutoff):
    """Use only sealed daily prices and as-known features through the weekly cutoff."""
    from pilot_release import contained

    root = Path(root)
    manifest = strict_json(root / "snapshot-manifest.json")
    launch = strict_json(root / "launch.json")
    capture = contained(root, launch["capture"])
    training = contained(root, launch["training_report"])
    prices = capture.parent / "prices.csv"
    features = training.parent / "features.json"
    hashes = {}
    for path in (capture, training, prices, features):
        name = path.relative_to(root).as_posix()
        safe = contained(root, name)
        hashes[name] = file_hash(safe)
        if hashes[name] != manifest["files"].get(name):
            raise ValueError("Strategy experiment inputs do not match the snapshot seal")
    data = pd.read_csv(prices, index_col=0, parse_dates=True)
    data = data.loc[:cutoff, ["SPY", "IEF"]]
    if (data.empty or data.index.tz is not None or not data.index.is_monotonic_increasing
            or not data.index.is_unique or data.index[-1].date().isoformat() != cutoff
            or not np.isfinite(data.to_numpy()).all() or (data <= 0).any().any()):
        raise ValueError("Complete aligned USD adjusted closes through the weekly cutoff are required")
    closes = data.groupby(data.index.to_period("W-FRI")).tail(1)
    if not closes.index.to_period("W-FRI").equals(pd.period_range(closes.index[0], closes.index[-1], freq="W-FRI")):
        raise ValueError("Missing complete weekly price observations")
    weekly = closes.pct_change(fill_method=None).iloc[1:].tail(156)
    dated = {}
    for row in strict_json(features):
        if row["date"] > cutoff or not row.get("macro_valid"):
            continue
        stamp = datetime.fromisoformat(row["as_of"].replace("Z", "+00:00"))
        if stamp.tzinfo is None or stamp.astimezone(ZoneInfo("America/New_York")).date().isoformat() != row["date"]:
            raise ValueError("Invalid as-known feature timestamp")
        if row["date"] in dated:
            raise ValueError("Duplicate dated regime feature")
        dated[row["date"]] = row.get("regime")
    return weekly, [dated.get(day.date().isoformat()) for day in weekly.index], hashes


def from_snapshot(root, cutoff):
    weekly, regimes, hashes = snapshot_inputs(root, cutoff)
    result = dict(status="RETROSPECTIVE_RESEARCH_EXPERIMENT", execution_enabled=False,
                  cutoff=cutoff, input_hashes=hashes, source_sha256=file_hash(__file__),
                  **evaluate(weekly, regimes))
    return {**result, "experiment_id": fingerprint(result)}
