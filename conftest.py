"""Shared deterministic fixtures for the publication and pilot suites."""

import pytest


@pytest.fixture
def data():
    r = dict(
        weeks=52,
        timing="test",
        total_return=0.0379,
        invested_pnl=0.03,
        cash_interest=0.01,
        trading_costs=0.0021,
        max_drawdown=-0.05,
        longest_underwater_weeks=3,
        mean_opening_cash=0.5,
        risky_dollars_traded_per_initial_dollar=1.1,
        worst_week=-0.03,
        weekly_expected_shortfall=0.02,
        annualized_volatility=0.07,
        tail_convention="Test only",
    )
    rows = [
        dict(status="HISTORICAL_DIAGNOSTIC", label="Candidate", result=r),
        dict(
            status="HISTORICAL_DIAGNOSTIC",
            label="USD cash proxy",
            result=dict(
                r,
                total_return=0.0394,
                cash_interest=0.0394,
                invested_pnl=0,
                trading_costs=0,
            ),
        ),
    ]
    p = dict(
        allocations=[
            dict(symbol="CASH", weight=1, risk_share=0, justification="Test cash only")
        ],
        estimated_volatility=0,
        mandate_benchmarks=dict(cash_status="DATED_TREASURY_PROXY", rows=rows),
        projections={
            "4": dict(
                weeks=4,
                p05_return=-0.1,
                median_return=0,
                p95_return=0.1,
                loss_frequency=0.5,
            )
        },
        declared_shocks={"Stress": 0},
    )
    t = dict(
        run_id="b" * 64,
        market_session="2026-01-02",
        execution_enabled=False,
        artifact_integrity_verified=True,
        evaluation=dict(
            start="2026-01-01",
            end="2026-01-02",
            sessions=2,
            cost_bps=15,
            cash_yield=0,
            freeze_date="2025-12-30",
        ),
        strategies=[
            dict(
                name="test",
                history=[["2026-01-01", 1, 0], ["2026-01-02", 1, 0]],
                metrics=dict(cagr=0, total_return=0, volatility=0, max_drawdown=0),
            )
        ],
        benchmarks=[],
        classifier=dict(
            evaluation_brier=dict(model=0.8, baseline=0.7),
            evaluation_mature_forecasts=2,
        ),
    )
    return dict(
        training=t,
        weekly=dict(
            research_id="a" * 64,
            market_session="2026-01-02",
            candidates=dict(aggregate=p),
        ),
        review={"decision": "TEST"},
        forecast=dict(
            regimes=list("abcd"),
            prediction=dict(probabilities=[0.25] * 4, baseline=[0.25] * 4),
            strict_full_input_available=False,
        ),
        stale=True,
    )
