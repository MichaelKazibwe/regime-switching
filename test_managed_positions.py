from datetime import timedelta
import hashlib
import hmac
import pytest
from test_managed_execution import system, NOW, adapter, prepare  # noqa: F401
from strategy_integrity import canonical
from ibkr_paper_orders import IBKRPaperOrders, GatewayPaperWriter
from test_managed_execution import Reader


def sign(e, p):
    return hmac.new(e.key, canonical(p).encode(), hashlib.sha256).hexdigest()


def fill(e, t, a, broker_id, event_id, quantity, notional, fee="0", status="FILLED"):
    return e.event(
        t,
        a,
        dict(
            tenant=a.tenant,
            account=a.account,
            event_id=event_id,
            broker_id=broker_id,
            status=status,
            cumulative_filled=quantity,
            cumulative_notional=notional,
            cumulative_fee=fee,
            trade_date="2026-11-02",
            settlement_date="2026-11-03",
        ),
    )


def bought(s):
    e, t, a, *_ = s
    prepare(s)
    e.dispatch(t, a, "one", adapter(lambda *_: [dict(order_id="99")]))
    fill(e, t, a, "99", "buy", "2", "200")
    book = e.account_book(t, a)
    e.reconcile(t, a, book, book)
    return book


def test_partial_costs_fees_and_explicit_settlement_are_atomic(system):  # noqa: F811
    e, t, a, *_ = system
    prepare(system)
    e.dispatch(t, a, "one", adapter(lambda *_: [dict(order_id="99")]))
    fill(e, t, a, "99", "part", "1", "100", "1", status="PARTIAL")
    book = e.account_book(t, a)
    assert book["positions"] == {"123": "1"} and book["available_cash"]["USD"] == "199"
    fill(e, t, a, "99", "full", "2", "200", "1.5")
    book = e.account_book(t, a)
    assert book["cash"]["USD"] == "98.5" and book["settled_cash"]["USD"] == "300"
    with e.store.connect() as db:
        settlements = db.execute(
            "SELECT id,sha FROM managed_settlements ORDER BY id"
        ).fetchall()
    p = {
        **system[-2],
        "settlement_id": settlements[0][0],
        "settlement_hash": settlements[0][1],
    }
    with pytest.raises(PermissionError, match="not due"):
        e.confirm_settlement(t, a, p, sign(e, p))
    later = NOW + timedelta(days=1)
    principal = e.sessions.resolve(t, now=NOW)
    token = e.sessions.issue(principal, now=later)
    for sid, sha in settlements:
        p = {
            **system[-2],
            "issued_at": later.isoformat(),
            "expires_at": (later + timedelta(minutes=5)).isoformat(),
            "settlement_id": sid,
            "settlement_hash": sha,
        }
        assert e.confirm_settlement(token, a, p, sign(e, p), now=later) == "CONFIRMED"
        assert (
            e.confirm_settlement(token, a, p, sign(e, p), now=later)
            == "ALREADY_CONFIRMED"
        )
    assert e.account_book(token, a, now=later)["settled_cash"]["USD"] == "98.5"


def test_reduce_only_sell_cannot_short_or_reuse_unsettled_proceeds(system):  # noqa: F811
    e, t, a, c, q, p, sig = system
    bought(system)
    with pytest.raises(PermissionError):
        e.prepare(t, a, "short", c, q, "3", p, sig, side="SELL", reduce_only=True)
    with pytest.raises(PermissionError):
        e.prepare(t, a, "not-reduce", c, q, "1", p, sig, side="SELL")
    e.prepare(t, a, "sell", c, q, "2", p, sig, side="SELL", reduce_only=True)
    transport = adapter(lambda *_: [dict(order_id="100")])
    e.dispatch(t, a, "sell", transport)
    fill(e, t, a, "100", "sale", "2", "199.98", "1")
    book = e.account_book(t, a)
    assert book["positions"] == {} and book["available_cash"]["USD"] == "100"
    e.reconcile(t, a, book, book)
    with pytest.raises(PermissionError, match="Settled cash"):
        e.prepare(t, a, "rebuy", c, q, "2", p, sig)


def test_pending_sells_reserve_holdings(system):  # noqa: F811
    e, t, a, c, q, p, sig = system
    bought(system)
    e.prepare(t, a, "sale1", c, q, "1", p, sig, side="SELL", reduce_only=True)
    with pytest.raises(PermissionError):
        e.prepare(t, a, "sale2", c, q, "2", p, sig, side="SELL", reduce_only=True)


