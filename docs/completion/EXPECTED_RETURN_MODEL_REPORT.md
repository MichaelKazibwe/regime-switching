# Return estimation

weekly_portfolios.allocate combines one quarter annualised arithmetic history with one quarter annualised 26-week momentum, clipping to [-8%, 12%]. Even the arm labelled unshrunk retains that scaling and clipping. The uncertainty arm further multiplies by 0.03² / (0.03² + estimated variance of the annualised sample mean). That pulls volatile assets toward zero before a positive cash hurdle is deducted.

completion_diagnostics.shrink accepts asset-specific priors, fractional weights and uncertainty deductions. The sensitivity grid compares zero, cash and clipped median priors at five shrinkage levels. These are decision-date sensitivities. No forward improvement follows from a better fit. capital_market_assumptions.py remains the reviewed posterior pathway. Historical proxies cannot supply independent equilibrium weights or view uncertainty estimates.
