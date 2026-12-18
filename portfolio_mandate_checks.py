"""Illustrative, non-executable checks for the four weekly portfolio mandates."""

from datetime import date, timedelta
import math

import numpy as np

from global_market_calendar import schedule


def funding_ladder(session, opening_cash, obligations, net_yield, *, settlement_sessions=1):
    """Plan at issue, with zero interest on residual cash and no risky-asset sales."""
    origin = date.fromisoformat(session)
    if not math.isfinite(opening_cash) or opening_cash < 0 or not 0 <= net_yield <= .25:
        raise ValueError("Invalid USD cash or illustrative net bill yield")
    if any(type(week) is not int or week < 1 or not math.isfinite(amount) or amount < 0
           for week, amount in obligations):
        raise ValueError("Positive weekly maturities and finite obligations required")
    if type(settlement_sessions) is not int or not 1 <= settlement_sessions <= 5:
        raise ValueError("Settlement buffer must be one to five sessions")
    if not obligations:
        return []
    last_due = origin + timedelta(weeks=max(week for week, _ in obligations))
    market_dates = [row.date() for row in schedule("XNYS", origin, last_due).index]
    cash_remaining = bill_budget = opening_cash
    rows = []
    for week, amount in sorted(obligations):
        due = origin + timedelta(weeks=week)
        available_dates = [day for day in market_dates if day < due]
        if len(available_dates) < settlement_sessions:
            raise ValueError("Settlement buffer cannot be met")
        maturity = available_dates[-settlement_sessions]
        discount = (1 + net_yield) ** ((maturity-origin).days / 365)
        bill_cost = amount / discount
        cash_payment = min(amount, cash_remaining)
        cash_remaining -= cash_payment
        bill_investment = min(bill_cost, bill_budget)
        bill_budget -= bill_investment
        rows.append(dict(due=due.isoformat(), maturity=maturity.isoformat(),
                         obligation=amount, full_bill_cost=bill_cost, cash_shortfall=amount-cash_payment,
                         bill_shortfall=max(0., amount-bill_investment*discount)))
    return rows


def funding_constraint(opening_cash, reserve, ladder, gap_key):
    """Minimum starting cash that funds every dated obligation plus the reserve."""
    if not math.isfinite(opening_cash) or not math.isfinite(reserve) or min(opening_cash,reserve) < 0:
        raise ValueError("Finite nonnegative cash and reserve required")
    bill = gap_key == "bill_shortfall"
    if not bill and gap_key != "cash_shortfall":
        raise ValueError("Unknown funding method")
    cumulative = reserve
    first = None
    for row in ladder:
        cumulative += row["full_bill_cost"] if bill else row["obligation"]
        if first is None and cumulative-opening_cash > 1e-8:
            first = row["due"]
    return dict(minimum_opening_cash=cumulative,additional_opening_cash=max(0.,cumulative-opening_cash),
                first_unfunded_payment=first,reserve=reserve)


