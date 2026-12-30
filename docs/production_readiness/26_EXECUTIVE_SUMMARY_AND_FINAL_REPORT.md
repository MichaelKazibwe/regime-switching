# 26 — Executive Summary and Final Report

## 1. What was audited

An independent, evidence-based, non-destructive production-readiness audit of the investment
platform at revision `0bc55415` (`integration/sovereign-publications-v1`), 552 Python files /
219,937 LOC / 362 source modules / 181 test modules, 112 commits. The full suite was executed:
**1,765 passed in 296.20 s, exit 0**. Nothing was modified, committed, or deployed by this audit.

Twenty-six documents, six JSON sidecars, and one execution command accompany this report. Every
claim in them cites a file, a line, a command output or a recorded absence. Where the audit says
"there is none", the search is described.

## 2. The one-paragraph answer

**This is a genuinely impressive research and publication system that is not ready to be called a
production service, and the gap is not where its author expects it.** The engineering discipline is
unusual: 1,765 passing tests, three browser engines verified against an exact image digest, a
container hardened beyond typical startup practice, every data-integrity path failing closed, and
a hard do-not-execute invariant that no build may cross. What is missing is everything *around*
the code: there is no licence on a public repository, the market data comes from a source whose
terms forbid this use, the product shows portfolio recommendations without a single word of
disclaimer, the service runs on one laptop with no offsite copy, and the monitor that would notice
a failure writes its findings to a file that nobody reads. The system's own release gate already
says `deployment: false` and `verified_sections: 0`. The verdict of this audit is the same: **not
production-ready — but far closer than that sentence usually implies.** Four gates (of the five in
doc 25; the fifth, release integrity, follows almost free from hosting), most of them days of work,
stand between today and a defensible five-user private beta.

## 3. Readiness scorecard

| Dimension | Score /10 | Summary |
|---|---|---|
| Quantitative validity | 6 | Substantial, benchmarked, honestly self-critical; survivorship bias and reused evaluation windows remain |
| Risk and safety controls | 8 | Execution disabled by invariant; fail-closed everywhere; no hard kill-switch gate, no risk limits for a live path |
| Data infrastructure | 4 | Single unlicensed provider, no failover, absolute path in state, no freshness SLO |
| Backend and API | 7 | Clean, small, well-bounded; no schema contract, exceptions indistinguishable from outages |
| Database and state | 6 | Integrity-checked backups; no migrations, no WAL, single-writer |
| Frontend and UX | 6 | Modern, coherent, three-engine verified; thin accessibility, untested small viewports |
| Publication studio | 5 | Strong design work, entirely uncommitted, scheduled channel stale, no disclaimer |
| Cybersecurity | 6 | Best-practice container and header work; CVE gate failing; no 2FA; no seccomp in compose |
| Observability | 4 | Excellent instrumentation, zero delivery, no metrics, no error sink, no access log |
| CI/CD and release | 5 | Real gates and a real SBOM; nothing evidenced in-repo, nothing deploys, no versioning |
| Testing and QA | 7 | 1,765 tests, exact-image browser proof; no coverage floor, no load test, untracked `conftest.py` |
| Operations and runbooks | 4 | One excellent paper-stack runbook; the pilot service has none; five of seven jobs failing |
| Supply chain | 5 | Hash-locked, scanned, SBOM'd, from-source provenance; nine unmerged upgrades, no licence inventory |
| Documentation | 5 | 1.6 MB of real content with no index, no currency rule, and stubs where the release decision lives |
| Legal and compliance | 2 | No licence, no disclaimer, no privacy notice, unlicensed data — the lowest score in the audit |
| Hosting and scalability | 3 | Excellent container craft on a single laptop; no offsite copy, no staging, no load evidence |
| **Overall** | **46 / 100** | **Not production-ready. Conditionally viable for a small private beta after four gates (L, H, S, O).** |

The overall figure is a judgement of launch readiness, not the mean of the sixteen dimensions (the
unweighted mean is 51.9/100 — 83 of 160). It is set lower deliberately: three P0 issues — legal rights
in the repository and the data (VCS-01, L-01), a laptop as the production failure domain (Host-01),
and alerts that reach nobody (IR-01) — cap readiness regardless of how well the engineering scores,
and none of them is a code problem. `readiness_scorecard.json` records the same arithmetic.

## 4. The ten findings that decide the outcome

