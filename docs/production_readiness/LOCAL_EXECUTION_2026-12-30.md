# Local execution record, 30 December 2026

## AT-26 · Sovereign research notice

The default authenticated shell and Sovereign covers share research_notice.RESEARCH_NOTICE v1.0. Renderer SH-1.0.1 changes publication identity so a newly requested export does not reuse an old identity. Existing files were not rewritten.

Local check using the conftest.data fixture and default configuration for each REGISTRY entry, with pdftotext restricted to page 1, found the exact notice in 14 of 14 PDFs. The automated tests also check the signed shell and first SVG preview. This evidence covers newly generated Sovereign exports only. Repeat against the candidate on the target host.

The three documents in docs/legal are drafts. No licence, legal opinion, data agreement or remote visibility decision is implied. Gate L remains open.

## W1 · Image remediation

The runtime base is now `cgr.dev/chainguard/wolfi-base@sha256:2784fca8e78c1f0625487a63bc01b0c86c5fe66c1f3f67ed6bbed48aa6f16200`, which ships glibc 2.44; the Debian stage is kept only to compile SQLite 3.54.1 and OpenSSL 3.5.9. `deploy/runtime/collect_runtime.py` no longer copies those packages' libraries into the runtime: it records the 14 the base supplies in `/usr/local/share/regime/os-libraries-from-base.json` and raises if a dependency is not supplied by the base.

Candidate `regime-pilot:wolfi-cand2`, image ID `sha256:2155b52f9a0bfb5902dda79341bf37d82c1b5d66b8ee083cbb6c0941424841ca`, linux/arm64, 169.9 MB, built 30 December 2026. `trivy image` reports 32 Wolfi packages and 47 Python packages: no HIGH, no CRITICAL, one MEDIUM — CVE-2026-137940, `pillow` 13.0.0, no fixed version published. `verify_image_scan.py --scan trivy-scan.json --sbom sbom.cdx.json --image regime-pilot@sha256:2155b52f…` wrote `PASSED_IMAGE_VULNERABILITY_GATE`, `unresolved_count: 0`, `production_approval: true`, scan sha256 `1e5c5c82581142b3c59c2ef4fbfd6b6b71f6711b3d833c25faa792cf647a4caa`, SBOM sha256 `c28901a1cc4c97a9b110a188304049d50f48bfd9d381e4e29598f743caf03323`, 80 SBOM components.

A probe run by Python inside the image reports `/bin/sh`, `/usr/bin/apk`, `/sbin/apk`, `/usr/bin/busybox`, `/lib/apk`, `/etc/apk`, `/usr/share/apk`, `/usr/lib/libapk.so.2.14.10`, `/var/lib/dpkg/status*` and `/usr/lib/gconv` all absent; 32 per-package SPDX documents under `/var/lib/db/sbom` as the licence and provenance record; uid 10001; `numpy`, `pandas`, `scipy`, `sqlite3` 3.54.1 and `zoneinfo` import and resolve.

The scan, SBOM, verdict, probe and a README describing them are in `docs/release_v1/wolfi_candidate/`. This closes Gate S for the candidate only: the digest that ships must be pushed, re-scanned and re-gated under its registry digest, and PR 11 (the Debian glibc bump) is superseded rather than merged.

## Focused regression tests

All 56 passed in 110.79 seconds with local socket access using `.venv/bin/python -m pytest -q test_sovereign.py test_sovereign_publications.py test_publication_extensions.py test_pilot.py --tb=short`.

The whole suite after the Wolfi change: 1780 passed in 300.14 seconds, exit 0 (`.venv/bin/python -m pytest -q`). `.venv/bin/python -m ruff check` on the changed modules is clean.

## Clean clone (Gate R progress, 30 December 2026)

