# 12 — Observability, Logging and Monitoring Audit

Evidence: `structuredlogging.py`, `operationalevent.py`, `operationalhealth.py`,
`alertengine.py` (31,210 bytes), `paperalerts.py`, `emailtransport.py`,
`var/*/heartbeat.json` (4 files, keys read directly), `var/dashboard-publication.log`,
`pilot_server.py:656-657`, `pilot_pipeline.py` (alert references: **none**),
`/tmp/audit/d19.out` (launchd), `docs/release_v1/V1_REQUIREMENTS.csv`.

---

## 1. What observability exists

| Layer | Implementation | Verified |
|---|---|---|
| Structured JSON logging | `structuredlogging.OperationalJSONFormatter` + `OperationalEvent.to_dict()`; severity routed to stdlib logging; falls back to `{"event_type": "LOG_MESSAGE", …}` for non-operational records (`structuredlogging.py:40-55`) | Yes |
| Event identity | `OperationalEvent` carries event type, severity, source, correlation — the formatter preserves them (`:46-47`) | Yes |
| Application logging | `logging.basicConfig(level=logging.INFO)` (`pilot_server.py:1149`); `LOG.exception(...)` on any unhandled failure (`:1119`) | Yes |
| Log redaction | `secretredaction.py` | Yes |
| Health endpoints | `/healthz` (unauthenticated liveness), `/readyz` (authenticated readiness) — `pilot_server.py:732-740`, `:751-935` | Yes |
| Heartbeats | 4 files, each with `status`, `checked_at`, and explicit `execution_enabled` / `promotion_enabled` flags | Yes |
| Heartbeat contents | `daily-alpha-training`: `assessment, checked_at, execution_enabled, expected_session, promotion_enabled, status` · `local-observation-scheduler`: adds `stage, finished_at` · `pilot-daily`: `checked_at, error_type, execution_enabled, retained_revision, status` · `pilot-pipeline`: `duration_seconds, execution_enabled, finished_at, stage, stages, started_at, status, waiting_stages` | Read from disk |
| Pipeline stage reporting | `heartbeat.json` records a `stages` map and a `waiting_stages` list — a caller can see exactly which stage blocks | Read from disk |
| Fault semantics | `pilot-daily` records `error_type: CalledProcessError` and `retained_revision` — the previous verified revision is retained on failure | Read from disk |
| Alert engine | `alertengine.py` (31 KB) with `operationalhealth`, `paperalerts`, `emailtransport` | Present, **but scoped to the paper stack** |

## 2. What does not exist

**Obs-01 (P1) — the deployed pilot path emits no alerts.** Searching `pilot_pipeline.py` for
"alert" returns **zero** matches, and the modules that consume `alertengine` are
`operationalhealth.py`, `paperalerts.py`, `emailtransport.py` and the Phase-5F tests — i.e. the
**paper** subsystem, not the path that runs in production today (`pilot_server.py` +
`pilot_daily.py` + `pilot_pipeline.py`). A stage that fails therefore writes a heartbeat and, as
observed on 2026-12-30, nothing is notified.

Concrete current instance: `var/pilot-daily/heartbeat.json` has `status: FAILED`,
`error_type: CalledProcessError`, `checked_at` 15:41:09Z, and the launch agents have been exiting
`78` for days. **No mechanism other than a human reading files detects this.**

**Obs-02 (P1) — no error-tracking sink.** `pilot_server.py` converts any unexpected exception into
`LOG.exception` + HTTP 503 (`:1118-1120`). With no aggregation and no alerting, a systematic
fault (every `/api/dashboard` raising) is invisible. There is no Sentry-equivalent, no metric
endpoint, and no counter of error classes.

**Obs-03 (P2) — no metrics or dashboards.** There is no `/metrics`, no time series store, and no
dashboards. Trend questions ("is p95 degrading?", "how often does collection fail?") can only be
answered by parsing logs.

**Obs-04 (P2) — access logging is disabled by design.** `log_message` is overridden to `pass`
(`pilot_server.py:656-657`). No request log exists for forensics or for reconstructing a user's
session during an incident.

**Obs-05 (P2) — heartbeat freshness is not checked by anything.** Each heartbeat carries
`checked_at`, but no watchdog compares it against a threshold. A job that stops running entirely
produces **no** heartbeat, and that is indistinguishable from "no news" unless someone diffs
timestamps.

## 3. Is the system observable enough to operate?

For a single operator on one machine, **partially**:

- You can answer "what is the state of each stage?" — read `var/*/heartbeat.json`; the keys are
  explicit and self-describing (`status`, `stage`, `waiting_stages`, `duration_seconds`).
- You can answer "why did it fail?" — `error_type` plus logs.
- You **cannot** answer "tell me when it fails" — that requires a human cron-equivalent.

For any deployment with users, the answer is **no** until Obs-01/02/03 are closed.

## 4. Minimum viable observability to close the gap

| Step | Change | Closes |
|---|---|---|
| 1 | Wire the existing `alertengine` + `emailtransport` into the pilot path: on every pipeline/daily heartbeat, evaluate staleness and failure; send on transition | Obs-01, Obs-05 |
| 2 | Add a heartbeat watchdog: alert if `now - checked_at > 2 × expected_interval` for each heartbeat file | Obs-05 |
| 3 | Enable an application access log to a rotated file (or structured stdout captured by the container runtime), with redaction | Obs-04 |
| 4 | Add `/metrics` (counters for requests by route/status, pipeline stage outcomes, heartbeat age) | Obs-03 |
| 5 | Emit an error counter and capture exception class + route (never payloads) into that counter | Obs-02 |

Every one of these reuses code already present in the repository. No new dependency is required.
