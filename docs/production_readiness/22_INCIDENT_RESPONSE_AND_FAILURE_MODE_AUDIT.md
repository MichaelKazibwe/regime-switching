# 22 — Incident Response and Failure-Mode Analysis

Evidence: `observation_watchdog.py` (read in full), `deploy/com.regime.observation-watchdog.plist`,
`var/observation-watchdog/latest.json`, `var/operations-support/incidents/*.json` (79 records,
counted and grepped), `launchctl list`, `var/*/heartbeat.json`, `OPERATIONAL_RUNBOOK.md`,
`verify_snapshot()` (`pilot_release.py`), `verify_image_scan.py`.

---

## 1. Detection — what exists, precisely

An independent monitor **does** exist. `observation_watchdog.py` is launched by launchd every
**300 s** (`StartInterval 300`, `ProcessType Background`, `RunAtLoad true`, `Umask 63`) and its
docstring is candid about its own limitation:

> *"Independent local missed-job monitor; no external message delivery."*

What it actually checks, and the conditions that raise an alert:

| Check | Condition for `ALERT_REQUIRED` |
|---|---|
| Integrated shadow job | `strategy_healthcheck.health()` status is not `HEALTHY_SHADOW_JOB` / not legitimately pending |
| Observation scheduler tick | `var/local-observation-scheduler/heartbeat.json` older than **7,200 s** (2 h), or `FAILED` / `RETRY_BUDGET_EXHAUSTED` |
| Live observation cycle | status not `PASSED_SHADOW_ONLY`, or its `market_session` ≠ expected session |
| Daily publication | `source_status` ∈ {`FAILED`, `RETRY_LIMIT_REACHED`, `RETRY_BUDGET_EXHAUSTED`}, or session ahead of expected, or **deadline passed** (`session T22:30Z` + **2 h 15 m**) |
| Weekly publication | not `COMPLETED_REVIEW_ONLY` for the expected session, or past deadline |
| Pipeline heartbeat | `status == "FAILED"` sets `pipeline_failed` |

It also **rejects future timestamps** (`"Future publication timestamp"` raises) — a clock-skew and
evidence-tamper guard that most homegrown monitors omit.

## 2. The state at audit time (2026-12-30T16:47Z)

```json
{"status": "ALERT_REQUIRED",
 "core": {"expected_session": "2026-12-29", "status": "HEALTHY_SHADOW_JOB"},
 "publications": {
   "daily":  {"expected_session": "2026-12-29", "deadline_at": "2026-12-30T00:45:00+00:00",
              "source_status": "FAILED", "recorded_session": null, "status": "ALERT_REQUIRED"},
   "weekly": {"expected_session": "2026-12-24", "recorded_session": "2026-12-24",
              "source_status": "COMPLETED_REVIEW_ONLY", "status": "CURRENT",
              "weekly_completed_after_deadline": true}},
 "pipeline_failed": false, "execution_enabled": false, "external_delivery": false,
 "incident_id": "0db4b3e8…"}
```

- The **daily publication is `FAILED`** and has missed its 00:45Z deadline; the monitor has
  correctly raised `ALERT_REQUIRED`.
- The **weekly publication completed 5 days late** (expected session 2026-12-24, deadline
  2026-12-25T00:45Z, recorded 2026-12-30T12:51Z) and is flagged
  `weekly_completed_after_deadline: true`.
- The incident register contains **79 records, every one `status: "OPEN"`**, created between
  **2026-12-09 and 2026-12-30** (~3.8 per day). 30 were triggered by `pipeline_failed`; 48 involve
  the daily publication, 46 the weekly.

## 3. Failure-mode inventory

