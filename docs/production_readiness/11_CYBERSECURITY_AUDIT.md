# 11 — Cybersecurity Audit

Evidence: `pilot_auth.py`, `pilot_server.py`, `pilot_admin.py`, `managed_accounts.py`,
`secretredaction.py`, `signing.py`, `pilot_release.py`, `verify_image_scan.py`,
`Dockerfile.pilot`, `compose.pilot.yaml`, `deploy/pilot/*.example`,
`var/investment-redesign/v1-checkpoint/restart/linux-scan-82ede712adb36abe.json`,
`docs/release_v1/V1_REQUIREMENTS.csv`, plus a fresh working-tree scan for committed secrets (§4).

---

## 1. Authentication

| Control | Evidence | Verdict |
|---|---|---|
| Password hashing | scrypt `n=131072, r=8, p=1, dklen=32`, 16-byte salt, `hmac.compare_digest` compare (`pilot_auth.py`) | Strong |
| Password policy | minimum length at creation and change; `must_change` forces rotation on first login (`:754-756`) | Strong |
| Session tokens | random, stored hashed, `HttpOnly`, `SameSite=Strict`, `Secure` when `pilot.secure` | Strong |
| Session lifetime | idle 1,800 s, absolute 28,800 s (`pilot_server.py:697-698`) | Adequate |
| Brute-force control | `failures(count, until)`; lockout raises `PermissionError` → generic 401 | Adequate |
| Roles | `viewer`, `tester`, `admin`; writes gated by role | Adequate |
| MFA | **absent** | SEC-01 |
| Logout | cookie cleared `Max-Age=0`; `Clear-Site-Data: "cache","cookies","storage"` when secure | Strong |
| Account audit | `pilot_auth.audit` records account events | Good |

**SEC-01 (P1, conditional on scope):** no second factor. Proportionate for a loopback
single-operator pilot; a gap for any internet-exposed deployment with paying users. Current
mitigation: `bind` defaults to `127.0.0.1`, and `--insecure-local` refuses a non-loopback bind
(`pilot_server.py:1136-1138`).

## 2. Transport and browser security

- CSP `default-src 'none'` with a **server-computed SHA-256 script hash**
  (`pilot/sovereign.html:3`) — injected inline script cannot execute.
