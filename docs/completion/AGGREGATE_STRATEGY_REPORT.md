# Adaptive aggregate

Net return of 3.4549% exceeds the equal mix by about 4.9 bp and trails dated USD cash by about 48.9 bp. Trading consumed 43.56 bp of initial capital. The observed equal-mix spread falls short of a 50 bp research hurdle. Aggregate turnover includes underlying trades. It is not a standalone estimate of switching cost.

Use the synchronized weekly sleeve covariance and excess means in diagnostics.json as historical diagnostics. A reallocation experiment must refit on prior observations only. Reusing these full-window means to allocate within the same year would introduce look-ahead. No new aggregate is promoted.

The final simulated fill carried 54.06% cash. The subsequent refit proposes 49.32% cash through its underlying holdings and roughly 99.98% medium, 0.02% long and zero short or separate cash sleeve. A zero separate reserve can coexist with substantial embedded cash. The refit has no subsequent return in this window.

## Sequential challenger study

causal_sleeve_review.py consumes the 52 verified weekly control paths and checks them against sealed net returns. It estimates on the preceding 26 weekly excess observations and fills at the following close. The first 26 observations are warm-up. The final 26 dates from 2 July through 24 December 2026 start from cash. The first evaluation interval earns cash before the first fill. No new prospective data is claimed.

The grid contains 286 nonnegative mixes of short, medium, long and separate cash in 10% steps. Weekly utility subtracts six times variance, half a conventional mean standard error, a squared stability charge and a switching regulariser. The switching term uses prior target mix. It is not a fee debit. The independent ledger nets the underlying asset trades, charges once against drifted holdings and accrues dated idle cash. The 40 bp case holds the 15 bp study decisions fixed. The legacy comparator also restarts from cash but retains its previously determined targets.

| Arm | Net at 15 bp | Net at 40 bp | Limit check |
|---|---:|---:|---|
| Adaptive | 2.0455% | 2.0455% | Passed tested constraints |
| Without switching regulariser | 2.0455% | 2.0455% | Passed tested constraints |
| USD proxy | 2.0455% | 2.0455% | Reference |
| Frozen aggregate targets | 1.4502% | 0.9835% | Passed tested constraints |
| Equal sleeve targets | 1.3012% | 1.1186% | Failed on 14 fills |

The equal mix breaches the independent 35% asset contribution limit 14 times. No relaxation was applied. Its counterfactual path is reported solely for diagnosis. This does not establish a breach in the separately published annual comparison. Despite a 74.43 bp spread versus this research benchmark at 15 bp, the adaptive arm only reproduces cash. The adjusted lower bound on mean weekly improvement versus the equal mix is negative, with adjusted p about 0.528. The one-year aggregate hurdle is not comparable to this half-year study. Do not promote.

No genuine strategic-policy return series, verified liability path, matched factor attribution or untouched selection sample was established. The grid is a challenger with limited allocation resolution. It does not replace weekly_portfolios.aggregate_fit.
