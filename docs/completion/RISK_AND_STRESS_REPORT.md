# Risk forecasts and declared stresses

Squared forecast errors use weekly equal-basket variance versus squared next-week innovation. Each of 52 origins uses 104 prior observations. Small MSE differences do not establish superiority for a constrained portfolio.

| Covariance | Mean squared error | Worst condition number |
|---|---|---|
| diagonal_30 | 1.745078e-07 | 608270.9 |
| ewma_26 | 1.733164e-07 | 1441447.0 |
| ledoit_wolf | 1.724577e-07 | 118.3 |
| oas | 1.720655e-07 | 183.5 |
| sample | 1.716353e-07 | 1005983.2 |
| winsorized | 1.738673e-07 | 904743.4 |

Hypothetical group shocks to the latest refit, before fees. These are not event probabilities.

| Horizon | Shock | Change |
|---|---|---|
| aggregate | Growth slowdown | 1.102% |
| aggregate | Inflation and rate shock | -6.638% |
| aggregate | Liquidity crisis | -3.816% |
| long | Growth slowdown | 0.864% |
| long | Inflation and rate shock | -6.908% |
| long | Liquidity crisis | -4.309% |
| medium | Growth slowdown | 1.102% |
| medium | Inflation and rate shock | -6.638% |
| medium | Liquidity crisis | -3.816% |
| short | Growth slowdown | 1.497% |
| short | Inflation and rate shock | -6.275% |
| short | Liquidity crisis | -3.095% |
