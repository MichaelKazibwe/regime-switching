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
