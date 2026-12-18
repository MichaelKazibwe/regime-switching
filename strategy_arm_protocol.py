"""Frozen, review-only strategy arms and fail-closed evidence scoring."""

from datetime import datetime
import math
from pathlib import Path

from global_market_calendar import schedule
from strategy_integrity import file_hash, fingerprint, strict_json
from strategy_promotion import COSTS_BPS, RULES
from strategy_receipts import atomic_json

ARMS = {
    "economic_balance": dict(primary="economic_no_forecast", secondary="economic_static_mix",
        research_role="Zero-forecast policy control with forecast in shadow",
        gate="Dated cash, common fills, prior-close model volatility and reviewed factor parity required."),
    "defensive_growth": dict(primary="defensive_without_trend", secondary="defensive_flat_equity",
        research_role="Guarded equity exit and re-entry challenger",
        gate="Paired net exit effect with completed episodes, days underweight and both sides of trading costs."),
    "inflation_resilience": dict(primary="economic_balance", secondary=None,
        research_role="Purchasing-power hedge",
        gate="Worst real advantage across both shocks after transition costs, with reviewed rates, FX and hedge inputs."),
    "tail_aware_ensemble": dict(primary="tail_simple_volatility", secondary="tail_without_feedback",
        research_role="Tail-control overlay only",
        gate="Matched cash, model volatility and factors. Require lower tail loss and cap turnover."),
}

ARM_SOURCES = (
    "strategy_arm_protocol.py","strategy_challenges.py","strategy_promotion.py","fourregimestrategies.py",
    "fourstrategysimulation.py","compare_portfolio_models.py","live_strategy_training.py",
    "global_market_calendar.py","portfolio_benchmarks.py","portfolio_exposures.py",
    "research/four_macro_strategies.json",
)


def design_receipt(protocol_path, output, *, now):
    """Lock each planned arm before the first session; never backdate or replace."""
    frozen = strict_json(protocol_path)
    if frozen["protocol_id"] != fingerprint({k:v for k,v in frozen.items() if k != "protocol_id"}):
        raise ValueError("Frozen experiment identity mismatch")
    if now.tzinfo is None or frozen["execution_enabled"] is not False:
        raise ValueError("Time zone and research-only protocol required")
    if frozen["rules"] != RULES or tuple(frozen["costs_bps"]) != COSTS_BPS:
        raise ValueError("Protocol rules changed")
    opens = []
    previous_end = ""
    for window in frozen["windows"]:
        first,last = window["first_close"],window["last_close"]
        sessions = schedule("XNYS",first,last)
        if (len(sessions) != 63 or first <= previous_end or str(sessions.index[0].date()) != first
                or str(sessions.index[-1].date()) != last):
            raise ValueError("Exactly 63 scheduled non-overlapping sessions required")
        opens.append(sessions.market_open.iloc[0].to_pydatetime())
        previous_end = last
    if len(opens) < max(rule["minimum_windows"] for rule in RULES.values()) or now >= opens[0]:
        raise ValueError("Register the full design before the first planned session opens")
    body = dict(protocol_id=frozen["protocol_id"],registration_time=now.isoformat(),
                windows=frozen["windows"], arms=ARMS, rules=RULES, costs_bps=COSTS_BPS,
                sources={name:file_hash(Path(__file__).parent/name) for name in ARM_SOURCES},
                completed_windows=0, status="DESIGN_REGISTERED_PENDING_INDEPENDENT_APPROVAL",
                promotion_enabled=False,execution_enabled=False)
    if "dependence_blocks" in frozen:
        blocks = frozen["dependence_blocks"]
        if (not isinstance(blocks,dict)
                or set(blocks) != {window["first_close"] for window in frozen["windows"]}
                or any(not isinstance(block,str) or not block.strip() for block in blocks.values())):
            raise ValueError("One predeclared dependence block required per window")
        body["dependence_blocks"] = blocks
    record = {**body,"design_id":fingerprint(body)}
    atomic_json(output,record,exclusive=True)
    return record