| Failure | Behaviour observed | Verdict |
|---|---|---|
| Daily collection fails (provider/network error) | `status: FAILED`, `recorded_session: null`, no publication written, watchdog `ALERT_REQUIRED` | **Fails closed, correctly.** No partial portfolio reaches a user |
| Pipeline resource waiting | `WAITING` / `collection` / `WAITING_FOR_RESOURCES` | Correct back-pressure; visible in the state file |
| Snapshot accepted with execution enabled | `verify_snapshot()` rejects — `execution_enabled is False` is a hard requirement | **Correct** — an invariant, not a convention (doc 15) |
| Dependency path traversal in release packaging | `contained()` refuses `..` and symlink escapes | **Correct** |
| Image scan finds HIGH/CRITICAL | `status="BLOCKED_SECURITY_FINDINGS"`, `production_approval=False`, exit `2` | **Correct**, no waiver path (SEC-02) |
| Interpreter missing for a launch agent | Kernel exit **78**; no output, no heartbeat, no alert | **Silent failure** — five agents (doc 16) |
| Watchdog finds a missed job | Writes `latest.json` + an `OPEN` incident record locally | **Detected, not delivered** (IR-01) |
| Web tier overload | Immediate `503` + `Retry-After: 1` (doc 21) | **Correct** |

The pattern is unmistakable: **every data-integrity path fails closed; every notification path
stops short of reaching a human.**

## 4. Findings

**IR-01 (P0) — the alert has no recipient.** The watchdog's `latest.json`, the incident records,
and the launchd logs all live under `var/` on the same host that produces them. `external_delivery`
is hard-coded `False`, as the docstring states. `ALERT_REQUIRED` has been the standing state for
at least three weeks, and the only way to learn that is to open a JSON file on the laptop. Alerting
that terminates in a file on the failing machine is not incident response; it is a diary.

**IR-02 (P1) — the incident register is append-only and unattended.** 79 records, **all `OPEN`**,
none acknowledged, none closed, none owned, none with a resolution note. `retain_incident()`
writes with `exclusive=True` and never revisits. So an incident from 2026-12-09 and one from
2026-12-30 look identical, and the file count carries no operational information. There is no
severity, no triage, no postmortem, no link to a fix, no "known issue" marker.

**IR-03 (P1) — a permanently alerting system is a silent system.** With `ALERT_REQUIRED` the
standing state for 21 days and ~4 new incidents per day, the signal has been normalised away. Even
if a notification channel were added tomorrow, it would emit continuously until the daily
collection failure and the weekly deadline drift are addressed. The alert volume must come down
*with* the channel, not after it.

**IR-04 (P1) — the watchdog watches some jobs and nobody watches it.** It covers the shadow job,
the observation scheduler, the live cycle, `pilot-daily`, the weekly portfolio and the pipeline
heartbeat. It does **not** cover the three agents that are currently failing — `p1-research`,
`daily-alpha-training`, `live-p1-monitor` — and there is no dead-man's switch on the watchdog
itself: if it stops being scheduled, every check simply goes quiet. Its launchd log has not been
written to since **Nov 27**, which is exactly what a stopped monitor looks like from the outside.

**IR-05 (P2) — no incident lifecycle for the pilot service.** No severity scale, no defined
detection-to-response target, no on-call (Ops-05), no postmortem template, no blow-by-blow
procedure for any pilot-side failure (Ops-02). The paper stack has three incident runbook
sections (doc 16); the service facing users has none.

**IR-06 (P2) — late completion is recorded but not escalated.** `weekly_completed_after_deadline`
is a boolean in a JSON field. A publication that completed five days after its deadline is a
material reliability event for a product whose users expect a weekly portfolio; the system treats
it as a footnote.

## 5. Verdict

**Detection engineered, response absent.** This is the most complete failure-detection apparatus
observed in the audit — independent monitor, 300 s cadence, seven explicit alert conditions,
deadline arithmetic, future-timestamp rejection, and immutable incident evidence retained rather
than overwritten. Then the last step is missing: nothing tells anyone. Combined with an
append-only register of 79 open incidents, a permanently-alerting baseline, three unmonitored
failing agents and an unmonitored monitor, the operational reality is a system that has been
quietly degraded for three weeks with no human in the loop.