def validate_mandate_inputs(inputs, session):
    origin = date.fromisoformat(session)
    if inputs is None:
        inputs = {}
    if not isinstance(inputs,dict) or set(inputs)-{"medium","long","aggregate"}:
        raise ValueError("Unexpected portfolio mandate input")
    raw = inputs.get("medium", {})
    if not isinstance(raw,dict) or set(raw)-{"capital","payment","payment_date","drawdown_limit","matched_maturity"}:
        raise ValueError("Unexpected medium mandate input")
    if raw and not {"capital","payment","payment_date"} <= set(raw):
        raise ValueError("Capital, payment and payment date must be supplied together")
    deadline = date.fromisoformat(raw.get("payment_date",(origin+timedelta(weeks=52)).isoformat()))
    medium = dict(capital=raw.get("capital",100000.),payment=raw.get("payment",103000.),
                  payment_date=deadline.isoformat(),weeks=(deadline-origin).days//7,
                  drawdown_limit=raw.get("drawdown_limit",.10),basis="Entered research mandate." if raw else "Illustrative mandate.")
    for key in ("capital","payment","drawdown_limit"):
        value = medium[key]
        if type(value) not in (int,float) or not math.isfinite(value) or value <= 0:
            raise ValueError("Finite positive medium mandate inputs required")
    if not 1 <= medium["weeks"] <= 156 or medium["drawdown_limit"] > 1:
        raise ValueError("Payment horizon must cover 1 to 156 complete weeks and the drawdown limit at most 100%")
    quote = raw.get("matched_maturity")
    if quote is not None:
        if not isinstance(quote,dict) or set(quote)!={"settled_by","net_proceeds","all_in_cost"}:
            raise ValueError("A maturity quote requires settlement date, net proceeds and all-in cost")
        settlement = date.fromisoformat(quote["settled_by"])
        amounts = (quote["net_proceeds"],quote["all_in_cost"])
        if not origin <= settlement < deadline or any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in amounts):
            raise ValueError("Positive maturity quote with settlement before payment required")
        medium["matched_maturity"] = dict(quote,
            additional_opening_capital=max(0.,quote["all_in_cost"]-medium["capital"]),
            payment_gap=max(0.,medium["payment"]-quote["net_proceeds"]),
            covered=quote["all_in_cost"]<=medium["capital"] and quote["net_proceeds"]>=medium["payment"])
    long_limits = inputs.get("long",{})
    if not isinstance(long_limits,dict) or set(long_limits)-set(FACTOR_SHOCKS) or any(
        type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in long_limits.values()
    ):
        raise ValueError("Invalid reviewed factor limits")
    raw = inputs.get("aggregate", {})
    if not isinstance(raw,dict) or set(raw)-{"fixed_sleeve_mix","rebalance_band","factor_tolerances"}:
        raise ValueError("Unexpected aggregate mandate input")
    mix = raw.get("fixed_sleeve_mix")
    if mix is not None and (not isinstance(mix,list) or len(mix)!=3
            or any(type(w) not in (int,float) or not math.isfinite(w) or w<0 for w in mix)
            or not math.isclose(sum(mix),1.,rel_tol=0.,abs_tol=1e-10)):
        raise ValueError("Fixed sleeve mix must give normalized short, medium and long weights")
    band = raw.get("rebalance_band",.01)
    if type(band) not in (int,float) or not math.isfinite(band) or not 0 <= band <= 1:
        raise ValueError("Rebalance band must be in [0,1]")
    tolerances = raw.get("factor_tolerances")
    if tolerances is not None and (not isinstance(tolerances,dict) or set(tolerances)!=set(FACTOR_SHOCKS)
            or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in tolerances.values())):
        raise ValueError("Explicit nonnegative tolerances for every aggregate factor required")
    return dict(medium=medium,long=long_limits,aggregate=dict(fixed_sleeve_mix=mix,rebalance_band=band,
                                                             factor_tolerances=tolerances))


FACTOR_SHOCKS = dict(equity_beta=-.25, real_duration_years=-.015,
                     nominal_duration_years=-.01, spread_duration_years=-.02, non_usd_unhedged=-.10)


def sourced_joint_shock(weights, evidence, exposures, limits=None):
    """First-order joint sensitivity requiring complete reviewed factor coverage."""
    shocks = FACTOR_SHOCKS
    contributions = dict.fromkeys(shocks,0.)
    observed = dict.fromkeys(shocks,0.)
    risky = sum(w for s,w in weights.items() if s!="USD_CASH")
    for symbol, weight in weights.items():
        if not weight or symbol=="USD_CASH" or symbol in exposures["unknown_symbols"]:
            continue
        for row in evidence["records"][symbol]["constituents"]:
            capital = weight*row["weight"]
            for name,shock in shocks.items():
                value = row.get(name)
                if (type(value) in (float,int) and math.isfinite(value) and
                        (0<=value<=1 if name=="non_usd_unhedged" else abs(value)<=100)):
                    observed[name] += capital
                    contributions[name] += capital*value*shock
    complete = all(math.isclose(c,risky,rel_tol=0.,abs_tol=1e-8) for c in observed.values())
    if not complete:
        return dict(status="UNAVAILABLE_INCOMPLETE_FACTOR_COVERAGE",covered_portfolio_weight=observed)
    factors = {name:contributions[name]/shock for name,shock in shocks.items()}
    breached = [{"factor":name,"exposure":factors[name],"limit":limit}
                for name,limit in (limits or {}).items() if abs(factors[name])>limit+1e-10]
    return dict(status="REVIEWED_INPUT_STRESS",covered_portfolio_weight=observed,
                contributions=contributions,combined_return=sum(contributions.values()),factors=factors,
                applied_limits=limits or {},breaches=breached)


