# Operating the checkpoint

Open http://localhost:8501 and select Portfolios, then Weekly. Change holding period and expand the historical evidence. Compare dated cash, passive and volatility-capped spreads. The zero-yield sensitivity is separate. Use the existing local account. Do not copy login.txt into reports.

Only if the preview has stopped, run from the project root on loopback. Check the port first to avoid duplicate processes.

```sh
lsof -nP -iTCP:8501 -sTCP:LISTEN
export PILOT_DAILY_ROOT="$PWD/var/development-preview/daily-current"
export PILOT_WEEKLY_ROOT="$PWD/var/development-preview/weekly-current"
export PILOT_TELEMETRY_ROOT="$PWD/var/pilot-telemetry"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
snap="$(.venv/bin/python -c 'from pilot_daily import revision_directory; import os; print(revision_directory(os.environ["PILOT_DAILY_ROOT"])[1])')" || exit 1
.venv/bin/python pilot_server.py --snapshot "$snap/launch.json" --benchmark "$snap/benchmark.json" --state "$PWD/var/development-preview/state" --origin http://localhost:8501 --port 8501 --bind 127.0.0.1 --insecure-local --live-ui
```

## Replication

Run one command at a time with the thread limits above and adequate headroom. The baseline file is the private checkpoint. Use new output paths on every rerun. Do not replace historical captures or edit the sealed report. Stop if a source digest changes.

```sh
.venv/bin/python completion_research.py --bundle var/strategy-operations-integrated-v1/runs/20261229T230945037864Z/dashboard/latest-strategy-run.json --weekly var/development-preview/weekly-current/64316* --out var/completion/repeat01
.venv/bin/python completion_diagnostics.py --bundle var/strategy-operations-integrated-v1/runs/20261229T230945037864Z/dashboard/latest-strategy-run.json --weekly var/development-preview/weekly-current/64316* --replays var/completion/repeat01 --output var/completion/repeat_diag.json
.venv/bin/python completion_utility.py --bundle var/strategy-operations-integrated-v1/runs/20261229T230945037864Z/dashboard/latest-strategy-run.json --weekly var/development-preview/weekly-current/64316* --replays var/completion/repeat01 --diagnostics var/completion/repeat_diag.json --output var/completion/repeat_utility.json
.venv/bin/python completion_scorecard.py --baseline var/completion/baseline/BASELINE_METRICS.json --replays var/completion/repeat01 --out var/completion/repeat_score
.venv/bin/python -m pytest -q --tb=short
.venv/bin/python pilot_ui_verification.py chromium
```

No database migration. For rollback preserve the research outputs and edits, then run the preceding e08de8e release from a separate checkout with its matching snapshot. Never switch source-bound code in a running service. Repeat health, readiness, role and workflow checks. Do not replace the installed container while the image gate fails.

The causal sleeve study requires the previously reconciled replay directory. Use a fresh output name.

```sh
.venv/bin/python causal_sleeve_review.py --bundle var/strategy-operations-integrated-v1/runs/20261229T230945037864Z/dashboard/latest-strategy-run.json --weekly var/development-preview/weekly-current/64316* --replays var/completion/replay02 --output var/completion/repeat_sleeves.json
```

Run the dated projection comparison after checking available resources. Use a new destination on repeat.

```sh
.venv/bin/python weekly_carry_review.py --bundle var/strategy-operations-integrated-v1/runs/20261229T230945037864Z/dashboard/latest-strategy-run.json --weekly var/development-preview/weekly-current/64316* --output var/priority-run/carry-repeat.json
```