def reviewed_inflation_shock(weights, shock, evidence, assessment):
    """Use reviewed constituent sensitivities and one-year net hedge carry."""
    coefficients = dict(nominal_duration_years=-shock["nominal_yield"],
                        real_duration_years=-shock["real_yield"],
                        spread_duration_years=-shock["credit_spread"],equity_beta=shock["equity"],
                        gold_beta=shock["gold"],commodity_beta=shock["commodities"],
                        non_usd_unhedged=shock["foreign_fx"],annual_hedge_carry=-1.)
    contributions = dict.fromkeys(coefficients,0.)
    missing = []
    for symbol,weight in weights.items():
        if weight <= 0 or symbol == "USD_CASH":
            continue
        if symbol in assessment["unknown_symbols"]:
            missing.append(symbol)
            continue
        for row in evidence["records"][symbol]["constituents"]:
            if row["weight"] == 0:
                continue
            for key,shock_value in coefficients.items():
                exposure = row.get(key)
                if (type(exposure) not in (int,float) or not math.isfinite(exposure)
                        or abs(exposure)>100 or (key=="non_usd_unhedged" and not 0<=exposure<=1)
                        or (key=="annual_hedge_carry" and abs(exposure)>1)):
                    missing.append(f"{symbol}:{key}")
                    continue
                contributions[key] += weight*row["weight"]*exposure*shock_value
    return dict(status="REVIEWED_INPUT_STRESS" if not missing else "INCOMPLETE_REVIEWED_INPUTS",
                return_estimate=sum(contributions.values()) if not missing else None,
                contributions=contributions,unsupported_assets=sorted(set(missing)))


def qualified_cost_pair(strategy, rows):
    """Compute one window's conservative hurdle result after evidence qualifications."""
    if set(rows) != {str(cost) for cost in COSTS_BPS}:
        raise ValueError("Both prescribed cost cases required")
    rule = RULES[strategy]
    cases = []
    for cost in COSTS_BPS:
        row = rows[str(cost)]
        metric,turnover = row["metric"],row["risky_turnover"]
        if (not all(row.get(key) is True for key in ("sealed","inputs_verified","pair_matched","complete"))
                or any(type(v) not in (float,int) or not math.isfinite(v) for v in (metric,turnover))
                or turnover < 0):
            return dict(status="UNQUALIFIED",meets=False)
        cases.append(metric >= rule["hurdle"] and turnover <= rule["max_turnover"])
    return dict(status="QUALIFIED_WINDOW",meets=all(cases))


def evaluate_windows(design, receipts, *, now):
    """Review locked outcomes once, with a conservative paired sign test."""
    if (now.tzinfo is None or design["design_id"] != fingerprint(
            {k:v for k,v in design.items() if k != "design_id"})
            or design["execution_enabled"] is not False or design["rules"] != RULES):
        raise ValueError("Current frozen research design required")
    registered = datetime.fromisoformat(design["registration_time"])
    locked_windows = {window["first_close"]:window["last_close"] for window in design["windows"]}
    results = {strategy:[] for strategy in RULES}
    seen = set()
    for receipt in receipts:
        key = receipt["strategy"],receipt["first_close"]
        last = locked_windows.get(key[1])
        sealed = datetime.fromisoformat(receipt["sealed_at"])
        outcome_id = receipt.get("outcome_id")
        if (key in seen or key[0] not in RULES or receipt["design_id"] != design["design_id"]
                or not last or last != receipt["last_close"] or sealed.tzinfo is None
                or not registered < sealed <= now
                or outcome_id != fingerprint({k:v for k,v in receipt.items() if k!="outcome_id"})):
            raise ValueError("Duplicate or incompatible sealed strategy outcome")
        close = schedule("XNYS",last,last).market_close.iloc[0].to_pydatetime()
        if sealed <= close:
            raise ValueError("Outcome window has not completed")
        seen.add(key)
        if receipt.get("eligibility_review") != "INDEPENDENT_APPROVAL_RECORDED":
            continue
        result = qualified_cost_pair(key[0],receipt["cost_cases"])
        if result["status"]=="QUALIFIED_WINDOW":
            results[key[0]].append((result["meets"],receipt.get("episode_id")))
    output = {}
    for strategy, entries in results.items():
        total = len(entries)
        successes = sum(passed for passed,_ in entries)
        episodes = [episode for _,episode in entries]
        distinct = all(isinstance(e,str) and e.strip() for e in episodes) and len(set(episodes))==total
        sufficient = total >= RULES[strategy]["minimum_windows"] and distinct
        pvalue = sum(math.comb(total,k) for k in range(successes,total+1)) / 2**total if sufficient else None
        output[strategy] = dict(qualified_windows=total,paired_hurdle_wins=successes,
            paired_sign_pvalue=pvalue,
            status="READY_FOR_INDEPENDENT_REVIEW" if pvalue is not None and pvalue<=.05/len(RULES)
            else "INSUFFICIENT_QUALIFIED_EVIDENCE" if not sufficient else "PAIRED_HURDLE_NOT_ESTABLISHED")
    return dict(design_id=design["design_id"],strategies=output,promotion_enabled=False,execution_enabled=False)


