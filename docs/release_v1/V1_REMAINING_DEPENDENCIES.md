# Release evidence and remaining dependencies

## Update, 30 December 2026

The 22 December decision below describes build `82ede712…` and still governs it. A later
candidate, `regime-pilot:wolfi-cand2`, built on Chainguard Wolfi (`glibc` 2.44) instead of
Debian 13, returns `PASSED_IMAGE_VULNERABILITY_GATE` with `unresolved_count: 0`. Its scan,
SBOM, verdict and contents probe are in `docs/release_v1/wolfi_candidate/`. It was built and
scanned locally and has not been pushed, so the release stays on hold until the digest that
ships is the digest that was scanned.

## Candidate decision on 22 December 2026

**Hold release.** The source-only candidate came from a modified working
tree. The SHA-256 image identifier is
`82ede712adb36abeb1321328e6b6c0651737769eaf2d612a85695684b1f8d942`.
The corresponding source release ID is
`96426983463ae71cbd5593dde9dcf8267fa14d7e801f492fb3ada320ed0c6568`.
No installed pilot was changed. Do not treat the source commit alone as
the identity of this build.

The fresh Trivy 0.76.2 scan found one High and zero Critical findings.
[Debian's CVE-2026-146838 record](https://security-tracker.debian.org/tracker/CVE-2026-146838)
lists the installed libc6 2.41-12+deb13u6 as affected. No corrected Trixie
version was listed at review. The runtime inventory found CP1255 and CP1258
conversion modules. The default C locale and absence of a locale archive
do not establish safety. No suppression, substituted package metadata or
relaxation of the security gate was applied. Require a supported corrected
runtime, reviewed dependency pins and a fresh build and scan. Do not mix
unstable distribution packages into the release image.

## Verified technical scope

- The local Python 3.12.16 environment passed the serial test suite.
- Chromium, WebKit and Firefox completed the 14-view check on macOS and
  on the same isolated Linux application image. The browser receipt includes
  matching source evidence, funding revision and benchmark downloads.
- The image passed its built-in health check, import checks and local TLS
  tests. Its two-reader diagnostic recorded 24 warm requests at 0.8582 seconds
  p95. This is separate from the four-reader CI gate, external route, and
  concurrent optimisation and export checks.
- The isolated Linux fixture was synthetic. It establishes no investor
  results. The dashboard can accept dated, account-bound benchmark and
  inflation observations. No private account assignment was provisioned.
- The QA VM was stopped after the run. The inventory, failed scan and
  acceptance receipts remain local. See V1_PROGRESS.json under
  linux_candidate and reference_integration for exact paths and hashes.

## Open requirements

Engineering still needs a clean reviewed build, green hosted CI, complete
clause-by-clause evidence, and recovery and rollback checks on the intended
operating route. The three-browser result does not close every workflow.
Verify the approved real account, index rights and dated data independently
before enabling private history. Data owners must provide eligible holdings,
economic look-through, access rights, custody quotes and settlement evidence.
Independent validators must complete the prospective evidence. Institutional
authorisation and any release decision remain with human reviewers.

## Financial export replay and workflow scope

The post-run replay used the saved synthetic Linux browser files. The new
gate in `deploy/pilot/image-acceptance.py` runs after receipt verification.
It checks both selected scenario rows, all five metrics, capital, benchmark
identity, manual currency direction and amount, ordered macro dates and
the ten-year minus three-month spread for every valid fixture row. Each
browser supplied 57 valid rows from the same fixture. This is one sample,
not 171 independent observations. The spread tolerance is 1e-10 percentage
points. CSV comparison metrics must match the JSON values exactly.
The replay proves export agreement for this sample only. It cannot establish
the correctness of the upstream economic series or forecast estimates.

[V1_JOURNEY_EVIDENCE.csv](V1_JOURNEY_EVIDENCE.csv) expands section 05.
Eleven steps have direct fixture checks, sixteen have partial evidence and
three remain open without direct proof (full profile creation and reopening,
objective entry and rebalancing recommendations). Partial checks include
same-session reopening and the denial of access to an unassigned account.
A fresh-session recovery test and a positive authorized paper history test
remain necessary. No section or release is certified by this mapping.
