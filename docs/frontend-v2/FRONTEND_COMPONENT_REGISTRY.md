# Component map

| Location | Responsibility |
|---|---|
| pilot/bootstrap.js and home.js | Theme, directory, density, service status, existing navigation and reference chart |
| pilot/decision-workspace.js | Proposal facts, allocation, risk, review queue and contextual daily marks |
| pilot/weekly.js | Matched comparison CSV, signed P&L, review evidence, drift and recalibration |
| pilot_server.lifecycle_summary | Revision-bound read-only model review |
| pilot/uganda-fx.js | Explicit FX scenario and download |
| pilot/workspace.js | Existing command palette and research navigation |
| pilot_ui_verification.py | Authenticated Chromium, responsive, keyboard and export checks |

## Comparison tools

- pilot/decision-workspace.js renderDNA consumes the active verified proposal context and equivalent peers. Updates on disclosure, perspective, peer or proposal change. The historical view reads portfolio_workspace.compare directly.
- pilot/workspace.js mountStrategyArena consumes the verified strategy report. It checks matching sessions and positive wealth paths before comparing published metrics from live_strategy_training._metrics. It does not rerun training or annualise partial windows.
- pilot_ui_verification.run checks the two components against authenticated responses, including chart geometry and the first and last evaluation sessions.