def policy_relative_recovery(candidate, policy):
    candidate, policy = np.asarray(candidate,float), np.asarray(policy,float)
    if (candidate.ndim != 1 or candidate.shape != policy.shape or not len(candidate)
            or not np.isfinite(candidate).all() or not np.isfinite(policy).all()
            or np.any(candidate<=-1) or np.any(policy<=-1)):
        raise ValueError("Aligned solvable policy and candidate paths required")
    relative = np.cumprod((1+candidate)/(1+policy))
    current = longest = 0
    for value in relative:
        current = current+1 if value < 1-1e-12 else 0
        longest = max(current,longest)
    return dict(ending_relative_return=float(relative[-1]-1),
                current_weeks_below_policy=current,longest_weeks_below_policy=longest)


def funding_options(initial, liability, five_percent_returns, *, deadline_weeks=52):
    """Capital and liability alternatives at the same stated conditional coverage."""
    factors = {weeks:1+value for weeks,value in sorted(five_percent_returns.items())}
    if not math.isfinite(initial) or not math.isfinite(liability) or min(initial,liability) <= 0 or deadline_weeks not in factors or any(
        not math.isfinite(factor) or factor <= 0 for factor in factors.values()
    ):
        raise ValueError("Positive funding inputs and terminal wealth factors required")
    supported = initial*factors[deadline_weeks]
    return dict(initial=initial,liability=liability,deadline_weeks=deadline_weeks,
                extra_capital=max(0., liability/factors[deadline_weeks]-initial),
                lower_liability=max(0.,liability-supported),supported_liability=supported,
                earliest_tested_weeks=next((weeks for weeks,factor in factors.items()
                                            if initial*factor >= liability),None))


def aggregate_hurdle(candidate, reference, hurdle):
    """Paired median net advantage and the fraction of paths beating a proposed hurdle."""
    if candidate.shape != reference.shape or candidate.ndim != 1 or not len(candidate):
        raise ValueError("Aligned path outcomes required")
    edge = candidate-reference
    if not np.isfinite(edge).all() or not math.isfinite(hurdle) or hurdle < 0:
        raise ValueError("Finite paired paths and nonnegative hurdle required")
    median = float(np.median(edge))
    return dict(median_edge=median, fraction_meeting=float(np.mean(edge >= hurdle)), meets=median >= hurdle)


def purchasing_power(nominal_return, opening_cpi, closing_cpi):
    if min(opening_cpi,closing_cpi) <= 0 or not all(map(math.isfinite,(nominal_return,opening_cpi,closing_cpi))):
        raise ValueError("Positive finite CPI levels and a finite return required")
    return (1+nominal_return)/(closing_cpi/opening_cpi)-1


def recovery_weeks(weekly_returns):
    """Count complete weekly closes below the prior peak, tracking open spells."""
    wealth = 1.
    high = 1.
    underwater = longest = 0
    for change in weekly_returns:
        wealth *= 1 + change
        if wealth >= high * (1-1e-12):
            high = max(high, wealth)
            underwater = 0
        else:
            underwater += 1
            longest = max(longest, underwater)
    return dict(longest_underwater_weeks=longest, current_underwater_weeks=underwater)


JOINT_SHOCK = dict(equity=-.25, government=-.15, credit=-.18,
                   real_assets=-.15, alternative=-.08, cash=0.)
FOREIGN_MANDATES = {"Developed ex-US", "Emerging markets", "Japan", "International government"}


def joint_shock(allocations):
    """Declared bucket shock plus an FX sensitivity on explicitly labelled mandates."""
    bucket = sum(row["weight"]*JOINT_SHOCK[row["bucket"]] for row in allocations)
    exposed = [row for row in allocations if row["region"] in FOREIGN_MANDATES]
    fx = sum(row["weight"]*(1+JOINT_SHOCK[row["bucket"]])*(-.10) for row in exposed)
    return dict(bucket_return=bucket, incremental_fx=fx, combined_return=bucket+fx,
                fx_covered_weight=sum(row["weight"] for row in exposed))