def test_invalid_fill_rolls_back_position_journal_and_event(system):  # noqa: F811
    e, t, a, *_ = system
    prepare(system)
    e.dispatch(t, a, "one", adapter(lambda *_: [dict(order_id="99")]))
    with pytest.raises(ValueError, match="limit"):
        fill(e, t, a, "99", "bad", "1", "101", status="PARTIAL")
    assert e.account_book(t, a)["positions"] == {}
    with e.store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM broker_events").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM managed_settlements").fetchone()[0] == 0


def test_real_paper_writer_cannot_accept_simulation(system):  # noqa: F811
    e, t, a, *_ = system
    prepare(system)
    writer = GatewayPaperWriter("DU123")
    with pytest.raises(PermissionError, match="Synthetic"):
        e.dispatch(t, a, "one", IBKRPaperOrders("DU123", Reader(), writer))


def test_production_authorization_is_required_and_bound_to_exact_order(
    system,  # noqa: F811
    monkeypatch,  # noqa: F811
):  # noqa: F811
    from authorizedorderintent import AuthorizedOrderIntent
    from test_phase_iv_i_authorized_order_intent import _make_authorization
    from order import Order

    e, t, a, c, q, p, _ = system
    e.simulation_only = False
    with pytest.raises(PermissionError, match="provider"):
        e.prepare(t, a, "risk", c, q, "2", p, sign(e, p))
    order = Order("SPY", "BUY", 2, order_id="risk", order_type="LIMIT", limit_price=100)
    artifact = AuthorizedOrderIntent.from_authorization(_make_authorization(), order)
    e.authorization_reader = lambda _: artifact
    p = {**p, "instrument_symbol": "SPY", "instrument_id": "123"}
    with pytest.raises(PermissionError, match="portfolio risk provider"):
        e.prepare(t, a, "risk", c, q, "2", p, sign(e, p))
    # This test isolates immutable production authorization; measured portfolio
    # evidence has its own fail-closed provider tests and is never fabricated here.
    monkeypatch.setattr(e, "_portfolio_envelope", lambda *_: None)
    from writer_fencing import claim

    e.writer_lease = claim(e.store, a, "test-process", now=NOW)
    assert e.prepare(t, a, "risk", c, q, "2", p, sign(e, p)) == "PAPER_QUEUED"
    changed = AuthorizedOrderIntent.from_authorization(
        _make_authorization(),
        Order("SPY", "BUY", 3, order_id="risk", order_type="LIMIT", limit_price=100),
    )
    e.authorization_reader = lambda _: changed
    with pytest.raises(PermissionError, match="dimensions"):
        e.dispatch(t, a, "risk", adapter(lambda *_: None))


def test_fee_headroom_is_reserved_and_overrun_records_truth_then_freezes(system):  # noqa: F811
    e, t, a, *_ = system
    with pytest.raises(PermissionError, match="Settled cash"):
        prepare(system, "all-cash", quantity="3")
    prepare(system)
    e.dispatch(t, a, "one", adapter(lambda *_: [dict(order_id="99")]))
    fill(e, t, a, "99", "fee-overrun", "2", "200", "3")
    assert e.account_book(t, a)["cash"]["USD"] == "97"
    with e.store.connect() as db:
        assert db.execute("SELECT frozen FROM accounts").fetchone()[0] == 1
        assert (
            db.execute("SELECT reason FROM managed_incidents").fetchone()[0]
            == "FEE_BUFFER_BREACH_REVIEW_REQUIRED"
        )


def test_journal_rejects_cross_currency_netting_on_write_and_replay():
    import sqlite3
    from managed_accounts import AccountScope
    from managed_positions import cash_state, post
    from strategy_integrity import fingerprint

    scope = AccountScope("fixture", "paper")
    entries = [
        dict(ledger="cash", currency="USD", amount="100"),
        dict(ledger="opening_capital", currency="EUR", amount="-100"),
    ]
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE journals (tenant, account, event, body, sha)")
        with pytest.raises(ValueError, match="separately"):
            post(db, scope, "opening", entries)
        assert db.execute("SELECT COUNT(*) FROM journals").fetchone()[0] == 0
        db.execute(
            "INSERT INTO journals VALUES (?,?,?,?,?)",
            (
                scope.tenant,
                scope.account,
                "legacy",
                canonical(entries),
                fingerprint(entries),
            ),
        )
        with pytest.raises(ValueError, match="separately"):
            cash_state(db, scope)


