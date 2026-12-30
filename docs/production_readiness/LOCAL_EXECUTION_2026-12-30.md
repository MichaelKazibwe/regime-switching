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