def strategy_status(evidence=None):
    if evidence is not None:
        return dashboard_review(evidence)
    return {key:dict(role=arm["research_role"],primary_control=arm["primary"],secondary_control=arm["secondary"],
                     status="AWAITING_SOURCE_MATCHED_CHALLENGE",rule=arm["gate"],details=[])
            for key,arm in ARMS.items()}


def load_dashboard_review(evidence, session, capture, training):
    if (evidence["market_session"] != session or evidence["capture_sha256"] != file_hash(capture)
            or evidence["training_sha256"] != file_hash(training)
            or evidence["protocol_sha256"] != file_hash(Path(__file__).with_name("strategy_challenges.py"))
            or evidence.get("promotion_rules_sha256") != file_hash(Path(__file__).with_name("strategy_promotion.py"))):
        raise ValueError("Strategy challenge receipt belongs to a different source or market session")
    return strategy_status(evidence)


def dashboard_review(evidence):
    """Label retrospective diagnostics separately from the forward evidence gate."""
    if (evidence["execution_enabled"] is not False or evidence["promotion_enabled"] is not False
            or evidence["status"] != "RETROSPECTIVE_RESEARCH_ONLY"):
        raise ValueError("Private retrospective strategy challenge receipt required")
    cases = evidence["strategy_mandate_review"]
    def pct(number):
        return "Unavailable" if number is None else f"{number:.3%}"
    def rows(cost):
        return cases[str(cost)]
    out = {}
    for key, arm in ARMS.items():
        out[key] = dict(role=arm["research_role"],primary_control=arm["primary"],secondary_control=arm["secondary"],
                        status="SHADOW_RESEARCH",rule=arm["gate"],details=[])
    for cost in COSTS_BPS:
        case = rows(cost)
        econ = case["economic_balance"]
        out["economic_balance"]["details"].append(
            f"{cost} bps · dated-cash paired return difference {pct(econ.get('net_return_advantage'))}. "
            "Historical risk match uses model volatility; holdings-level factor parity remains unverified.")
        def event_line(name):
            events = case["defensive_growth"][name]
            complete = [event for event in events if event["net_exit_benefit"] is not None]
            days = sum(event.get("sessions_underweight") or 0 for event in complete)
            benefit = sum(event["net_exit_benefit"] for event in complete) if complete else None
            return f"{len(complete)} complete · net equity-proxy benefit {pct(benefit)} · {days} measured sessions"
        out["defensive_growth"]["details"].append(
            f"{cost} bps · incumbent {event_line('defensive_growth')} · no-trend {event_line('defensive_without_trend')}.")
        shocks = case["inflation_resilience"]
        for label in ("demand_inflation","real_rate_tightening"):
            shock = shocks[label]
            basis = "Reviewed constituent inputs." if shock.get("reviewed_inputs_complete") else "Illustrative exposure assumptions."
            out["inflation_resilience"]["details"].append(
                f"{cost} bps · {label.replace('_',' ')} · real return {pct(shock['candidate_real'])} · "
                f"net real advantage {pct(shock['real_advantage'])}. Hypothetical shock and modeled costs. {basis}")
        tail = case["tail_aware_ensemble"]
        match = tail.get("cash_matched_diagnostic",{})
        out["tail_aware_ensemble"]["details"].append(
            f"{cost} bps · diagnostic relative tail-loss change {pct(tail['relative_es95_reduction'])} · "
            f"{match.get('risk_matched_dates',0)} of {match.get('risky_dates',0)} common risky fills match volatility · "
            f"risky turnover {tail['turnover']:.2f}× over the replay.")
    return out