def cash_matched_reference(weights, reference, covariance):
    """Scale a fixed risky mix to the candidate cash weight and test model-risk parity."""
    invested = weights.sum()
    risk = float(np.sqrt(max(0., weights @ covariance @ weights)))
    if reference.sum() <= 0 and invested > 0:
        return None, dict(cash_matched=False, volatility_matched=False)
    reference = reference * (invested / reference.sum()) if reference.sum() else reference
    reference_risk = float(np.sqrt(max(0., reference @ covariance @ reference)))
    return reference, dict(cash_matched=bool(np.isclose(reference.sum(), invested, atol=1e-9)),
                           volatility_matched=bool(abs(reference_risk-risk) <= .10*risk+1e-9),
                           candidate_volatility=risk, reference_volatility=reference_risk)


def review_lines(horizon, review):
    """Plain-language evidence shared by the browser and the tagged PDF."""
    lines = [review["method"]]
    if horizon == "short":
        for row in review["ladder"]:
            lines.append(
                f"Due {row['due']} · obligation USD {row['obligation']:,.0f} · "
                f"assumed bill maturity {row['maturity']} · cash gap USD {row['cash_shortfall']:,.2f} · "
                f"bill ladder gap USD {row['bill_shortfall']:,.2f}"
            )
        for name, result in review.get("funding_gate",{}).items():
            lines.append(f"{name.title()} funding gate · minimum opening cash USD {result['minimum_opening_cash']:,.2f} · "
                         f"additional opening cash USD {result['additional_opening_cash']:,.2f} · "
                         f"first unfunded payment {result['first_unfunded_payment'] or 'none'}.")
        if "maximum_illustrative_risky_weight" in review:
            lines.append(f"Illustrated ladder status: {review['illustrated_funding_status'].lower().replace('_',' ')} · "
                         f"maximum capital available for risky holdings after prefunding: "
                         f"{review['maximum_illustrative_risky_weight']:.2%}.")
    elif horizon == "medium":
        capital = review.get("funding_inputs",{}).get("capital",100000.)
        for case in review["cases"]:
            delay = "one-week delayed entry" if case["entry_delay_weeks"] else "immediate entry"
            lines.append(f"{case['fee_bps']} bps · {delay}.")
            for label,key in (("Candidate","candidate"),("Risk-scaled 60/40","reference"),("Treasury-bill fund proxy","treasury_proxy")):
                row = case.get(key)
                if row is None:
                    lines.append(f"{label} · unavailable.")
                    continue
                gap = row.get("average_when_short")
                gap_text = f"USD {gap*capital:,.2f}" if gap is not None else "none observed"
                lines.append(f"{label} · shortfall {row['frequency']:.2%} · average gap when short {gap_text} · "
                             f"drawdown above {row.get('drawdown_limit',.10):.1%} on {row.get('drawdown_limit_breach',0.):.2%} of paths.")
        sizing = review.get("goal_sizing")
        if sizing and sizing["selected"] is not None:
            selection = sizing["selected"]
            lines.append(f"Goal-sizing diagnostic · retain {selection['risk_scale']:.0%} of candidate risky holdings · "
                         f"average shortfall USD {selection['average']*capital:,.2f} · "
                         f"95th-percentile drawdown {selection['p95_drawdown']:.2%}.")
        elif sizing:
            lines.append("No tested sizing met the modeled drawdown limit.")
        quote = review.get("funding_inputs",{}).get("matched_maturity")
        if quote:
            lines.append(f"Entered maturity quote settled by {quote['settled_by']} · extra opening capital "
                         f"USD {quote['additional_opening_capital']:,.2f} · payment gap USD {quote['payment_gap']:,.2f}.")
        else:
            lines.append("Matched maturity coverage unavailable without a net quote and settlement date.")
        options = review.get("funding_options")
        if options:
            horizon_text = (f"Week {options['earliest_tested_weeks']} supported the full payment."
                            if options["earliest_tested_weeks"] else "No tested horizon supported the full payment.")
            lines.append("Conditional fifth-percentile wealth, 40 bps costs and a one-week entry delay · "
                         f"week {options.get('deadline_weeks',52)} requires USD {options['extra_capital']:,.2f} more capital "
                         f"or a USD {options['lower_liability']:,.2f} smaller payment. {horizon_text}")
    elif horizon == "long":
        shock, recovery = review["joint"], review["recovery"]
        lines.append(f"Joint loss {shock['combined_return']:.2%} · bucket shock {shock['bucket_return']:.2%} · "
                     f"incremental FX sensitivity {shock['incremental_fx']:.2%} on {shock['fx_covered_weight']:.2%} of capital.")
        lines.append(f"Historical weekly replay · longest time below peak {recovery['longest_underwater_weeks']} weeks · "
                     f"current spell {recovery['current_underwater_weeks']} weeks.")
        sourced = review.get("sourced_joint_stress")
        if sourced and sourced["status"]=="REVIEWED_INPUT_STRESS":
            lines.append(f"Joint first-order stress using reviewed constituents · {sourced['combined_return']:+.2%}.")
            lines.extend(f"{factor.replace('_',' ').capitalize()} contribution {effect:+.2%}."
                         for factor,effect in sourced["contributions"].items())
            lines.extend(f"{row['factor'].replace('_',' ').capitalize()} exposure {row['exposure']:.3f} "
                         f"exceeds absolute limit {row['limit']:.3f}." for row in sourced["breaches"])
        else:
            lines.append("Sourced factor attribution unavailable without complete reviewed equity, rates, credit and unhedged FX coverage.")
        concentration = review.get("lookthrough_concentration")
        if concentration is not None:
            lines.append(f"Reviewed look-through: {concentration['status'].lower().replace('_',' ')} · "
                         f"risky coverage {concentration['covered_risky_fraction']:.2%}.")
            lines.extend(f"{row['dimension'].title()} {row['exposure']} at {row['weight']:.2%} exceeds {row['limit']:.2%}."
                         for row in concentration["breaches"])
        relative = review.get("policy_relative_recovery")
        if relative is not None:
            lines.append(f"Candidate wealth versus policy wealth · ending difference {relative['ending_relative_return']:+.2%} · "
                         f"longest below policy {relative['longest_weeks_below_policy']} weeks · "
                         f"current spell {relative['current_weeks_below_policy']} weeks.")
        real = review.get("purchasing_power")
        if real and real["status"] == "HISTORICAL_CPI_COMPARISON":
            lines.append("Dated-cash replay using the CPI observation three calendar months before each endpoint · real return "
                         f"{real['candidate_real_return']:.2%} vs {real['policy_real_return']:.2%} for policy · "
                         f"longest underwater spell {real['candidate_underwater_weeks']} vs "
                         f"{real['policy_underwater_weeks']} weeks.")
        elif real:
            lines.append(real["reason"])
    else:
        match = review["risk_match"]
        if "candidate_volatility" in match:
            lines.append(f"Annual model volatility · candidate {match['candidate_volatility']:.2%} · "
                         f"reference {match['reference_volatility']:.2%}.")
        if not review["cases"]:
            lines.append("The cash and volatility match was not established. Paired outcomes withheld.")
        for case in review["cases"]:
            candidate, reference = case["candidate"], case["reference"]
            lines.append(f"{case['fee_bps']} bps · median one-year return {candidate['median_return']:.2%} vs "
                         f"{reference['median_return']:.2%} · median risky turnover per starting dollar "
                         f"{candidate['funding_shortfall']['median_turnover']:.2f} vs "
                         f"{reference['funding_shortfall']['median_turnover']:.2f}.")
            if "drawdown_delta" in case:
                lines.append(f"{case['fee_bps']} bps · candidate minus policy 95th-percentile drawdown severity "
                             f"{case['drawdown_delta']:+.2%}.")
            if case.get("equal_reference"):
                lines.append(f"Secondary equal-sleeve reference · median net return {case['equal_reference']['median_return']:.2%}.")
            if "hurdle" in case:
                score = case["hurdle"]
                lines.append(f"{case['fee_bps']} bps · median paired net advantage {score['median_edge']:+.4%} · "
                             f"share of sampled paths clearing the proposed hurdle {score['fraction_meeting']:.2%}.")
        lines.append("Sourced factor match · "+review.get("factor_match","UNVERIFIED").lower().replace("_"," ")+".")
        if "clears_hurdle" in review:
            lines.append(f"Aggregate research hurdle {'cleared' if review['clears_hurdle'] else 'not cleared'} at both costs. "
                         "Verified factor matching and an approved hurdle are required before changing sleeves.")
    return lines