def test_marked_book_counts_unsettled_trade_once(system):  # noqa: F811
    e, t, a, *_ = system
    bought(system)
    mark = dict(
        currency="USD", price="105", observed=NOW, source="unit", basis="unadjusted"
    )

    def book(marks):
        return e.marked_book(t, a, marks, max_age=timedelta(minutes=5))

    result = book({"123": mark})
    assert result["nav"] == {"USD": "310"}
    assert result["positions"]["123"]["unrealized"] == "10"
    assert result["cash"] == {"USD": "100"} and result["settled"] == {"USD": "300"}
    for change in (
        dict(currency="EUR"),
        dict(price="0"),
        dict(observed=NOW + timedelta(seconds=1)),
        dict(observed=NOW - timedelta(minutes=6)),
        dict(basis="adjusted"),
    ):
        with pytest.raises(ValueError):
            book({"123": mark | change})
    with pytest.raises(ValueError):
        book({})


def test_paper_valuation_report_fx_and_scope(system):  # noqa: F811
    from managed_api import ManagedPaperAPI
    from strategy_integrity import fingerprint

    e, t, a, *_ = system
    bought(system)
    mark = dict(
        currency="USD", price="105", observed=NOW, source="unit", basis="unadjusted"
    )
    quote = dict(rate="3700", as_of=NOW.isoformat(), source="test quote")
    data = dict(marks={"123": mark}, base_currency="UGX", fx={("USD", "UGX"): quote})
    calls = []

    def read(scope):
        calls.append(scope)
        return data

    api = ManagedPaperAPI(
        e,
        instruments={},
        quote_reader=None,
        permit_reader=None,
        transport_reader=None,
        broker_reader=None,
        local_reader=None,
        valuation_reader=read,
    )
    request = dict(tenant=a.tenant, account=a.account, action="valuation", payload={})
    result = api.handle(t, request)
    assert result.pop("report_sha256") == fingerprint(result)
    assert result["base_nav"] == "1147000"
    assert result["native"]["nav"] == {"USD": "310"}
    usd = result["components"]["USD"]
    assert usd["unrealized"] == "10" and usd["market_value"] == "210"
    assert usd["fx_down_20pct_nav_change"] == "-229400.00"
    assert result["execution_enabled"] is result["promotion_enabled"] is False
    with pytest.raises(PermissionError):
        api.handle(t, request | dict(tenant="other"))
    with pytest.raises(ValueError):
        api.handle(t, request | dict(payload={"marks": {}}))
    assert calls == [a]
    for rates in (
        {},
        {("UGX", "USD"): quote},
        {("USD", "UGX"): quote | dict(as_of=(NOW - timedelta(minutes=6)).isoformat())},
    ):
        with pytest.raises(ValueError):
            e.valuation_report(t, a, **(data | dict(fx=rates)))
    with e.store.connect() as db:
        db.execute(
            "UPDATE managed_positions SET cost='199' WHERE tenant=? AND account=?",
            (a.tenant, a.account),
        )
    with pytest.raises(ValueError, match="Position cost"):
        api.handle(t, request)


def test_receipt_timing_and_native_income_report(system):  # noqa: F811
    from managed_accounts import Principal

    e, t, a, *_ = system
    bought(system)
    principal = Principal("journal", frozenset({(a.tenant, a.account, "journal")}))
    receipt = dict(
        source_id="dividend-1",
        kind="dividend",
        instrument="123",
        currency="USD",
        gross="10",
        withheld="2",
        paid_on=NOW.date(),
        as_of=NOW.date(),
        price_basis="unadjusted",
    )
    assert e.store.post_receipt(principal, a, **receipt) == "POSTED"
    assert e.store.post_receipt(principal, a, **receipt) == "ALREADY_POSTED"
    mark = dict(
        currency="USD", price="105", observed=NOW, source="unit", basis="unadjusted"
    )
    args = dict(marks={"123": mark}, base_currency="USD", fx={})
    result = e.valuation_report(t, a, **args)
    assert result["base_nav"] == "318"
    assert result["components"]["USD"]["gross_income"] == "10"
    assert result["components"]["USD"]["expenses_and_withholding"] == "2"
    assert result["components"]["USD"]["fx_down_20pct_nav_change"] == "0"
    later = NOW.date() + timedelta(days=1)
    e.store.post_receipt(
        principal,
        a,
        **(receipt | dict(source_id="dividend-2", paid_on=later, as_of=later)),
    )
    with pytest.raises(ValueError, match="Future cash"):
        e.account_book(t, a)
    with pytest.raises(ValueError, match="Future cash"):
        e.valuation_report(t, a, **args)