if __name__ == "__main__":
    import argparse
    from datetime import timezone
    parser = argparse.ArgumentParser(description=__doc__)
    import json
    parser.add_argument("--protocol",type=Path,required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--register",type=Path)
    mode.add_argument("--evaluate",type=Path,nargs="*")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    if args.register:
        print(design_receipt(args.protocol,args.register,now=now)["design_id"])
    else:
        print(json.dumps(evaluate_windows(strict_json(args.protocol),[strict_json(p) for p in args.evaluate],now=now),indent=2))


SCORECARD_WEIGHTS = dict(objective=20,oos_performance=20,tail_resilience=15,economic_rationale=10,
                         robustness=10,diversification=10,cost_liquidity=5,governance=5,transparency=5)
HARD_GATES = ("mandate_funding","independent_oos","risk_compliance","committee_authorization")


def governance_scorecard(ratings=None, evidence=None):
    """Score only supplied ratings and keep hard gates independent of the score."""
    from clientmandate import finite
    ratings={} if ratings is None else ratings
    evidence={} if evidence is None else evidence
    if ratings.keys()-SCORECARD_WEIGHTS.keys() or evidence.keys()-set(HARD_GATES):
        raise ValueError("Unknown scorecard measure or gate")
    checked = {k:finite(value,k,0.,10.) for k,value in ratings.items()}
    score = sum(SCORECARD_WEIGHTS[k]*v/10 for k,v in checked.items()) if len(checked)==len(SCORECARD_WEIGHTS) else None
    statuses={}
    for key in HARD_GATES:
        row=evidence.get(key,{})
        if row.get("status")=="FAIL":
            statuses[key]="FAIL"
        elif (row.get("status")=="PASS" and isinstance(row.get("reviewer"),str) and row["reviewer"].strip()
              and isinstance(row.get("evidence_id"),str) and row["evidence_id"].strip()
              and row.get("independent") is True):
            statuses[key]="SUPPLIED_PASS_PENDING_AUTHORITY_VERIFICATION"
        else:
            statuses[key]="UNKNOWN"
    # This committee worksheet does not authenticate any external authority.
    band="UNRATED" if score is None else "RESEARCH" if score<60 else "FURTHER_VALIDATION" if score<85 else "FORMAL_REVIEW_SCORE_BAND"
    return dict(score=score,rating_basis="SUPPLIED_RESEARCH_RATINGS",band=band,gates=statuses,
                status="NO_PROMOTION_AUTHORITY",execution_enabled=False,promotion_enabled=False)


def validation_partition(sessions, validation_start, holdout_start, *, label_sessions, embargo_sessions):
    """Freeze three chronological slices without labels reaching the next partition."""
    from datetime import date
    from bisect import bisect_left
    parsed=[date.fromisoformat(day) for day in sessions]
    if (parsed!=sorted(set(parsed)) or type(label_sessions) is not int or label_sessions<1
            or type(embargo_sessions) is not int or embargo_sessions<0):
        raise ValueError("Unique increasing sessions, positive label span and nonnegative embargo required")
    boundaries=[date.fromisoformat(value) for value in (validation_start,holdout_start)]
    if not all(boundary in parsed for boundary in boundaries):
        raise ValueError("Partition boundaries must be observed sessions")
    v,h=(bisect_left(parsed,boundary) for boundary in boundaries)
    gap=label_sessions+embargo_sessions
    if not (v>gap and h-v>gap and len(parsed)-h>label_sessions):
        raise ValueError("Insufficient independent space for purged chronological partitions")
    receipt=dict(method="PURGED_CHRONOLOGICAL_V1",label_sessions=label_sessions,embargo_sessions=embargo_sessions,
                 train=list(sessions[:v-gap]),validation=list(sessions[v:h-gap]),
                 holdout=list(sessions[h:len(parsed)-label_sessions]),outcome_data_cutoff=sessions[-1],
                 execution_enabled=False,promotion_enabled=False)
    return {**receipt,"partition_id":fingerprint(receipt)}
