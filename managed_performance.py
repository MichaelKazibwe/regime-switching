"""Immutable observed PAPER closes. No interpolation or inferred cash flows."""

from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
import json
from math import exp, expm1, fsum, isfinite

from strategy_integrity import canonical, fingerprint
from managed_accounts import amount, identifier, verify_receipt, validate_journal

D = Decimal


def seal(db, scope, report):
    base = report["base_currency"]
    day = (
        datetime.fromisoformat(report["native"]["as_of"])
        .astimezone(timezone.utc)
        .date()
        .isoformat()
    )
    key = (scope.tenant, scope.account, base)
    latest = db.execute(
        "SELECT day,sha,body FROM paper_closes WHERE tenant=? AND account=? AND base=? ORDER BY day DESC LIMIT 1",
        key,
    ).fetchone()
    digest = fingerprint(report)
    if latest and latest[0] >= day:
        if latest == (day, digest, canonical(report)):
            return
        raise ValueError("A close must follow the last immutable valuation date")
    db.execute(
        "INSERT INTO paper_closes VALUES (?,?,?,?,?,?)",
        (*key, day, canonical(report), digest),
    )


def closes(db, scope, base):
    for day, body, digest in db.execute(
        "SELECT day,body,sha FROM paper_closes WHERE tenant=? AND account=? AND base=? ORDER BY day",
        (scope.tenant, scope.account, base),
    ):
        report = json.loads(body)
        if fingerprint(report) != digest:
            raise ValueError("Close integrity failure")
        sha = report.pop("report_sha256")
        stamp = datetime.fromisoformat(report["native"]["as_of"])
        if (
            stamp.utcoffset() is None
            or stamp.astimezone(timezone.utc).date().isoformat() != day
            or fingerprint(report) != sha
            or report["mode"] != "PAPER"
            or report["execution_enabled"] is not False
            or report["promotion_enabled"] is not False
            or (report["tenant"], report["account"], report["base_currency"])
            != (scope.tenant, scope.account, base)
        ):
            raise ValueError("Invalid close identity")
        yield date.fromisoformat(day), report, sha


def annual_irr(flows):
    """ACT/365. A single sign change ensures a unique positive discount factor."""
    values = [(float(v), (day - flows[0][0]).days / 365) for day, v in flows if v]
    if (
        not values
        or sum((x[0] > 0) != (y[0] > 0) for x, y in zip(values, values[1:])) != 1
    ):
        return None, "NON_CONVENTIONAL_CASH_FLOWS"

    def npv(x):
        # Scaling by the largest exponent avoids overflow over long histories.
        offset = max(0, -x * values[-1][1])
        return fsum(v * exp(-x * years - offset) for v, years in values)

    low, high = -30.0, 30.0
    if not npv(low) > 0 > npv(high):
        return None, "OUTSIDE_NUMERICAL_BRACKET"
    for _ in range(100):
        mid = (low + high) / 2
        if npv(mid) > 0:
            low = mid
        else:
            high = mid
    rate = expm1(mid)
    if not isfinite(rate) or abs(npv(mid)) > 1e-10 * fsum(abs(v) for v, _ in values):
        return None, "UNRECONCILED"
    return rate, "SOLVED"


def external_flows(db, scope, start, end):
    result = {}
    for event, body, sha in db.execute(
        "SELECT event,body,sha FROM journals WHERE tenant=? AND account=? AND event LIKE 'receipt:%'",
        (scope.tenant, scope.account),
    ):
        receipt = verify_receipt(db, scope, event, sha)
        day = date.fromisoformat(receipt["paid_on"])
        if not start < day <= end or receipt["kind"] not in ("deposit", "withdrawal"):
            continue
        entries = json.loads(body)
        validate_journal(entries)
        if (
            fingerprint(entries) != sha
            or len(entries) != 2
            or entries[0]["ledger"] != "cash"
            or entries[1]["ledger"] != receipt["kind"]
        ):
            raise ValueError("External flow integrity failure")
        key = (day, entries[0]["currency"], receipt["kind"])
        result[key] = result.get(key, D(0)) + amount(entries[0]["amount"])
    return result


def reference_returns(reference, base, start, end, now, wealth):
    """Use dated, server-owned endpoint observations. Never forward fill."""
    result = {
        "benchmark_return": None,
        "active_return": None,
        "real_return": None,
        "references": {},
    }
    if reference is None:
        return result
    if not isinstance(reference, dict) or set(reference) - {"benchmark", "inflation"}:
        raise ValueError("Invalid performance references")
    for kind, series in reference.items():
        if (
            not isinstance(series, dict)
            or set(series) != {"currency", "source", "index_id", "observations"}
            or series["currency"] != base
        ):
            raise ValueError("Matching reference currency required")
        identifier(series["source"])
        identifier(series["index_id"])
        observations = series["observations"]
        if not isinstance(observations, dict) or set(observations) != {
            str(start),
            str(end),
        }:
            raise ValueError("Reference dates must match performance endpoints")
        levels = []
        for day in (start, end):
            obs = observations[str(day)]
            if not isinstance(obs, dict) or set(obs) != {"level", "published_at"}:
                raise ValueError("Exact reference observation required")
            stamp = datetime.fromisoformat(identifier(obs["published_at"]))
            level = amount(obs["level"])
            if (
                stamp.utcoffset() is None
                or stamp > now
                or stamp.astimezone(timezone.utc).date() < day
                or level <= 0
            ):
                raise ValueError("Invalid publication time or index level")
            levels.append(level)
        change = levels[1] / levels[0]
        if kind == "benchmark":
            result.update(
                benchmark_return=str(change - 1), active_return=str(wealth - change)
            )
        else:
            result["real_return"] = str(wealth / change - 1)
        result["references"][kind] = series
    return result


