# 21 — Scalability and Performance Audit

Evidence: `pilot_server.py` (`BoundedServer`, `send`, headers), `pilot_auth.py` (SQLite PRAGMAs),
`pilot_pipeline.py` (`limit_worker_threads`), `pilot/` asset sizes, `docs/release_v1/V1_PROGRESS.json`
(acceptance latency), full-suite and restart timings, `/tmp/audit/pytest.out`, `pytest.ini`.

---

## 1. Measured characteristics

| Property | Value | Source |
|---|---|---|
| HTTP server model | `BoundedServer(ThreadingHTTPServer)`, `daemon_threads = True`, `allow_reuse_address = True` | `pilot_server.py:613-615` |
| Concurrency bound | `BoundedSemaphore(workers)` default **8**; non-blocking acquire → immediate `503` + `Retry-After: 1` | `pilot_server.py:617-627` |
| Bounded work pool | `ThreadPoolExecutor(max_workers=2)` for in-request heavy work | `pilot_server.py:140` |
| Response compression | **none** — no `gzip`, `deflate` or `Accept-Encoding` handling anywhere in the server | grep over `pilot_server.py` |
| Caching | `Cache-Control: no-store` on responses | `pilot_server.py:662,746` |
| Transport security headers | HSTS `max-age=31536000`, `X-Content-Type-Options: nosniff` | `pilot_server.py:662-667` |
| Auth database | SQLite, `timeout=10`, `PRAGMA foreign_keys=ON`, `PRAGMA synchronous=FULL` | `pilot_auth.py:54-57` |
| Job-side CPU policy | `limit_worker_threads()` called at pipeline start | `pilot_pipeline.py:14-16` |
| Recorded acceptance latency | **p95 = 0.858 s** over **24 requests**, 2 workers | `V1_PROGRESS.json` |
| Full test suite | 1,765 tests in **296.20 s** | `/tmp/audit/pytest.out` |
| Restart suite | 1,659 tests in **120.21 s** | `V1_RESTART_RESULTS.json` |
| Largest served assets | `atlas.json` 195,720 B · `decision-workspace.js` 88,867 B · `publication-math.json` 52,978 B · `home.js` 38,580 B · `decision-workspace.css` 26,843 B | `pilot/` listing |

## 2. Findings

**Perf-01 (P1) — accepted performance rests on 24 requests.** The only committed latency figure is
p95 = 0.858 s from 24 requests at 2 workers. That is a smoke measurement, not a load profile: it
cannot separate cold-start cost from steady-state, says nothing about p99, nothing about
concurrency beyond two, and nothing about behaviour while a pipeline job competes for the same
CPU. For a private beta of invited users this is *probably* enough; it is not evidence anyone can
rely on, and there is no committed load harness to reproduce it (T-02).

**Perf-02 (P2) — ~340 KB of uncompressed assets per page and no caching.** `atlas.json`
(195,720 B) plus `decision-workspace.js` (88,867 B) plus `publication-math.json` (52,978 B) are
served raw; the server does not implement `Accept-Encoding`, and every response carries
`Cache-Control: no-store`. The `no-store` choice is **correct** for authenticated dynamic data —
it is what keeps a user's portfolio out of browser caches — but it also applies to the
invariant JS/JSON assets, so each navigation re-downloads them. Over localhost this is invisible;
over a mobile connection to a small VM it is the difference between a snappy workspace and a
hesitant one. Two low-risk changes recover most of it: a static-asset path with long `max-age`
and content hashes, and gzip at Caddy (the proxy already terminates TLS and can compress without
any application change).

**Perf-03 (P2) — single-writer SQLite with `synchronous=FULL`.** Correct for durability and
perfectly adequate for tens of users, but it fixes a hard ceiling: one writer at a time, and each
commit fsyncs. WAL is not enabled (`pilot_auth.py:54-57` shows no `journal_mode` pragma). This is a
capacity statement, not a defect — record it as the known scale limit: **this architecture is
appropriate to roughly tens of concurrent users on one host and would need a different store
before hundreds.**

**Perf-04 (P2) — no horizontal scale by construction (A-02, A-03).** File locks (`publish.lock`,
`pipeline.lock` observed under `var/`) and in-process caches mean a second replica of the service
would not share state or coordinate work. The system is *deliberately* single-instance. That
simplifies correctness enormously and is the right call for the current stage; the consequence is
that "scale out" is not a configuration change but a redesign, and capacity must be planned
vertically.

**Perf-05 (P3) — the batch pipeline competes with the web service on the same 2 CPUs.** With
`cpus: 2` on each of two containers on one host, a validation run and a user request share
hardware. `limit_worker_threads()` shows the team has already thought about this; there is no
measured evidence of the interaction under load (Perf-01).

## 3. What is genuinely good here

- **Overload protection by design.** `BoundedServer` refuses rather than queues: when all 8 slots
  are busy a request gets an instant `503` with `Retry-After: 1`, instead of the unbounded
  thread-per-connection pile-up that `ThreadingHTTPServer` defaults to. This is the single best
  scalability decision in the codebase and it is easy to get wrong.
- **Heavy work is bounded separately** (`ThreadPoolExecutor(max_workers=2)`), so one expensive
  render cannot consume the request budget.
- **`limit_worker_threads()` on the job side** — deliberate behaviour under 2 CPUs.
- **`Cache-Control: no-store` on user data** — privacy-correct.
- **Process isolation of credentials** (doc 20) and read-only mounts mean the web tier cannot
  corrupt history.
- **Performance of the test suite itself is respectable**: 1,765 tests in 296 s (~0.17 s/test)
  for a 220k-LOC codebase means the tests are mostly unit-level and stay cheap to run.

## 4. Verdict

**Correctly bounded for the scale it claims, unmeasured beyond it.** This is a single-instance,
single-host, vertically-scaled service that defends itself well against overload and is honest
about durability. What is missing is evidence: one load run at 10× the current concurrency, a
static-asset cache, and gzip at the proxy would turn "probably fine for a beta" into "known
behaviour at N users". None of this blocks the first ten invited users; all of it is required
before the architecture is claimed to serve more.

