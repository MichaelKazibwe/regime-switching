# MASTER — Production Execution Command

**Decision on the record: NO-GO** (doc 25). **The audit that produced this document was read-only:**
no code, state, configuration or git history was changed, and no commits were made.

**Status, 31 December 2026: W1 has since been executed in part and is recorded in §4.** The Wolfi base
is committed and pushed (`origin/integration/sovereign-publications-v1` at `b49e0e8`), a clone from
origin installs and runs 1780 tests green, `paper_release.manifest` is clean, and Dependabot PR #11 is
closed as superseded. The one W1 step still open is publishing the image and re-gating the registry
digest. Gates L, H, O and S remain open, so the overall decision has not moved: **NO-GO**, with a
conditional GO for a 3–5 person read-only beta once those four gates close.

This file is the order of operations. If you read only one of the 27 documents, read this one, then
doc 26 for why, then doc 25 for the gates.

---

## 0. The whole task in one screen

| Wave | What it is | Elapsed | Closes |
|---|---|---|---|
| **W0** | Licence, data rights, disclaimer, terms, privacy | **2–4 weeks, calendar-bound — start today** | Gate **L** |
| **W1** | CVE gate, commit what was tested, push, clean clone | 2–3 days (parallel with W0) | Gates **S**, **R** |
| **W2** | One VM, one scheduler, one alert, one tested offsite restore | 2–3 days | Gates **H**, **O** |
| **W3** | Run the 50-case acceptance plan on the new host, rewrite the release record | 3–4 days | Evidence for all five |
| **W4** | 3–5 invited users, read-only, four weeks | 4 weeks observation | Stage 1 exit |
| **W5** | Everything P1/P2 — not assessed here | after W4 | Stage 2 entry |

**Stage 1 (a private beta of 3–5 known people, read-only) is permitted when Gates L, H, S and O are
closed.** R closes almost for free during W1–W2. No other item in this audit blocks that step.

---

## 1. Ground rules

1. **Legal work is calendar time, not effort.** W0 starts today, in parallel with everything else,
   because it is the only work that cannot be compressed by working harder.
2. **A gate is closed by evidence in the repository, not by intention.** Each closing act names a
   file it commits. If a task has no artefact, it is not done.
