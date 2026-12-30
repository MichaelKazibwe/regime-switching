# 18 — Documentation Audit

Evidence: repository root listing, `docs/**` inventory (counted with a script), size measurements,
`README.md`, `docs/release_v1/*`, `MODULE_REGISTRY.md`, `OPERATIONAL_RUNBOOK.md`, CI workflows.

---

## 1. Volume — measured

| Location | Files | Bytes |
|---|---|---|
| Repository root (`*.md`) | **75** | 881,524 |
| `docs/` (all nine subdirectories, including this audit) | **136** | 738,183 |
| **Total markdown** | **211** | **≈1.62 MB** |

`docs/` breakdown: `frontend-v2` 32 · `completion` 24 · `production_readiness` 18 (this audit) ·
`release_v1` 16 · `investment_redesign` 14 · `lifecycle` 14 · `ui` 9 · `publications` 6 ·
`adoption` 2 · 1 at `docs/` root.

Largest root documents: `ROADMAP_TO_DEPLOYMENT.md` (62,662 B), `MODULE_REGISTRY.md` (58,358 B),
`CODEX_Investment_Platform_Implementation_Instructions.md` (36,314 B),
`INSTITUTIONAL_FEATURE_AND_UX_AUDIT_20261119.md` (30,342 B),
`END_TO_END_SYSTEM_PORTFOLIO_STRATEGY_AUDIT.md` (28,076 B),
`RECOMMENDATION_PRODUCT_GUIDE.md` (27,944 B), `PROJECT_REVIEW_EXECUTION.md` (24,755 B),
`PROJECT_REVIEW_20261117.md` (24,339 B). `README.md` is 4,799 B.

Meta-files **absent**: `LICENSE`, `NOTICE`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`.

## 2. Findings

**Doc-01 (P1) — 1.6 MB of documentation with no entry point.** `README.md` is 4.8 KB against 75
root-level documents. There is no index, no "start here", no currency marker on any root file, and
no statement of which documents are live guidance versus historical record. Dated artefacts
(`FORECAST_RETURN_RISK_REVIEW_20261112`, `PILOT_EXECUTION_RESULTS_20261114`,
`DASHBOARD_ACCURACY_AUDIT_20261115`, `PROJECT_REVIEW_20261117`,
`INSTITUTIONAL_FEATURE_AND_UX_AUDIT_20261119`, `SYSTEM_DEPLOYMENT_AUDIT_2026_10_30`) sit beside
undated guidance with no ordering rule. A new engineer cannot determine, from the repository,
which document is authoritative today.

**Doc-02 (P1) — the release-v1 document set is the thinnest part of the archive.** This is the
documentation a launch decision rests on, and it contains: a 9-line checklist, a 5-line
limitations note (Ops-01), a progress JSON that self-classifies as **`"classification": "C"` with
`"verified_sections": 0` out of 33** (`V1_PROGRESS.json:1-40`), and a test-results JSON that is
now stale (Doc-03). The rich material in `V1_MAINTENANCE_PLAN.md` (141 lines) shows the team can
write this well — the release-decision documents simply have not been written to the same standard.

**Doc-03 (P2) — committed status documents contradict each other and nothing says which wins.**
`docs/release_v1/V1_TEST_RESULTS.json` records **1,649 passed**, `firefox
BLOCKED_PROFILE_CREATION`, `release_runtime UNVERIFIED`; `V1_PROGRESS.json` records all browser
engines **`MATCHED`** with `missing: []` and `V1_RESTART_RESULTS.json` records **1,659 passed**;
the full suite today is **1,765 passed**. Three credible numbers, no timestamps or supersession
notes that resolve the conflict for a reader. A single `status/` index with "as of" dates would
remove an entire class of misreading.

**Doc-04 (P2) — internal vocabulary is never defined.** Documents use `P1`, `Wave`, `section 31`,
`Phase IV H`, `MVP-3`, `classification C`, `surplus`, and `regime` as if each were unambiguous.
For an internal engineering archive that is fine; for an institutional reviewer, a due-diligence
reader, or a future employee it is a barrier. A one-page glossary plus a section map into
`V1_REQUIREMENTS.csv` would make the archive legible from outside.

**Doc-05 (P2) — overlap between `docs/ui` (9 files) and `docs/frontend-v2` (32 files), and 75
files flat in the root.** The frontend alone is documented across 41 files in two directories plus
six root-level dashboard documents. Three stray artefacts also sit in the root: a
`Investment_Committee_Portfolio_and_Strategy_Review (1).pdf` (a duplicate-download filename), a
loose `Options_Stress.py`, and other untracked working files (VCS-03).

**Doc-06 (P3) — no governance meta-files.** No `LICENSE` (see VCS-01/SC-05), no `SECURITY.md`
describing how to report a vulnerability privately — a material omission for a system handling
authentication and user data — no `CHANGELOG.md`, and no `CONTRIBUTING.md`.

**Doc-07 (P3) — documentation is unverified.** No link checker, no spell check, no doc build, no
test asserting that the paths and JSON keys a document cites still exist. Documents are validated
only by the reader, which is why stale figures (Doc-03) persist unchallenged.

## 3. What is genuinely good here

- **`MODULE_REGISTRY.md` (58 KB)** — a full module catalogue; unusually disciplined for a single-team
  codebase of 362 modules.
- **`OPERATIONAL_RUNBOOK.md` (20.8 KB, 480 lines)** — real procedures, three incident classes (doc 16).
- **`deploy/runtime/README.md`** — provenance for the three from-source components.
- **`V1_MAINTENANCE_PLAN.md` (141 lines)** — hardware-specific and actionable.
- **Machine-readable status** — `V1_PROGRESS.json`, `V1_TEST_RESULTS.json`,
  `V1_RESTART_RESULTS.json`, `acceptance.json`, `E2E_PROOF_MATRIX.{json,csv}`. Status is expressed
  as data, not only prose. That is the right instinct and the reason this audit could quantify
  anything at all.
- **A genuine review culture** — the sequence of dated audit and review documents shows the system
  has been independently re-examined repeatedly rather than assumed correct.

## 4. Verdict

**Unusually well-documented, and unreachable.** The archive is deep, candid and, in places
(exact-image QA, from-source provenance, runbook incident sections), better than most funded
companies produce. What it lacks is architecture: an index, a currency rule, a glossary, and an
assembly of the release-decision documents — the very artefacts a reviewer opens first. The fix
is editorial, not investigative: the content exists, scattered across 211 files with no door into
it.

