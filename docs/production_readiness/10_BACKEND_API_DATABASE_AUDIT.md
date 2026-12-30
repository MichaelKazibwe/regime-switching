# 10 — Backend, API and Database Audit

Evidence: `pilot_server.py` (1,196 L, read in sections), `pilot_auth.py` (195 L),
`pilot_admin.py` (96 L), `publication_service.py`, `structuredlogging.py`, `secretredaction.py`,
`writer_fencing.py`, `restartrecovery.py`, `paper_backup.py`, live runtime probes.

---

## 1. API architecture (measured)

| Property | Value |
|---|---|
| Framework | none — `BaseHTTPRequestHandler` + `ThreadingHTTPServer` (`pilot_server.py:13`) |
| Routes | **31** (4 unauthenticated, 19 authenticated GET, 10 POST) |
| Request size limit | `0 < Content-Length <= 8192`, single `Content-Length` (`:705-707`) |
| Content type | must be `application/json`, no `Transfer-Encoding` (`:701-702`) |
| JSON strictness | duplicate keys rejected (`object_pairs_hook`); `NaN`/`Infinity` rejected (`parse_constant`) (`:711-719`) |
| Socket timeout | `self.connection.settimeout(15)` (`:654`) |
| Concurrency bound | `BoundedServer` semaphore; excess connections get **503** + `Retry-After: 1` (`:621-633`) |
| Single-owner state | `fcntl.flock(..., LOCK_EX \| LOCK_NB)` on `var/pilot/service.lock`; second process raises "Another pilot process owns this state directory" (`:1143-1148`) |
| Shutdown | `SIGTERM`/`SIGINT` → `server.shutdown()`; `server_close()` + lock release in `finally` (`:1183-1192`) |
| Throttling | per-peer `pilot.throttle(...)` → 429 (`:728-731`); login failures tracked in `failures(count, until)` |
| Access logs | `log_message` overridden to silence default access logging (`:656-657`) |
| Security headers | `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`; `Strict-Transport-Security` + `Clear-Site-Data` when `pilot.secure` (`:659-672`) |
| Origin policy | `Host == pilot.host`, `Origin == pilot.origin`, `Sec-Fetch-Site ∈ {same-origin, none}` (`:682-685`) |

**API-01 (P2):** no response-schema contract and no OpenAPI description. Acceptable for one
bundled client; a prerequisite for "API access" as a product. Answer to the mandate: **API access
is not offered and not documented.**

**API-02 (P2):** suppressing access logs removes request-level forensics. `pilot_auth.audit`
records account events only.

## 2. Input validation and error handling

- Every POST validates an **exact key set** — `set(body) != {"username","password"}` (`:956`),
  `{"result_id"}` (`:1101`), `{"profile_id"}` (`:1109`). Widening a payload is rejected, not
  ignored: a strong and unusual discipline.
- `ValueError|TypeError|KeyError|JSONDecodeError` → **400** with a generic message (`:1116-1117`);
  `PermissionError` → 401 (`:1114`); anything else → `LOG.exception` + **503**
  `"Service temporarily unavailable"` (`:1118-1120`). No exception text reaches the client.
- `must_change` forces 403 on every route until the password is changed (`:754-756`, `:981-982`).
- Malformed cookies return `None` rather than raising (`:687-694`).

**API-03 (P1, operational):** unexpected exceptions collapse into a 503 + a log line. With no
error-tracking sink (the alert engine is not wired — see 06/20), a systematic failure across every
`/api/dashboard` call would be invisible unless a human reads logs.

## 3. Database architecture

| Property | Status |
|---|---|
| Engine | SQLite 3; container builds **3.54.1** and asserts `sqlite3.sqlite_version == "3.54.1"` (`Dockerfile.pilot:25`) |
| Durability | `PRAGMA synchronous=FULL`, `foreign_keys=ON`, 10 s busy timeout (`pilot_auth.py:55-59`) |
| Permissions | directory `0o700`, database chmod `0o600` (`pilot_auth.py:29,51`) |
| Symlink refusal | `if self.path.is_symlink(): raise` (`pilot_auth.py:30-31`) |
| Migrations | **none** — `CREATE TABLE IF NOT EXISTS` only (`pilot_auth.py:35-50`) |
| Backup | `pilot_admin.py ... backup <dest>` → `auth.backup()`; `paper_backup.py`; `managed_disaster_recovery.py` |
| Integrity | `docs/release_v1/V1_PROGRESS.json` → `restart.sqlite_integrity_ok`: **824** |
| Isolation | account binding by `digest(actor)` directories and `managed_accounts.AccountScope` |
| Concurrency | single process + `flock` owner lock; no WAL configured |

**DB-01 (P1):** no migration framework. Any future schema change must be applied by hand to a
live database, with no versioned reversible step. Acceptable for a single-machine research pilot;
not acceptable for a hosted product.

**DB-02 (P2):** the server's `service.lock` does not fence the launchd pipeline jobs, which write
into the same `var/` tree under `pipeline.lock`/`publish.lock`. The cross-lock discipline between
the two lock families is not documented and was not tested.

## 4. Multi-user isolation

**Adequate for the inspected paths.** Evidence: per-actor content-addressed directories
(`publication_service.directory`), per-actor account scopes (`AccountScope`), actor-scoped funding
receipts (`V1_ARCHITECTURE.md`), role checks on every write, session tokens stored hashed.

**API-04 (P2):** state is one shared `var/` tree on one host, with no per-tenant encryption or
quota. Isolation is by path convention and code, not by a database permission model. Proportionate
for a private alpha; insufficient for commercial multi-tenancy.

## 5. Scalability assessment

| Dimension | Current capacity | Evidence |
|---|---|---|
| Concurrent requests | bounded by `BoundedServer` slots; overflow → 503 | `:621` |
| Internal concurrency | `ThreadPoolExecutor(max_workers=2)` for the heaviest cached computation | `:131-140` |
| Measured latency | **p95 ≈ 0.858 s over 24 requests, 2 workers** (Linux candidate) | `docs/release_v1/V1_PROGRESS.json:225-227`; not re-measured here |
| Horizontal scale | **not possible** without rework: in-process locks and caches | A-02, A-03 |
| Storage growth | unbounded `var/`; 65 daily snapshots with no pruning policy in code | `ls var/pilot-daily/snapshots` |

**API-05 (P2):** p95 from 24 requests is not a latency SLO. A load test of 200+ requests at
concurrency 10 is required before any external beta.

## 6. Verdict

The backend is **unusually well hardened for a hand-written server**: bounded concurrency,
single-owner locking, exact-key payload validation, generic error surfaces, correct security
headers, strict JSON, graceful shutdown. Its weaknesses only matter when the product grows: no
schema contract, no migrations, no access log, no error sink, no horizontal scale path. Adequate
for the declared private-research scope; four changes are needed for any hosted commercial scope.

