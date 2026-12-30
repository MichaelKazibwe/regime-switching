# Monitoring interpretation

Weekly returns use 104 reference and 52 comparison observations. Reference decile boundaries are frozen and repeated quantiles collapsed. Add one half observation per bin, then renormalise each side. PSI is the sum of (q-p) log(q/p). A zero reference variance produces no standardised mean shift. The KS statistic, Wasserstein distance, Jensen-Shannon divergence, quantiles and peak CUSUM are descriptive. A peak is not an independently calibrated structural break.

Research-only PSI levels are 0.10 for investigation and 0.25 for material drift. The separate persistence flag uses four nonoverlapping 13-week windows, two successive warnings and a seven-day cooldown. Sixteen of 32 series reached 0.25 in the full 52-week comparison. Short samples can produce many false positives. Do not equate asset distribution changes with invalid forecasts. The feature importance, causal relationship and false alarm calibration studies are incomplete.
