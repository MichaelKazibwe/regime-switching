# 09 — Publication Studio and Reporting Audit

Evidence: `publication_design.py` (1,345 L), `sovereign_publications.py` (486 L),
`publication_service.py` (230 L), `publication_schedule.py` (146 L), `publication_batch.py`,
`publication_analytics.py`, `publication_evidence.py`, `publication_equations.py`,
`pilot/publication-studio.js` (147 L), `pilot_server.py:984-1011`, the uncommitted diffs in
`pilot_pipeline.py` / `pilot_release.py` / `Dockerfile.pilot`, and the on-disk weekly artefact
`var/weekly-portfolios/runs/2026-12-24-…/dashboard-report.pdf` (167,534 bytes).

The Studio was **not exercised end-to-end** in this audit (no running server; generation requires
simultaneous verified weekly + daily sources). The existing weekly PDF was confirmed present.

---

## 1. What the Studio is

| Layer | Module | Function |
|---|---|---|
| Request handling | `publication_service.py` | `directory(state, actor)` `:34`, `read()` `:41`, `info()` `:50`, `catalogue()` `:58`, `request()` `:82`, `_request()` `:110` |
| Permissions | `publication_service.py:117` | `generate`/`template` require `session["role"] == "tester"`, else `PermissionError` → HTTP 403 (`pilot_server.py:1006-1007`) |
| Data binding | `sovereign_publications.py` | `snapshot(weekly, training, forecast, lifecycle, stale)` `:242`, `prepare(data, spec)` `:317`, `render(spec, data, previews)` `:478`, `template()` `:45` |
| Validation | `sovereign_publications.py` | `require()` `:101`, `canonical()` / `digest()` `:106-112`, `number()`/`pct()`/`same()` `:116-128`, `validate_history()` `:199` |
| Layout / design | `publication_design.py` | ReportLab A4, bundled TTF fonts (`Inter`, `Playfair Display`, `DejaVuSansMono`) via `pdfmetrics`/`TTFont` |
| Scheduling | `publication_schedule.py` | `issue(folder, data, kind, now)` `:20`, `publish(daily, weekly, destination, now=None)` `:84` |
| Batch generation | `publication_batch.py` | `generate(call, config, folder)` `:14`, `main()` `:43` |
| Account-bound editions | `publication_evidence.py` | `bind_account(current, config, user_id, now)` — restricted editions are re-bound to the requesting actor at download (`publication_service.py:133-141`) |

## 2. Controls verified in code

| Control | Evidence | Assessment |
|---|---|---|
| Per-actor archive isolation | `directory()` = `state/"publications"/digest(actor)`; symlinks rejected at both levels | Strong |
| Content addressing | folder name is a 64-hex digest; `info()` re-digests the record and **refuses** on mismatch (`:52-54`) | Strong |
| Bounded reads | `read()` refuses >16 MB and symlinks (`:44`) | Strong |
| Single concurrent job | `JOB = threading.Lock()`; `acquire(False)` → HTTP 429 (`:119-120`) | Strong in one process; see A-03 |
| Action allow-list | only preview, validate, generate, template, download, regenerate (`:112-116`) | Good |
| Download id validation | `re.fullmatch("[0-9a-f]{64}", body["id"])`, `type == "pdf"` (`:124-131`) | Good |
| Verified-source requirement | `publication_source()` rejects synthetic data — "Verified research required" (`pilot_server.py:992-993`) | **No edition from synthetic snapshots** |
| Staleness travels with the edition | `stale = retained or weekly session mismatch or training session mismatch` → `snapshot()` (`:999-1002`) | Good |
| Audit of actions | structured log: job id, hashed actor, allow-listed action, status, edition (`:96-107`) | Good |
| Error surface | 422 with a generic message naming likely causes (`pilot_server.py:1009`); no internals leaked | Good |

## 3. Report types and export modes

The catalogue is **data-driven**, not hardcoded in the UI: `REGISTRY`, `TITLES`, `LOOKS`,
`EDITIONS`, `PORTFOLIOS`, `VERSION` are exported from `sovereign_publications.py` and returned by
`catalogue()`, together with `write: session["role"] == "tester"` so a viewer sees a read-only
Studio (`publication_service.py:58-79`).

| Artefact | Verified |
|---|---|
| Weekly portfolio PDF | **Present on disk** — `dashboard-report.pdf`, 167,534 bytes, written `2026-12-30T00:53Z` |
| Weekly recommendations JSON | **Present** — 124,351 bytes |
| Run manifest | **Present** — 3,042 bytes |
| Tagged PDF structure | `tagged_pdf.py` (`PDFArray`, `PDFDictionary`, `Paragraph`) — accessibility tagging |
| Mathematical typesetting | `publication_equations.py` (48 L) + `pilot/publication-math.json` |
| Cover/page archetypes, looks, editions | `publication_design.py` (1,345 L) + `sovereign_publications.py` registry |

PDF generation therefore **works on the weekly path** — that is verified output, not a claim.

## 4. What is broken or unverified

**Pub-01 (P1) — the scheduled publication channel is stale.** The `sovereign_publications` stage
added to `pilot_pipeline.py` (uncommitted) resolves to
`WAITING_FOR_VERIFIED_PUBLICATIONS` whenever the daily/weekly stages are not both healthy
(`daily_ok = stages["daily"]["status"] == "PUBLISHED"`; `weekly_ok = …`). Since the daily stage is
`WAITING_FOR_RESOURCES`/`FAILED` (see 07), the **pipeline-driven** edition stream cannot resume
until collection is fixed. The **interactive** Studio path may work independently — staging must
prove it.

**Pub-02 (P1) — the entire Studio is uncommitted.** `publication_*.py`,
`sovereign_publications.py`, both test modules, `pilot/publication-studio.js`,
`pilot/publication-math.json` and `design_reference/publications/` are untracked; `pilot_server.py`,
`pilot_pipeline.py`, `pilot_release.py`, `Dockerfile.pilot` and `.dockerignore` are modified but
uncommitted. **No release can be built reproducibly from `HEAD` with the Studio present.**

**Pub-03 (P2) — the container change is unreleased.** `Dockerfile.pilot` now installs
`requirements-ops.hashed.lock` and copies fonts. The image has not been rebuilt since, so this
dependency delta has never been built, accepted or scanned. Any rebuild must re-run the scan gate.

**Pub-04 (P2) — templated narrative must not overreach.** Text comes from `template()` /
`prepare()` interpolating computed values (no LLM — see 05). The mitigation in place is the
`limitations` array; a reviewer should confirm every Sovereign Hybrid archetype renders it.

## 5. Verdict

The Publication Studio is **the most carefully engineered surface in the platform**:
content-addressed archive, actor isolation, permission checks, single-job concurrency guard,
verified-source requirement, integrity re-digest on read, and audit logging. It is also **entirely
uncommitted and never released in an image**, and its scheduled channel is blocked behind the
broken daily stage. It cannot be counted as part of a shipped release until Pub-01/02/03 close.

