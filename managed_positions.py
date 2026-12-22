"""Transactional paper positions, fill costs and explicit settlement confirmation.

Average carrying cost only, not tax-lot accounting. Opening positions without
verified cost retain unknown P&L. No inferred broker fills or settlement dates.
"""

from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
import json

from managed_accounts import amount, validate_journal, verify_receipt
from strategy_integrity import canonical, fingerprint


def initialize(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS managed_positions(tenant TEXT,account TEXT,instrument TEXT,currency TEXT,quantity TEXT,cost TEXT,PRIMARY KEY(tenant,account,instrument));
      CREATE TABLE IF NOT EXISTS fill_accounting(client_id TEXT PRIMARY KEY,notional TEXT,fee TEXT);
      CREATE TABLE IF NOT EXISTS managed_settlements(id TEXT PRIMARY KEY,tenant TEXT,account TEXT,body TEXT,sha TEXT,confirmed INTEGER NOT NULL DEFAULT 0);
      CREATE TABLE IF NOT EXISTS position_baselines(tenant TEXT,account TEXT,sha TEXT,PRIMARY KEY(tenant,account));
    """)


def post(db, scope, event, entries):
    validate_journal(entries)
    db.execute(
        "INSERT INTO journals VALUES (?,?,?,?,?)",
        (scope.tenant, scope.account, event, canonical(entries), fingerprint(entries)),
    )


def journal_values(db, scope, *, as_of=None):
    values = {}
    with localcontext() as ctx:
        ctx.prec = 60
        for event, body, digest in db.execute(
            "SELECT event,body,sha FROM journals WHERE tenant=? AND account=?",
            (scope.tenant, scope.account),
        ):
            receipt = verify_receipt(db, scope, event, digest)
            if receipt and as_of and date.fromisoformat(receipt["paid_on"]) > as_of:
                raise ValueError("Future cash receipt in current book")
            entries = json.loads(body)
            if fingerprint(entries) != digest:
                raise ValueError("Accounting journal integrity failure")
            validate_journal(entries)
            for r in entries:
                key = (r["ledger"], r["currency"])
                values[key] = values.get(key, Decimal(0)) + amount(r["amount"])
    return values


def cash_state(db, scope, *, values=None, as_of=None):
    if values is None:
        values = journal_values(db, scope, as_of=as_of)
    with localcontext() as ctx:
        ctx.prec = 60
        currencies = {c for _, c in values}
        settled = {c: values.get(("cash", c), Decimal(0)) for c in currencies}
        cash = {
            c: settled[c]
            + values.get(("trade_payable", c), Decimal(0))
            + values.get(("settlement_receivable", c), Decimal(0))
            for c in currencies
        }
        available = {
            c: settled[c]
            + min(values.get(("trade_payable", c), Decimal(0)), Decimal(0))
            + min(values.get(("settlement_receivable", c), Decimal(0)), Decimal(0))
            for c in currencies
        }
    return cash, settled, available


def apply_fill(db, scope, client_id, intent, event, previous_filled):
    quantity = amount(event["cumulative_filled"])
    old = amount(previous_filled)
    prior = db.execute(
        "SELECT notional,fee FROM fill_accounting WHERE client_id=?", (client_id,)
    ).fetchone()
    old_notional, old_fee = (
        (amount(v) for v in prior) if prior else (Decimal(0), Decimal(0))
    )
    if quantity == old and "cumulative_fee" not in event:
        return
    notional = amount(event["cumulative_notional"])
    fee = amount(event["cumulative_fee"])
    if notional < old_notional or fee < old_fee or notional < 0 or fee < 0:
        raise ValueError("Trade corrections require separate broker review")
    dq, dn, df = quantity - old, notional - old_notional, fee - old_fee
    if dq == 0 and dn != 0 or dq > 0 and dn <= 0:
        raise ValueError("Notional/quantity delta mismatch")
    if dq == 0 and df == 0:
        return
    trade, settles = (
        date.fromisoformat(event[k]) for k in ("trade_date", "settlement_date")
    )
    if settles < trade:
        raise ValueError("Settlement precedes trade")
    currency = intent["currency"]
    row = db.execute(
        "SELECT quantity,cost,currency FROM managed_positions WHERE tenant=? AND account=? AND instrument=?",
        (scope.tenant, scope.account, intent["instrument_id"]),
    ).fetchone()
    held = amount(row[0]) if row else Decimal(0)
    cost = (
        amount(row[1])
        if row and row[1] is not None
        else Decimal(0)
        if not row
        else None
    )
    if row and row[2] != currency:
        raise ValueError("Position currency mismatch")
    with localcontext() as ctx:
        ctx.prec = 60
        limit = (
            amount(intent["price"]) * amount(intent.get("quote_to_currency", "1")) * dq
        )
        if dq > 0 and (
            (intent["side"] == "BUY" and dn > limit)
            or (intent["side"] == "SELL" and dn < limit)
        ):
            raise ValueError("Fill violates prepared limit price")
        rows = []

        def entry(ledger, value):
            rows.append(
                dict(ledger=ledger, currency=currency, amount=format(value, "f"))
            )

        if intent["side"] == "BUY":
            new_qty = held + dq
            new_cost = cost + dn if cost is not None else None
            entry("positions_cost", dn)
            entry("trade_payable", -dn - df)
            entry("fees", df)
            net = -dn - df
            clearing = "trade_payable"
        else:
            if dq > held:
                raise ValueError("Fill would create a short position")
            new_qty = held - dq
            removed = (
                (cost * dq / held).quantize(
                    Decimal("0.00000001"), rounding=ROUND_HALF_EVEN
                )
                if cost is not None and held
                else Decimal(0)
            )
            new_cost = cost - removed if cost is not None else None
            entry("settlement_receivable", dn - df)
            entry("fees", df)
            if cost is None:
                entry("unverified_cost_disposal", -dn)
            else:
                entry("positions_cost", -removed)
                entry("realized_pnl", removed - dn)
            net = dn - df
            clearing = "settlement_receivable"
        if new_qty == 0:
            new_cost = Decimal(0)
        amount(format(new_qty, "f"))
        post(db, scope, "fill:" + event["event_id"], rows)
        db.execute(
            "INSERT OR REPLACE INTO managed_positions VALUES (?,?,?,?,?,?)",
            (
                scope.tenant,
                scope.account,
                intent["instrument_id"],
                currency,
                format(new_qty, "f"),
                format(new_cost, "f") if new_cost is not None else None,
            ),
        )
        db.execute(
            "INSERT OR REPLACE INTO fill_accounting VALUES (?,?,?)",
            (client_id, str(notional), str(fee)),
        )
        settlement = dict(
            currency=currency,
            net_cash=format(net, "f"),
            clearing=clearing,
            trade_date=trade.isoformat(),
            settlement_date=settles.isoformat(),
            event_id=event["event_id"],
        )
        key = fingerprint(
            dict(tenant=scope.tenant, account=scope.account, settlement=settlement)
        )
        db.execute(
            "INSERT INTO managed_settlements VALUES (?,?,?,?,?,0)",
            (
                key,
                scope.tenant,
                scope.account,
                canonical(settlement),
                fingerprint(settlement),
            ),
        )


def confirm_settlement(db, scope, settlement_id, record_hash, as_of):
    row = db.execute(
        "SELECT body,sha,confirmed FROM managed_settlements WHERE tenant=? AND account=? AND id=?",
        (scope.tenant, scope.account, settlement_id),
    ).fetchone()
    if not row:
        raise PermissionError("Unknown account settlement")
    record = json.loads(row[0])
    if fingerprint(record) != row[1] or row[1] != record_hash:
        raise PermissionError("Settlement evidence mismatch")
    if date.fromisoformat(record["settlement_date"]) > as_of.date():
        raise PermissionError("Settlement not due")
    if row[2]:
        return "ALREADY_CONFIRMED"
    net = amount(record["net_cash"])
    entries = [
        dict(ledger="cash", currency=record["currency"], amount=str(net)),
        dict(ledger=record["clearing"], currency=record["currency"], amount=str(-net)),
    ]
    post(db, scope, "settle:" + settlement_id, entries)
    db.execute(
        "UPDATE managed_settlements SET confirmed=1 WHERE id=?", (settlement_id,)
    )
    return "CONFIRMED"


def marked_book(db, scope, marks, now, max_age, *, values=None):
    from datetime import datetime, timedelta
    from managed_accounts import identifier

    if (
        not isinstance(max_age, timedelta)
        or max_age <= timedelta(0)
        or now.utcoffset() is None
        or not isinstance(marks, dict)
    ):
        raise ValueError(
            "Explicit valuation time and positive freshness interval required"
        )
    if values is None:
        values = journal_values(db, scope, as_of=now.date())
    cash, settled, available = cash_state(db, scope, values=values)
    nav = cash.copy()
    lines = {}
    with localcontext() as ctx:
        ctx.prec = 60
        for symbol, currency, qty, cost in db.execute(
            "SELECT instrument,currency,quantity,cost FROM managed_positions WHERE tenant=? AND account=?",
            (scope.tenant, scope.account),
        ):
            quantity = amount(qty)
            if not quantity:
                continue
            mark = marks.get(symbol)
            if (
                not isinstance(mark, dict)
                or set(mark) != {"currency", "price", "observed", "source", "basis"}
                or mark["currency"] != currency
                or mark["basis"] != "unadjusted"
            ):
                raise ValueError("Exact unadjusted settlement-currency mark required")
            observed = mark["observed"]
            price = amount(mark["price"])
            if (
                price <= 0
                or not isinstance(observed, datetime)
                or observed.utcoffset() is None
                or not timedelta(0) <= now - observed <= max_age
            ):
                raise ValueError("Invalid, stale or future mark")
            value = quantity * price
            nav[currency] = nav.get(currency, Decimal(0)) + value
            lines[symbol] = dict(
                quantity=qty,
                currency=currency,
                price=str(price),
                value=str(value),
                unrealized=None if cost is None else str(value - amount(cost)),
                observed=observed.isoformat(),
                source=identifier(mark["source"]),
            )
    if marks.keys() != lines.keys():
        raise ValueError("Unexpected marks")

    def strings(values):
        return {key: str(value) for key, value in values.items()}

    return dict(
        as_of=now.isoformat(),
        positions=lines,
        nav=strings(nav),
        cash=strings(cash),
        settled=strings(settled),
        available=strings(available),
    )


def valuation_report(db, scope, marks, now, base_currency, fx):
    """Spot translation only. Income and realized results stay in native currency."""
    from datetime import timedelta
    from managed_boundary import cash_nav
    from managed_accounts import identifier

    if base_currency not in ("USD", "EUR", "GBP", "UGX") or not isinstance(fx, dict):
        raise ValueError("Supported reporting currency and direct FX required")
    values = journal_values(db, scope, as_of=now.date())
    book = marked_book(db, scope, marks, now, timedelta(minutes=5), values=values)
    currencies = set(book["nav"])
    if set(fx) != {(c, base_currency) for c in currencies if c != base_currency}:
        raise ValueError("One direct FX quote per foreign currency required")
    components = {}
    total = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 60
        for code in sorted(currencies):
            quote = fx.get((code, base_currency))
            if code != base_currency:
                if not isinstance(quote, dict) or set(quote) != {
                    "source",
                    "as_of",
                    "rate",
                }:
                    raise ValueError("Exact direct FX evidence required")
                identifier(quote["source"])
                identifier(quote["as_of"])
            rate = cash_nav({code: "1"}, base_currency, fx, now=now)
            ledger = {k: v for (k, c), v in values.items() if c == code}
            positions = [r for r in book["positions"].values() if r["currency"] == code]
            market = sum(
                (Decimal(r["quantity"]) * Decimal(r["price"]) for r in positions),
                Decimal(0),
            )
            cash = sum(
                (
                    ledger.get(k, Decimal(0))
                    for k in ("cash", "trade_payable", "settlement_receivable")
                ),
                Decimal(0),
            )
            nav = Decimal(book["nav"][code])
            if cash + market != nav or cash != Decimal(book["cash"].get(code, "0")):
                raise ValueError("Native NAV reconciliation failed")
            known = all(r["unrealized"] is not None for r in positions)
            unrealized = (
                sum((Decimal(r["unrealized"]) for r in positions), Decimal(0))
                if known
                else None
            )
            if (
                known
                and not ledger.get("unverified_cost_disposal")
                and market - unrealized != ledger.get("positions_cost", Decimal(0))
            ):
                raise ValueError("Position cost differs from accounting journal")
            contribution = nav * rate
            total += contribution
            components[code] = dict(
                ledger={k: str(v) for k, v in sorted(ledger.items())},
                market_value=str(market),
                unrealized=str(unrealized) if known else None,
                realized=None
                if ledger.get("unverified_cost_disposal")
                else str(-ledger.get("realized_pnl", Decimal(0))),
                gross_income=str(
                    -sum(
                        ledger.get(k, Decimal(0))
                        for k in ("dividend", "coupon", "interest")
                    )
                ),
                expenses_and_withholding=str(
                    sum(
                        ledger.get(k, Decimal(0))
                        for k in ("fees", "custody_fee", "withholding_tax")
                    )
                ),
                fx_direction=f"{base_currency} per {code}",
                fx_quote=quote,
                rate=str(rate),
                base_value=str(contribution),
            )
        check = sum(
            (
                Decimal(row["market_value"]) * Decimal(row["rate"])
                for row in components.values()
            ),
            Decimal(0),
        )
        check += sum(
            (
                Decimal(book["cash"].get(c, "0")) * Decimal(row["rate"])
                for c, row in components.items()
            ),
            Decimal(0),
        )
        if total != check:
            raise ValueError("Translated NAV reconciliation failed")
        for code, row in components.items():
            row["capital_fraction"] = (
                str(Decimal(row["base_value"]) / total) if total > 0 else None
            )
            row["fx_down_20pct_nav_change"] = (
                str(-Decimal(row["base_value"]) * Decimal("0.20"))
                if code != base_currency
                else "0"
            )
    return dict(
        mode="PAPER",
        execution_enabled=False,
        promotion_enabled=False,
        base_currency=base_currency,
        base_nav=str(total),
        native=book,
        components=components,
        stress_basis="Hypothetical 20% fall in each foreign settlement currency separately, fixed local prices. Economic look-through unavailable.",
        accounting_basis="Unadjusted market prices. Native cumulative journal amounts. Spot NAV before conversion costs.",
    )
