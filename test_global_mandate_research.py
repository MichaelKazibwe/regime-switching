import json
from decimal import Decimal

import pytest

from global_mandate_research import PATH, load_research_policies
from global_research_evidence import CYCLE_FIELDS, compare_cycle
from strategy_integrity import strict_json


def test_distinct_research_allocations_and_unconfigured_mandates():
    data = load_research_policies()
    for row in data["policies"].values():
        assert sum(map(Decimal, row.values())) == 1
    assert sum(map(Decimal, data["growth_equity_regions"].values())) == Decimal(".65")
    assert data["mandates"]["pension_intergenerational"] is None
    assert data["mandates"]["public_institution"] is None
    assert data["execution_enabled"] is data["promotion_enabled"] is False


@pytest.mark.parametrize(("section", "key", "value", "message"), [
    ("growth_equity_regions", "japan", "0.06", "declared total"),
    ("private_multi_goal", "tactical", {"target": "0.05", "min": "0", "max": "0.04"}, "inside its band"),
    ("return_ensemble", "macro", "0.20", "declared total"),
])
def test_bad_policy_rejected(tmp_path, section, key, value, message):
    data = strict_json(PATH)
    data[section][key] = value
    path = tmp_path / "policy.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match=message):
        load_research_policies(path)


def test_cycle_reconciliation_fails_on_unrounded_difference_and_execution_flag():
    left = {key: {} for key in CYCLE_FIELDS}
    left.update(status="RESEARCH_BENCHMARK", execution_enabled=False, promotion_enabled=False,
                test={"total_return": .02538822})
    assert compare_cycle(left, left)["status"] == "MATCHED"
    assert compare_cycle(left, {**left, "test": {"total_return": .02538821}})["status"] == "MISMATCH"
    with pytest.raises(ValueError, match="Research-only"):
        compare_cycle(left, {**left, "promotion_enabled": True})


def test_private_multi_goal_ring_fences_payments_and_blocks_cross_currency_gap():
    from global_mandate_research import funded_research_plan

    inputs = dict(as_of="2026-12-22T12:00:00+00:00",
                  cash_accounts={"USD": {"opening_cash": 1200, "reserve": 100}},
                  obligations=[{"due": "2027-01-05", "currency": "USD", "amount": 100}])
    plan = funded_research_plan("private_investor", multi_goal=True, **inputs)
    assert Decimal(plan["allocations"]["USD"]["long_growth"]) == 550
    assert sum(map(Decimal, plan["allocations"]["USD"].values())) == 1000
    assert plan["execution_enabled"] is plan["promotion_enabled"] is False
    assert funded_research_plan("public_institution", **inputs)["status"] == "MANDATE_POLICY_REQUIRED"
    with pytest.raises(ValueError, match="private investors"):
        funded_research_plan("investment_firm", multi_goal=True, **inputs)
    inputs["obligations"].append({"due": "2027-02-01", "currency": "UGX", "amount": 500})
    blocked = funded_research_plan("private_investor", **inputs)
    assert blocked["status"] == "FUNDING_BLOCKED" and not blocked["allocations"]


def test_restricted_mix_and_currency_rounding():
    from pilot_funding import preview
    policy = load_research_policies()["policies"]["private_growth"]
    rows = {key: {"min": 0, "max": 10000} for key in policy}
    rows["global_equities"]["max"] = 5700
    inputs = dict(mandate="private_investor", multi_goal=False, tags=["Study", "Income"],
                  as_of="2026-12-22T00:00:00+00:00", settlement_buffer_days=0,
                  cash_accounts={"USD": dict(opening_cash=1200, reserve=100)},
                  obligations=[dict(due="2027-01-03", amount=100, currency="USD")],
                  editor=dict(method="closest_policy", rows=rows))
    plan = preview(inputs)["plan"]
    assert Decimal(plan["allocations"]["USD"]["global_equities"]) == 570
    for key in set(policy) - {"global_equities"}:
        assert Decimal(plan["research_weights"][key]) == Decimal(policy[key]) + Decimal(".01")
    assert sum(map(Decimal, plan["allocations"]["USD"].values())) == 1000
    assert not plan["execution_enabled"] and not plan["promotion_enabled"]
    with pytest.raises(ValueError):
        preview(inputs | dict(tags=["Income", "income"]))
    rows["global_equities"]["min"] = 5700
    with pytest.raises(ValueError, match="rounding"):
        preview(inputs | dict(cash_accounts={"UGX": dict(opening_cash=1, reserve=0)}, obligations=[]))
    rows["gold"]["min"] = 5000
    with pytest.raises(ValueError, match="feasible"):
        preview(inputs)


def test_manual_policy_and_mandate_restrictions():
    from global_mandate_research import bounded_policy
    config = load_research_policies()
    policy = "public_operating_treasury"
    rows = {k: dict(min=0, max=10000 if Decimal(v) else 0, weight=int(Decimal(v)*10000))
            for k, v in config["policies"][policy].items()}
    editor = dict(method="manual", rows=rows)
    assert Decimal(bounded_policy(config, policy, False, editor)["cash_bills"]) == Decimal(".85")
    rows["cash_bills"]["weight"] -= 1
    with pytest.raises(ValueError, match="100%"):
        bounded_policy(config, policy, False, editor)
    rows["global_equities"].update(max=1, weight=1)
    with pytest.raises(ValueError, match="eligibility"):
        bounded_policy(config, policy, False, editor)
    with pytest.raises(ValueError):
        bounded_policy(config, None, False, editor)
    horizons = {k: dict(min=0, max=10000) for k in config["private_multi_goal"]}
    with pytest.raises(ValueError, match="bands"):
        bounded_policy(config, "private_growth", True, dict(method="closest_policy", rows=horizons))


def test_revision_bound_research_profile(tmp_path):
    from pilot_funding import funding_request, preview
    inputs = dict(name="Reserve", mandate="private_investor", multi_goal=False,
                  as_of="2026-12-22T00:00:00+00:00", settlement_buffer_days=0,
                  cash_accounts={"USD": dict(opening_cash=1200, reserve=100)}, obligations=[])
    original = preview(inputs)
    profile = dict(objective="growth", base_currency="UGX", horizon_months=120, loss_limit_bps=1225)
    named = inputs | dict(profile=profile)
    result = preview(named)
    assert result["revision"] != original["revision"]
    assert result["plan"] == original["plan"]
    save = dict(action="save", inputs=named, revision=result["revision"])
    funding_request(tmp_path, save)
    opened = funding_request(tmp_path, dict(action="open", revision=result["revision"]))
    assert opened["inputs"]["profile"] == profile
    assert not opened["execution_enabled"] and not opened["promotion_enabled"]
    with pytest.raises(ValueError):
        funding_request(tmp_path, save | dict(inputs=inputs))
    for patch in (dict(objective="unknown"), dict(base_currency="XYZ"), dict(horizon_months=True),
                  dict(loss_limit_bps=-1), dict(loss_limit_bps=10001), dict(horizon_months=0),
                  dict(approved=True)):
        with pytest.raises(ValueError):
            preview(inputs | dict(profile=profile | patch))
