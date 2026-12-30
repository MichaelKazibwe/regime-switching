# Matched 52-week comparisons

All control net returns reproduce the sealed values. Challenger history was reused. No selection-adjusted or independent holdout claim.

| Study | total_return | annualized_volatility | max_drawdown | excess_cash | excess_mandate |
|---|---|---|---|---|---|
| short-control | 3.2219% | 0.5965% | -0.3537% | -0.7223% | -0.3819% |
| short-cash_aware | 3.9441% | 0.0416% | 0.0000% | 0.0000% | 0.3404% |
| short-unshrunk_cash_aware | 4.2792% | 3.6271% | -2.8732% | 0.3351% | 0.6755% |
| medium-control | 2.8606% | 1.2149% | -0.9662% | -1.0835% | -1.2966% |
| medium-cash_aware | 3.9441% | 0.0416% | 0.0000% | 0.0000% | -0.2131% |
| medium-unshrunk_cash_aware | 3.8705% | 6.5662% | -5.3230% | -0.0736% | -0.2867% |
| long-control | 2.5487% | 1.3927% | -1.1820% | -1.3955% | -2.5572% |
| long-cash_aware | 3.9441% | 0.0416% | 0.0000% | 0.0000% | -1.1617% |
| long-unshrunk_cash_aware | 2.5666% | 9.4485% | -7.8488% | -1.3776% | -2.5393% |
| aggregate-control | 3.4549% | 1.2247% | -0.8954% | -0.4892% | 0.0486% |

Paired circular block resampling of net return differences against the same horizon control. Seed 20261230. Each interval spans the 5th to 95th percentiles over 1,000 resamples. A 26-week block leaves only two full blocks.

| Arm | Weeks per block | Low | Median | High |
|---|---|---|---|---|
| long-cash_aware | 13 | -0.131% | 1.418% | 2.873% |
| long-cash_aware | 26 | 0.557% | 1.395% | 2.249% |
| long-cash_aware | 4 | -1.153% | 1.476% | 3.965% |
| long-cash_aware | 8 | -0.669% | 1.489% | 3.319% |
| long-unshrunk_cash_aware | 13 | -8.356% | -0.363% | 9.347% |
| long-unshrunk_cash_aware | 26 | -4.375% | 0.018% | 4.910% |
| long-unshrunk_cash_aware | 4 | -12.281% | -0.250% | 13.686% |
| long-unshrunk_cash_aware | 8 | -11.257% | -0.140% | 12.666% |
| medium-cash_aware | 13 | -0.268% | 1.107% | 2.489% |
| medium-cash_aware | 26 | 0.352% | 1.084% | 1.825% |
| medium-cash_aware | 4 | -1.116% | 1.077% | 3.419% |
| medium-cash_aware | 8 | -0.748% | 1.108% | 2.940% |
| medium-unshrunk_cash_aware | 13 | -4.605% | 0.698% | 7.623% |
| medium-unshrunk_cash_aware | 26 | -1.927% | 1.032% | 4.201% |
| medium-unshrunk_cash_aware | 4 | -7.602% | 0.778% | 10.625% |
| medium-unshrunk_cash_aware | 8 | -6.864% | 0.931% | 9.477% |
| short-cash_aware | 13 | 0.111% | 0.711% | 1.406% |
| short-cash_aware | 26 | 0.351% | 0.720% | 1.127% |
| short-cash_aware | 4 | -0.410% | 0.739% | 1.847% |
| short-cash_aware | 8 | -0.123% | 0.721% | 1.512% |
| short-unshrunk_cash_aware | 13 | -2.366% | 0.939% | 5.008% |
| short-unshrunk_cash_aware | 26 | -0.825% | 1.100% | 2.992% |
| short-unshrunk_cash_aware | 4 | -3.996% | 0.894% | 6.565% |
| short-unshrunk_cash_aware | 8 | -3.764% | 1.005% | 5.935% |
