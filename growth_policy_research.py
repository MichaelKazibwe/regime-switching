"""Common-sample research reconstruction of the Growth & Resilience reference."""

from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from compare_portfolio_models import metrics, simulate
from growth_resilience import WEIGHTS
from investment_policy import BUCKETS, policy_weights, strategic_family
from portfolio_attribution_research import paired_history
from portfolio_benchmarks import cash_accruals
from portfolio_mandate_checks import purchasing_power
from strategy_integrity import fingerprint, strict_json


def research_design(path=None):
    config=strict_json(path or Path(__file__).parent/"research/growth_resilience_research_v1.json")
    if (config["schema_version"]!=1 or config["status"]!="ILLUSTRATIVE_RESEARCH_ONLY"
            or config["execution_enabled"] is not False):
        raise ValueError("Growth research configuration must be illustrative")
    sleeves=config["sleeves"]
    required={"strategic_core":.70,"diversifiers":.15,"tactical_satellite":.10,"liquidity":.05}
    if set(sleeves)!=set(required):
        raise ValueError("All Growth & Resilience research sleeves must be declared")
    asset_classes=config["asset_class_by_symbol"]
    weights=defaultdict(float)
    bucket_totals=dict.fromkeys(BUCKETS,0.)
    for name,holdings in sleeves.items():
        if (not holdings or set(holdings)-set(asset_classes)
                or any(type(w) not in (int,float) or not np.isfinite(w) or w<0 for w in holdings.values())
                or not np.isclose(sum(holdings.values()),required[name],atol=1e-10,rtol=0.)):
            raise ValueError(f"Invalid sleeve total or instrument for {name}")
        for symbol,weight in holdings.items():
            weights[symbol]+=weight
            bucket_totals[asset_classes[symbol]]+=weight
    anchor=strategic_family()["policies"][config["policy_family"]]["weights"]
    values=policy_weights(bucket_totals)
    if any(not np.isclose(values[name],anchor[name],rtol=0.,atol=1e-10) for name in BUCKETS):
        raise ValueError("Sleeve exposures disagree with the strategic anchor")
    return config,dict(weights),dict(required)


def cpi_endpoints(vintages,start,end):
    selected=[]
    for endpoint in (start,end):
        released=vintages.as_of(endpoint.tz_localize("America/New_York")+pd.Timedelta(hours=16)).loc[:endpoint].dropna()
        if released.empty or (endpoint-released.index[-1]).days>120 or not 0<float(released.iloc[-1]):
            return None
        selected.append(dict(valuation=str(endpoint.date()),cpi_month=str(released.index[-1].date()),
                             cpi=float(released.iloc[-1])))
    return selected


