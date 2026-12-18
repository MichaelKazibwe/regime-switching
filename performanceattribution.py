import pandas as pd

# ============================================================
# PERFORMANCE ATTRIBUTION
# ============================================================

class PerformanceAttribution:

    def contribution(
        self,
        weights,
        returns
    ):

        contributions = (

            weights
            *
            returns
        )

        return contributions

    def summary(
        self,
        weights,
        returns
    ):

        contrib = (
            self.contribution(
                weights,
                returns
            )
        )

        return pd.DataFrame({

            "weight":
                weights,

            "return":
                returns,

            "contribution":
                contrib
        })

    def allocation_selection(self, portfolio_weights, benchmark_weights, portfolio_returns, benchmark_returns):
        """Brinson–Fachler effects linked to cumulative portfolio-minus-benchmark wealth.

        Supply common-currency simple returns and opening weights for the same
        exhaustive groups on each valuation date. Include cash and any explicit costs
        in the supplied return convention. All group returns must be observable or
        explicitly assigned by the caller, including groups held in just one arm.
        """
        import numpy as np

        axes = portfolio_weights
        for frame in (benchmark_weights, portfolio_returns, benchmark_returns):
            if not axes.index.equals(frame.index) or not axes.columns.equals(frame.columns):
                raise ValueError("Attribution requires identical dates and group axes")
        if (axes.empty or not axes.index.is_unique or not axes.index.is_monotonic_increasing
                or not axes.columns.is_unique):
            raise ValueError("Attribution requires nonempty, unique chronological observations")
        weights = (portfolio_weights, benchmark_weights)
        returns = (portfolio_returns, benchmark_returns)
        if any(not np.isfinite(frame.to_numpy(dtype=float)).all() for frame in (*weights, *returns)):
            raise ValueError("Complete finite attribution observations required")
        if any((frame < 0).any().any() or not np.allclose(frame.sum(axis=1), 1., atol=1e-10, rtol=0.)
               for frame in weights):
            raise ValueError("Attribution requires fully funded long-only weights")
        if any((frame < -1).any().any() for frame in returns):
            raise ValueError("Simple group returns cannot fall below minus one")

        portfolio = self.contribution(portfolio_weights, portfolio_returns).sum(axis=1)
        benchmark = self.contribution(benchmark_weights, benchmark_returns).sum(axis=1)
        if (portfolio <= -1).any() or (benchmark <= -1).any():
            raise ValueError("Both arms must retain positive period-end wealth")
        excess_weights = portfolio_weights-benchmark_weights
        group_active_returns = portfolio_returns-benchmark_returns
        effects = {
            "allocation": excess_weights*benchmark_returns.sub(benchmark, axis=0),
            "selection": benchmark_weights*group_active_returns,
            "interaction": excess_weights*group_active_returns,
        }
        opening_portfolio_wealth = (1+portfolio).cumprod().shift(fill_value=1.)
        closing_benchmark_wealth = (1+benchmark).cumprod()
        # Each period's contribution enters at portfolio opening wealth and then
        # compounds at benchmark returns through all subsequent periods.
        link = opening_portfolio_wealth*closing_benchmark_wealth.iloc[-1]/closing_benchmark_wealth
        linked = pd.DataFrame({name: group_effect.mul(link, axis=0).sum(axis=0)
                               for name, group_effect in effects.items()})
        difference = float((1+portfolio).prod()-(1+benchmark).prod())
        if not np.isclose(linked.to_numpy().sum(), difference, atol=1e-9, rtol=1e-8):
            raise ArithmeticError("Linked effects do not reconcile to active wealth")
        return dict(active_wealth_difference=difference, effects_by_group=linked.to_dict(orient="index"),
                    periods=len(portfolio), method="BRINSON_FACHLER_COMPOUNDED_ACTIVE_WEALTH")
