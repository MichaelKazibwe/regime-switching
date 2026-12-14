"""Reproducible, source-bound challenges for the four private research strategies."""

import argparse
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from fourregimestrategies import FourMacroStrategies
from fourstrategysimulation import simulate_strategy
from investmentcatalog import catalogue
from live_strategy_training import fit_classifier, forecast, prepare_states
from pilot_release import contained, verify_snapshot
from portfolio_benchmarks import cash_accruals, load_cash_vintages
from strategy_promotion import (COSTS_BPS, cash_matched_comparison, exit_receipts, prospective_protocol, real_shock, tail_review)
from portfolio_strategy_experiment import from_snapshot
from strategy_integrity import file_hash, strict_json
from strategy_receipts import atomic_json
from strategy_report import load_training_report
from training_macro import TrainingMacro


class ChallengePolicy(FourMacroStrategies):
    """Change one declared mechanism while retaining inherited safeguards."""

    def __init__(self, base, *, fixed_mix=False, volatility_cap=None):
        self.config = deepcopy(base.config)
        self.fixed_mix = fixed_mix
        self.volatility_cap = volatility_cap

    def mixture(self, signal):
        mixture = super().mixture(signal)
        return np.full(4, .25) if self.fixed_mix else mixture

    def volatility_ceiling(self, name, signal):
        ceiling = super().volatility_ceiling(name, signal)
        return min(ceiling, self.volatility_cap) if self.volatility_cap else ceiling


def flatten_defensive_equity(policy):
    """Hold the pre-guard equity budget constant, preserving relative non-equity shares."""
    budgets = policy.config["strategies"]["defensive_growth"]["risk_budgets"]
    average = float(np.mean([row[0] for row in budgets.values()]))
    for regime, row in budgets.items():
        tail = np.asarray(row[1:]) * ((1-average)/(1-row[0]))
        budgets[regime] = [average, *map(float,tail)]


def exposure_events(trades, market_returns):
    """An exit is a >=5-point equity reduction; a rebound is positive over the next 20 sessions."""
    equity = {s for s, asset in catalogue().items() if asset.bucket == "equity"}
    previous = 0.
    exits = rebounds = unresolved = 0
    for trade in trades:
        current = sum(w for s,w in trade["weights"].items() if s in equity)
        if previous-current >= .05-1e-12:
            exits += 1
            following = market_returns.loc[market_returns.index > pd.Timestamp(trade["date"])].iloc[:20]
            if len(following) != 20:
                unresolved += 1
            elif (1+following).prod() > 1:
                rebounds += 1
        previous = current
    return dict(exits=exits, exits_followed_by_rebound=rebounds, unresolved_exits=unresolved)


def summarize(frame, trades, info, market_returns):
    values = frame["return"].to_numpy()
    loss_tail = values[values <= np.quantile(values,.05)]
    market = market_returns.reindex(frame.index).to_numpy()
    positive = market > 0
    return dict(total_return=float(frame["equity"].iloc[-1]-1),
                max_drawdown=float(frame["account_drawdown"].min()),
                historical_daily_es95=max(0., -float(loss_tail.mean())),
                upside_capture=float(values[positive].mean()/market[positive].mean()) if positive.any() else None,
                average_cash=float(frame["cash"].mean()),
                turnover=float(frame["turnover"].sum()),
                cost_per_initial_dollar=float(frame["cost_as_initial_capital"].sum()),
                rejections=len(info["rejections"]),
                **exposure_events(trades,market_returns))


# Explicit hypothetical sensitivities. These are not issuer-reported durations.
NOMINAL_DURATION = {"TLT":16., "IEF":7., "SHY":1.8, "SGOV":.1, "IGOV":7., "LQD":8., "HYG":3.5}
REAL_DURATION = {"TIP":6.5}
INFLATION_SHOCKS = {
    "demand_inflation": dict(nominal_yield=.010, real_yield=.003, equity=-.05,
                             credit_spread=.002, gold=.04, commodities=.12, foreign_fx=-.02),
    "real_rate_tightening": dict(nominal_yield=.015, real_yield=.013, equity=-.15,
                                 credit_spread=.008, gold=-.12, commodities=-.08, foreign_fx=-.06),
}


def inflation_reprice(weights, shock):
    assets = catalogue()
    contributions = dict(equity=0., nominal_duration=0., real_duration=0.,
                         credit=0., gold=0., commodities=0., currency=0.)
    unsupported = []
    for symbol, weight in weights.items():
        if weight <= 0 or symbol == "USD_CASH":
            continue
        if symbol in NOMINAL_DURATION:
            effect = -NOMINAL_DURATION[symbol]*shock["nominal_yield"]
            contributions["nominal_duration"] += weight*effect
            if symbol in ("LQD","HYG"):
                spread = -NOMINAL_DURATION[symbol]*shock["credit_spread"]
                contributions["credit"] += weight*spread
                effect += spread
        elif symbol in REAL_DURATION:
            effect = -REAL_DURATION[symbol]*shock["real_yield"]
            contributions["real_duration"] += weight*effect
        elif symbol in ("GLD","DBC"):
            name = "gold" if symbol == "GLD" else "commodities"
            effect = shock[name]
            contributions[name] += weight*effect
        elif symbol in assets and assets[symbol].bucket == "equity":
            effect = shock["equity"]
            contributions["equity"] += weight*effect
        else:
            unsupported.append(symbol)
            continue
        if symbol in ("VEA","VWO","IGOV"):
            contributions["currency"] += weight*(1+effect)*shock["foreign_fx"]
    return dict(return_estimate=sum(contributions.values()) if not unsupported else None,
                contributions=contributions, unsupported_assets=unsupported)


