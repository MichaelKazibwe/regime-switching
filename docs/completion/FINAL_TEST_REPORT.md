# Verified investment-economics checkpoint

Hosted baseline e08de8e passed 1,709 tests. Local sequential runs passed 1,714 in 146.11 seconds, then 1,716 in 184.05 seconds including both utility tests. See var/completion/final2.xml and final2.log. The focused run passed 22 checks including dated carry, timing, matched controls and eligibility. Tests do not qualify an investment strategy.

Chromium first passed the view checks but timed out on a reload during a load spike. After recovery the 30-second bounded reload assertion passed. var/investment-redesign/v1-checkpoint/restart/ui-chromium-sn4qlu7i contains the 28 view captures and browser receipts. Four workflow groups passed, all 11 widths reconciled and check_display.py verified 56 displayed figures. This does not certify every possible interaction or another browser engine. These results precede the supplemental monitoring changes.

The sequential integration run after the frontend, monitoring and causal aggregate changes passed 1,724 tests in 168.15 seconds. The 17 focused integration checks are in var/completion/combined.log. The final reference panel correction has separate evidence in docs/frontend-v2/FRONTEND_REGRESSION_TEST_REPORT.md.

Final integrated run including the same-session retained quote fallback passed all 1,731 tests in 162.28 seconds. See var/completion/verified-final.xml and verified-final.log. Run with the thread limits in the operating manual and .venv/bin/python -m pytest -q --tb=short. Changed Python files passed Ruff checks. The final focused Chromium check returned HTTP 401 without a session and HTTP 200 on authenticated readiness.
