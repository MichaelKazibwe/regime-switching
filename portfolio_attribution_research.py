"""Paired historical uncertainty and exact reporting-currency attribution."""

import numpy as np
import pandas as pd


def paired_history(candidate, reference, *, block_lengths=(5, 21, 63), draws=2000, seed=20261216):
    """Circular moving blocks preserve paired sessions and local dependence."""
    if (not candidate.index.equals(reference.index) or not candidate.index.is_unique
            or not candidate.index.is_monotonic_increasing):
        raise ValueError("Identical unique chronological observations required")
    pair = np.column_stack((candidate, reference)).astype(float)
    if not np.isfinite(pair).all() or (pair <= -1).any():
        raise ValueError("Finite simple returns above minus one required")
    if type(draws) is not int or not 100 <= draws <= 10000:
        raise ValueError("Bootstrap draws must be between 100 and 10000")
    annualization = 252
    length = len(pair)
    logged = np.log1p(pair)
    observed = np.expm1(logged.mean(axis=0)*annualization) if length else [0., 0.]
    intervals = {}
    rng = np.random.default_rng(seed)
    for block in block_lengths:
        if type(block) is not int or block < 1:
            raise ValueError("Positive integer block lengths required")
        if length < 10*block:
            intervals[str(block)] = dict(status="INSUFFICIENT_OBSERVED_BLOCKS", lower=None, upper=None)
            continue
        count = (length+block-1)//block
        differences = np.empty(draws)
        for start in range(0, draws, 64):
            batch_size = min(64, draws-start)
            starts = rng.integers(length, size=(batch_size, count, 1))
            indices = ((starts+np.arange(block)) % length).reshape(batch_size, -1)[:, :length]
            growth = np.expm1(logged[indices].mean(axis=1)*annualization)
            differences[start:start+batch_size] = growth[:, 0]-growth[:, 1]
        lower, upper = np.quantile(differences, [.025, .975])
        intervals[str(block)] = dict(status="HISTORICAL_SENSITIVITY", lower=float(lower), upper=float(upper))
    return dict(observed_annualized_difference=float(observed[0]-observed[1]) if length else None,
                observed_sessions=length, resamples=draws, seed=seed, coverage=.95,
                sessions_per_year=annualization, block_intervals=intervals,
                method="Paired circular moving-block percentile intervals for the annualized net return difference. "
                       "Historical sensitivity assumes comparable dependence across the sample. "
                       "No independent holdout or prospective confidence claim.")


def currency_attribution(local, fx, opening_weights, adjustment):
    """Link attribution in beginning-capital units using reporting currency per local unit.

    Inputs include every funded sleeve, including cash. Adjustment is a signed reporting
    currency return contribution from fees or hedge P&L, expressed on period opening NAV.
    """
    for frame in (fx, opening_weights):
        if not local.index.equals(frame.index) or not local.columns.equals(frame.columns):
            raise ValueError("Currency attribution requires identical instrument and date axes")
    if (local.empty or not local.index.is_unique or not local.columns.is_unique
            or not local.index.is_monotonic_increasing or not local.index.equals(adjustment.index)):
        raise ValueError("Currency attribution requires unique aligned chronological observations")
    if (any(not np.isfinite(item.to_numpy(dtype=float)).all()
            for item in (local, fx, opening_weights, adjustment))
            or (local < -1).any().any() or (fx <= -1).any().any()
            or (opening_weights < 0).any().any()
            or not np.allclose(opening_weights.sum(axis=1), 1., atol=1e-10, rtol=0.)):
        raise ValueError("Currency attribution requires valid returns and fully funded long-only weights")
    contributions = pd.DataFrame(dict(
        local=(opening_weights*local).sum(axis=1),
        translation=(opening_weights*fx).sum(axis=1),
        interaction=(opening_weights*local*fx).sum(axis=1),
        adjustment=adjustment))
    returns = contributions.sum(axis=1)
    if (returns <= -1).any():
        raise ValueError("Period closing NAV must remain positive")
    wealth = (1+returns).cumprod()
    linked = contributions.mul(wealth.shift(fill_value=1.), axis=0).sum()
    return dict(total_return=float(wealth.iloc[-1]-1), contribution=linked.to_dict(),
                quote_direction="reporting currency per unit of instrument return currency",
                sessions=len(local))
