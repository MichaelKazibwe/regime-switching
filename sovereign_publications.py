"""Read-only publication contracts. Financial measures come from the sealed pilot."""

from dataclasses import dataclass, asdict
from datetime import date
import hashlib
import json
import math
import re
from statistics import stdev, mean

from publication_design import paint

VERSION = "SH-1.0.1"
EDITIONS = ["Executive", "Professional", "Technical"]
LOOKS = ["Signature Hybrid", "Immersive Digital", "Professional Print"]
PORTFOLIOS = ["aggregate", "short", "medium", "long"]
TITLES = dict(
    correlation="Return correlations",
    covariance="Return covariance",
    rolling="Rolling performance",
    scatter="Risk and return",
    issuers="Reviewed issuer exposure",
    balance="Funding evidence",
    brief="Executive briefing",
    lifecycle="Model register",
    methodology="Portfolio methodology",
    limitations="Source limitations",
    macro="Regime Compass",
    capital="Capital architecture",
    strategy="Strategy Arena",
    performance="Performance Theatre",
    risk="Risk observatory",
    scenario="Economic Time Machine",
    model="Model evolution",
    math="Investment mathematics",
    evidence="Evidence passport",
    planning="Funding and planning",
    costs="Return attribution",
    market="Market Pulse",
    holdings="Position rationale",
    terms="Research conventions",
)


def template(title, core, options):
    return dict(title=title, required=core.split(), optional=options.split())


