"""Generate offline committee reports from reconciled research evidence."""

import argparse
import csv
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from global_asset_registry import capability_matrix, load_registry
from global_mandate_research import load_research_policies
from strategy_integrity import strict_json


def pct(value):
    return f"{value:.2%}"


def universe_csv(path):
    registry = load_registry()
    fields = ("symbol", "name", "asset_class", "asset_type", "sector", "registry_country", "region",
              "listing_currency", "venue", "calendar", "research_enabled", "paper_qualified",
              "live_execution_qualified", "admission_requirements", "institutional_eligibility")
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in capability_matrix(registry)["instruments"]:
            item = registry.instruments[row["symbol"]]
            writer.writerow({
                **{field: getattr(item, field) for field in fields[:5]},
                "registry_country": item.country, "region": item.region,
                "listing_currency": item.listing_currency, "venue": item.venue, "calendar": item.calendar,
                "research_enabled": item.research_enabled, "paper_qualified": item.paper_qualified,
                "live_execution_qualified": False, "admission_requirements": "|".join(row["admission_requirements"]),
                "institutional_eligibility": "REQUIRES_MANDATE_AND_EVIDENCE",
            })


def report_pdf(path, title, lead, sections):
    styles = getSampleStyleSheet()
    styles["Title"].textColor = colors.HexColor("#183853")
    document = SimpleDocTemplate(str(path), title=title, author="Regime research", topMargin=46, bottomMargin=46)
    story = [Paragraph(escape(title), styles["Title"]), Spacer(1, 10),
             Paragraph(escape(lead), styles["BodyText"])]
    for label, lines in sections:
        story.extend([Spacer(1, 10), Paragraph(escape(label), styles["Heading2"])])
        story.extend(Paragraph(escape(line), styles["BodyText"]) for line in lines)
    story.extend([Spacer(1, 12), Paragraph("Private research evidence. Execution and promotion disabled.", styles["Italic"])])
    document.build(story)


def generate(evidence_path, output):
    evidence = strict_json(evidence_path)
    if evidence.get("execution_enabled") is not False or evidence.get("promotion_enabled") is not False:
        raise ValueError("Research-only evidence required")
    cycle = evidence["cycle"]
    macro = evidence["macro_quarantine"]
    policies = load_research_policies()
    output.mkdir(parents=True, exist_ok=False)
    universe_csv(output / "GLOBAL_INVESTMENT_UNIVERSE.csv")
    comparison = [(name, row["total_return"], row["annual_volatility"], row["maximum_drawdown"])
                  for name, row in {"Cycle": cycle["test"], **cycle["references"]}.items()
                  if "total_return" in row]
    result_lines = [f"{name.replace('_', ' ').title()} | return {pct(ret)} | "
                    f"volatility {pct(vol)} | maximum drawdown {pct(dd)}"
                    for name, ret, vol, dd in comparison]
    control = cycle.get("bills_balanced_control", {})
    cost_lines = [f"{bps} bps | return {pct(row['total_return'])} | volatility {pct(row['annual_volatility'])} | "
                  f"maximum drawdown {pct(row['maximum_drawdown'])}"
                  for bps, row in control.get("cost_sensitivity_bps", {}).items()]
    lead = f"Frozen Cycle and macro evidence through {cycle['market_session']}."
    reports = {
        "STRATEGY_COMPARISON_REPORT": ("Strategy comparison", [
            ("Frozen historical results", result_lines),
            ("Bills and 60/40 challenger", cost_lines or ["Control unavailable."]),
            ("Interpretation", ["Cycle remains a defensive research candidate. The challenger and Cycle "
                                "have different realized risk. Balanced 60/40 and original Growth & Resilience "
                                "remain separate growth comparators."]),
        ]),
        "RISK_MANAGEMENT_REPORT": ("Risk management", [
            ("Observed risk", result_lines),
            ("Proposed policy exposure", ["The private growth policy assigns 65% to global equity. "
                                         "An isolated 40% equity decline implies a 26% capital loss before other returns."]),
            ("Dependencies", ["Institutional stress approval needs dated issuer, rate, credit, FX, liquidity "
                              "and counterparty data, executable hedges and verified settlement terms."]),
        ]),
        "MACROECONOMIC_VALIDATION_REPORT": ("Macroeconomic validation", [
            ("December 21 historical frequency baseline", [
                f"{name}: {pct(value)}" for name, value in zip(
                    ("Disinflationary growth", "Inflationary growth", "Stagflation", "Deflationary slowdown"),
                    macro["forecast"]["baseline"], strict=True)]),
            ("Frozen evidence", [
                f"Training transitions: {cycle['observed_training_transitions']}. "
                f"Regime blocks: {cycle['conditional_blocks']}.",
                f"Classifier Brier score {macro['frozen_gate']['brier_model']:.6f}; "
                f"frequency baseline {macro['frozen_gate']['brier_baseline']:.6f}. "
                "Model disabled. Prospective forecast skill remains unproven."]),
            ("Missing input causes", [f"{label}: {count}" for label, count in macro["evaluation_reasons"].items()]),
        ]),
        "BACKTEST_VALIDATION_REPORT": ("Backtest validation", [
            ("Source reconciliation", [f"{field.replace('_', ' ')}: {'matched' if match else 'mismatched'}"
                                       for field, match in cycle["matches"].items()]),
            ("Cost sensitivity", [f"Cycle doubled-cost return: {pct(cycle['doubled_cost_test']['total_return'])}.",
                                  *cost_lines]),
            ("Validation boundary", ["The independent rerun used the existing benchmark engine and matched bundle. "
                                     "The new challenger reuses that historical test window. Its results require a "
                                     "fresh independently registered forward test before promotion."]),
        ]),
        "PERFORMANCE_ATTRIBUTION_REPORT": ("Performance attribution", [
            ("Frozen macro performance", [
                f"{name.replace('_', ' ').title()} | net {pct(row['net_return'])} | "
                f"quarantine-labelled gross {pct(row['gross_pnl_on_quarantine_labelled_sessions'])} | "
                f"other gross {pct(row['gross_pnl_on_other_sessions'])} | "
                f"fees {pct(row['fees_on_quarantine_labelled_sessions'] + row['fees_on_other_sessions'])}"
                for name, row in macro["strategies"].items()]),
            ("Interpretation", [macro["qualification"], "Issuer, factor and currency P&L attribution remain "
                                  "pending matched exposures and dated source returns."]),
        ]),
        "INSTITUTIONAL_READINESS_REPORT": ("Institutional readiness", [
            ("Mandate profiles", [
                f"{name.replace('_', ' ').title()} | {anchor.replace('_', ' ') if anchor else 'policy required'}"
                for name, anchor in policies["mandates"].items()]),
            ("Approval dependencies", [policies["funding_rule"], "Require signed policy and eligibility, known "
                                       "balances and obligations, custody terms, reviewed holdings and independent approval."]),
        ]),
    }
    for filename, (title, sections) in reports.items():
        report_pdf(output / (filename + ".pdf"), title, lead, sections)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    generate(args.evidence, args.output)