- `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `X-Content-Type-Options: nosniff`,
  `Permissions-Policy: camera=(), microphone=(), geolocation=()` on every response
  (`pilot_server.py:661-664`); `Strict-Transport-Security: max-age=31536000` when `pilot.secure` (`:667`).
- `Cache-Control: no-store` on every response (`:661`) — no cached authenticated content.
- Origin lock: `Host`, `Origin` and `Sec-Fetch-Site` must all match (`:682-685`) — a real
  CSRF/DNS-rebinding defence *in addition to* the `X-CSRF-Token` check (`:966`).
- Cookie attributes are constructed server-side (`:697-698`), never echoed from input.

**TLS is terminated at a front proxy, not in the application.** The image is `base-nossl`, and
`deploy/pilot/Caddyfile` provides ACME certificates for `{$PILOT_DOMAIN}`, caps request bodies at
**16 KB**, strips `Server`, re-asserts `X-Content-Type-Options`/`X-Frame-Options`/`Referrer-Policy`,
and proxies to `pilot:8780` with a 5 s dial timeout and 120 s response timeout. In that topology
the application binds `0.0.0.0` inside the compose network and is never directly reachable, so
`pilot.secure` (which sets `Secure` cookies and HSTS) must be enabled — otherwise session cookies
would cross plain HTTP inside the compose network.

## 3. Key management and integrity

| Control | Evidence | Verdict |
|---|---|---|
| Release signing | `signing.py` (ed25519) | Strong |
| Snapshot verification | `pilot_release.verify_snapshot()`; a deployed pilot **refuses to start** without a verified portable snapshot (`pilot_server.py:1164-1170`) | Strong |
| Context verification | `verify_context(Path.cwd())` unless `--insecure-local` (`:1169-1170`) | Strong |
| Image scan gate | `verify_image_scan.verify()`: report `ArtifactName`/`ImageID`/`RepoDigests` must equal the exact image, be ≤ 24 h old, have non-empty `Results`, and no unfixed finding above threshold (`verify_image_scan.py:16-35`) | Very strong |
| Log redaction | `secretredaction.py` | Present |

### 3.1 The one open vulnerability — accurately characterised

Scan evidence read directly from
`var/investment-redesign/v1-checkpoint/restart/linux-scan-82ede712adb36abe.json`:

```
Targets: sha256:82ede712adb36abe… (debian 13.8), Python
HIGH  CVE-2026-146838  libc6  2.41-12+deb13u6  FixedVersion: None
```

`FixedVersion` is `None` — Debian has published no fix. The same block of
`docs/release_v1/V1_PROGRESS.json` (`:205-238`) records the exact consequence for the same image
digest `82ede712…`: `"security_gate": "FAILED"`, `"issues": [{"VulnerabilityID":
"CVE-2026-146838", "Severity": "HIGH", "PkgName": "libc6", "FixedVersion": null}]`,
`"deployment": false`, `"sbom_components": 63`, `"qa_vm": "stopped"`.

The gate predicate is explicit in source: `verify_image_scan.verify()` collects every finding with
`Severity in {"HIGH","CRITICAL"}` and returns `status="BLOCKED_SECURITY_FINDINGS"` with
`production_approval=False` whenever that list is non-empty (`verify_image_scan.py:30-48`);
`__main__` exits `2`. **There is no waiver parameter.**

### 3.2 The team's actual response to that CVE — verified, and correct

`deploy/runtime/README.md:42-44` states the posture in one paragraph:

> This is a runtime mitigation for CVE-2026-146838. It does not update libc6 or qualify the
> package as patched. Keep the unfiltered High/Critical gate, package inventory and release hold
> until a corrected supported runtime passes.

The mitigation is in `Dockerfile.pilot`: the unused glibc converters `CP1255`/`CP1258` are deleted
from the merged filesystem *inside a build stage*, then the result is copied into a `FROM scratch`
final stage (`:48`, `:57-61`) — deliberately flattened so the modules are **absent from every
shipped layer**, not merely deleted in a later one. The image acceptance check requires UTF-8
support, an explicit unsupported-conversion response in both directions for both encodings, no
remaining module files, and the retained Debian `libc6` package record.

The build also states its own discipline at `:12`: *"Pin the available Debian security fix; do not
silently relax unresolved findings."* `libc6=2.41-12+deb13u6` and `zlib1g` are pinned as build
args, and the Dockerfile never adds a scanner ignore file or lowers a severity threshold.

**Assessment:** this is the correct handling of an unfixable advisory — mitigate what can be
mitigated, keep the gate failing, keep the deployment held, and document precisely what was and
was not fixed. It does not make the platform releasable; it makes the reason for the hold
auditable.

**SEC-02 (P1, release-blocking):** the gate is failing **correctly** and must not be waived
(`verify_image_scan` has no waiver path, by design). Resolution needs a base-image rebuild once
Debian ships `libc6 2.41-12+deb13u7`, or migration to a base without that package. Until then the
platform is **not releasable to production on its own gates**. This is the single most important
security fact in this audit.

## 4. Secret hygiene in the repository

Fresh scan of the working tree (this audit):

| Check | Result |
|---|---|
| Tracked files matching `.env`, `secret`, `credential`, `key.json`, `.pem`, `.p12` | only `.env.paper.example`, `.env.product.example`, `deploy/pilot/market.env.example`, `deploy/pilot/pilot.env.example`, and `secretredaction.py` — examples and source, **no real secrets** |
| `BEGIN … PRIVATE KEY` in tracked files | **none** |
| Hardcoded long credential literal (`API_KEY`, `SECRET`, `TOKEN` = 20+ chars) in tracked Python | **none** |

**SEC-03 (P2):** `.gitignore` still lists `*.py.backup`, `pre_rewrite_backup_*/`, `*.py.bak_*` —
evidence of past history rewrites. History should be re-scanned with a dedicated tool
(gitleaks/trufflehog) before the repository is ever made public; this audit scanned the working
tree only.

## 5. Container and deployment hardening

| Control | Evidence |
|---|---|
| Base images pinned by digest | `python:3.12-slim-trixie@sha256:5e2bdb1b…` (build), `gcr.io/distroless/base-nossl-debian13:nonroot@sha256:4006ac92…` (assembled — replaced 2026-12-30, see §8) |
| Final stage | `FROM scratch` with only the assembled filesystem + `/app` copied in (`Dockerfile.pilot:57-61`) — no shell, no package manager, no OS utilities |
| Runtime user | `USER 10001:10001` (`:64`), set only after the root-only flatten step |
| Hashed lockfiles | `requirements-paper.hashed.lock`, `requirements-ops.hashed.lock` (`--require-hashes` + `pip check` at `:9`, `:21`) |
| SBOM | `linux-sbom-82ede712adb36abe.json` + `.log` beside the scan; 63 components recorded in `V1_PROGRESS.json:238` |
| Read-only rootfs | `compose.pilot.yaml:7` `read_only: true` |
| Capability drop | `cap_drop: [ALL]` (`:12`) |
| No privilege escalation | `security_opt: no-new-privileges:true` (`:18`) |
| Mounts | `var/pilot:/app/var/pilot` writable; other directories read-only |
| Network exposure | `127.0.0.1:8780:8780` — loopback only (`:4`) |
| Healthcheck | in-image `HEALTHCHECK` polling `/healthz` with the configured `Host` header (`Dockerfile.pilot:65`), plus compose-level check |

### 5.1 Dependencies built from source rather than taken from the base

`Dockerfile.pilot` does not trust the distribution's copies of three security-sensitive
components (`deploy/runtime/README.md` documents each):

| Component | Treatment |
|---|---|
| **SQLite** | 3.54.1 compiled from the official release after verifying its published SHA3-256; the vulnerable Debian library is not copied; `sqlite-build.json` records origin + checksum; the build asserts `sqlite3.sqlite_version == "3.54.1"` (`Dockerfile.pilot:25`) |
| **OpenSSL** | 3.5.9 LTS built from checksum-pinned source plus the upstream fixes for CVE-2026-107494 and CVE-2026-124709; labelled a patched 3.5.9, never described as 3.5.10; QUIC excluded at compile time; TLS 1.2/1.3 handshakes verified by `verify_native_tls.py`; the Debian copy is excluded and acceptance asserts no second system OpenSSL remains |
| **zlib** | pinned to `1:1.3.dfsg+really1.3.1-1+deb13u1` (`:13-14`) |
| **glibc converters** | `CP1255`/`CP1258` removed as the CVE-2026-146838 mitigation (§3.2) |

Debian dependency metadata is deliberately preserved beside every copied OS library so the scanner
retains package coverage — i.e. the build is engineered so that removing a library does not hide
it from the scan. `deploy/runtime/README.md:5` states: *"No CVE ignore list or severity threshold
reduction is used."*

**SEC-04 (P2):** no seccomp profile is named in `compose.pilot.yaml`; the default Docker profile
applies. `no-new-privileges` plus `cap_drop: ALL` largely compensates.

## 6. Threat-model coverage

`docs/release_v1/V1_REQUIREMENTS.csv` lists four release-blocking security requirements, all
marked complete: V1-18 (CSP restricts scripts to hashed inline script), V1-19 (session cookie
HttpOnly/Secure/SameSite), V1-20 (CSRF tokens, origin and content-type validation), V1-21
(response headers). **All four are independently confirmed in code by this audit** — none is a
false claim.

Not covered anywhere: malware/abuse detection, per-account rate limiting (only per-peer), audit
log tamper resistance, multi-factor authentication.

## 7. Verdict

Security engineering here is **above the level of the product's stated scope**: digest-pinned
distroless image, read-only rootfs, capability drop, exact-image time-bounded scan gate with no
waiver path, signed snapshots, strict CSP with script hashing, origin+CSRF+content-type triples,
scrypt hashing, clean secret hygiene. Two blocking facts remain: **the gate is failing on a
libc6 advisory with no published fix (SEC-02)**, and **no MFA (SEC-01)**. Neither is a coding
defect; both are release decisions that must be recorded, not worked around.

## 8. SEC-02 remediation landed 30 December 2026

The advisory had no fix inside the Debian family, so the runtime base changed rather than the
pinned version: `cgr.dev/chainguard/wolfi-base@sha256:2784fca8e78c1f0625487a63bc01b0c86c5fe66c1f3f67ed6bbed48aa6f16200`
(glibc 2.44). The security properties this section credits are unchanged and re-verified against
the new image by probing it, not by reading the Dockerfile:

| Property | State in the Wolfi candidate |
|---|---|
| No shell | `/bin/sh` absent; `ENTRYPOINT ["python", "pilot_server.py"]` resolves to `/usr/local/bin/python` (3.12.16) and nothing else runs |
| No package manager | `/usr/bin/apk`, `/sbin/apk`, `/usr/bin/busybox`, `/usr/lib/libapk.so*` and the apk keyring removed before the final stage |
| No Debian package metadata in a non-Debian image | `/var/lib/dpkg/status*` absent; `deploy/runtime/collect_runtime.py` now **fails** the build if a dependency is not supplied by the base instead of copying Debian provenance into it |
| Non-root | `USER 10001:10001`; the built image reports `uid 10001` |
| Read-only rootfs, `cap_drop: [ALL]`, `no-new-privileges` | unchanged (`compose.pilot.yaml`) |
| OS-library provenance | `/usr/local/share/regime/os-libraries-from-base.json` (14 libraries) plus 32 per-package SPDX documents under `/var/lib/db/sbom/` |
| Scan result | 0 HIGH/CRITICAL; one MEDIUM reported and not waived (`CVE-2026-137940`, `pillow` 13.0.0, no fixed version published); `verify_image_scan.py` → `PASSED_IMAGE_VULNERABILITY_GATE`, `production_approval: true`; scan sha256 `1e5c5c82…`, SBOM sha256 `c28901a1…`, 80 components |

**SEC-01 (no MFA) is untouched** — it remains a release decision, not a code fix. The candidate's
gate verdict is bound to a locally built digest; the shipped digest must be pushed and re-gated
(doc 17 §5, `MASTER_PRODUCTION_EXECUTION_COMMAND.md` §4).

