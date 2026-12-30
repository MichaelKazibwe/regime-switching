"""Generate private review packets from a verified monitoring job."""

import argparse
import csv
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from model_lifecycle import history
from strategy_integrity import strict_json, fingerprint
from strategy_receipts import atomic_json


def export(root, out):
    pointer = strict_json(root / "latest.json")
    report = strict_json(root / "jobs" / pointer["job"] / "review.json")
    r = report["body"]
    if (
        fingerprint(r) != report["digest"]
        or pointer["digest"] != report["digest"]
        or pointer["job"] != r["job"]
        or r["execution_enabled"] is not False
        or r["promotion_enabled"] is not False
    ):
        raise ValueError("Review identity mismatch")
    events = history(root / "registry")
    versions = {e["version"] for e in events}
    if not all(m["registry_id"] in versions for m in r["models"]):
        raise ValueError("Missing model records")
    out.mkdir(parents=True, exist_ok=False)
    models = r["models"]
    fields = sorted({key for m in models for key in m if key != "paired"})
    with (out / "MODEL_HEALTH_SCORECARD.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(models)
    for name, states in [
        ("RECALIBRATION", ("CHALLENGER_TRAINING", "CHALLENGER_VALIDATION")),
        (
            "PROMOTION",
            (
                "PROMOTED",
                "REJECTED",
                "ROLLED_BACK",
                "SUSPENDED",
                "RETIRED",
                "APPROVED_INCUMBENT",
            ),
        ),
        (
            "VALIDATION",
            (
                "INITIAL_VALIDATION",
                "VALIDATED_CANDIDATE",
                "CHALLENGER_VALIDATION",
                "PROSPECTIVE_SHADOW",
            ),
        ),
    ]:
        atomic_json(
            out / f"MODEL_{name}_HISTORY.json",
            dict(
                scope="Local lifecycle registry",
                events=[e for e in events if e["state"] in states],
            ),
            exclusive=True,
        )
    for cadence, scope in r["review_scope"].items():
        atomic_json(
            out / (cadence + "-review.json"),
            dict(
                period=r["inputs"]["slots"][cadence],
                scope=scope,
                snapshot=report,
                summary="Research diagnostics only. No investment change or prospective recalibration approved.",
            ),
            exclusive=True,
        )
    pdf = Canvas(str(out / "MODEL_LIFECYCLE_REVIEW.pdf"), pagesize=(595, 842))
    pdf.setTitle("REGIME | Model lifecycle review")

    def line(x, y, value, size=10, bold=False, color="#142F48"):
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, y, value)

    def paragraph(y, title, content):
        line(42, y, title, 13, True, "#00675E")
        for i, t in enumerate(simpleSplit(content, "Helvetica", 10.5, 505)):
            line(42, y - 20 - i * 15, t, 10.5)

    def header(title, page):
        pdf.setFillColor(HexColor("#142F48"))
        pdf.rect(0, 771, 595, 71, fill=1, stroke=0)
        line(42, 802, "REGIME     /     MODEL GOVERNANCE", 11, True, "#FFFFFF")
        line(
            420, 802, r["executed_at"][:10] + "     /     " + page, 10, False, "#C9EDE5"
        )
        line(42, 727, title, 22, True)
        line(
            42,
            32,
            "Private research    /    No trade authority    /    Review "
            + r["job"][:16],
            9,
        )

    header("Retain the incumbent", "01")
    paragraph(
        682,
        "Review scope",
        f"{len(models)} versioned research studies. The weekly panel ends {r['cutoff']}. The classifier has a separate data cutoff. No production model was updated. Performance is historical and does not estimate a live account return.",
    )
    paragraph(
        583,
        "One-week variance challengers",
        "Lower QLIKE is better. Each weighting rule uses 104 preceding weekly observations. The same next-week equal-basket squared innovation is used across methods. The lower bound measures reduction in loss against equal weighting.",
    )
    for x, label in zip(
        [42, 158, 246, 327, 403, 486],
        ["Half-life", "Effective N", "QLIKE", "Gain", "Lower", "Adj. p"],
    ):
        line(x, 480, label, 10, True)
    for i, m in enumerate([x for x in models if x["family"] == "variance"]):
        p = m.get("paired")
        values = [
            m["half_life"],
            format(m["effective_n"], ".1f"),
            format(m["qlike"], ".5f"),
        ] + (
            [format(p[k], ".5f") for k in ("delta", "lower", "p_adjusted")]
            if p
            else ["Control"] * 3
        )
        for x, v in zip([42, 158, 246, 327, 403, 486], values):
            line(x, 455 - 23 * i, v)
    paragraph(
        317,
        "Testing uncertainty",
        "Four-week circular blocks, 4,000 paired resamples and a Bonferroni adjustment across four half-lives. The one-sided lower bound is exploratory. The 52 evaluation periods have been reused. No independent investment advantage can be inferred.",
    )
    clf = next(m for m in models if m["family"] == "classification")
    paragraph(
        208,
        "Macro forecasts",
        f"At {clf['cutoff']}, historical Brier was {clf['brier']:.4f} against {clf['baseline']:.4f} for the baseline across {clf['sample']} predictions. Lower is better. A forward outcome is required before prospective scoring.",
    )
    paragraph(
        113,
        "Review path",
        "Verified capture  >  dated window  >  matched loss  >  independent review  >  human decision",
    )
    pdf.showPage()
    header("Economic and operational evidence", "02")
    for x, label in zip(
        [42, 160, 240, 330, 424, 493],
        ["Control", "Net", "vs cash", "Drawdown", "Costs", "Cash target"],
    ):
        line(x, 670, label, 10, True)
    for i, m in enumerate([x for x in models if x["family"] == "allocation"]):
        line(42, 643 - 24 * i, m["model_id"].replace("weekly_", "").title())
        for x, k in zip(
            [160, 240, 330, 424, 493],
            ["net", "cash_gap", "drawdown", "fees", "target_cash"],
        ):
            line(x, 643 - 24 * i, format(m[k], ".2%"))
    paragraph(
        525,
        "Interpretation",
        "Net includes dated cash and estimated costs. Cash gap is a difference of compounded returns. Drawdown uses weekly marks. Cash target refers to the latest proposal. No observed broker cost series or verified account impact is available.",
    )
    paragraph(
        410,
        "Return distribution drift",
        f"{sum(s['psi'] >= 0.25 for s in r['drift'].values())} of {len(r['drift'])} return series reached the exploratory 0.25 PSI threshold. Reference decile counts use half-count smoothing. Investigate economic causes before any change. No automatic refit follows.",
    )
    paragraph(
        300,
        "Blocked recalibration",
        ", ".join(k.replace("_", " ") for k in r["blockers"])
        + ". No newly approved model or fallback was established by this packet.",
    )
    paragraph(
        205,
        "Uncleared evidence",
        ", ".join(k.replace("_", " ") for k in r["gates_missing"]) + ".",
    )
    paragraph(
        102,
        "Reversibility",
        "The previous controls remain unchanged. Monitor the next eligible cutoff. Confirm funding and risk independently before any model transition.",
    )
    pdf.save()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("var/lifecycle"))
    p.add_argument("--out", type=Path, required=True)
    export(**vars(p.parse_args()))
