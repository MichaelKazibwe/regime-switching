# 17 — Supply Chain and Dependency Audit

Evidence: `requirements-{paper,ops,dev,browser}.lock` and their `.hashed.lock` companions (read in
full), `Dockerfile.pilot`, `deploy/runtime/README.md`, `deploy/runtime/build_{sqlite,openssl}.py`,
`.github/workflows/*.yml`, `.github/dependabot.yml`, `verify_image_scan.py`,
`docs/release_v1/V1_PROGRESS.json`.

---

## 1. The dependency set — measured

Four lock families, each exact-pinned, each with a `--require-hashes` companion:

| Lock | Bytes (hashed) | Packages | Notes |
|---|---|---|---|
| `requirements-paper.lock` | 75,908 | **45** | Runtime + numerical stack. Header records the closure was verified by a clean Linux Python 3.12 resolver on 2026-11-14 |
| `requirements-ops.lock` | 5,119 | 1 | `cryptography==50.0.2` |
| `requirements-dev.lock` | 2,402 | 5 | `-r requirements-paper.lock` + `pytest==9.0.3`, `ruff==0.15.20`, `iniconfig`, `packaging`, `pluggy` |
| `requirements-browser.lock` | 17,730 | 3 | `playwright==1.65.2`, `greenlet`, `coverage==7.17.3` |

Key runtime versions: `pandas==3.0.2`, `numpy==2.4.4`, `scikit-learn==1.8.0`, `scipy==1.17.1`,
`pydantic==2.13.4`, `reportlab==4.5.1`, `pillow==13.0.0`, `requests==2.33.1`,
`exchange_calendars==4.13.2`, `pandas_market_calendars==5.4.0`, `yfinance==1.2.1` (pulling
`curl_cffi`, `websockets`, `protobuf`, `peewee`, `frozendict`, `multitasking`, `beautifulsoup4`),
`fredapi==0.5.2`. Dev and browser tooling sit entirely **outside** the runtime lock — a deliberate
and correct separation.

## 2. What the repository does right

| Control | Evidence |
|---|---|
| Fully pinned, hash-verified installs | Every `pip install` in every workflow and Dockerfile uses `--require-hashes` against a `.hashed.lock` |
| Post-install consistency check | `python -m pip check` (`Dockerfile.pilot:9,21`; `paper-ci.yml:113`) |
| Automated dependency audit | `pypa/gh-action-pip-audit@1220774d…` in `paper-ci.yml:125` on every PR and push |
| Container scanning with failure | Trivy v0.76.2 (`aquasecurity/trivy-action@ed142fd0…`), `severity: CRITICAL,HIGH`, `exit-code: '1'` in all four workflows |
| Exact-image scan gate in code | `verify_image_scan.verify()` — digest identity, ≤24 h freshness, non-empty results, no waiver path |
| SBOM | CycloneDX via Trivy on dispatch; **63 components** for image `82ede712…` (`V1_PROGRESS.json:238`) |
| Base images digest-pinned | `python:3.12-slim-trixie@sha256:5e2bdb1b…` (build), `distroless/base-nossl-debian13:nonroot@sha256:4006ac92…` (assembled at audit time; replaced by `cgr.dev/chainguard/wolfi-base@sha256:2784fca8…` on 2026-12-30 — §5) |
| Update automation | Dependabot weekly for **docker**, **pip** and **github-actions**, with per-ecosystem labels and commit prefixes |
| No unvetted OS packages in runtime | `FROM scratch` final stage — only collected files + `/app` |
| From-source build with checksum verification | SQLite 3.54.1 verified by published **SHA3-256**; OpenSSL 3.5.9 from checksum-pinned source with named upstream CVE patches; zlib pinned to a security revision |

This is a **mature supply chain**: hash-locked installs, automated advisory scanning, digest-pinned
bases, an exact-image gate, SBOM generation, and provenance records for components compiled from
source. Few teams at this stage operate at this level.

## 3. Findings

**SC-01 (P1, release-blocking) — one open vulnerability in the image, and it is not a Python
package.** The image carries `libc6 2.41-12+deb13u6` with `CVE-2026-146838` (HIGH, no fixed
version). Full analysis in document 11 §3. Because it is in the base OS, the **Python dependency
chain is clean as scanned** — the blocking finding sits one layer below it.

