"""Source-bound printable companion to the weekly research dashboard."""

from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, PageBreak

from tagged_pdf import TaggedCanvas, TaggedParagraph, tag_table


def report_pdf(data, output):
    styles = getSampleStyleSheet()
    styles["BodyText"].fontSize = 9
    styles["BodyText"].leading = 12
    story = []
    def paragraph(text, style="BodyText"):
        item = TaggedParagraph(escape(str(text)), styles[style])
        item.spaceAfter = 5
        story.append(item)
    def table(rows, widths):
        wrapped = [[Paragraph(escape(str(cell)), styles["BodyText"]) for cell in row] for row in rows]
        t = Table(wrapped, colWidths=widths, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ede9fe")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("LINEBELOW", (0, 0), (-1, -1), .3, colors.HexColor("#dddde5"))]))
        t.spaceAfter = 14
        story.append(tag_table(t))
    def pct(value):
        return "Unavailable" if value is None else f"{value:.2%}"
    paragraph("Weekly portfolio research", "Title")
    paragraph(f"Completed market week: {data['market_session']} | Client review required", "Heading2")
    paragraph("Three adaptive holding periods plus an aggregate strategy. No trading authority.")
    paragraph(data["methodology"])
    table([["Candidate", "Model volatility", "Effective holdings", "Cash"]] + [
        [c["policy"]["label"], pct(c["estimated_volatility"]), f"{c['effective_holdings']:.1f}",
         pct(c["group_weights"].get("cash", 0))] for c in data["candidates"].values()], [180, 110, 105, 105])
    paragraph("How to interpret the dashboard", "Heading2")
    for warning in data["limitations"]:
        paragraph(warning)
    paragraph(f"Observed sample: {data['first_week']} to {data['market_session']}; {data['weekly_observations']} weekly returns.")
    paragraph("Eligible symbols: " + ", ".join(data["eligible_symbols"]))
    paragraph("Excluded for insufficient complete history: " + (", ".join(data["excluded_insufficient_history"]) or "None"))
    mandate_review = {
        "short": "Near-term funding review. Compare dated withdrawals and settlement needs with cash and a Treasury-bill ladder.",
        "medium": "One-year funding review. Measure the shortfall versus the funding target and compare a policy with similar risk after costs.",
        "long": "Long-term growth review. Test recovery time and joint losses in duration, real assets and equity before allocating more to shared risks.",
        "aggregate": "Combined mandate review. Compare with fixed proportions of the same sleeves after matching cash, risk and trading costs.",
    }
    for horizon, candidate in data["candidates"].items():
        story.append(PageBreak())
        paragraph(candidate["policy"]["label"].replace("·", "-"), "Title")
        paragraph(mandate_review[horizon])
        if candidate.get("strategy_mix"):
            paragraph("Data-optimized strategy proportions", "Heading2")
            table([["Horizon sleeve", "Weight"]] + [[name, pct(weight)] for name, weight in candidate["strategy_mix"].items()], [360, 140])
            paragraph(candidate["strategy_note"])
            paragraph("Cash in the holdings table includes cash held inside each sleeve. The separate reserve row shows only the cash sleeve selected directly by the blend.")
        paragraph(f"Selected risky assets: {candidate.get('asset_count', 'See allocation table')}. Weights refresh from completed market data.")
        paragraph("Capital allocation and signed variance contributions", "Heading2")
        table([["Asset / exposure", "Weight", "Risk share", "Bucket"]] + [
            [f"{r['symbol']} / {r['region']}", pct(r["weight"]), pct(r["risk_share"]), r["bucket"]]
            for r in candidate["allocations"]], [235, 75, 80, 110])
        paragraph("Conditional projections - not calibrated predictions", "Heading2")
        table([["Period", "5th / median / 95th return", "Loss frequency", "95th drawdown"]] + [
            [label, " / ".join(pct(p[k]) for k in ("p05_return", "median_return", "p95_return")),
             pct(p["loss_frequency"]), pct(p["p95_drawdown"])]
            for label, p in [(label, candidate["projections"][key]) for label, key in
                (("Month (4w)", "4"), ("Quarter (13w)", "13"), ("Year (52w)", "52"), ("3 years (156w)", "156"))]],
            [95, 215, 95, 95])
        paragraph("Causal historical replay and stress", "Heading2")
        replay = candidate["replay"]
        paragraph(f"{replay['weeks']} weekly returns; total return {pct(replay['total_return'])}; volatility "
                  f"{pct(replay['annualized_volatility'])}; weekly-close drawdown {pct(replay['max_drawdown'])}. {replay['timing']}. {replay['note']}.")
        baseline = candidate["baseline_60_40"]
        paragraph(f"Same-period 60% SPY / 40% IEF reference: return {pct(baseline['total_return'])}; "
                  f"weekly-close drawdown {pct(baseline['max_drawdown'])}; same next-close fills, costs and zero cash yield. "
                  "This historical comparison does not establish future outperformance.")
        if candidate.get("mandate_benchmarks"):
            benchmarks = candidate["mandate_benchmarks"]
            paragraph("Dated cash and mandate benchmarks", "Heading2")
            paragraph(benchmarks["method"])
            for line in benchmarks["display_lines"]:
                paragraph(line)
        stress = candidate["historical_static_stress"]
        paragraph(f"Worst observed fixed-weight 13-week block ending {stress['end']}: {pct(stress['return_13w'])}. {stress['note']}.")
        for name, loss in candidate["declared_shocks"].items():
            paragraph(f"Declared hypothetical {name.lower()}: {pct(loss)} before fees. Shocks are assumptions, not predictions.")
        if candidate.get("mandate_checks"):
            paragraph("Portfolio mandate checks", "Heading2")
            for line in candidate["mandate_checks"]["display_lines"]:
                paragraph(line)
        paragraph("Why these holdings", "Heading2")
        for row in candidate["allocations"]:
            paragraph(f"{row['symbol']} - {row['justification']}")
        paragraph("Diversification by mandate", "Heading2")
        table([["Exposure label (not country look-through)", "Capital weight"]] + [
            [name, pct(weight)] for name, weight in candidate["exposure_labels"].items()], [360, 140])
        paragraph("Underlying holdings evidence", "Heading2")
        exposure = candidate.get("economic_exposures")
        if exposure is None:
            paragraph("Not supplied. Registered geographic labels are not verified underlying holdings coverage.")
        else:
            paragraph(f"Review status: {exposure['status']}; risky capital covered: "
                      f"{pct(exposure['covered_risky_fraction'])}; cutoff: {exposure['evidence_cutoff']}.")
            paragraph("Supplied reviewed-file integrity only; independent issuer authentication, rights and execution approval remain separate. Limits are post-optimization review checks.")
            for breach in exposure['breaches']:
                paragraph(f"Review exception: {breach['dimension']} / {breach['exposure']}: "
                          f"{pct(breach['weight'])} versus declared limit {pct(breach['limit'])}.")
    story.append(PageBreak())
    paragraph("Dashboard evidence snapshot", "Title")
    context = data.get("dashboard_context", {})
    if context:
        paragraph(f"Saved dashboard market session {context['market_session']}; training {context['training_status']}; "
                  f"macro inputs available: {context['macro_available']}; engine status {context['engine_status']}; "
                  f"dynamic strategy status {context['dynamic_status']}.")
        paragraph("The following saved plans use their own dated assumptions and are separate from the weekly candidates. "
                  "Their expected returns are unvalidated planning priors, not the weekly model projections.")
        for plan in context["plans"]:
            paragraph(plan["title"], "Heading2")
            paragraph(f"Status {plan['status']}; planning volatility {pct(plan['volatility'])}; "
                      f"unvalidated planning return {pct(plan['expected_return'])}.")
            table([["Saved holding", "Weight"]] + [[s, pct(w)] for s, w in plan["weights"].items() if w > 0], [360, 140])
            for warning in plan["limitations"]:
                paragraph(warning)
        growth = context["growth"]
        paragraph(growth["name"], "Heading2")
        paragraph(f"Status {growth['status']}; historical window {growth['start']} to {growth['end']}. "
                  "Historical performance is separate from a forecast or a release approval.")
        table([["Growth reference holding", "Weight"]] + [[s, pct(w)] for s, w in growth["weights"].items()], [360, 140])
        metric_rows = [["Historical reference", "Metric", "Value"]]
        for name, values in growth["metrics"].items():
            if isinstance(values, dict):
                for metric in ("total_return", "cagr", "annual_volatility", "maximum_drawdown"):
                    if isinstance(values.get(metric), (int, float)):
                        metric_rows.append([name, metric.replace("_", " "), pct(values[metric])])
        table(metric_rows, [200, 190, 110])
        for warning in growth["limitations"]:
            paragraph(warning)
        paragraph(f"Bound dashboard document SHA-256: {context['document_sha256']}")
    story.append(PageBreak())
    paragraph("Review and evidence", "Title")
    alpha = data.get('macro_alpha_monitor')
    if alpha:
        paragraph("Shared macro alpha research monitor", "Heading2")
        paragraph(f"Signal session {alpha['market_session']}; {alpha['status']}. Separate from weekly candidate weights. "
                  "Experimental 63-session released-condition regime probabilities; no demonstrated forecasting advantage.")
        table([["Regime", "Research probability", "Frequency baseline"]] + [
            [name.replace('_', ' '), pct(alpha['prediction']['probabilities'][i]) if alpha['prediction']['probabilities'] else 'Unavailable',
             pct(alpha['prediction']['baseline'][i])] for i,name in enumerate(alpha['regimes'])], [250,125,125])
        paragraph('Included components: ' + ', '.join(alpha['prediction']['feature_names']))
        for name,reason in alpha['missing_components'].items():
            paragraph(f"Excluded {name}: {reason}")
        paragraph('Research monitoring only. Portfolio alpha activation, risk controls and execution gates are unchanged.')
    if data.get("strategy_controls"):
        paragraph("Strategy controls and research evidence", "Heading2")
        for name,row in data["strategy_controls"].items():
            paragraph(name.replace("_"," ").title(), "Heading2")
            paragraph(f"{row['role']}. Primary control: {row['primary_control'].replace('_',' ')}. {row['rule']}")
            if row["details"]:
                for line in row["details"]:
                    paragraph(line)
            else:
                paragraph("Source-matched challenge evidence is unavailable for this weekly snapshot.")
    foundations = data.get("investment_foundations")
    if foundations:
        story.append(PageBreak())
        paragraph("Strategic policy and funding research", "Title")
        paragraph("Illustrative committee anchors with no approved instrument mappings or policy bands. "
                  "The incumbent allocations retain their original calculation.")
        family=foundations["strategic_family"]
        order=family["bucket_order"]
        table([["Policy","Equity","Nominal bonds","Inflation-linked","Diversifiers","Cash/bills"]]+
              [[row["label"],*[pct(row["weights"][name]) for name in order]] for row in family["policies"].values()],
              [140,62,81,78,69,70])
        paragraph(f"Policy configuration {family['configuration_id']}")
        paragraph("Mandate status "+foundations["mandate"]["status"].lower().replace("_"," ")+". "
                  "The committee scorecard cannot authorize execution.")
        paragraph("Defensive convergence diagnostic", "Heading2")
        table([["Horizon","Assumption","Cash","Equity","Annual vol"]]+[
            [name.title(),arm.replace("_"," "),pct(row.get("cash")),pct(row.get("equity")),pct(row.get("annual_volatility"))]
            for name,arms in foundations["convergence"].items() for arm,row in arms.items()],[95,180,75,75,75])
        paragraph("The diagnostic holds universe, constraints and optimizer constant. It changes return shrinkage "
                  "or the cash opportunity cost one at a time. Cash opportunity cost uses the last available Treasury proxy quote.")
        sensitivity=foundations["medium_cash_sensitivity"]
        if sensitivity.get("cases"):
            paragraph("Medium-term cash sensitivities", "Heading2")
            paragraph(f"Hypothetical ACT/365 paths · opening annual proxy {pct(sensitivity['opening_annual_rate'])} · "
                      "40 bps risky turnover cost · one-week entry delay. Adjusted fund returns already contain distributions.")
            table([["Cash path","Sampled shortfall","Median funding ratio","Average deficit, USD"]]+[
                [name.replace("_"," "),pct(row["frequency"]),pct(row["terminal_funding_ratios"]["p50"]),
                 f"{row['average']*sensitivity['starting_capital']:,.2f}"]
                for name,row in sensitivity["cases"].items()],[150,105,125,120])
        if foundations["sourced_funding"]:
            for name,ledger in foundations["sourced_funding"].items():
                paragraph(name.replace("_"," ").title()+" funding", "Heading2")
                for currency,row in ledger["accounts"].items():
                    extra=row["additional_opening_cash"]
                    text=f"{currency} {extra:,.2f}" if extra is not None else "unavailable"
                    paragraph(f"{currency} · extra opening cash {text} · first uncovered date {row['first_unfunded_payment'] or 'none recorded'}.")
        else:
            paragraph("Sourced funding unavailable without a complete mandate and dated account evidence.")
        surplus = foundations.get("surplus_candidate")
        if surplus:
            paragraph("Discretionary sleeve · "+surplus["status"].lower().replace("_"," ")+".")
            if surplus.get("reason"):
                paragraph(surplus["reason"].lower().replace("_"," ")+".")
            elif surplus.get("weights"):
                paragraph("Shadow weights · "+", ".join(f"{symbol} {pct(weight)}" for symbol,weight in surplus["weights"].items())+".")
        institutional=foundations.get("institutional_review")
        if institutional:
            paragraph("Institutional capacity and risk budgets · "+institutional["status"].lower().replace("_"," ")+".")
            if institutional.get("capacity"):
                paragraph("Dated capacity estimates use entered trade notionals, spread, impact, stressed volume and settlement assumptions.")
                for name in ("capacity","risk_budget"):
                    paragraph(name.replace("_"," ").title()+" · "+institutional[name]["status"].lower().replace("_"," ")+".")
    growth_research = data.get("growth_policy_research")
    if growth_research:
        story.append(PageBreak())
        paragraph("Growth & Resilience reconstruction", "Title")
        if growth_research["status"]=="HISTORICAL_RESEARCH_ONLY":
            paragraph(growth_research["method"])
            paragraph(f"Common evaluation {growth_research['start']} to {growth_research['end']} · "
                      f"{growth_research['sessions']} sessions. Each cash case shares the same history and cost convention.")
            for mode,costs in growth_research["comparisons"].items():
                for cost,rows in costs.items():
                    paragraph(f"{mode.replace('_',' ').capitalize()} · {cost} bps", "Heading2")
                    table([["Research arm","CAGR","Volatility","Max drawdown","Real return"]]+[
                        [name,pct(row["cagr"]),pct(row["volatility"]),pct(row["max_drawdown"]),
                         pct(row["cumulative_real_return"])] for name,row in rows.items()],
                        [220,65,66,79,70])
                    paired=rows["Reconstructed Growth & Resilience"].get("paired_uncertainty",{})
                    if paired:
                        paragraph("Paired annualized net return differences · 95% historical intervals")
                        table([["Control","Block sessions","Observed","Lower","Upper"]]+[
                            [name,block,pct(result["observed_annualized_difference"]),
                             pct(band["lower"]),pct(band["upper"])]
                            for name,result in paired.items()
                            for block,band in result["block_intervals"].items()], [240,70,65,65,60])
                        paragraph(next(iter(paired.values()))["method"])
            for note in growth_research["limitations"]:
                paragraph(note)
        else:
            paragraph(growth_research["status"].lower().replace("_"," ")+".")
    paragraph("Before adopting a candidate, review holding period, liquidity needs, tax, product availability, "
              "currency exposure, overlapping underlying holdings, concentration and ability to bear loss. "
              "This report records research only; it does not record client approval.")
    paragraph(f"Research ID: {data['research_id']}")
    for name, digest in data.get("input_evidence", {}).items():
        paragraph(f"{name}: {digest}")
    paragraph("Scope: automated weekly candidates, allocations, projections, stress, saved dashboard plans, training availability and growth-reference evidence. "
              "Existing scenario-specific saved-plan PDFs and cycle-lab downloadable evidence retain their separate complete records. "
              "News is dated third-party context and is not used to optimize these weekly allocations.")
    def footer(canvas, doc):
        with canvas.artifact():
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(colors.HexColor("#615878"))
            canvas.drawString(48, 27, f"Weekly research | {data['market_session']} | Review required")
            canvas.drawRightString(548, 27, str(doc.page))
    SimpleDocTemplate(str(output), pagesize=(596, 842), rightMargin=48, leftMargin=48,
                      topMargin=45, bottomMargin=48, title="Weekly portfolio research").build(story, onFirstPage=footer, onLaterPages=footer, canvasmaker=TaggedCanvas)