def run(snapshot, *, lookthrough_root=None):
    snapshot = Path(snapshot).resolve()
    verified = verify_snapshot(snapshot)
    launch = strict_json(snapshot/"launch.json")
    capture = contained(snapshot,launch["capture"])
    training = contained(snapshot,launch["training_report"])
    report = load_training_report(training)
    if not report["current_numerical_source_match"] or report["capture_sha256"] != file_hash(capture):
        raise ValueError("Current sealed strategy inputs required")
    base = FourMacroStrategies()
    prices = pd.read_csv(capture.parent/"prices.csv",index_col=0,parse_dates=True)
    metadata = strict_json(capture.parent/"macro-manifest.json")
    with TemporaryDirectory(prefix="regime-ablation-") as work:
        for name, row in metadata["series"].items():
            sealed = contained(capture.parent,f"{name}.csv")
            if file_hash(sealed) != row["sha256"]:
                raise ValueError("Macro vintage hash mismatch")
            row["path"] = str(sealed)
        macro = Path(work)/"macro.json"
        atomic_json(macro,metadata)
        daily, states, features = prepare_states(prices,TrainingMacro(macro),base)
    evaluation = report["evaluation"]
    start, end = pd.Timestamp(evaluation["new_account_start"]), pd.Timestamp(evaluation["end"])
    split = next(i for i,row in enumerate(features) if pd.Timestamp(row["date"]) == start)
    settings = base.config["macro_forecast"]
    model, baseline, info = fit_classifier(features,split-1,settings)
    frozen = strict_json(training.parent/"models.json")["frozen_evaluation_model"]
    if info != frozen:
        raise ValueError("Frozen evaluation classifier identity changed")
    gate = report["classifier"]["frozen_gate"]["enabled"]
    for row in features[split:]:
        states[pd.Timestamp(row["date"])]["signal"]["macro_forecast"] = forecast(model,baseline,row,settings,gate,info)
    configs = {name: ChallengePolicy(base) for name in (
        "economic_balance","economic_no_forecast","economic_static_mix",
        "defensive_growth","defensive_without_trend","defensive_flat_equity","defensive_without_both","inflation_resilience","tail_aware_ensemble","tail_without_feedback","tail_simple_volatility")}
    configs["economic_no_forecast"].config["macro_forecast"]["allocation_forecast_weight"] = 0.
    configs["economic_static_mix"].fixed_mix = True
    for name in ("defensive_without_trend","defensive_without_both"):
        configs[name].config["strategies"]["defensive_growth"]["trend_overlay"] = False
    for name in ("defensive_flat_equity","defensive_without_both"):
        flatten_defensive_equity(configs[name])
    for name in ("tail_without_feedback","tail_simple_volatility"):
        configs[name].config["strategies"]["tail_aware_ensemble"]["tail_feedback"] = False
    configs["tail_simple_volatility"].volatility_cap = .06
    strategies = dict(economic_no_forecast="economic_balance",economic_static_mix="economic_balance",
                      defensive_without_trend="defensive_growth",defensive_flat_equity="defensive_growth",
                      defensive_without_both="defensive_growth",tail_without_feedback="tail_aware_ensemble",
                      tail_simple_volatility="tail_aware_ensemble")
    results = {}
    correlation = {}
    archived = {r["name"]:r for r in report["strategies"]}
    mandate_reviews = {}
    vintages = load_cash_vintages(strict_json(capture), metadata, capture.parent)
    dates = prices.loc[start:end].index
    rates, _ = cash_accruals(dates, vintages) if vintages is not None else ({}, [])
    cash = pd.Series(rates, dtype=float).reindex(dates[1:])
    equity = {s for s, asset in catalogue().items() if asset.bucket == "equity"}
    for cost in COSTS_BPS:
        arms = {}
        daily_returns = {}
        fills = {}
        for name, policy in configs.items():
            strategy = strategies.get(name,name)
            settings = policy.config["strategies"][strategy]
            frame,trades,info = simulate_strategy(prices,daily,states,policy,
                dict(strategy=strategy,volatility_ceiling=max(settings["volatility_ceilings"].values())),
                start=start,end=end,cost_rate=cost/10000)
            if len(frame) != evaluation["sessions"]:
                raise ValueError("Comparison window mismatch")
            arms[name] = summarize(frame,trades,info,daily.SPY)
            daily_returns[name] = frame["return"]
            fills[name] = trades
            print(f"Verified {name} replay at {cost} bps", flush=True)
            if cost == 15 and name in archived and not np.isclose(
                arms[name]["total_return"],archived[name]["metrics"]["total_return"],atol=1e-9,rtol=0.
            ):
                raise ValueError(f"Sealed incumbent result mismatch for {name}")
        results[str(cost)] = arms
        economic = (cash_matched_comparison(daily, states, fills["economic_balance"],
                                        fills["economic_no_forecast"], cash, cost)
                    if cash.notna().all() else {"status":"UNAVAILABLE_DATED_CASH_GAPS"})
        tail = tail_review(arms["tail_aware_ensemble"],arms["tail_simple_volatility"])
        if cash.notna().all():
            tail["cash_matched_diagnostic"] = cash_matched_comparison(
                daily, states, fills["tail_aware_ensemble"], fills["tail_simple_volatility"], cash, cost)
        mandate_reviews[str(cost)] = dict(
            economic_balance=economic,
            defensive_growth={name: exit_receipts(fills[name], daily.SPY.loc[start:end], equity, cost)
                              for name in ("defensive_growth","defensive_without_trend","defensive_flat_equity","defensive_without_both")},
            tail_aware_ensemble=tail)
        names = ("economic_balance","defensive_growth","inflation_resilience")
        correlations = pd.DataFrame(daily_returns)[[*names,"tail_aware_ensemble"]].corr()
        correlation[str(cost)] = {name: float(correlations.loc[name,"tail_aware_ensemble"])
                                  if np.isfinite(correlations.loc[name,"tail_aware_ensemble"]) else None
                                  for name in names}
    lookthrough = None
    if lookthrough_root is not None:
        from portfolio_exposures import reviewed_evidence, assess_exposures
        from strategy_arm_protocol import reviewed_inflation_shock
        cutoff = pd.Timestamp(verified["market_session"],tz="America/New_York")+pd.Timedelta(hours=16)
        lookthrough = reviewed_evidence(lookthrough_root,cutoff.to_pydatetime())
    inflation = {}
    for label, shock in INFLATION_SHOCKS.items():
        inflation[label] = dict(assumptions=shock)
        for name in ("economic_balance","inflation_resilience"):
            weights = archived[name].get("candidate",{}).get("weights")
            if weights and lookthrough is not None:
                exposure = assess_exposures(weights,lookthrough["records"],cutoff.date(),
                    limits=lookthrough["limits"],minimum_coverage=lookthrough["minimum_coverage"],
                    max_age_days=lookthrough["max_age_days"])
                inflation[label][name] = reviewed_inflation_shock(weights,shock,lookthrough,exposure)
            else:
                inflation[label][name] = inflation_reprice(weights,shock) if weights else None
    for cost in COSTS_BPS:
        mandate_reviews[str(cost)]["inflation_resilience"] = {}
        for label, assumptions in inflation.items():
            cpi_shock = .04 if label == "demand_inflation" else .02
            candidate = archived["inflation_resilience"].get("candidate",{}).get("weights") or {}
            control = archived["economic_balance"].get("candidate",{}).get("weights") or {}
            turnover = sum(abs(candidate.get(s,0.)-control.get(s,0.))
                           for s in candidate.keys() | control.keys() if s != "USD_CASH")
            candidate_real = real_shock((assumptions["inflation_resilience"] or {}).get("return_estimate"),
                                        cpi_shock, turnover, cost)
            control_real = real_shock((assumptions["economic_balance"] or {}).get("return_estimate"),
                                      cpi_shock, 0., cost)
            mandate_reviews[str(cost)]["inflation_resilience"][label] = dict(
                reviewed_inputs_complete=bool(lookthrough and candidate_real is not None and control_real is not None),
                assumed_cpi_increase=cpi_shock, one_way_risky_transition_notional=turnover,
                candidate_real=candidate_real, reference_real=control_real,
                real_advantage=(candidate_real-control_real if candidate_real is not None
                                and control_real is not None else None))
    tail = archived["tail_aware_ensemble"].get("candidate",{}).get("weights") or {}
    overlap = {}
    for name in ("economic_balance","defensive_growth","inflation_resilience"):
        weights = archived[name].get("candidate",{}).get("weights") or {}
        overlap[name] = sum(min(tail[symbol],weights.get(symbol,0.)) for symbol in tail)
    return dict(status="RETROSPECTIVE_RESEARCH_ONLY", execution_enabled=False,promotion_enabled=False,
                market_session=verified["market_session"],window=evaluation, capture_sha256=file_hash(capture),
                training_sha256=file_hash(training), protocol_sha256=file_hash(__file__),
                promotion_rules_sha256=file_hash(Path(__file__).with_name("strategy_promotion.py")),
                actual_strategy_ablations=results, strategy_mandate_review=mandate_reviews,
                prospective_protocol=prospective_protocol(),
                economic_policy_comparison=from_snapshot(snapshot,verified["market_session"]),
                holdings_source_hashes=lookthrough["source_hashes"] if lookthrough is not None else {},
                inflation_sensitivities=inflation, tail_risky_capital_overlap=overlap,
                tail_daily_return_correlation=correlation)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    atomic_json(args.output,run(args.snapshot),exclusive=True)