def performance(db, scope, base, now, reference=None):
    if base not in ("USD", "GBP", "EUR", "UGX"):
        raise ValueError("Unsupported reporting currency")
    rows = list(closes(db, scope, base))
    result = dict(
        mode="PAPER",
        execution_enabled=False,
        promotion_enabled=False,
        tenant=scope.tenant,
        account=scope.account,
        base_currency=base,
        observations=len(rows),
        convention="Observed UTC close, external cash at period end, annualization ACT/365. Net of recorded charges only.",
    )
    if rows and datetime.fromisoformat(rows[-1][1]["native"]["as_of"]) > now:
        raise ValueError("Future close")
    if len(rows) < 2:
        return result | dict(status="INSUFFICIENT_OBSERVED_CLOSES")
    with localcontext() as ctx:
        ctx.prec = 60
        start, end = rows[0][0], rows[-1][0]
        events = external_flows(db, scope, start, end)
        if {key[0] for key in events} - {row[0] for row in rows}:
            return result | dict(status="MISSING_FLOW_DATE_VALUATION")
        opening = D(rows[0][1]["base_nav"])
        wealth = peak = before_costs = D(1)
        trough = D(0)
        investor = [(start, -opening)]
        periods = []
        for (prior, old, _), (day, new, _) in zip(rows, rows[1:]):
            before, after = D(old["base_nav"]), D(new["base_nav"])
            if before <= 0 or after < 0:
                return result | dict(status="NONPOSITIVE_CAPITAL")
            flow = local = currency = costs = income = D(0)
            for code in old["components"].keys() | new["components"].keys():
                a = old["components"].get(code, {})
                b = new["components"].get(code)
                if not b:
                    raise ValueError("Missing prior currency in closing book")
                rate = D(b["rate"])
                opening_local = D(old["native"]["nav"].get(code, "0"))
                ending_local = D(new["native"]["nav"][code])

                def change(key):
                    return D(b["ledger"].get(key, "0")) - D(
                        a.get("ledger", {}).get(key, "0")
                    )

                recognized = {
                    "cash",
                    "positions_cost",
                    "trade_payable",
                    "settlement_receivable",
                    "realized_pnl",
                    "unverified_cost_disposal",
                    "fees",
                    "custody_fee",
                    "withholding_tax",
                    "dividend",
                    "coupon",
                    "interest",
                    "deposit",
                    "withdrawal",
                }
                if any(
                    change(k)
                    for k in (set(a.get("ledger", {})) | set(b["ledger"])) - recognized
                ):
                    return result | dict(status="UNCLASSIFIED_JOURNAL_MOVEMENT")
                costs += (
                    sum(change(k) for k in ("fees", "custody_fee", "withholding_tax"))
                    * rate
                )
                income -= (
                    sum(change(k) for k in ("dividend", "coupon", "interest")) * rate
                )
                native_flow = D(0)
                for kind in ("deposit", "withdrawal"):
                    delta = D(a.get("ledger", {}).get(kind, "0")) - D(
                        b["ledger"].get(kind, "0")
                    )
                    if delta != events.get((day, code, kind), D(0)):
                        raise ValueError("External flows disagree with ledger")
                    native_flow += delta
                flow += native_flow * rate
                local += (ending_local - native_flow - opening_local) * rate
                currency += opening_local * (rate - D(a.get("rate", rate)))
            gain = after - before - flow
            if gain != local + currency:
                raise ValueError("Attribution does not reconcile")
            if after - flow <= 0:
                return result | dict(status="NONPOSITIVE_PREFLOW_NAV")
            r = gain / before
            wealth *= 1 + r
            before_costs *= 1 + (gain + costs) / before
            peak = max(peak, wealth)
            trough = min(trough, wealth / peak - 1)
            investor.append((day, -flow + (after if day == end else D(0))))
            periods.append(
                dict(
                    start=str(prior),
                    end=str(day),
                    external_flow=str(flow),
                    net_gain=str(gain),
                    gross_income=str(income),
                    recorded_costs_and_withholding=str(costs),
                    local_result_excluding_income_and_costs=str(local - income + costs),
                    local_result_at_closing_fx=str(local),
                    opening_balance_fx_effect=str(currency),
                    net_return=str(r),
                )
            )
        years = D((end - start).days) / 365
        irr, reason = annual_irr(investor) if years >= 1 else (None, "UNDER_ONE_YEAR")
        result.update(reference_returns(reference, base, start, end, now, wealth))
        annual = wealth ** (1 / years) - 1 if years >= 1 else None
        result.update(
            status="OBSERVED_PAPER_HISTORY",
            start=str(start),
            end=str(end),
            source_reports=[row[2] for row in rows],
            periods=periods,
            time_weighted_return=str(wealth - 1),
            return_before_recorded_costs_and_withholding=str(before_costs - 1),
            annual_money_weighted_return=irr,
            irr_status=reason,
            annualized_time_weighted_return=str(annual) if annual is not None else None,
            observed_max_drawdown=str(trough),
            observed_current_drawdown=str(wealth / peak - 1),
        )
        return result | dict(report_sha256=fingerprint(result))
