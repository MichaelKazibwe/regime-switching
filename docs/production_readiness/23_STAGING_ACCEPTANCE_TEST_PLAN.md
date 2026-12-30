# 23 — Staging Acceptance Test Plan

This document is **prescriptive**. Every other document in this set says what is true today; this
one says what must be executed, in what order, with what evidence, before the system is described
as production-ready. It is written so that a second engineer, who has never seen the repository,
could run it.

---

## 1. Entry criteria (must be true before AT-01 starts)

| # | Criterion | Closes |
|---|---|---|
| E-1 | `CVE-2026-146838` resolved or an explicit, signed, time-boxed risk acceptance exists — the gate in `verify_image_scan.py` passes with `production_approval=True` | SEC-02, SC-01 |
| E-2 | Legal sign-off recorded for market-data licensing, and a disclaimer/terms version string is present in the pilot UI and every generated publication | L-01, L-03 |
| E-3 | Repository has a `LICENSE`, the remote is private or the licence question is settled | VCS-01, L-02 |
| E-4 | An alert delivery channel exists and has been proven by a synthetic `ALERT_REQUIRED` reaching the operator | IR-01, Obs-01 |
| E-5 | A staging host exists that is **not** the operator's laptop | Host-01 |
| E-6 | Build under test is a digest `sha256:…`, recorded verbatim in the evidence file | CI-01 |

If any of E-1 … E-5 is false, **stop**: the acceptance run would only re-measure known-failing
conditions.

## 2. Environment definition

| Item | Requirement |
|---|---|
| Host | One Linux VM (2 vCPU, 4 GB, 40 GB disk) or one small managed container host; **not** the developer laptop |
| Orchestration | `compose.pilot.yaml` unmodified, `PILOT_IMAGE` / `PILOT_PROXY_IMAGE` set to digests |
| Scheduler | **systemd only** (remove launchd from the staging path) — `regime-pilot-validation.timer` plus the three pilot jobs |
| TLS | Caddy with ACME against a real hostname; certificate issued over the public internet |
| State | `./runtime` seeded from a **copy** of a real `var/`, never the live directory |
| Accounts | 1 `viewer`, 1 `tester`, 1 revoked user |
| Data provider keys | present in `./.secrets/market.env` only — **assert the web container does not receive them** |
| Clock | NTP-synchronised; record skew |
| Evidence | every command's stdout into `var/acceptance/<run-id>/`, one file per case |

## 3. Test cases

Each case states: **ID — title · steps · expected result · evidence file · finding it retires.**

### Group A — Build and image integrity

- **AT-01 — Digest identity.** `docker image inspect $PILOT_IMAGE --format '{{.Id}}'` and confirm it
  equals the digest under test. *Expected:* exact match. *Evidence:* `A/at-01.txt`. *(CI-01)*
- **AT-02 — Scan gate.** Run `python verify_image_scan.py --image $PILOT_IMAGE --scan <fresh trivy
  json>`. *Expected:* `status` is not `BLOCKED_SECURITY_FINDINGS` and `production_approval` is
  `True`. *Evidence:* `A/at-02.txt`. *(SEC-02)*
- **AT-03 — SBOM captured.** Generate CycloneDX SBOM for the digest; commit it with the run.
  *Evidence:* `A/sbom.cdx.json`. *(CI-01)*
- **AT-04 — Config fail-fast.** `docker compose -f compose.pilot.yaml config` with each of
  `PILOT_IMAGE`, `PILOT_PUBLIC_ORIGIN`, `PILOT_DOMAIN`, `ACME_EMAIL` unset in turn. *Expected:*
  four hard failures, no default substitution. *Evidence:* `A/at-04.txt`.

### Group B — Runtime hardening (asserted on the running container, not the file)

- **AT-05 — Identity.** `docker exec … id` → `uid=10001 gid=10001`. *(SEC-03)*
- **AT-06 — Read-only root.** `touch /app/x` inside the container fails with `Read-only file
  system`. *Evidence:* `B/at-06.txt`.
- **AT-07 — Capabilities and privilege escalation.** `grep CapEff /proc/self/status` → `0000000000000000`;
  `cat /proc/self/status | grep NoNewPrivs` → `1`. *Evidence:* `B/at-07.txt`.
- **AT-08 — No shell and no package manager.** `sh`, `bash`, `apt`, `pip` all absent (`FROM scratch`).
- **AT-09 — Credential separation.** `docker exec pilot env` shows **no** market-data key; the
  `validation` profile container **does** show them. *Expected:* separation confirmed. *(doc 20)*