def growth_comparison(prices, *, cash_vintages=None, inflation_vintages=None):
    config,weights,sleeves=research_design()
    arms={"Reconstructed Growth & Resilience":weights,"Archived Growth & Resilience":WEIGHTS,
          "US equity":{"SPY":1.},"US balanced":{"SPY":.60,"IEF":.40},
          "All Weather-style proxy":{"SPY":.30,"TLT":.40,"IEF":.15,"GLD":.075,"DBC":.075},
          "USD cash proxy":{"USD_CASH":1.},**config["benchmarks"]}
    symbols=sorted(set().union(*(row.keys() for row in arms.values()))-{"USD_CASH"})
    if set(symbols)-set(prices):
        return dict(status="UNAVAILABLE_INSTRUMENTS",missing=sorted(set(symbols)-set(prices)))
    for label,row in arms.items():
        if not np.isfinite(list(row.values())).all() or min(row.values())<0 or abs(sum(row.values())-1)>1e-10:
            raise ValueError(f"Invalid fully funded research arm {label}")
    if not prices.index.is_unique or not prices.index.is_monotonic_increasing:
        raise ValueError("Unique increasing valuation dates required")
    panel=prices[symbols]
    beginnings=[panel[symbol].first_valid_index() for symbol in symbols]
    if any(day is None for day in beginnings):
        return dict(status="UNAVAILABLE_OBSERVED_HISTORY")
    panel=panel.loc[max(beginnings):]
    if len(panel)<505 or not np.isfinite(panel.to_numpy()).all() or (panel<=0).any().any():
        return dict(status="UNAVAILABLE_COMMON_HISTORY",observations=len(panel))
    returns=panel.pct_change(fill_method=None).iloc[1:]
    zero=pd.Series(0.,index=returns.index)
    accrued, observations=cash_accruals(panel.index,cash_vintages) if cash_vintages is not None else ({},[])
    cash=pd.Series(accrued,dtype=float).reindex(returns.index)
    modes={"zero_yield_sensitivity":zero}
    if cash.notna().all():
        modes["dated_treasury_cash_proxy"]=cash
    endpoints=cpi_endpoints(inflation_vintages,returns.index[0],returns.index[-1]) if inflation_vintages is not None else None
    results={}
    for mode,cash_series in modes.items():
        results[mode]={}
        for bps in config["cost_bps"]:
            rows={}
            scenarios={}
            for name,allocation in arms.items():
                target=np.array([allocation.get(symbol,0.) for symbol in symbols])
                targets={day:target for day in returns.index[::config["rebalance_every_sessions"]]}
                frame=simulate(returns,targets,cost_rate=bps/10000,cash_returns=cash_series)
                line=metrics(frame,cash_series)
                line["sharpe_over_cash_path"]=line.pop("sharpe_over_sgov")
                line["calmar"]=line["cagr"]/(-line["max_drawdown"]) if line["max_drawdown"]<0 else None
                line["cagr_per_volatility"]=line["cagr"]/line["volatility"] if line["volatility"]>0 else None
                opening=frame.equity.shift(fill_value=1.)
                carried=float((opening*frame.cash.shift(fill_value=1.)*cash_series).sum())
                line.update(cash_carry_as_initial_capital=carried,
                            risky_pnl_as_initial_capital=line["total_return"]+line["cost_pct_initial_capital"]-carried,
                            cumulative_real_return=purchasing_power(line["total_return"],*(x["cpi"] for x in endpoints))
                            if endpoints is not None else None)
                rows[name]=line
                scenarios[name]=frame["return"]
            reference=scenarios["Global balanced proxy"]
            for name,row in rows.items():
                active=scenarios[name]-reference
                row["tracking_error_vs_global_balanced"]=float(active.std(ddof=1)*np.sqrt(252))
                row["net_gain_vs_global_balanced"]=row["total_return"]-rows["Global balanced proxy"]["total_return"]
            candidate="Reconstructed Growth & Resilience"
            comparison_names=("Archived Growth & Resilience","Global balanced proxy")
            rows[candidate]["paired_uncertainty"]={
                name:paired_history(scenarios[candidate],scenarios[name]) for name in comparison_names
            }
            results[mode][str(bps)]=rows
    return dict(status="HISTORICAL_RESEARCH_ONLY",execution_enabled=False,promotion_enabled=False,
                source_config_id=fingerprint(config), start=str(returns.index[0].date()),end=str(returns.index[-1].date()),
                sessions=len(returns),strategic_weights=weights,sleeve_weights=sleeves,
                overlap_of_sleeves=sorted({symbol for symbol in weights if
                    sum(symbol in sleeve for sleeve in config["sleeves"].values())>1}),
                lookup_status="ISSUER_AND_FACTOR_LOOKTHROUGH_NOT_SUPPLIED",
                cash_gap_count=len(returns)-len(accrued),cash_observations=observations,
                inflation_endpoints=endpoints,comparisons=results,
                method="Common observed adjusted closes; scheduled 21-session fills; self-financing costs; no forecast overlay.",
                limitations=["Retrospective fixed weights and hypothetical cost rates. No independent holdout.",
                             "The satellite is a fixed research sleeve. Tactical signals and investor-specific targets are unavailable.",
                             "Fund exposures and issuer concentrations require dated holdings evidence."])