def _select_quotes(payments, quotes):
    """Minimize prefunding using whole, already qualified quotes."""
    from decimal import Decimal
    from scipy.optimize import Bounds, LinearConstraint, milp

    cumulative=Decimal(0)
    # Solve in units of total scheduled obligations to avoid currency-dependent
    # feasibility tolerances. The extra variable is opening cash net of reserve.
    base=sum(payments.values(),Decimal(0))
    limits=[0.]
    matrix=[[float(-cost/base) for _,_,cost,_ in quotes]+[1.]]
    for due,amount in sorted(payments.items()):
        cumulative+=amount
        limits.append(float(cumulative/base))
        matrix.append([float(((proceeds if clear<=due else 0)-cost)/base)
                       for _,clear,cost,proceeds in quotes]+[1.])
    count=len(quotes)
    exact=np.array(matrix)
    constraint=LinearConstraint(exact,np.array(limits),np.inf)
    binary=np.r_[np.ones(count),0.]
    bounds=Bounds(np.zeros(count+1),np.r_[np.ones(count),np.inf])
    primary=milp(np.r_[np.zeros(count),1.],integrality=binary,bounds=bounds,
                 constraints=constraint,options={"mip_rel_gap":0.,"time_limit":5.})
    if not primary.success or not np.isfinite(primary.x).all():
        return None
    secondary=milp(np.r_[[float(cost/base) for _,_,cost,_ in quotes],0.],
                   integrality=binary,bounds=Bounds(bounds.lb,np.r_[np.ones(count),primary.x[-1]+1e-10]),
                   constraints=constraint,options={"mip_rel_gap":0.,"time_limit":5.})
    solution=secondary.x if secondary.success else primary.x
    chosen=solution[:-1]>.5
    solver_slack=exact@np.r_[chosen,solution[-1]]-limits
    if (np.max(np.abs(chosen-solution[:-1]))>1e-7 or np.min(solver_slack)<-1e-8):
        return None
    return [quote for quote,keep in zip(quotes,chosen,strict=True) if keep]