- **AT-10 — Published ports.** `docker compose ps` shows only `proxy` publishing 80/443. *(doc 20)*
- **AT-11 — Outbound egress.** From the `pilot` container, attempt a TCP connection to an arbitrary
  external host. *Expected:* refused or blocked; record what is actually reachable. *(doc 11)*

### Group C — Transport and browser security

- **AT-12 — Headers.** `curl -sSI https://$HOST/` → `Strict-Transport-Security: max-age=31536000`,
  `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`, `Server` absent, CSP present with a
  `script-src 'sha256-…'` matching a script actually served. *Evidence:* `C/at-12.txt`. *(SEC-04)*
- **AT-13 — Body cap.** POST a 32 KB body to `/api/login`. *Expected:* rejected by Caddy (16 KB cap)
  before the application sees it. *Evidence:* `C/at-13.txt`.
- **AT-14 — Origin lock.** Send a cross-origin `POST /api/…` with a foreign `Origin` header.
  *Expected:* rejected. *Evidence:* `C/at-14.txt`.
- **AT-15 — Cookie flags.** Log in; inspect `Set-Cookie` → `__Host-regime_session`, `Secure`,
  `HttpOnly`, `Path=/`, no `Domain`. *(SEC-04)*
- **AT-16 — Logout clears state.** `POST /api/logout` → `Max-Age=0` plus
  `Clear-Site-Data: "cache", "cookies", "storage"`. *(doc 11)*

### Group D — Identity, authorisation and session

- **AT-17 — Unauthenticated access.** Every `/api/*` and every page except `/login` returns 401/302
  without a session. Enumerate routes from `pilot_server.py` and test each. *(SEC-01)*
- **AT-18 — Role boundary.** `viewer` cannot perform any action available to `tester`; record the
  exact refused endpoints. *(doc 11)*
- **AT-19 — Revoked user.** `revoke-user` for an account with a live session → the next request is
  rejected immediately, not at session expiry. *(L-04)*
- **AT-20 — Password reset invalidates sessions.** `reset-password` kills existing sessions.
- **AT-21 — Brute force.** 20 failed logins for one account within a minute. *Expected:* throttled
  or locked, and an audit record exists. *Evidence:* `D/at-21.txt`. *(SEC-01)*
- **AT-22 — No credential leakage in logs.** Search the container logs for the submitted password
  string and for the session token. *Expected:* zero hits. *(doc 11)*
- **AT-23 — Erasure.** Attempt to remove a user's personal data. **This case is expected to
  FAIL today** — there is no delete/erasure command (L-04). Record the failure; it is the
  acceptance artefact for that finding.

### Group E — Data and publication integrity

- **AT-24 — Publication carries no execution.** For every generated publication and snapshot,
  assert `execution_enabled is False` and `release_approved` matches the release record. *(doc 15)*
- **AT-25 — Determinism.** Regenerate a publication from the same snapshot twice; the payload is
  byte-identical apart from the timestamp fields named in the schema. *(Pub-01…04)*
- **AT-26 — Disclaimer present.** Every generated PDF/HTML publication contains the current
  disclaimer string and terms version. **Expected to FAIL today** (L-03).
- **AT-27 — Stale-session refusal.** Request a publication for a session with no data. *Expected:*
  an explicit "not available", never a silently reused older session. *(DB-01/02)*
- **AT-28 — Read-only web tier.** The `pilot` container cannot create a publication; only the
  `validation` profile can. *(doc 20)*
- **AT-29 — Path containment.** A request naming `..` or a symlink in a publication identifier is
  refused by `contained()`. *(doc 15)*

### Group F — Scheduling, operations and alerting

- **AT-30 — Scheduler is systemd, not launchd.** `systemctl list-timers` shows the pilot timers;
  no launchd agent is loaded on the host. *(Host-02)*
- **AT-31 — Every job produces a heartbeat within one interval.** After 24 h, each of the seven
  jobs has a heartbeat no older than its period, and a non-error exit code. *(Ops-03)*
- **AT-32 — Synthetic alert end-to-end.** Stop one job's timer, wait past its deadline, and confirm
  the operator **receives** the alert by the chosen channel within 15 minutes. *Evidence:*
  timestamped receipt. **This is the single most important case in the plan** — it is the only one
  that proves IR-01/Obs-01 are closed. *(IR-01, Obs-01)*
- **AT-33 — Watchdog staleness.** Disable the watchdog timer for 15 minutes; confirm something
  notices. **Expected to FAIL today** (IR-04).
