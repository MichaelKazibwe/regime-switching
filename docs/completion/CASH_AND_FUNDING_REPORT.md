# Cash and funding

The USD proxy compounds to 3.944127% over 52 weeks. The aggregate actually earns 1.287958 percentage points of interest on changing opening balances. Applying 4% to the rounded last simulated fill of 54.06% gives 2.1624 percentage points for a static year. Adding that amount to a dated-carry result would double count interest.

test_replayed_illustration_not_an_account reproduces a USD 11,764.42 shortfall, reduced to USD 11,505.63 under assumed ladder terms. Neither case meets all withdrawals. Obtain bank balances, reserved amounts, signed payment dates, settlement calendars and executable net quotes before treating the liability schedule as funded.

## Cash-sensitive weekly projections

weekly_carry_review.py uses the sealed December 24 weekly snapshot and the latest eligible December 22 three-month reference observation of 4.45% annualised. It applies the existing portfolio_benchmarks.cash_rate_sensitivities convention over seven-day intervals and reuses weekly_portfolios.projections. This is an assumed path, not a series of future quotes. The controls preserve the four published zero-yield projections. The same seed 187 drives 1,000 four-week block paths through 156 weeks at 15 and 40 bp and four cash assumptions, giving 32 sets of estimates.

| Proposal | Median paired change at 52 weeks, flat opening yield versus zero at 15 bp |
|---|---:|
| Short | +244.0 bp |
| Medium | +226.5 bp |
| Long | +213.1 bp |
| Aggregate | +226.5 bp |

These are hypothetical carry effects. The realised return and proposal records remain unchanged. The two other sensitivities shift the opening annual rate by minus or plus 200 bp. Account rates, tax, liquidity restrictions and signed liability terms remain outstanding.