The fix is small and unblocked: one delivery channel (even an email from a provider the operator
already trusts), a severity field plus a "close" action, and a `StartInterval`-based staleness
check on the watchdog itself. That work is worth more than any remaining code-quality improvement
in this audit, because it converts extraordinarily good instrumentation into an operational
capability.

---

## 6. Remediation landed 30 December 2026 (evidence, not yet a closed gate)

The three code-side gaps — severity, closure, delivery, and a monitor for the monitor — are now
implemented and covered by tests. **Gate O stays open** until the channel is configured with real
credentials and one synthetic miss is proven to reach a human (`MASTER_PRODUCTION_EXECUTION_COMMAND.md`
§5, AT-31).

| Finding | Change | Evidence |
|---|---|---|
| IR-01 alert has no recipient | `observation_watchdog.deliver_once()` writes one delivery record per incident under `var/observation-watchdog/deliveries/<incident_id>.json` and emails through the existing paper alert path (`AlertEngine` + `EmailNotificationTransport`). Configuration reuses the paper runner's environment: `PAPER_SMTP_HOST`, `PAPER_SMTP_SENDER`, `PAPER_ALERT_RECIPIENT` (optional `PAPER_SMTP_PORT`, `PAPER_SMTP_USERNAME`, `PAPER_SMTP_PASSWORD`, `PAPER_SMTP_TLS`). With no configuration nothing is sent, `external_delivery` stays `false` and the local record remains authoritative | `observation_watchdog.py:99-193`; `test_watchdog_alerts.py::test_unconfigured_channel_reports_without_writing_a_delivery` |
| IR-02 register is append-only and unattended | `register_incident()` keeps the first `detected_at`, counts `occurrences`, and reopens a closed incident with a `closures` history instead of creating a new file. `close_incident()` requires `--operator` and `--note`; `open_incidents()` lists what is still awaiting a human. CLI: `python observation_watchdog.py --list`, `--close <incident_id> --operator <who> --note <what was done>` | `observation_watchdog.py:34-97,291-310`; `test_watchdog_alerts.py::test_closing_requires_an_operator_and_a_resolution_and_keeps_history` |
| IR-03 no severity scale | `incident_severity()` ranks by the first broken link: `pipeline_failed` → **SEV1**, any publication at `ALERT_REQUIRED` → **SEV2**, everything else → **SEV3** | `observation_watchdog.py:25-32`; `test_watchdog_alerts.py::test_incident_severity_and_repeat_counting` |
| IR-04 nobody watches the watchdog | `watchdog_watch.py` reads `observation-watchdog/latest.json`, raises a SEV1 incident when the watchdog's `checked_at` is missing, in the future, or older than `2 × 300 s`, writes `observation-watchdog/watcher.json`, and ships as `deploy/com.regime.watchdog-watch.plist` (`StartInterval 300`, registered by `deploy/install_local_observations.py`). A one-shot grace applies until the watchdog has run once on a fresh install | `watchdog_watch.py`; `deploy/com.regime.watchdog-watch.plist`; `test_watchdog_alerts.py::test_staleness_monitor_graces_first_run_then_alerts` |
| IR-06 late completion is a footnote | The watchdog's publication checks already carry `weekly_completed_after_deadline`; a weekly publication at `ALERT_REQUIRED` now becomes a SEV2 incident with a delivery record rather than a status field alone | `observation_watchdog.py:195-290` |

Still open: **IR-05** (no pilot-service runbook or on-call, docs 16 and 20), **IR-03's volume** (the
daily collection failure and weekly deadline drift that make `ALERT_REQUIRED` the standing state
are data/provider problems, not code problems), and the three unmonitored agents named in IR-04 —
`p1-research`, `daily-alpha-training`, `live-p1-monitor` — which now fail loudly at the launchd
level (exit 78) but are still outside the watchdog's `check()` list.


