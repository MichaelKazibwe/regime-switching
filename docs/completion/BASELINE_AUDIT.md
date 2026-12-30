# REGIME investment economics baseline

Checkpoint e08de8ec56684687ae0fd693382ffa30734479b0 on release/regime-v1-20261223. The workspace has 765 tracked files including 519 Python files. Source hashes, APIs, dependency versions, local screenshot hashes and sealed research are recorded under var/completion/baseline. Private evidence stays outside Git. The supplied weekly-research-64316bdc0e59.pdf matches the local 24 December report by SHA-256. The dashboard observation is dated 29 December 2026. Preserve both dates.

The active server is pilot_server.py on loopback port 8501. It composes dashboard/investor.js with pilot/weekly.js and other pilot views. No Streamlit migration is needed. The weekly publication chain runs weekly_portfolios.py, portfolio_benchmarks.py, portfolio_mandate_checks.py and investment_research_p0.py. Changes to source-bound modules invalidate older weekly evidence. Preserve the sealed engine as the control.

The weekly estimator clips a quarter of the annualised mean plus a quarter of compounded 26-week momentum. Their coefficients sum to 0.5. Even the unshrunk control therefore retains implicit attenuation. The default then scales by 0.03² divided by 0.03² plus sampling variance. The optimiser combines annual reward and variance with weekly tail loss and multieweek drawdown. It applies a separate turnover regulariser. Neither that penalty nor the model volatility is a realised fee or observed portfolio volatility. A zero-equity result does not itself prove a solver defect.

The adaptive fit estimates from current sleeve holdings applied to history. The historical portfolio replay re-estimates at each origin. These are different objects. A causal outer replay does not turn a static inner covariance sample into a history of investable sleeve returns. Prior tests did not supply untouched selection data.

Hosted run 52639129531 passed 1,709 tests, 45 targeted coverage checks and exact-image browser acceptance. The image vulnerability gate failed. The local 244-file source release built successfully. Debian Trixie libc6 2.41-12+deb13u6 remains flagged High for CVE-2026-146838. No image replacement. The 28→29 December replay passed the real refresh interval on isolated copies. Future automatic rollover has not been witnessed.

The local baseline includes a full static inventory, not manual validation of every algorithm. No portfolio, instrument eligibility, account balance or approval was changed.
