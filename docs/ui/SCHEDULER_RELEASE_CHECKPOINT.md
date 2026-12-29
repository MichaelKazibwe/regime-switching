# Scheduler recovery and private pilot staging

## 29 December 2026

The 09:19 UTC check reached the prospective ledger. The training collector differed from the reviewed cohort, so registration failed. The authoritative collector now matches the SHA-256 in the 22 December training report. The pin test must be reviewed together with any future cohort migration. Do not edit the expected digest merely to pass CI.

The 09:29 UTC recovery used the existing reviewed runtime and restored product reference directory, with shared ledger locks. Core job 20261229T092956658868Z accepted 4,272 price sessions through 28 December for 33 instruments and recorded decision session 21. No missing decisions were backfilled. The current cohort rejects incomplete price panels. Penultimate-session recovery remains available for XLV in capture_growth_inputs.py. The newer last-close retry is retained for research tests only until a reviewed migration.

The installed pipeline runs every 900 seconds, the standalone tick every 3600 seconds and the watchdog every 300 seconds while the user session is available. The pipeline observed WAITING_FOR_OBSERVATION_LOCK at 09:35 UTC. A lock conflict or a resource wait must stop dependent stages without consuming a retry. The Mac check at tick entry requires one-minute load below 8 and at least 25 percent system memory free. A heartbeat timestamp alone does not qualify data. Inspect the final cycle, pipeline, watchdog and pilot readiness separately.

## Release procedure

1. Check var/local-observation-scheduler/heartbeat.json, var/live-observation-cycle/latest.json and var/pilot-pipeline/heartbeat.json. Investigate private logs and preserve sealed ledgers on failure. Never reset attempt counters to manufacture a successful result.
2. Run the scheduler and runtime regression tests sequentially. Run pilot_release.py with --source-only and a fresh --destination from a clean reviewed checkout. Verify the image source directory using pilot_release.verify_context. Keep private PDFs and runtime state outside the build.
3. Require an immutable tested image, vulnerability and hosted CI checks, verified current data, authenticated route tests, recovery, rollback, external alerts and independent approval before deployment. An awake managed host is needed for uninterrupted scheduling while the Mac sleeps or is offline.
4. To roll back, retain evidence and restore the last qualified image and compatible signed snapshot together. Confirm the active cohort source fingerprint before resuming collection. Never revert a ledger to an older copy to accommodate a code change.

## 30 December verification

The installed scheduler independently captured 29 December on its first attempt. Core job 20261229T230945037864Z recorded session 22. Three replays reconciled 4,020 sessions and 776 fills each. The scheduler finished at 23:33:16 UTC on 29 December. The separate VM publication failed its source check in the older running pipeline. No image was replaced. The new daily publisher classifies that specific rejection as waiting for a compatible image and deduplicates unchanged revision and image digest pairs. The new behavior was unit tested. A future VM publication still needs verification.

The opt-in local preview uses var/development-preview/enable-verified-mirror. Normal daily and weekly publication attempts mirror verified outputs to the daily-current and weekly-current directories there, independently of VM success. The initial local copy was seeded manually from the verified 29 December snapshot. A subsequent unattended rollover has not been observed. Remove the opt-in marker to stop mirroring. For a local restart from the repository root, use the existing preview account state and these commands. Do not start a second listener.

```sh
export PILOT_DAILY_ROOT="$PWD/var/development-preview/daily-current"
export PILOT_WEEKLY_ROOT="$PWD/var/development-preview/weekly-current"
export PILOT_TELEMETRY_ROOT="$PWD/var/pilot-telemetry"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
snap="$(.venv/bin/python -c 'from pilot_daily import revision_directory; import os; print(revision_directory(os.environ["PILOT_DAILY_ROOT"])[1])')" || exit 1
.venv/bin/python pilot_server.py --snapshot "$snap/launch.json" --benchmark "$snap/benchmark.json" --state "$PWD/var/development-preview/state" --origin http://localhost:8501 --port 8501 --bind 127.0.0.1 --insecure-local --live-ui
```

Local health, authenticated observations and readiness returned 200. Chromium verified 28 view/theme combinations and the current close. The preview is loopback-only. Its readiness does not authorize public use. All 98 focused tests passed. Local evidence is under var/integrated-deployment in scheduler-30-regression.xml and scheduler-30-readiness.json. The 244-file source-only candidate scheduler-20261230-003055 passed manifest verification. It was staged from the working tree and requires clean release qualification. Financial evidence, host and image, external alert delivery, jurisdiction review, completed forward observation and independent validation remain outstanding.