| # | Finding | Why it decides |
|---|---|---|
| 1 | **L-01 / D-01** — unlicensed market data | Nothing built on it can be sold, marketed, or shown to outside users without legal exposure |
| 2 | **L-03** — no disclaimer, terms or regulatory boundary | The product's *output* is the regulated thing, and it is delivered bare |
| 3 | **VCS-01 / L-02** — public repo, no licence | Publicly exposes the pipeline before the licence question is answered |
| 4 | **Host-01** — production on one laptop, no offsite backup | One disk failure erases the product; availability is bounded by a laptop lid |
| 5 | **IR-01 / Obs-01** — alerts with no recipient | A failure that is detected but not delivered is not detected |
| 6 | **SEC-02 / SC-01** — failing CVE gate on `libc6` | The project's own gate says do not deploy; the fix is already in an open PR |
| 7 | **Ops-03 / Risk-02** — five of seven agents silently failing | The system is *currently* degraded and has been for weeks, unnoticed |
| 8 | **R-02** — survivorship bias | Methodologically the most serious quant defect; it inflates the story |
| 9 | **A-05 / Pub-02 / VCS-02** — running code not in git | What was tested is not what is committed; the audit could not reconstruct the tree |
| 10 | **IR-02** — 79 open incidents, none closed | Operational memory with no operational response |

## 5. What this system is genuinely good at

Written plainly, because the register reads harshly and the code does not deserve it:

- **Safety by construction.** `execution_enabled` must be `False`; `verify_snapshot()` rejects the
  alternative. No order is ever placed. For an investment product, this is the single most
  important property and it holds.
- **Verification beyond the norm.** 1,765 tests, Chromium/Firefox/WebKit browser proof bound to an
  exact image digest, `MATCHED_BROWSER_RUNS` with `missing: []`, restart-resilience suite,
  from-source builds of SQLite 3.54.1 and OpenSSL 3.5.9 with provenance in `deploy/runtime/README.md`.
- **Container craft.** Digest-pinned images, `FROM scratch`, uid 10001, read-only rootfs, all
  capabilities dropped, resource caps, credential separation between the web tier and the batch
  job, and *no published backend port*.
- **Failure honesty.** Deadlines, future-timestamp rejection, immutable incident evidence,
  `external_delivery` stated rather than implied, and documents that say what the system cannot do.
- **Bounded concurrency.** A semaphore that answers `503 Retry-After: 1` instead of a thread pile-up.
- **Self-critical research.** The project documents its own multiple-testing problem, its own
  benchmark weaknesses, and its own 28-instrument blind spot. That is rarer than any of the above.

## 6. What this system is not

- It is **not** an AI or machine-learning product: no deep learning, no reinforcement learning, no
  LLM anywhere (M-01, M-02). Publication prose is template-driven.
- It is **not** a trading system: the execution path is complete but unreachable (Risk-01).
- It is **not** a multi-tenant platform: one shared `var/` tree, in-process locks, single instance.
- It is **not** currently being delivered to anyone: the last successfully published daily
  session is older than the current one, and the weekly completed five days late.

## 7. Recommended sequence

**Week 1 (calendar-bound, start immediately):** obtain legal advice on data licensing and on the
regulatory status of the publication output; choose the data provider; commit a `LICENSE`; decide
the remote's visibility. These are three conversations, not three tickets.

**Week 1 (engineering, parallel):** close the CVE gate (AT-02) — done locally on 2026-12-30 by
moving the runtime base to Chainguard Wolfi (`docs/release_v1/wolfi_candidate/`), so what remains is
to push and re-scan the shipped digest; commit `conftest.py` and the Publication Studio; re-tag the
remote.

**Week 2:** stand up one small VM; move the service off the laptop; set up an offsite backup and
perform a restore (AT-38 – AT-41); add one alert delivery channel and prove it end to end (AT-32);
fix the five failing agents or remove them; add a disclaimer to the UI and to every publication
(AT-26).

**Week 3:** run documents 23's acceptance plan in full, on the new host, against the digest to be
shipped; re-issue document 25.

**Then, and only then:** invite three to five people, read-only, with `execution_enabled` still
`False`.

The same sequence with the gates, the issues and the exit criteria for each wave is
`MASTER_PRODUCTION_EXECUTION_COMMAND.md`; that file, not this summary, is the one to work from.

## 8. Closing note

The distance between this system and a production service is not measured in architecture. It is
measured in a licence, a disclaimer, a VM, a backup, and one email that actually arrives. All five
are the kind of work that gets deferred because they are not interesting; all five are what an
institutional reviewer will ask about first. The code is ready enough. The institution around it
is not yet built.

