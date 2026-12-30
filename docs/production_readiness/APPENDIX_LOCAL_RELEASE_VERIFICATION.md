# Appendix — Release verification

30 December 2026 · Working tree based on `0bc5541` · Local candidate only

**Hold deployment.** The previous Linux image failed its vulnerability gate. The current
publication changes have local evidence only. No image was built or scanned in this review.

## What the evidence covers

| Check | Result | Scope |
|---|---|---|
| Source packaging | Passed as CANDIDATE | Temporary source-only stage, 277 manifest entries, built-in verify_context completed |
| Python lint | Passed | Ruff on publication*.py, sovereign_publications.py and pilot_server, pilot_pipeline, pilot_release |
| Studio syntax | Passed | Playwright's bundled Node ran --check on pilot/publication-studio.js |
| Previous Linux image | Failed security gate | [Recorded candidate](../release_v1/V1_PROGRESS.json) lists a HIGH finding against libc6. Its status on a new build is unknown. |

## Packaging boundary

Reproduce the candidate check with `pilot_release.stage('.', destination, source_only=True,
allow_dirty=True)` using a fresh temporary destination. Inspect image/pilot-release.json.
The manifest included the Studio script, math JSON, font files and licenses, sovereign_publications
and the analytics, design, evidence, schedule and service modules. The batch and equation
utilities were absent. Verify those separately if a deployment runs either standalone utility.
The source-only check does not exercise runtime data, rendering inside Docker or the scheduler.

## Release criteria

1. Review and commit the intended source and assets. Reproduce staging from a clean checkout
   without the dirty-tree override. Compare the publication files against the list above.
2. Add the Studio script to the explicit Node checks in [pilot CI](../../.github/workflows/pilot-ci.yml).
   Run the full locked Python 3.12 suite and all three browser engines against the built image.
3. Retain the image ID, release manifest and Trivy SARIF together. The workflow fails on
   HIGH or CRITICAL findings. Require a passing scan for that same image before deployment.

## Focused regression results

**56 passed in 132.97 seconds** on local Python 3.14.3. The sandbox initially denied
loopback binds during 18 fixture setups. The complete rerun with localhost access passed.

```sh
.venv/bin/python -m pytest -q test_publication_extensions.py test_sovereign_publications.py test_sovereign.py test_pilot.py --tb=short
```

For an invited pilot, prioritize the image gate and authentication review in chapter 11,
then verify that a fresh scheduled report reaches the dashboard and that a missed run
triggers an alert (chapters 6 and 9). Before commercial distribution, resolve the data
rights issue in chapter 7. These tests establish none of those approvals.