def priced_funding_ledger(*, as_of, cash_accounts, obligations, quotes=(), settlement_buffer_days=0, optimize_quotes=False):
    """Ring-fence reserves and pay quoted purchase costs at the research cutoff.

    `funds_available_on` is the documented account availability date following
    custody settlement. Same-date receipts require a strictly earlier date even
    with a zero buffer. The buffer is calendar days and never assumes a venue
    calendar can substantiate custody settlement.
    """
    from decimal import Decimal
    from clientmandate import aware_time
    from investment_policy import currency_code

    def money(value, label):
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError(f"Finite nonnegative {label} required")
        return Decimal(str(value))

    if (type(settlement_buffer_days) is not int or not 0<=settlement_buffer_days<=30
            or len(cash_accounts)>32 or len(obligations)>1000 or len(quotes)>1000):
        raise ValueError("Funding calendar bounds exceeded")
    cutoff=aware_time(as_of)
    today=cutoff.date()
    payments={}
    for row in obligations:
        code=currency_code(row["currency"])
        due=date.fromisoformat(row["due"])
        amount=money(row["amount"],"obligation")
        if due<today or amount<=0:
            raise ValueError("Positive obligation at or after funding cutoff required")
        by_day=payments.setdefault(code,{})
        by_day[due]=by_day.get(due,Decimal(0))+amount

    qualified={}
    excluded=[]
    quote_ids=set()
    for quote in quotes:
        ident=quote["quote_id"]
        code=currency_code(quote["currency"])
        if not isinstance(ident,str) or not ident.strip() or ident in quote_ids:
            raise ValueError("Unique quote identity required")
        quote_ids.add(ident)
        if (quote.get("kind")!="INDIVIDUAL_MATURITY_SECURITY"
                or quote.get("evidence_status")!="VERIFIED_EXECUTABLE_QUOTE"
                or not quote.get("settlement_source") or not quote.get("price_source")):
            excluded.append(dict(quote_id=ident,reason="UNVERIFIED_QUOTE_OR_SETTLEMENT"))
            continue
        available=date.fromisoformat(quote["funds_available_on"])
        maturity=date.fromisoformat(quote["maturity"])
        published, expires = (aware_time(quote[k]) for k in ("quote_available_at","quote_expires_at"))
        if not published<=cutoff<=expires or not today<=maturity<=available:
            excluded.append(dict(quote_id=ident,reason="QUOTE_STALE_FUTURE_OR_SETTLEMENT_INVALID"))
            continue
        cost=money(quote["all_in_cost"],"quoted cost")
        proceeds=money(quote["net_proceeds"],"net maturity proceeds")
        if cost<=0 or proceeds<=0:
            raise ValueError("Positive all-in cost and net maturity proceeds required")
        clear=available+timedelta(days=max(1,settlement_buffer_days))
        if not payments.get(code) or clear>max(payments[code]):
            excluded.append(dict(quote_id=ident,reason="SETTLES_AFTER_ALL_PAYMENTS"))
            continue
        qualified.setdefault(code,[]).append((ident,clear,cost,proceeds))

    results={}
    for code in sorted(set(cash_accounts)|set(payments)):
        currency_code(code)
        account=cash_accounts.get(code)
        known=account is not None
        opening=money(account["opening_cash"],"opening cash") if known else Decimal(0)
        reserve=money(account["reserve"],"reserve") if known else Decimal(0)
        accepted=qualified.get(code,[])
        picked=_select_quotes(payments[code],accepted) if optimize_quotes and accepted else accepted
        quote_status="QUALIFIED_QUOTES_SELECTED" if picked is not None else "QUOTED_SELECTION_UNAVAILABLE"
        selected=[] if picked is None else picked
        cost=sum((item[2] for item in selected),Decimal(0))
        required=initial_commitment=reserve+cost
        cumulative_due=Decimal(0)
        covered=Decimal(0)
        first_gap=None
        rows=[]
        for due,amount in sorted(payments.get(code,{}).items()):
            proceeds=sum((value for _,clear,_,value in selected if clear<=due),Decimal(0))
            before=opening-initial_commitment+proceeds-cumulative_due
            paid=min(amount,max(Decimal(0),before))
            cumulative_due+=amount
            covered+=paid
            required=max(required,initial_commitment+cumulative_due-proceeds)
            gap=amount-paid if known else None
            if (gap is None or gap>0) and first_gap is None:
                first_gap=due.isoformat()
            rows.append(dict(due=due.isoformat(),amount=float(amount),available_before=float(before) if known else None,
                            funding_gap=float(gap) if known else None))
        extra=max(Decimal(0),required-opening) if known else None
        results[code]=dict(status="COVERED_UNDER_ENTERED_ASSUMPTIONS" if extra==0
                           else "FUNDING_GAP" if known else "OPENING_CASH_UNAVAILABLE",
                           quote_selection_status=quote_status,selected_quotes=[item[0] for item in selected],
                           initial_commitment=float(initial_commitment),
                           minimum_required_opening_cash=float(required) if known else None,
                           additional_opening_cash=float(extra) if known else None,
                           first_unfunded_payment=first_gap,
                           funded_ratio=float(covered/cumulative_due) if known and cumulative_due else None,
                           discretionary_cash=float(max(Decimal(0),opening-required)) if known else None,
                           schedule=rows)
    eligible=bool(results) and all(row["status"]=="COVERED_UNDER_ENTERED_ASSUMPTIONS" for row in results.values())
    return dict(status="FUNDED_RESEARCH_ONLY" if eligible else "FUNDING_BLOCKED",
                accounts=results,excluded_quotes=excluded,settlement_buffer_calendar_days=settlement_buffer_days,
                execution_enabled=False,promotion_enabled=False)
