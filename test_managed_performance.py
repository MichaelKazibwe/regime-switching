from datetime import timedelta
from decimal import Decimal
import pytest
from managed_accounts import Principal
from managed_api import ManagedPaperAPI
from managed_performance import annual_irr
from test_managed_execution import system, NOW  # noqa: F401
from test_managed_positions import bought


def setup_history(fixture):
    e, _, a, *_ = fixture
    bought(fixture)
    p = Principal(
        "accountant",
        frozenset((a.tenant, a.account, x) for x in ("read", "journal", "seal_close")),
    )

    def close(days, price):
        stamp = NOW + timedelta(days=days)
        e.clock = lambda: stamp
        token = e.sessions.issue(p, now=stamp)
        mark = dict(
            currency="USD",
            price=price,
            observed=stamp,
            source="fixture",
            basis="unadjusted",
        )
        return e.valuation_report(
            token, a, marks={"123": mark}, base_currency="USD", fx={}, seal_close=True
        )

    def flow(days, kind, value):
        day = NOW.date() + timedelta(days=days)
        return e.store.post_receipt(
            p,
            a,
            source_id=f"{days}-{kind}",
            kind=kind,
            instrument="cash",
            currency="USD",
            gross=value,
            withheld="0",
            paid_on=day,
            as_of=day,
            price_basis="unadjusted",
        )

    def history():
        token = e.sessions.issue(p, now=e.clock())
        return e.performance_report(token, a, "USD")

    return close, flow, history


def test_observed_cash_flow_returns_and_immutable_closes(system):  # noqa: F811
    close, flow, history = setup_history(system)
    assert history()["status"] == "INSUFFICIENT_OBSERVED_CLOSES"
    assert close(0, "100") == close(0, "100")
    with pytest.raises(ValueError, match="immutable"):
        close(0, "101")
    with pytest.raises(ValueError, match="sealed"):
        flow(0, "deposit", "20")
    with pytest.raises(ValueError, match="available"):
        flow(1, "withdrawal", "101")
    assert flow(182, "deposit", "100") == "POSTED"
    close(182, "115")
    assert flow(182, "deposit", "100") == "ALREADY_POSTED"
    close(365, "136.5")
    report = history()
    assert Decimal(report["time_weighted_return"]) == Decimal(".21")
    assert Decimal(report["annualized_time_weighted_return"]) == Decimal(".21")
    rate = report["annual_money_weighted_return"]
    assert 300 * (1 + rate) + 100 * (1 + rate) ** (183 / 365) == pytest.approx(473)
    assert [Decimal(r["net_gain"]) for r in report["periods"]] == [30, 43]
    assert report["execution_enabled"] is False
    assert report["report_sha256"] == history()["report_sha256"]


def test_missing_flow_date_blocks_return(system):  # noqa: F811
    close, flow, history = setup_history(system)
    close(0, "100")
    flow(1, "deposit", "50")
    close(2, "100")
    assert history()["status"] == "MISSING_FLOW_DATE_VALUATION"


def test_read_only_performance_and_seal_grants(system):  # noqa: F811
    e, t, a, *_ = system
    api = ManagedPaperAPI(
        e,
        instruments={},
        quote_reader=None,
        permit_reader=None,
        transport_reader=None,
        broker_reader=None,
        local_reader=None,
    )
    request = dict(
        tenant=a.tenant,
        account=a.account,
        action="performance",
        payload=dict(base_currency="USD"),
    )
    assert api.handle(t, request)["observations"] == 0
    with pytest.raises(PermissionError):
        api.handle(t, request | dict(action="seal_close", payload={}))
    with pytest.raises(PermissionError):
        api.handle(t, request | dict(account="other"))
    with pytest.raises(ValueError):
        api.handle(t, request | dict(payload=dict(base_currency="USD", closes=[])))


def test_ambiguous_irr_is_not_selected():
    flows = [
        (NOW.date() + timedelta(days=365 * i), Decimal(x))
        for i, x in enumerate((-100, 230, -132))
    ]
    assert annual_irr(flows) == (None, "NON_CONVENTIONAL_CASH_FLOWS")