REGISTRY = {
    "daily": template("Daily Intelligence Brief", "macro", "market risk"),
    "weekly": template(
        "Weekly Investment Research",
        "capital risk costs",
        "macro market strategy scenario model holdings planning",
    ),
    "monthly": template(
        "Monthly Global Outlook", "macro market", "strategy risk scenario"
    ),
    "annual": template(
        "Annual Investment Outlook", "macro strategy risk", "market scenario model"
    ),
    "portfolio": template(
        "Portfolio Investment Review",
        "capital costs risk",
        "holdings strategy scenario market",
    ),
    "committee": template(
        "Investment Committee Memorandum",
        "capital risk model",
        "macro costs scenario holdings",
    ),
    "strategy": template(
        "Strategy Research Report", "strategy costs", "model risk capital"
    ),
    "risk": template(
        "Risk and Resilience Report", "risk scenario capital", "costs holdings macro"
    ),
    "wealth": template(
        "Private Wealth Report", "planning capital risk", "holdings costs scenario"
    ),
    "planning": template(
        "Financial Planning Report", "planning scenario", "capital costs risk"
    ),
    "quant": template(
        "Quantitative Research Paper",
        "strategy model math",
        "capital macro scenario risk costs",
    ),
    "validation": template(
        "Model Validation Report", "model strategy", "macro math risk"
    ),
    "recalibration": template(
        "Model Recalibration Report", "model", "strategy math macro"
    ),
    "academic": template(
        "Academic Research Report", "math model strategy", "macro risk costs"
    ),
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def canonical(obj):
    return json.dumps(
        obj, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def number(x):
    require(
        type(x) in (float, int) and math.isfinite(x),
        "Non-finite or missing financial value",
    )
    return x


def pct(x):
    return f"{number(x):.2%}"


def same(a, b):
    require(
        math.isclose(number(a), number(b), abs_tol=1e-8, rel_tol=1e-8),
        "Financial reconciliation failed",
    )


@dataclass(frozen=True)
class Spec:
    kind: str
    title: str
    subtitle: str
    edition: str
    appearance: str
    portfolio: str
    sections: tuple[str, ...]
    version: str


def configure(raw):
    require(
        isinstance(raw, dict) and set(raw) <= set(Spec.__annotations__),
        "Unsupported configuration",
    )
    kind = raw.get("kind", "weekly")
    require(isinstance(kind, str) and kind in REGISTRY, "Unknown publication")
    item = REGISTRY[kind]
    edition = raw.get("edition", EDITIONS[1])
    appearance = raw.get("appearance", LOOKS[0])
    portfolio = raw.get("portfolio", "aggregate")
    require(
        edition in EDITIONS and appearance in LOOKS and portfolio in PORTFOLIOS,
        "Invalid publication option",
    )
    options = item["required"] + item["optional"]
    sections = raw.get(
        "sections",
        item["required"] + (item["optional"] if edition != "Executive" else []),
    )
    require(
        isinstance(sections, (tuple, list))
        and all(x in options for x in sections)
        and len(set(sections)) == len(sections)
        and set(item["required"]) <= set(sections),
        "Check mandatory sections",
    )

    def label(key, default, limit):
        val = raw.get(key, default)
        require(
            isinstance(val, str)
            and ".." not in val
            and len(val) <= limit
            and re.fullmatch(r"[\w .,()'&%+/–—-]+", val, re.ASCII)
            and val.strip(),
            "Invalid " + key,
        )
        return val.strip()

    return Spec(
        kind,
        label("title", item["title"], 96),
        label("subtitle", "Investment research and decision evidence", 86),
        edition,
        appearance,
        portfolio,
        tuple(sections),
        label("version", "1", 12),
    )


def validate_history(t):
    require(
        t["artifact_integrity_verified"] is True and t["execution_enabled"] is False,
        "Unverified training evidence",
    )
    ev = t["evaluation"]
    reference = None
    for s in t["strategies"] + t["benchmarks"]:
        hist = s["history"]
        days = [date.fromisoformat(r[0]) for r in hist]
        require(
            len(days) == ev["sessions"] >= 2
            and days == sorted(set(days))
            and str(days[0]) == ev["start"]
            and str(days[-1]) == ev["end"]
            and (reference is None or days == reference),
            "Incompatible strategy windows",
        )
        reference = days
        peak = last = 1.0
        dd = 0.0
        returns = []
        for _, v, loss in hist:
            require(number(v) > 0, "Invalid NAV")
            returns.append(v / last - 1)
            last = v
            peak = max(peak, v)
            same(loss, v / peak - 1)
            dd = min(dd, loss)
        m = s["metrics"]
        same(last - 1, m["total_return"])
        same(last ** (252 / len(days)) - 1, m["cagr"])
        same(dd, m["max_drawdown"])
        vol = stdev(returns) * math.sqrt(252)
        same(vol, m["volatility"])
        if (
            vol > 1e-10
            and ev["cash_yield"] == 0
            and m.get("sharpe_over_zero_cash") is not None
        ):
            same(mean(returns) * 252 / vol, m["sharpe_over_zero_cash"])


def snapshot(w, t, forecast=None, review=None, stale=False):
    require(
        w["execution_enabled"] is False
        and w["promotion_enabled"] is False
        and re.fullmatch("[a-f0-9]{64}", w["research_id"]),
        "Invalid weekly evidence",
    )
    require(
        date.fromisoformat(w["market_session"])
        <= date.fromisoformat(t["market_session"]),
        "Inconsistent price sessions",
    )
    validate_history(t)
    if forecast:
        require(
            forecast["execution_enabled"] is False
            and forecast["portfolio_activation_enabled"] is False
            and not forecast["synthetic_fixture"]
            and forecast["market_session"] == t["market_session"]
            and len(set(forecast["regimes"])) == len(forecast["regimes"]) == 4,
            "Invalid shadow forecast",
        )
        for key in ["baseline", "probabilities"]:
            v = forecast["prediction"][key]
            require(
                len(v) == 4 and all(0 <= number(x) <= 1 for x in v),
                "Invalid probability",
            )
            same(sum(v), 1)
    data = dict(
        weekly={
            k: w[k]
            for k in [
                "research_id",
                "market_session",
                "first_week",
                "weekly_observations",
                "generated_at",
                "candidates",
                "methodology",
                "limitations",
            ]
        },
        training={
            k: t[k]
            for k in [
                "run_id",
                "evaluation",
                "market_session",
                "strategies",
                "benchmarks",
                "classifier",
                "generated_at",
            ]
        },
        forecast={
            k: forecast[k]
            for k in [
                "forecast_id",
                "market_session",
                "as_of",
                "regimes",
                "prediction",
                "strict_full_input_available",
            ]
        }
        if forecast
        else None,
        extended=True,
        review=review,
        stale=stale,
    )
    return json.loads(canonical(data))


def prepare(data, spec):
    w = data["weekly"]
    t = data["training"]
    p = w["candidates"][spec.portfolio]
    a = p["allocations"]
    vol = number(p["estimated_volatility"])
    require(
        vol >= 0
        and 0 < len(a) <= 500
        and len({r["symbol"] for r in a}) == len(a)
        and all(0 <= number(r["weight"]) <= 1 for r in a),
        "Invalid holdings",
    )
    same(sum(r["weight"] for r in a), 1)
    same(sum(number(r["risk_share"]) for r in a), int(vol > 0))
    if not vol:
        require(all(r["risk_share"] == 0 for r in a), "Undefined variance shares")
    b = p["mandate_benchmarks"]
    rows = b["rows"]
    require(
        len(rows) >= 2
        and rows[0]["label"] == "Candidate"
        and rows[1]["label"] == "USD cash proxy"
        and b["cash_status"] == "DATED_TREASURY_PROXY",
        "Dated cash comparison unavailable",
    )
    for row in rows[:2]:
        r = row["result"]
        require(
            row["status"] == "HISTORICAL_DIAGNOSTIC"
            and r["weeks"] == rows[0]["result"]["weeks"] > 0
            and r["timing"] == rows[0]["result"]["timing"],
            "Incompatible net comparison",
        )
        same(
            r["total_return"],
            r["invested_pnl"] + r["cash_interest"] - r["trading_costs"],
        )
    r = rows[0]["result"]
    cash = rows[1]["result"]["total_return"]
    require(
        0 < len(p["projections"]) <= 4 and 0 < len(p["declared_shocks"]) <= 6,
        "Check scenario coverage",
    )
    for value in p["declared_shocks"].values():
        number(value)
    require(
        -1 <= number(r["max_drawdown"]) <= 0
        and number(r["trading_costs"]) >= 0
        and number(r["annualized_volatility"]) >= 0,
        "Invalid risk or cost",
    )
    for v in p["projections"].values():
        require(
            number(v["p05_return"])
            <= number(v["median_return"])
            <= number(v["p95_return"])
            and 0 <= number(v["loss_frequency"]) <= 1,
            "Invalid simulation range",
        )
    warnings = [
        "Research only. No account performance, trade or approval is implied.",
        "Weekly observations omit intraweek losses. Conditional scenarios can understate losses.",
    ]
    if data["stale"]:
        warnings.append("Stale snapshot. Historical review only.")
    if spec.kind in {"monthly", "annual"}:
        warnings.append(
            "Point-in-time outlook only. No completed calendar-period return is supplied."
        )
    private = data.get("private_review")
    if spec.kind in {"wealth", "planning"} and not private:
        warnings.append(
            "No personal balances, tax assumptions, spending schedule or verified liabilities supplied."
        )
    if not data["forecast"] and "macro" in spec.sections:
        warnings.append("Shadow forecast unavailable. No probability inferred.")
    if not data["review"] and "model" in spec.sections:
        warnings.append(
            "No matching lifecycle receipt. Recalibration cannot be assessed."
        )
    if not vol:
        warnings.append("Zero estimated variance. Risk shares undefined.")
    if "capital" in spec.sections and not private:
        warnings.append("No verified issuer or factor look-through is asserted.")
    if "strategy" in spec.sections or "model" in spec.sections:
        require(
            t["evaluation"]["end"] <= t["market_session"] and t["strategies"],
            "Missing frozen evaluation",
        )
    if spec.kind == "daily" and not data["forecast"]:
        raise ValueError("Daily forecast missing")
    if spec.kind == "recalibration" and not data["review"]:
        raise ValueError("Matching model review required")
    if "model" in spec.sections:
        scores = t["classifier"]["evaluation_brier"]
        for key in ("model", "baseline"):
            if scores.get(key) is not None:
                require(0 <= number(scores[key]) <= 2, "Invalid multiclass score")
    keys = ["brief", *spec.sections]
    if "strategy" in keys and spec.edition != "Executive":
        keys.insert(keys.index("strategy") + 1, "performance")
    if private:
        keys.append("issuers")
        if spec.kind in ("wealth", "planning"):
            keys.append("balance")
    if (
        data.get("extended")
        and "performance" in keys
        and len(t["strategies"] + t["benchmarks"]) <= 10
    ):
        keys.extend(["scatter", "correlation"])
        if spec.edition == "Technical":
            keys.append("covariance")
        if t["evaluation"]["sessions"] >= 64:
            keys.append("rolling")
    if spec.edition == "Technical":
        if "math" not in keys:
            keys.append("math")
        keys.append("terms")
    if (
        "model" in keys
        and (data["review"] or {}).get("models")
        and spec.edition != "Executive"
    ):
        keys.insert(keys.index("model") + 1, "lifecycle")
    if w.get("methodology") and spec.edition == "Technical":
        keys.append("methodology")
    if w.get("limitations") and spec.edition == "Technical":
        keys.append("limitations")
    keys.append("evidence")
    pages = []
    for k in keys:
        count = {
            "lifecycle": (len((data["review"] or {}).get("models", [])) + 9) // 10,
            "issuers": (len(private["issuers"]) + 8) // 9 if private else 0,
            "balance": (len(private["balances"]) + 8) // 9 if private else 0,
            "rolling": (len(t["strategies"] + t["benchmarks"]) + 2) // 3,
            "holdings": (len(a) + 4) // 5,
            "capital": (len(a) + 8) // 9,
            "market": (len(a) + 9) // 10,
            "performance": (len(t["strategies"] + t["benchmarks"]) + 2) // 3,
            "strategy": (len(t["strategies"] + t["benchmarks"]) + 6) // 7,
        }.get(k, 1)
        pages.extend((k, j) for j in range(count))
    require(len(pages) <= 120, "Split this export into fewer sections")
    return dict(
        pages=pages,
        warnings=warnings,
        summary=dict(
            net=r["total_return"],
            cash=cash,
            drawdown=r["max_drawdown"],
            weeks=r["weeks"],
            volatility=vol,
        ),
        id=digest([VERSION, asdict(spec), data]),
        snapshot=digest(data),
    )


def render(spec, data, previews=None):
    prep = prepare(data, spec)
    return paint(
        spec,
        data,
        prep["pages"],
        {**prep, "names": TITLES, "version": VERSION},
        previews,
    )
