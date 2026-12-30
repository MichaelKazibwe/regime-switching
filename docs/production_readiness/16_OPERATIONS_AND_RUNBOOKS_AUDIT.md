# 16 — Operations and Runbooks Audit

Evidence: `OPERATIONAL_RUNBOOK.md` (480 lines), `MANAGED_PAPER_RUNBOOK.md` (22 lines),
`docs/release_v1/{V1_MAINTENANCE_PLAN,V1_RELEASE_CHECKLIST,V1_KNOWN_LIMITATIONS,
V1_ACCOUNTING_AND_RECOVERY,V1_RESTART_RECOVERY}.md`, `deploy/**`, `launchctl list`,
`var/*/heartbeat.json`, `deploy/runtime/README.md`.

---

## 1. Runbook inventory — measured

| Document | Size | Scope | Assessment |
|---|---|---|---|
| `OPERATIONAL_RUNBOOK.md` | **480 lines** | Paper worker: normal startup, deployment, initial limits, daily operator review, state backup/restore, research snapshot replay, stop & kill switch, startup failure, normal shutdown, abnormal restart, recovery failure, kill-switch incident, circuit-breaker incident, operational-health failure, alert failure, audit-trail failure | **Genuinely operational** — 16+ named sections including three distinct incident procedures |
| `MANAGED_PAPER_RUNBOOK.md` | 22 lines | Managed founder-paper qualification | Adequate for its narrow scope |
| `docs/release_v1/V1_MAINTENANCE_PLAN.md` | 141 lines | 8 GB Mac recovery checks, Python 3.12 qualification, pinned Firefox on macOS 27, isolated Linux diagnostics, replaying financial exports **without starting the VM**, local full-workflow verification | **Strong** — concrete and hardware-specific |
| `V1_ACCOUNTING_AND_RECOVERY.md`, `V1_RESTART_RECOVERY.md` | — | Accounting identities and recovery | Present |
| `deploy/runtime/README.md` | 44 lines | Image composition, from-source SQLite/OpenSSL, CVE mitigation posture | **Exemplary** provenance record |
| `docs/release_v1/V1_RELEASE_CHECKLIST.md` | **9 lines** | Release acceptance | **Stub** — Ops-01 |
| `docs/release_v1/V1_KNOWN_LIMITATIONS.md` | **5 lines** | Known limitations | **Stub** — Ops-01 |

## 2. Findings

**Ops-01 (P1) — the two documents a release reviewer reads first are stubs.**
`V1_RELEASE_CHECKLIST.md` is 9 lines of prose that refers the reader back to "section 31 conditions
in `V1_REQUIREMENTS.csv`"; `V1_KNOWN_LIMITATIONS.md` is a single 5-line paragraph. Neither is a
checklist or a limitations register in any usable sense. The material that would fill them exists
— the runbook has the procedures, `V1_PROGRESS.json` has the open gates, and this audit's documents
06/07/19 enumerate the limitations. The gap is assembly, not knowledge.

**Ops-02 (P1) — the runbook covers the paper worker, not the pilot service.** All 480 lines of
`OPERATIONAL_RUNBOOK.md` describe the paper stack. The service intended to face invited users —
`pilot_server.py` + `pilot_daily.py` + `pilot_pipeline.py`, run by three launch agents or
`compose.pilot.yaml` — has **no operational runbook**: no procedure for "the pilot container will
not start", "the daily refresh failed", "a user reports a 503", "restore
`var/pilot/auth.sqlite3`", or "rotate a launch-agent interpreter path".

**Ops-03 (P1) — the observed state is exactly what an unwritten runbook produces.** On 2026-12-30:

| Agent | Last exit | Meaning |
|---|---|---|
| `com.regime.observation-watchdog` | 0 | ran |
| `com.regime.pilot-daily-refresh` | 0 | ran (its *heartbeat* records `FAILED`) |
| `com.regime.live-observations` | **78** | `EX_CONFIG` |
| `com.regime.p1-research` | **78** | `EX_CONFIG` |
| `com.regime.daily-alpha-training` | **78** | `EX_CONFIG` |
| `com.regime.live-p1-monitor` | **78** | `EX_CONFIG` |
| `com.regime.weekly-portfolios` | **78** | `EX_CONFIG` |

`EX_CONFIG` (sysexits 78) is the kernel-level signal that the job's **configuration is invalid** —
consistent with plists invoking `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3`,
an interpreter no longer present at that path. The supporting evidence agrees: the launchd
`stdout`/`stderr` logs in the heartbeat directories are dated **Nov 17 and Nov 26** — the failing
jobs exit before producing a single line of output, so nothing is logged at all.