3. **Do not waive the security gate.** `verify_image_scan.py` has no waiver path by design
   (`"no implicit risk waivers"`). At audit time the expected fix was an open Dependabot PR (#11); it
   turned out to be closed-wont-fix upstream (Debian trixie publishes no fix for `CVE-2026-146838`),
   so the fix became a base-image replacement to Chainguard Wolfi. What never changes is that the fix
   is a new artefact, not a signature.
4. **`execution_enabled` stays `False`.** Through every wave. No broker credentials, no order path,
   no exception — this is what keeps the regulatory surface small (doc 25 §4).
5. **Fail-closed behaviour is correct behaviour.** A failed daily publication and a watchdog that
   raises `ALERT_REQUIRED` are the system working. Never "fix" a missed deadline by publishing
   stale numbers as current.
6. **One change, one evidence file, one commit.** The audit's single worst repository finding
   (A-04/A-05/VCS-02) is that what was tested is not what was committed. Every wave ends with a
   clean-clone check for exactly that reason.
7. **Nothing in `var/` is evidence.** `var/` is 34 GB of historical copies plus live state. The 272
   `.json` files that look like proof in copies under `var/project-review/` belong to earlier
   candidates (Host-01, doc 20).

---

## 2. What the starting position actually is

- **1,765 tests pass in 296.20 s, exit 0** — this audit, `.venv` Python 3.14.3, on a tree that
  includes uncommitted work.
- Three browser engines matched against an exact image digest, `missing: []`.
- Container hardening is at or above industry practice.
- **`docs/release_v1/V1_PROGRESS.json`: `security_gate: FAILED`, `deployment: false`,
  `classification: C`, `verified_sections: 0` of 33, `qa_vm: stopped`.**
- Five of seven launchd agents exiting **78**; watchdog state `ALERT_REQUIRED`; daily publication
  `FAILED`; weekly completed five days late; **79 incident records, all `OPEN`**; alert delivery
  is local-file only (`external_delivery: false`).
- No `LICENSE`, no disclaimer, no terms, no privacy notice; market data from an unlicensed source.

Everything in W1–W3 exists to convert the first two bullets into evidence a stranger can verify.

---

## 3. W0 — Legal and licensing (start today; 2–4 weeks elapsed)

**Issues:** VCS-01, L-01, L-02 (= VCS-01), L-03, L-04.
**Gate:** L. **Acceptance cases:** AT-23, AT-26.

| # | Task | Owner | Evidence to commit |
|---|---|---|---|
| 1 | Written legal advice on using `yfinance` → Yahoo endpoints for stored and redistributed prices | counsel | `docs/legal/data-licensing-opinion.md` |
| 2 | Contract a licensed provider **or** document why the use is permitted | author | provider agreement reference, or the opinion from (1) |
| 3 | Written regulatory opinion on publishing portfolio recommendations to named individuals | counsel | `docs/legal/regulatory-boundary-opinion.md` |
| 4 | Commit a `LICENSE`; decide whether the remote stays public | author | `LICENSE`, `LICENCE_DECISION.md` |
| 5 | Draft disclaimer, terms of use, privacy notice; give each a version string | author + counsel | `docs/legal/*.md`, string constant in the UI and publication renderer |
| 6 | Ship the disclaimer in the UI **and** in every generated publication | author | AT-26 evidence |

**Exit criteria (Gate L):** a `LICENSE` exists; the data source is licensed or advised unnecessary;
a versioned disclaimer appears in the UI and in every generated publication; the remote's
visibility is recorded.

**Do not** publish, invite, screenshot, or describe the product publicly before this gate closes.
The cheapest thing in the whole audit to fix — one markdown file — is also the one that converts a
readable repository into a lawful one.

---

## 4. W1 — Unblock the release gate and the repository (2–3 days, parallel with W0)

**Issues:** SEC-02, SC-01, A-04, A-05, Pub-02, VCS-02, REL-02, VCS-03.
**Gates:** S, R. **Acceptance cases:** AT-01, AT-02, AT-03, AT-04.

The security gate, verified exactly as the project intends it to be verified:

```sh
# 1. Build the candidate and scan the digest (Trivy JSON, <24 h old — older is rejected).
# 2. Feed the scan to the project's own gate; exit code 2 means findings remain.
.venv/bin/python verify_image_scan.py \
  --scan   var/release/scan.json \
  --image  <repo>@sha256:<digest> \
  --output var/release/image-scan-verdict.json
# expect: PASSED_IMAGE_VULNERABILITY_GATE 0
```

`verify_image_scan.py` requires the scan to be bound to the exact image identity and created within
86,400 seconds; `production_approval` is `False` whenever any HIGH/CRITICAL finding is unresolved.
At audit time that verdict was `BLOCKED_SECURITY_FINDINGS` with `CVE-2026-146838` on `libc6`
`2.41-12+deb13u6` (`docs/release_v1/V1_PROGRESS.json`), and Dependabot PR #11
(`distroless/base-nossl-debian13` `4006ac9` → `a6d287e`) looked like the cheapest path. Both
statements are superseded by the status note at the end of this section.

| # | Task | Evidence |
|---|---|---|
| 1 | Re-scan and re-verify the **shipped registry digest** after the push (the local candidate already passes — see the status note) | `image-scan-verdict.json`, scan JSON |
| 2 | `git add conftest.py` — an untracked `conftest.py` means a clean clone cannot run the suite | commit |
| 3 | Commit the Publication Studio and the Sovereign work (A-05, Pub-02) | commit |
| 4 | Push to the remote; verify from a clean clone | clean-clone log |
| 5 | Delete stray artefacts (`deploy/__pycache__/*.pyc`, 34 GB of `var/` copies) | commit, disk report |

**Status, 30 December 2026 — task 1 is done in code, Gate S is closed on the candidate only.**
Dependabot PR #11 was not the path: Debian trixie carries no fix for `CVE-2026-146838`, so the
runtime base moved to `cgr.dev/chainguard/wolfi-base@sha256:2784fca8…` (glibc 2.44) with the C
library and ten companion packages supplied by that base instead of copied out of the build image
(`Dockerfile.pilot:36-53`, `deploy/runtime/collect_runtime.py`). A scan of the candidate returns
`PASSED_IMAGE_VULNERABILITY_GATE`, `unresolved_count: 0`, `production_approval: true`. The digest,
the scan and SBOM hashes and the image-contents probe are recorded in
`docs/production_readiness/LOCAL_EXECUTION_2026-12-30.md` §W1, and the four evidence files with a
README that reads its figures out of them are in `docs/release_v1/wolfi_candidate/`; doc 17 §5 and
doc 11 §8 carry the supply-chain and hardening reading.

**Status, 31 December 2026 — tasks 2 to 5 are done and on the remote; the one remaining step is
publishing the image.** `conftest.py` and the Publication Studio are committed (`2654213`, `b93e3f3`),
the Wolfi base is committed (`721cbb1`), the stray artefacts are out of the tree, and
`integration/sovereign-publications-v1` is on origin at `b49e0e8` (PR #11 commented and closed as
superseded, not merged). A clone from origin — not from the working directory — installs from the four
hashed lockfiles with `pip check` clean and runs **1780 passed in 202.59s, exit 0**;
`paper_release.manifest` in that clone returns `clean_commit: true`, `qualification: RELEASE_SOURCE`
over 137 files. Commits after `b49e0e8` touch only files under `docs/production_readiness/`.

What still blocks Gate S (and the last item under Gate R) is that the evidenced image is **locally
built**. The digest that ships has to be built from the pushed commit, pushed to the registry, and
re-scanned under its registry digest — `verify_image_scan.py` binds to `ImageID` or a `RepoDigests`
entry of the scan, and a local build has only the former. `var/` is not evidence (rule 7): the
SHA-like figures in `LOCAL_EXECUTION_2026-12-30.md` are reproducible references, not substitutes
for the pushed artefact. No registry credential is configured on this machine (`~/.docker/config.json`
holds no `auths`, and the `gh` token carries `repo`, `workflow`, `read:org`, `gist` but not
`write:packages`), so the registry and the credential are an owner decision, not a code change:

```sh
# 1. Build from the pushed commit, not from an uncommitted tree.
git clone --branch integration/sovereign-publications-v1 <remote> /tmp/ship && cd /tmp/ship
docker buildx build --platform linux/arm64 -f Dockerfile.pilot \
  -t <registry>/<owner>/regime-pilot:<tag> --push .
# 2. Capture the digest the registry returned, then re-scan and re-gate under that identity.
docker buildx imagetools inspect <registry>/<owner>/regime-pilot:<tag>     # RepoDigests / Digest
trivy image --format json      --output trivy-scan.json <registry>/<owner>/regime-pilot@sha256:<digest>
trivy image --format cyclonedx --output sbom.cdx.json  <registry>/<owner>/regime-pilot@sha256:<digest>
.venv/bin/python verify_image_scan.py --scan trivy-scan.json --sbom sbom.cdx.json \
  --image <registry>/<owner>/regime-pilot@sha256:<digest> --output image-scan-verdict.json
# expect: PASSED_IMAGE_VULNERABILITY_GATE, unresolved_count 0, production_approval true
```

The clean-clone check is the one that matters, and it is four commands (all four lockfiles — without
`requirements-browser.hashed.lock` the three browser tests in `test_sovereign.py` skip):

```sh
git clone --branch integration/sovereign-publications-v1 <remote> /tmp/clean && cd /tmp/clean
python -m venv .venv && .venv/bin/python -m pip install --require-hashes \
  -r requirements-paper.hashed.lock -r requirements-ops.hashed.lock \
  -r requirements-dev.hashed.lock -r requirements-browser.hashed.lock
.venv/bin/python -m pytest -q          # expect: 1780 passed, exit 0
```

**Exit criteria:** `verify_image_scan.py` returns `production_approval: true` against a scan of the
digest to be shipped; the suite passes on a clean clone of the pushed commit; `V1_PROGRESS.json` no
longer reports `verified_sections: 0`.

---

## 5. W2 — Operability: one host, one scheduler, one alert, one tested restore (2–3 days)

**Issues:** Host-01, Host-02, Ops-03, Risk-02, Ops-04, IR-01, Obs-01, IR-04, IR-02, IR-03.
**Gates:** H, O. **Acceptance cases:** AT-30 – AT-41.

| # | Task | Evidence |
|---|---|---|
| 1 | Provision **one** small Linux VM or managed container host; deploy `compose.pilot.yaml` there (digest-pinned, no published backend port, `read_only`, uid 10001) | host record: OS, Docker, kernel, disk; `docker compose -f compose.pilot.yaml config` output |
| 2 | Move state with it. `var/pilot/` (auth SQLite, paper history) and the publication tree are the state | restore log |
| 3 | Settle the scheduler: **systemd only** on the host. Delete or repair the five launchd agents that exit 78 (`deploy/*.plist`, `deploy/pilot/*.plist`) | commit removing/repairing the plists |
| 4 | Offsite backup of state, nightly, encrypted, **pruned** — not a 34 GB copy | backup job, retention policy |
| 5 | Perform and record a restore from that offsite copy | `AT-41` evidence |
| 6 | One alert delivery channel; prove it with a synthetic `ALERT_REQUIRED` | `AT-32` evidence: a message a human actually received |
| 7 | Watch the watchdog: alert if `observation_watchdog/latest.json` is older than 2× `StartInterval` (300 s) | `AT-33` |
| 8 | Incident register gets severity and a close action | `AT-34` |

**Status, 30 December 2026 — rows 6, 7 and 8 are implemented; none of them is proven.** The
watchdog now emails each new incident once through the paper runner's existing SMTP path
(`PAPER_SMTP_HOST`, `PAPER_SMTP_SENDER`, `PAPER_ALERT_RECIPIENT`), records a delivery per incident
under `var/observation-watchdog/deliveries/`, ranks incidents `SEV1`–`SEV3`, and closes them with
`python observation_watchdog.py --close <id> --operator <who> --note <what was done>` (`--list`
shows what is still open). `watchdog_watch.py` + `deploy/com.regime.watchdog-watch.plist` raise a
SEV1 incident when the watchdog's own `latest.json` is missing, from the future, or older than
2 × 300 s. Tests: `test_watchdog_alerts.py` (7). With no SMTP configuration nothing is sent and
`external_delivery` stays `false`, so **Gate O still requires a real message a human received**
(AT-32) on the new host — the code path is ready, the proof is not.

**Backup and restore, with the commands that exist:**

```sh
# Backup. pilot_admin asserts PRAGMA integrity_check == ok on the copy before it reports success.
.venv/bin/python pilot_admin.py --database var/pilot/auth.sqlite3 \
  backup /srv/backup/pilot-auth-$(date -u +%Y%m%dT%H%MZ).sqlite3
# Users, roles and revocation are also operator-visible state:
.venv/bin/python pilot_admin.py --database var/pilot/auth.sqlite3 list-users
# Watchdog is argument-free and prints its decision to stdout:
.venv/bin/python observation_watchdog.py
```

**What "healthy" looks like on the new host (today it is not):** seven of seven jobs producing fresh
heartbeats; `observation-watchdog/latest.json` `status` either `HEALTHY_LOCAL_OBSERVATIONS`
or — when something is genuinely wrong — `ALERT_REQUIRED` **with a human notified**. Right now the
file says `ALERT_REQUIRED`, `external_delivery: false`, the daily publication is `FAILED` with
`recorded_session: null`, the weekly is `CURRENT` with `weekly_completed_after_deadline: true`, and
79 incident files sit in `var/operations-support/incidents/` all at `"status":"OPEN"`.

**Exit criteria (Gates H and O):** the service runs on a host that is not the operator's laptop;
state is backed up off that host; a restore has been performed from that backup; one alert delivery
channel has carried a synthetic miss to a human; heartbeats exist for all seven jobs; the watchdog is
itself watched.

---

## 6. W3 — Acceptance run and release record (3–4 days)

**Issues:** Ops-01, Ops-02, REL-01, CI-01, CI-02, SEC-03, SEC-04, Obs-02, Obs-03, Obs-04, API-03.
**Acceptance cases:** all 50, in full, on the new host, against the digest to be shipped.

1. Add access logging, an error sink and a metrics endpoint (the server currently has none of the
   three; it does have `Cache-Control: no-store`, HSTS and `nosniff`, and a bounded semaphore that
   answers `503 Retry-After: 1` at eight in-flight requests).
2. Tag a release candidate; publish CI evidence **inside** the repository (run log, SBOM, scan JSON).
3. Execute `23_STAGING_ACCEPTANCE_TEST_PLAN.md` AT-01 → AT-50. Record each case's evidence path.
   `deployment_checklist.json` is the machine-readable copy of that list.
4. Rewrite `V1_RELEASE_CHECKLIST.md` and `V1_KNOWN_LIMITATIONS.md` for real; update
   `V1_PROGRESS.json` so `verified_sections` is no longer 0.
5. Re-issue doc 25 with the new evidence and a new date.

**Twelve of the fifty cases are predicted to fail today** (AT-02, AT-23, AT-26, AT-30, AT-31, AT-32,
AT-33, AT-34, AT-35, AT-36, AT-37, AT-41) and **eight cannot be settled without a host that is not
this laptop** (AT-11, AT-21, AT-42, AT-44, AT-46, AT-47, AT-49, AT-50). Seven cases are launch
blocking: AT-01, AT-02, AT-24, AT-26, AT-31, AT-32, AT-41.

**Exit criteria:** all 50 cases executed with evidence; every blocking case passes;
`V1_PROGRESS.json` classification is no longer `C`.

---

## 7. W4 — First invited users: 3–5 people, read-only (4 weeks observation)

**Issues:** SEC-01, Perf-01, L-05, L-06, L-07, Host-03. **Acceptance cases:** AT-23, AT-44 – AT-47.

| Condition | Requirement |
|---|---|
| Gates | **L, H, S, O closed** (R expected closed too) |
| Users | 3–5, personally known, each told in writing what the system is and is not |
| Role | `viewer` only. Nothing `tester` |
| Delivery | Publication delivery **manual**, not scheduled |
| Data | One market, one asset set, one publication cadence |
| Support | Named operator, personal contact, a stated response expectation — not an SLA |
| Monitoring | AT-32 proven: a silent failure reaches a human |
| Rollback | `revoke-user`, stop the proxy, restore the pre-beta backup — minutes, not a migration |

```sh
# Invite (read-only) and revoke. There is no self-service signup by design.
.venv/bin/python pilot_admin.py --database var/pilot/auth.sqlite3 add-user <name> --role viewer
.venv/bin/python pilot_admin.py --database var/pilot/auth.sqlite3 revoke-user <name>
```

Before the first invitation, add an **erasure path** for personal data (AT-23). Today the operator
CLI can `add-user`, `revoke-user`, `reset-password`, `list-users`, `init-paper-history` and
`backup` — and cannot delete a person's record. For a pilot that holds names and email addresses,
that is the gap that turns a courtesy into an obligation.

Before the first invitation, also run one real load profile — 200 requests — and record p50/p95/p99
(AT-44 – AT-47). The only latency number that exists today is p95 **0.858 s over 24 requests**, which
is a smoke test, not an SLO.

**Exit criteria (Stage 1):** four consecutive weeks with all scheduled jobs completing, zero
unresolved incidents, no data incident, and users confirming the published numbers match the
documented methodology — then, and only then, re-issue doc 25 for Stage 2.

---

## 8. W5 — Stage 2 and beyond (not assessed)

Everything P1 and P2: a second price provider with failover (D-02), survivorship-free universe
construction (R-02, the most serious quant defect), held-out evaluation windows (M-03), static-asset
caching and gzip at the proxy (Perf-02), a documentation index and glossary (Doc-01, Doc-03 – Doc-05),
and a staging tier distinct from production (Host-03). Stage 3 requires a contracted data licence and
a second host; it is not assessable from this audit.

---

## 9. Definition of done for Stage 1 — the checklist

- [ ] **Gate L** — `LICENSE` committed; data rights settled in writing; disclaimer + terms + privacy
      notice shipping in the UI and in every publication (AT-23, AT-26).
- [ ] **Gate H** — service on a host that is not the laptop; offsite backup; **restore performed**
      (AT-38 – AT-41).
- [ ] **Gate S** — `verify_image_scan.py` returns `PASSED_IMAGE_VULNERABILITY_GATE`,
      `production_approval: true`, `unresolved_count: 0` (AT-02).
- [ ] **Gate O** — one alert channel proven with a synthetic miss; seven fresh heartbeats; watchdog
      watched (AT-31, AT-32, AT-33).
- [ ] **Gate R** — digest built from a pushed commit; suite passes on a clean clone;
      `verified_sections` no longer 0 (AT-01 – AT-04). Doc 25 treats this as following almost free
      from Gate H: a hosted deployment cannot escape being built from a commit.
- [ ] All 50 acceptance cases executed with committed evidence; seven blocking cases pass.
- [ ] `execution_enabled` still `False`, verified in the shipped artefact.
- [ ] Doc 25 re-issued, dated, with the new evidence.

**Nothing else is required to invite five people read-only.** That is the honest size of the
remaining work — a licence, a disclaimer, a VM, a backup, and one email that actually arrives.

---

## 10. Stop conditions and anti-priorities

Do not start, even if it feels productive:

- **Do not rewrite for horizontal scale before the first user.** File locks and in-process caches
  make this single-instance by design (Perf-04). It is a redesign, not a config change, and it is
  not what stands between this system and five users.
- **Do not begin with P2 product-surface work.** The P2 list is large and pleasant. None of it
  closes a gate.
- **Do not publish, screenshot, demo publicly, or describe the system as production-ready** while
  the verdict is NO-GO. `docs/release_v1/V1_PROGRESS.json` is already a NO-GO; this audit confirms
  it rather than overrules it.
- **Do not add a second scheduler.** macOS launchd agents and Linux systemd units currently coexist
  and the macOS ones are broken. Choose systemd on the new host and delete the other set.
- **Do not enable trading.** `execution_enabled` is `False` by invariant, and "by convention" is the
  finding (A-07/Risk-01): make it one server-side gate, do not loosen it.
- **Do not treat a passing test suite as readiness.** 1,765 passing tests coexist with a failed
  security gate, a failed daily publication, and 79 open incidents. The suite measures code.

**Stop and re-decide** if any of these happen: a data incident involving an invited user; the
watchdog going more than one interval without a fresh heartbeat after W2; a restore that does not
verify (`PRAGMA integrity_check` not `ok`); any HIGH/CRITICAL finding that is not fixable by a base
image bump; or legal advice that forbids the current data source outright — in which case Gate L
reopens as a product decision, not an engineering one.

---

## 11. Re-assessment

Re-issue **doc 25** with a new date and the new evidence when all of the following are true:

1. `verify_image_scan.py` returns `production_approval: true` against the digest to be shipped.
2. A `LICENSE`, disclaimer, terms and privacy notice exist and ship with the output.
3. Legal advice on the data source is on file (or a licensed provider is contracted).
4. The service runs off the laptop and one restore from the offsite backup has been performed.
5. One real alert has been received by a human, end to end.
6. The 50 acceptance cases have been executed with committed evidence.

At that point the honest answer to "can we invite five people?" changes from no to yes — and doc 25,
not a conversation, is where that answer is recorded. Everything downstream (Stage 2, Stage 3) needs
what Stage 1 proves: that the institution around the code is now real.

---

## 12. The deliverable set

| File | What it is |
|---|---|
| `01` … `26` | The 26 domain audits, ending with the Go/No-Go (25) and the executive report (26) |
| `APPENDIX_LOCAL_RELEASE_VERIFICATION.md` | How the local release evidence was reproduced |
| `MASTER_PRODUCTION_EXECUTION_COMMAND.md` | This file — the order of operations |
| `readiness_scorecard.json` | 46/100 across sixteen dimensions, verdict NO-GO, all five gates false |
| `issue_register.json` | 99 rows, 86 distinct issues, alias groups, per-issue docs |
| `execution_roadmap.json` | Waves W0 – W5 with issues, tasks and exit criteria |
| `deployment_checklist.json` | AT-01 … AT-50 with expected outcome today, blocking flag, run block |
| `test_results.json` | This audit's suite run and the conflicting records it contradicts |
| `system_inventory.json` | Measured facts: code volume, docs volume, packaging, state, scheduling |

**Evidence base:** full suite 1,765 passed / 0 failed / 0 skipped / 296.20 s / exit 0 on
`integration/sovereign-publications-v1` at `0bc55415`; live state read at 2026-12-30T16:47Z;
`V1_PROGRESS.json` self-assessment `classification: C`, `verified_sections: 0`.

**Mutations by this audit: none.** No commits, no code changes, no state changes, no deletions. The
only files written were inside `docs/production_readiness/` and the temporary evidence directory
`/tmp/audit/`.
