"""Research-only stability tests for each published mandate."""

from pathlib import Path

import numpy as np

from pilot_release import contained
from portfolio_contract import extended_prices
from portfolio_workspace import proposal_weights
from strategy_integrity import file_hash, strict_json
from weekly_portfolios import POLICIES, allocate, observations


def evaluate_mandates(root, research):
    """Refit the existing constraints with shorter trailing estimation windows."""
    root = Path(root)
    manifest = strict_json(root / "snapshot-manifest.json")
    launch = strict_json(root / "launch.json")
    for artifact in (launch["capture"], "extension/capture.json", "extension/XLV-adjusted.csv"):
        if file_hash(contained(root, artifact)) != manifest["files"].get(artifact):
            raise ValueError("Mandate sensitivity inputs must match the verified snapshot")
    prices = extended_prices(contained(root, launch["capture"]), root / "extension")
    weekly, _ = observations(prices, research["market_session"])
    result = {}
    for key, candidate in research["candidates"].items():
        published = proposal_weights(candidate)
        current = {}
        for window in (52, 78):
            try:
                weights, covariance, _ = allocate(weekly.tail(window), POLICIES[key])
                fitted = dict(zip(weekly.columns, map(float, weights)))
                fitted["USD_CASH"] = float(1 - weights.sum())
                differences = [(symbol, fitted.get(symbol, 0.) - published.get(symbol, 0.))
                               for symbol in sorted(published.keys() | fitted.keys())]
                changes = sorted(differences, key=lambda pair: -abs(pair[1]))
                current[str(window)] = dict(
                    status="SENSITIVITY_REFIT",
                    reallocated_capital=.5 * sum(abs(delta) for _, delta in differences),
                    estimated_volatility=float(np.sqrt(max(0., weights @ covariance @ weights))),
                    largest_changes=[dict(symbol=s, delta=d) for s,d in changes[:5] if abs(d)>1e-8],
                )
            except (ValueError, KeyError, np.linalg.LinAlgError):
                current[str(window)] = {"status": "NO_VERIFIED_REFIT"}
        result[key] = current
    return result