- **AT-34 — Incident can be closed.** Open the incident raised by AT-32, set a severity, close it
  with a resolution note, and confirm the register distinguishes open from closed. **Expected to
  FAIL today** (IR-02).
- **AT-35 — Access log.** Confirm requests appear in a log with method, path, status and duration,
  and that no secrets or session tokens appear. *(Obs-04)*
- **AT-36 — Error sink.** Force an exception; confirm it reaches a durable, queryable sink rather
  than stdout only. **Expected to FAIL today** (Obs-02).
- **AT-37 — Metrics.** Confirm a scrapeable endpoint or a metric export exists and reports request
  count, error count and job duration. **Expected to FAIL today** (Obs-03).

### Group G — Backup, restore and recovery

- **AT-38 — Backup.** `pilot_admin.py --database …/auth.sqlite3 backup --to <path>` produces a file;
  record its size and hash. *(Ops-04)*
- **AT-39 — Restore integrity.** Restore into a clean directory; `PRAGMA integrity_check` returns
  `ok` (the implementation already asserts this — `pilot_admin.py:193`). *(DB-01)*
- **AT-40 — Restored instance serves.** Point a second container at the restored directory and log
  in with a pre-backup credential. *Expected:* success. *(Ops-04)*
- **AT-41 — Offsite copy exists.** The backup of AT-38 exists somewhere other than the production
  host, and a restore has been performed from **that** copy. **Expected to FAIL today**
  (Host-01, Ops-04).
- **AT-42 — Cold rebuild.** Rebuild the staging host from documented steps alone, in a fresh
  environment, and reach a serving state. *Record every undocumented step* — those are the findings.
  *(Host-05)*
- **AT-43 — Restart safety.** `docker compose restart pilot` mid-request; no partial write, no
  corrupt state, the next request succeeds. *(V1_RESTART_RESULTS)*

### Group H — Performance and capacity

- **AT-44 — Baseline latency.** Fixed 200-request run at concurrency 4 against the landing page and
  the decision workspace; record p50/p95/p99. *(Perf-01)*
- **AT-45 — Concurrency ceiling.** Ramp to 32 concurrent; confirm the 503-with-`Retry-After`
  behaviour appears and that it degrades rather than collapses. *(Perf-01, doc 21)*
- **AT-46 — Load during a job.** Run AT-44 while the validation pipeline is executing; record the
  delta. *(Perf-05)*
- **AT-47 — Asset weight.** Measure total transfer size for a cold decision-workspace load; confirm
  whether compression and asset caching have been added. *(Perf-02)*

### Group I — Browser acceptance (already automated; re-run against the digest)

- **AT-48 — Three engines, exact image.** Chromium, Firefox and WebKit all complete the flow and
  their run hashes match the image digest (`MATCHED_BROWSER_RUNS`, `missing: []` is the current
  proven state). *Evidence:* the QA JSON for the run. *(T-01)*
- **AT-49 — Mobile viewport.** The user flows that matter (login, home, decision workspace,
  publication) render and function at 390 × 844 and 768 × 1024. *(UX-01)*
- **AT-50 — Accessibility pass.** Keyboard-only path to login and to a publication; contrast and
  focus visible; no trap. *(UX-02/03)*

## 4. Mapping of expected failures to findings

| Will fail today | Finding | Blocking? |
|---|---|---|
| AT-23 erasure | L-04 | No (fix: add `delete-user`) |
| AT-26 disclaimer | L-03 | **Yes** |
| AT-33 watchdog staleness | IR-04 | No |
| AT-34 incident closure | IR-02 | No |
| AT-36 error sink | Obs-02 | No |
| AT-37 metrics | Obs-03 | No |
| AT-41 offsite copy | Host-01, Ops-04 | **Yes** |
| AT-02 scan gate | SEC-02, SC-01 | **Yes** |
| AT-11 egress (unknown) | doc 11 | Depends on result |

Everything else should pass on the current build. If any of the "should pass" cases fails, treat
it as a regression and record it against the issue register.

## 5. Exit criteria and sign-off

The build is **production-ready for invited users** when:

1. E-1 … E-6 all hold and are evidenced.
2. AT-01 … AT-50 have been executed, each with a committed evidence file.
3. Every case marked *blocking* in §4 passes.
4. Non-blocking failures are recorded in the issue register with an owner and a date.
5. The JSON sidecars (`test_results.json`, `deployment_checklist.json`) are updated with the run
   id, digest, timestamp, pass/fail per case, and the operator's name.

Sign-off is a single dated line in `deployment_checklist.json`, not a chat message. If the plan is
re-run, it is re-run in full: half an acceptance run proves nothing.



