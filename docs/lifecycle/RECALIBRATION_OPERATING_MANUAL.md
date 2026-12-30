# Local monitoring

Run the following sequentially from the repository root with the verified December 24 weekly snapshot and its matching December 29 capture. Use the actual corresponding bundle and weekly directory for a new revision. Repeat only after checking resource headroom. The scheduler offers an idempotent tick. No external scheduled service has been installed.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1;
.venv/bin/python scheduled_model_review.py --bundle var/strategy-operations-integrated-v1/runs/20261229T230945037864Z/dashboard/latest-strategy-run.json --weekly var/development-preview/weekly-current/64316*
.venv/bin/python model_review_report.py --out var/lifecycle/export02
.venv/bin/python -m pytest -q test_model_lifecycle.py test_review_operations.py test_local_observation_scheduler.py
```

Append --event with a non-sensitive review reason for an event-driven check. Use a fresh export path for each report. Review the local operator-alert.json and job failure receipts after an exception. The original job has two retries after the first attempt. A failed data or eligibility review cannot trigger training. Check prior versions before using any report after a failure.

Open Workspace, Model lifecycle to inspect the matching sealed weekly record. Historical version events stay under var/lifecycle/registry. Limit file access to authorised operators. No application password, private customer data or provider keys are required in source.

## Observation host integration

The existing hourly observation service calls model_review_host.review after a successful scheduler invocation when the local verified mirror marker exists. It checks resource headroom separately, reads the verified weekly revision, resolves the matching bundle digest against the current pointer or 14 most recent local run folders and preserves its archive mapping. An unmatched source blocks the review. The previous report stays intact. Inspect var/lifecycle/host-heartbeat.json after a tick. The scheduler records a separate status from the publication heartbeat. Missing resources defer the review. Repeated calendar inputs reuse the stored job and verify its version references.

For an isolated host review without running publication, use the repository root with the documented single-thread environment.

```sh
.venv/bin/python -c 'from model_review_host import review; from pathlib import Path; print(review(Path.cwd()))'
```

This supersedes the earlier on-demand-only checkpoint. No additional launch agent is required. A manual host review deferred on load and then completed on retry. An unattended new-session invocation must still be witnessed. No scheduled production refits or authorisations occur.