**SC-02 (P2) — nine Dependabot PRs unmerged, two of them major-version jumps.** `pandas >=3.1.1`
(from 3.0.2) and `scikit-learn >=1.9.1` (from 1.8.0) cross a minor boundary in libraries every
numerical result depends on. They should be adopted **deliberately** — full regression suite plus
financial parity re-verified, decision recorded in `V1_DECISIONS.md` — not merged out of
housekeeping instinct. The `distroless` `4006ac9 → a6d287e` bump (#11) looked like the most likely
path to closing SC-01; it was not — the base moved to Wolfi instead (§5). PR #11 still needs an
explicit close or merge decision.

**SC-03 (P2) — `yfinance` is simultaneously a licence risk and a supply risk.** `yfinance==1.2.1`
is an unofficial client over an undocumented Yahoo endpoint (D-01). Its dependency tree is
unusually wide for its function (`curl_cffi`, `websockets`, `protobuf`, `peewee`,
`beautifulsoup4`, `frozendict`, `multitasking`) — added attack surface and maintenance burden —
and Yahoo's terms prohibit the commercial and redistribution use this product contemplates. This
is the weakest link in the dependency graph, on legal grounds more than technical ones.

**SC-04 (P2) — no lock regeneration procedure.** The paper lock header documents one resolver run
(2026-11-14, clean Linux, Python 3.12) but no script or workflow step regenerates the hashed
locks. A single committed command (plus a CI job asserting regeneration is a no-op) would make
provenance repeatable instead of historical.

**SC-05 (P3) — no `LICENSE` of its own and no per-dependency licence inventory.** The repository
grants no rights (VCS-01) and has no SBOM-level licence report. Most dependencies are permissive
(BSD/MIT/Apache), but `reportlab` and the `yfinance` tree deserve an explicit review before any
distribution. See document 19.

**SC-06 (P3) — the ≤24 h scan-freshness rule means committed evidence can never satisfy the
gate.** The rule lives in `verify_image_scan.verify()`, and CI re-scans rather than reusing the
committed file. Correct behaviour; a reader should simply understand the gate is a runtime check,
not a file check.

## 4. Verdict

**Supply-chain hygiene is excellent; terminal risk is concentrated in one OS package and one data
client.** Hash-locked, scanned, SBOM'd, digest-pinned, with from-source builds for the three
components the team chose not to trust. The blocking issue is not a process failure — the process
is precisely what surfaced it. What remains is procedural: adopt the Dependabot queue in priority
order (base image first), document lock regeneration, and resolve the `yfinance` licence question
(D-01/SC-03) before any distribution.

---

## 5. W1 remediation landed 30 December 2026

**SC-01 is closed in the candidate, not in the queue.** The base OS moved from
`distroless/base-nossl-debian13:nonroot@sha256:4006ac92…` (Debian 13, glibc 2.41, `CVE-2026-146838`
with a `<no-dsa>` tracker entry and no backport) to
`cgr.dev/chainguard/wolfi-base@sha256:2784fca8e78c1f0625487a63bc01b0c86c5fe66c1f3f67ed6bbed48aa6f16200`,
which ships glibc **2.44**. This is not a Dependabot bump: no Debian-family image yet carries a fix,
so the runtime family changed.

What that change required, and what it now records:

| Change | Evidence |
|---|---|
| C library and ten companion packages come from the pinned base instead of the Debian build image | `Dockerfile.pilot:40-43`; `deploy/runtime/collect_runtime.py` `BASE_PROVIDED_LIBRARIES` |
| A build that needs an OS library the base does not supply **fails** rather than importing Debian `dpkg` provenance into a Wolfi image | `deploy/runtime/collect_runtime.py:88-96`; `test_minimal_runtime.py::test_runtime_base_refuses_a_library_it_does_not_supply` |
| Shipped OS libraries are named in an audit manifest inside the image | `/usr/local/share/regime/os-libraries-from-base.json` — 14 libraries, `ld-linux-aarch64.so.1` … `libz.so.1` |
| `apk`, `busybox`, `libapk.so` and the apk keyring are removed before the final stage; no shell and no package manager remain (verified by probing the built image, not by reading the Dockerfile) | `Dockerfile.pilot:49-53`; probe of `regime-pilot:wolfi-cand2` |
| OS licence and provenance record for the shipped packages | 32 per-package SPDX documents under `/var/lib/db/sbom/` inside the image, plus the 80-component CycloneDX SBOM the gate hashes |

**The gate result.** `verify_image_scan.py` returns `PASSED_IMAGE_VULNERABILITY_GATE`,
`unresolved_count: 0`, `production_approval: true` against a Trivy JSON scan of the candidate
digest (`docs/production_readiness/LOCAL_EXECUTION_2026-12-30.md` §W1 carries the digest, the
timestamps and the sha256 of the scan and SBOM). One MEDIUM remains and is reported, not waived:
`CVE-2026-137940` in `pillow` 13.0.0 (integer overflow in `ImageMath` division, denial of service),
with no fixed version published at the time of the scan. The evidence bundle is
`docs/release_v1/wolfi_candidate/`, generated from the image rather than typed, together with the
sha256 of the scan and of the SBOM the gate hashed.

**What is still open in this document.** SC-02 (nine unmerged Dependabot PRs, two major jumps),
SC-04 (no lock regeneration procedure), SC-05 (no repository `LICENSE`, `reportlab`/`yfinance`
licence review — doc 19), and SC-06 (the ≤24 h freshness rule, which is by design). The candidate
digest is locally built; the digest that ships must be pushed, re-scanned and re-gated (Gate R).