The verified state is committed on `integration/sovereign-publications-v1` in three commits: `2654213`
publication studio, scheduled editions and the sovereign shell; `b93e3f3` watchdog delivery, severity
and supervision; `721cbb1` the Wolfi runtime base and the image gate evidence; `5c6a3ba` this record.
Three local leftovers kept the tree dirty at `721cbb1`: `docs/release_v1/V1_REQUIREMENTS 2.csv` and
two exported PDFs. The CSV differed from the tracked `V1_REQUIREMENTS.csv` only in line endings (a
`diff` on CRLF-stripped copies is empty), so it was deleted; the PDFs were moved out of the repository
to `~/Documents/regime-exports-2026-12-30/`. The working tree is clean, and
`paper_release.manifest(Path("."))` now returns `source_commit 5c6a3ba3334433934dd7b48801fc6473c7ac92a8`,
`clean_commit true`, `qualification RELEASE_SOURCE` over 137 files, with no `--allow-dirty`. Both
release entry points read `git status --porcelain --untracked-files=all`, so any new untracked file
makes the tree dirty again.

A clean clone of the branch into `/tmp/regime-clean-check` was built with the repository's own locks:
`requirements-paper.hashed.lock` and `requirements-ops.hashed.lock`, plus `requirements-dev.hashed.lock`
for the test run. `python -m pip check` reports no broken requirements. The clone carries 953 tracked
files, including `conftest.py` (untracked at audit time), both runtime lockfiles, the publication fonts under
`design_reference/publications/sovereign_hybrid_v1/fonts/` and the candidate evidence in
`docs/release_v1/wolfi_candidate/`.

`./.venv/bin/python -m pytest -q` in the clone, with all three locks installed: **1780 passed in
293.89 seconds, exit 0** — the same count as the working tree. With only the paper, ops and dev locks
the suite gives 1777 passed, 3 skipped in 205.81 seconds; the three skips are the browser proof in
`test_sovereign.py` (lines 37, 65 and 122), which needs `requirements-browser.hashed.lock`.
Installing that lock turns them into passes (`pytest -q -rs test_sovereign.py`: 6 passed in 11.58
seconds, exit 0), and the 1780 figure above is the full rerun afterwards.

On 30 December 2026 the branch was pushed for the first time:
`origin/integration/sovereign-publications-v1` is at `b49e0e8`, the same commit as local HEAD, after
`git push -u origin integration/sovereign-publications-v1` exited 0. The branch is no longer local-only,
which is what VCS-02 recorded. Dependabot PR #11 was commented with the reason it cannot help
(`CVE-2026-146838` has no fix in Debian 13) and closed as superseded rather than merged:
https://github.com/MichaelKazibwe/regime-switching/pull/11#issuecomment-8238279785.

The pushed commit was then re-verified from the remote rather than from the working directory.
`git clone --branch integration/sovereign-publications-v1 https://github.com/MichaelKazibwe/regime-switching.git /tmp/regime-remote-clone`
lands on `b49e0e8` with 953 tracked files. A fresh virtualenv on Python 3.14.3 installed from the four
hashed lockfiles (`pip install --require-hashes -r requirements-paper.hashed.lock -r requirements-ops.hashed.lock -r requirements-dev.hashed.lock -r requirements-browser.hashed.lock`, exit 0),
`pip check` reported no broken requirements, and `./.venv/bin/python -m pytest -q` gave **1780 passed
in 202.59 seconds, exit 0** — the same count as the working tree and the earlier local clean clone.
`paper_release.manifest(Path("."))` inside that clone returns `source_commit b49e0e80…`,
`clean_commit true`, `qualification RELEASE_SOURCE` over 137 files.

This is still not Gate R on its own: the work is on an integration branch rather than `main`, and the
digest that ships has not been pushed, scanned or re-gated under its registry identity. Closing Gate R
and moving Gate S off "closed on the candidate" are the same remaining step.

Every commit after `b49e0e8` exists only to record this evidence: `git diff --name-only b49e0e8 ba67d7e`
lists five files, all under `docs/production_readiness/`, and no other path. So the verified code is the
code on origin, and re-reading these paragraphs cannot change the 1780 result.