def test_income_costs_references_and_recovery(system, tmp_path):  # noqa: F811
    from managed_disaster_recovery import backup, restore
    from managed_performance import performance
    import sqlite3

    e, _, a, *_ = system
    close, flow, history = setup_history(system)
    close(0, "100")
    flow(365, "interest", "12")
    flow(365, "custody_fee", "3")
    close(365, "100")
    result = history()
    assert Decimal(result["time_weighted_return"]) == Decimal(".03")
    assert Decimal(result["return_before_recorded_costs_and_withholding"]) == Decimal(
        ".04"
    )
    assert result["annual_money_weighted_return"] == pytest.approx(0.03)
    assert result["real_return"] is None and result["active_return"] is None
    day = e.clock()

    def series(level):
        return dict(
            currency="USD",
            index_id="fixture",
            source="test",
            observations={
                str(NOW.date()): dict(level="100", published_at=NOW.isoformat()),
                str(day.date()): dict(level=level, published_at=day.isoformat()),
            },
        )

    refs = dict(benchmark=series("105"), inflation=series("102"))
    backup(e.store.path, tmp_path / "copy")
    restore(tmp_path / "copy", tmp_path / "recovered")
    with sqlite3.connect(tmp_path / "recovered/managed.sqlite3") as db:
        assert performance(db, a, "USD", day) == result
        calculated = performance(db, a, "USD", day, refs)
        assert Decimal(calculated["active_return"]) == Decimal("-.02")
        assert float(calculated["real_return"]) == pytest.approx(1.03 / 1.02 - 1)
        refs["inflation"]["observations"][str(day.date())]["published_at"] = (
            day + timedelta(seconds=1)
        ).isoformat()
        with pytest.raises(ValueError, match="publication"):
            performance(db, a, "USD", day, refs)


def test_withdrawal_does_not_create_drawdown(system):  # noqa: F811
    close, flow, history = setup_history(system)
    close(0, "100")
    flow(1, "withdrawal", "50")
    close(1, "100")
    report = history()
    assert Decimal(report["time_weighted_return"]) == 0
    assert Decimal(report["observed_max_drawdown"]) == 0
    assert report["annual_money_weighted_return"] is None
    assert report["irr_status"] == "UNDER_ONE_YEAR"


def test_dashboard_reads_only_assigned_snapshot(system, tmp_path):  # noqa: F811
    from pilot_history import private_history
    import json
    from managed_disaster_recovery import backup

    e, _, a, *_ = system
    close, flow, history = setup_history(system)
    close(0, "100")
    flow(1, "interest", "3")
    close(1, "100")
    root = tmp_path / "paper-history"
    backup(e.store.path, root)
    (root / "bindings.json").write_text(
        json.dumps(
            {"one": dict(tenant=a.tenant, account=a.account, base_currency="USD")}
        )
    )
    assert private_history(tmp_path, "one") == history()
    assert private_history(tmp_path, "two")["status"] == "NO_ASSIGNED_PAPER_HISTORY"
    with (root / "managed.sqlite3").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="backup mismatch"):
        private_history(tmp_path, "one")


def test_private_references_are_bound_to_account_and_backup(system, tmp_path):  # noqa: F811
    import json
    from managed_disaster_recovery import backup
    from pilot_history import private_history
    from strategy_integrity import fingerprint

    e, _, scope, *_ = system
    close, flow, _ = setup_history(system)
    close(0, "100")
    flow(1, "interest", "3")
    close(1, "100")
    root = tmp_path / "paper-history"
    evidence = backup(e.store.path, root)
    binding = dict(tenant=scope.tenant, account=scope.account, base_currency="USD")

    def index(level):
        return dict(
            currency="USD",
            index_id="test",
            source="fixture",
            observations={
                str(NOW.date()): dict(level="100", published_at=NOW.isoformat()),
                str(e.clock().date()): dict(
                    level=level, published_at=e.clock().isoformat()
                ),
            },
        )

    record = dict(
        **binding,
        backup_sha256=evidence["sha256"],
        series=dict(benchmark=index("102"), inflation=index("101")),
    )

    def assign(data):
        digest = fingerprint(data)
        (root / (digest + ".json")).write_text(json.dumps(data))
        (root / "bindings.json").write_text(
            json.dumps({"one": binding | dict(reference_sha256=digest)})
        )

    assign(record)
    result = private_history(tmp_path, "one")
    assert Decimal(result["active_return"]) == Decimal("-.01")
    assert Decimal(result["real_return"]) == 0
    assert private_history(tmp_path, "other")["status"] == "NO_ASSIGNED_PAPER_HISTORY"
    for patch in (
        dict(account="other"),
        dict(backup_sha256="b" * 64),
        dict(base_currency="GBP"),
    ):
        assign(record | patch)
        with pytest.raises(ValueError, match="mismatch"):
            private_history(tmp_path, "one")
    assign(record)
    (root / (fingerprint(record) + ".json")).write_text("{}")
    with pytest.raises(ValueError, match="mismatch"):
        private_history(tmp_path, "one")