**Five of seven agents have been failing silently**, with no alert (Obs-01) and no runbook step
that would have caught it.

**Ops-04 (P2) — no documented backup or restore procedure for the pilot's own state.** The runbook
covers paper state. For the pilot, `pilot_admin.py --database var/pilot/auth.sqlite3 … backup`
exists (`pilot_admin.py:51-92`) and the restart evidence records `pilot_restore: isolated local
restore passed`, but no operator document states when to back up, where the backup goes, how to
verify it, or what the recovery-point objective is.

**Ops-05 (P2) — no on-call or escalation definition.** Nothing states who is notified, within what
time, or what counts as a production incident. For a single-operator system this is a resourcing
fact rather than an oversight — but it must be written down, because it bounds every other
recovery objective in this audit.

## 3. What is genuinely good here

- **Snapshot replay without a VM** (`V1_MAINTENANCE_PLAN.md`) — an operator can verify financial
  exports without starting Colima/Docker. A real daily cost saving.
- **8 GB Mac recovery checks** — the maintenance plan targets the machine the system actually runs on.
- **Pinned Firefox on macOS 27** — a version pin with a reason, not "use a recent browser".
- **Isolated Linux diagnostics** — a documented path to reproduce Linux-only failures.
- **Structured stop/kill-switch/restart/incident sections**, including *Recovery Failure* and
  *Abnormal Restart* — the two sections most runbooks omit.

## 4. Verdict

The repository contains **a good runbook for the wrong system** and **two stubs where the release
decision belongs**. The paper stack's operational knowledge is documented at a level most
seed-stage teams never reach; the pilot service that faces users has none, and the operating
evidence shows five jobs failing silently in precisely the space the missing runbook would cover.
Closing Ops-01/02 and wiring the alert path (Obs-01) is roughly a day of work and removes a whole
class of silent failure.

## 5. Remediation landed 30 December 2026 — the alert path and the incident lifecycle

The operations surface now has the pieces the runbook would tell an operator to use. None of this
replaces the missing pilot runbook (Ops-02) or the unowned on-call (Ops-05); it gives them something
to page.

| Piece | What it does | Where |
|---|---|---|
| Alert channel | Email on each **new** incident through the paper runner's existing transport. Configure `PAPER_SMTP_HOST`, `PAPER_SMTP_SENDER`, `PAPER_ALERT_RECIPIENT` (optional `PAPER_SMTP_PORT`, `PAPER_SMTP_USERNAME`, `PAPER_SMTP_PASSWORD`, `PAPER_SMTP_TLS`). Unconfigured means nothing is sent and `external_delivery` stays `false` | `observation_watchdog.py:99-193` |
| One message per incident | The first delivery writes `var/observation-watchdog/deliveries/<incident_id>.json`; a repeating condition updates the incident's `occurrences` and does not re-send | `observation_watchdog.py:154-183` |
| Severity | `SEV1` pipeline failed, `SEV2` publication at `ALERT_REQUIRED`, `SEV3` everything else | `observation_watchdog.py:25-32` |
| Operator actions | `python observation_watchdog.py --list` (what is open), `--close <incident_id> --operator <who> --note <what was done>` (requires both; keeps a closure history and reopens on recurrence) | `observation_watchdog.py:291-315` |
| Watched watchdog | `watchdog_watch.py` raises `SEV1` when `observation-watchdog/latest.json` is missing, from the future, or older than 2 × 300 s; writes `observation-watchdog/watcher.json`; runs as `com.regime.watchdog-watch` (`StartInterval 300`), registered by `deploy/install_local_observations.py` | `watchdog_watch.py`, `deploy/com.regime.watchdog-watch.plist` |

Two operator notes that belong in any runbook written from this:

- The delivery record, not the mailbox, is the audit trail. `deliveries/` says whether a message was
  attempted and what the transport returned; `latest.json` carries `delivery` and
  `external_delivery`.
- On a fresh install `watchdog_watch` waits one cycle for the watchdog's first run before alerting,
  so a first boot does not page on an empty state directory.

Still open here: **Ops-01/Ops-02** (no pilot-service runbook, no restore procedure for
`var/pilot/auth.sqlite3` in writing), **Ops-05** (no on-call), and **Host-01/Host-02** — all three
jobs still run on the operator's laptop, so an alert about them is still an alert about a machine
that is asleep.

