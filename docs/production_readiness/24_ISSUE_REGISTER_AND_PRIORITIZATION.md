# 24 — Issue Register and Prioritisation

This is the consolidated register from documents 01–23. Every identifier minted in those documents
appears here; the JSON sidecar `issue_register.json` mirrors this table exactly.

**Severity scale**

| Tier | Meaning |
|---|---|
| **P0** | Blocks launch in its own right. No technical work compensates for it |
| **P1** | Must be fixed or explicitly accepted in writing before invited users |
| **P2** | Should be fixed before general availability; tolerable for a small private beta |
| **P3** | Housekeeping. Fix opportunistically |
| **Info** | Factual observation with no action implied |

**Canonical-issue rule.** Where two documents name the same defect from different angles, the
register keeps one row and lists aliases. §6 maps every alias.

---

## 1. Summary

| Tier | Rows in this register | Distinct issues |
|---|---|---|
| **P0** — blocks launch in its own right | 5 | **5** |
| **P1** — before invited users | 33 | **29** |
| **P2** — before general availability | 47 | **40** |
| **P3** — housekeeping | 12 | **10** |
| **Info** — factual, no action implied | 2 | **2** |
| **Total** | **99 rows** | **86 distinct** |

Rows listed in this register: **99**. Thirteen of them are alias rows (§6), which is how 99 rows
reduce to 86 distinct issues. A distinct issue is counted once, at the highest severity present in
its alias group; the arithmetic is reproducible from `issue_register.json`. Where the weight sits:

- **Legal** — 8 distinct issues, 3 of them P0. Nothing in this domain can be closed by code.
- **Operations and incident response** — 10 issues, 1 P0. Detection is strong; delivery and
  lifecycle are absent. **Observability** adds 3, **hosting** 6 more including the P0 laptop.
- **Release engineering** — 16 issues across CI/CD (4), VCS (2), release (2), supply chain (2),
  testing (4) and repository hygiene (2), 1 P0 (VCS-01). Discipline is high, but nothing is
  evidenced inside the repository and nothing is deployed.
- **Product surface** — 11 issues across API (4), UI (3), publication (3) and safety (1), none P0.
  Ordinary debts of a fast-moving system.
- **Performance** — 5 issues. All measurement gaps, no observed failure.
- **Data, quant and model** — 13 issues, none P0 in their own right; the P0 data-rights issue (L-01)
  is filed under Legal. One methodological P1 (survivorship).
- **Documentation** — 7 issues, including the register and release-document gaps.
- **Security** — 4 issues. Hard controls present; one external CVE blocks release.
- **Architecture** — 2 issues. Deliberate single-instance design, documented honestly.
- **Research** — 1 issue.

## 2. P0 — launch-blocking (5)

| ID | Area | Issue | Aliases | Doc | Fixable by code? |
|---|---|---|---|---|---|
| **VCS-01** | Legal | Public remote, `licence: null`, no `LICENSE` file anywhere | L-02, SC-05 | 13, 19, 17 | No — decision + paperwork |
| **L-01** | Legal | Market data from an unlicensed source (`yfinance` → Yahoo endpoints, redistribution prohibited by its terms) | D-01, SC-03 | 19, 07, 17 | No — needs a licensed provider |
| **L-03** | Legal | No disclaimer, no terms of use, no regulatory-boundary statement anywhere in the product | — | 19 | Partly — template text + counsel review |
| **Host-01** | Hosting | Production failure domain is a laptop: one host holds service, scheduler, state and TLS; no offsite copy | — | 20, 16 | Yes — one small VM + backups |
| **IR-01** | Ops | Alerts terminate in a local file (`external_delivery: false`); nobody is notified | Obs-01 | 22, 12 | Yes — one delivery channel |

The shape of this list is the finding: **four of the five P0s are legal or hosting decisions, not
code.** The engineering is not what is blocking launch.

## 3. P1 — before invited users (33 rows · 29 distinct)

| ID | Area | Issue |
|---|---|---|
| **D-02** | Data | Single price provider, no failover |
| **D-03** | Data | Absolute `/Users/...` path in `var/weekly-portfolios/latest.json` breaks relocation |
| **R-02** | Quant | Survivorship bias: universe is built from currently listed, currently tradable tickers |
| **M-03** | Model | Evaluation periods reused; no held-out window |
| **Risk-02** | Ops | Silent job failure — five launch agents exiting 78 with no output and no alert |
| **A-04** | Repo | `conftest.py` untracked; clean clone cannot run the suite |
| **A-05** | Repo | Publication Studio uncommitted but already wired into the server and pipeline |
| **SEC-01** | Security | No second factor; conditional on scope beyond a small invited set |
| **SEC-02** | Security | Image scan gate failing on `CVE-2026-146838`; **must not be waived** |
| **Obs-01** | Observability | The deployed pilot path emits no alerts (`alertengine` consumers are paper-stack only) |
| **Obs-02** | Observability | No error-tracking sink; unexpected exceptions collapse to a 503 and a log line |
| **API-03** | API | Unexpected exceptions are indistinguishable from normal unavailability to the client |
| **DB-01** | Data | No migration framework; schema evolves by `CREATE TABLE IF NOT EXISTS` |
| **UX-03** | UI | Server-down reload behaviour undefined; user sees an undiagnosed failure |
| **Pub-01** | Publication | The scheduled publication channel is stale relative to the current session |
| **Pub-02** | Publication | The entire Studio is uncommitted (alias of A-05) |
| **CI-01** | CI | CI results are not evidenced in the repository (no artefact, no run log) |
| **CI-02** | CI | No continuous delivery; nothing builds, signs or deploys an image |
| **VCS-02** | VCS | Current work is not on the remote; the repository does not contain what is running |
| **REL-01** | Release | No release versioning scheme; ten tags, all `phase-*` or `execution-v1` |
| **T-01** | Testing | Local interpreter differs from CI and from the shipped runtime |
| **Ops-01** | Docs | `V1_RELEASE_CHECKLIST.md` (9 lines) and `V1_KNOWN_LIMITATIONS.md` (5 lines) are stubs |
| **Ops-02** | Ops | The 480-line runbook covers the paper worker, not the pilot service |
| **Ops-03** | Ops | Five of seven scheduled agents have been failing silently |
| **Doc-01** | Docs | 1.6 MB of documentation with no index or currency rule |
| **Doc-02** | Docs | The release-decision document set is the thinnest part of the archive |
| **L-04** | Legal | Personal data processed with no notice, no retention policy, no erasure command |
| **Host-02** | Hosting | Two parallel schedulers (launchd + systemd), neither exercised in its target environment |
| **Host-03** | Hosting | No staging environment between the laptop and invited users |
| **Perf-01** | Perf | Accepted performance rests on 24 requests at 2 workers |
| **IR-02** | Ops | Incident register is append-only: 79 records, all `OPEN`, no triage, no closure |
| **IR-03** | Ops | Permanent `ALERT_REQUIRED` baseline has normalised the signal away |
| **IR-04** | Ops | Three failing agents are unmonitored, and nothing monitors the watchdog |

(33 rows; `Obs-01` and `Pub-02` are alias rows — see §6.)

## 4. P2 — before general availability (47 rows · 40 distinct)

| ID | Area | Issue |
|---|---|---|
| **Q-01** | Quant | Documented limitation: 28 US-listed instruments unsupported |
| **Q-03** | Quant | Defensive collapse is real and measurable across the four published plans |
| **Q-04** | Quant | Multiple-testing acknowledged and partly mitigated, not fully controlled |
| **Q-05** | Quant | Baseline comparison limited (60/40 US, All Weather proxy, Growth & Resilience) |
| **R-01** | Research | The project states the correct conclusion about its own statistics; it is not acted on operationally |
| **Risk-01** | Safety | "Execution disabled" expressed as 25+ literal `False` values rather than one hard gate |
| **A-07** | Safety | Execution path is full-featured but unreachable; no single server-side gate (alias of Risk-01) |
| **UX-01** | UI | Only 4 ARIA attributes in the shell; `benchmark.html` unlabelled |
| **UX-02** | UI | 320 px viewport, the narrowest required, is not exercised |
| **Pub-03** | Publication | Container change required by the Studio is unreleased |
| **Pub-04** | Publication | Templated narrative can overreach beyond its inputs |
| **API-01** | API | No response-schema contract and no OpenAPI description |
| **API-02** | API | Access logs suppressed, removing request-level forensics |
| **API-04** | API | One shared `var/` tree, no per-tenant isolation or encryption |
| **API-05** | API | p95 from 24 requests is not a latency SLO (alias of Perf-01) |
| **DB-02** | Data | `service.lock` does not fence the launchd pipeline jobs |
| **SEC-03** | Security | `.gitignore` still lists backup patterns; no seccomp profile named in compose |
| **SEC-04** | Security | CSP relies on a server-computed script hash; any inline-script addition silently breaks it |
| **Obs-03** | Observability | No metrics, no dashboards, no `/metrics` endpoint |
| **Obs-04** | Observability | Access logging disabled by design (`log_message` → `pass`) |
| **Obs-05** | Observability | Heartbeat freshness is not checked (alias of IR-04) |
| **CI-03** | CI | Nine Dependabot PRs unmerged, two crossing minor-version boundaries |
| **CI-04** | CI | Two feature PRs open and unmerged (#12, #13) |
| **VCS-03** | VCS | Repository hygiene: git garbage, stray files, committed `__pycache__` |
| **T-02** | Testing | Coverage measured for five modules only, no `--fail-under` |
| **T-03** | Testing | No performance or load regression test (alias of Perf-01) |
| **T-04** | Testing | `test_alertengine_corrected_fixed.py` is a named patch of another test module |
| **T-05** | Testing | `conftest.py` untracked (alias of A-04) |
| **REL-02** | Release | `pilot_release.py` modified but uncommitted |
| **Ops-04** | Ops | No documented backup/restore procedure for the pilot's own state |
| **Ops-05** | Ops | No on-call or escalation definition |
| **SC-02** | Supply chain | Dependabot queue unadopted (alias of CI-03) |
| **SC-03** | Supply chain | `yfinance` is both a licence risk and a supply risk |
| **SC-04** | Supply chain | No lock regeneration procedure |
| **Doc-03** | Docs | Committed status JSONs contradict each other with no supersession rule |
| **Doc-04** | Docs | Internal vocabulary (`P1`, `Wave`, `section 31`, `classification C`) never defined |
| **Doc-05** | Docs | `docs/ui` and `docs/frontend-v2` overlap; 75 root-level markdown files |
| **L-05** | Legal | Third-party API terms (FRED attribution, rate limits) not recorded |
| **L-06** | Legal | No data-residency or sub-processor statement |
| **L-07** | Legal | No breach-notification procedure |
| **Host-04** | Hosting | ACME/80-443 inbound requirement and DNS arrangement unstated |
| **Host-05** | Hosting | No infrastructure as code; no host build record |
| **Perf-02** | Perf | ~340 KB uncompressed assets per page; static assets uncacheable |
| **Perf-03** | Perf | Single-writer SQLite, `synchronous=FULL`, no WAL — hard capacity ceiling |
| **Perf-04** | Perf | No horizontal scale by construction (alias of A-02, A-03) |
| **IR-05** | Ops | No incident lifecycle for the pilot service: no severity, no postmortem |
| **IR-06** | Ops | Late publication completion recorded but not escalated |

(47 rows; `A-07`, `API-05`, `Obs-05`, `T-03`, `T-05` and `SC-02` are alias rows — see §6.)

## 5. P3 and informational (12 + 2 rows · 10 + 2 distinct)

| ID | Tier | Area | Issue |
|---|---|---|---|
| **Q-02** | P3 | Quant | Requirement list implies optimisers the platform does not offer |
| **T-06** | P3 | Testing | No mutation, property-based or fuzz testing of the HTTP surface |
| **SC-05** | P3 | Supply chain | No per-dependency licence inventory (alias of VCS-01) |
| **SC-06** | P3 | Supply chain | The ≤ 24 h scan-freshness rule means committed scan evidence can never satisfy the gate |
| **Doc-06** | P3 | Docs | No governance meta-files: no `SECURITY.md`, `CHANGELOG.md`, `CONTRIBUTING.md` |
| **Doc-07** | P3 | Docs | Documentation is unverified: no link check, no doc test, no build |
| **L-08** | P3 | Legal | No coordinated vulnerability-disclosure policy (same as Doc-06) |
| **L-09** | P3 | Legal | No dependency licence review for the publication and data paths |
| **Host-06** | P3 | Hosting | Six `.example.json` config templates with no validator |
| **Perf-05** | P3 | Perf | Batch pipeline competes with the web service on the same 2 CPUs (unmeasured) |
| **A-01** | P3 | Arch | Flat module root: 362 source modules imported by bare name |
| **A-06** | P3 | Arch | Four PDF stacks and four release-gate modules overlap |
| **M-01** | Info | Model | No deep learning and no reinforcement learning anywhere in the platform |
| **M-02** | Info | Model | No LLM is used; publication prose is template-driven |

(M-01 and M-02 carry no defect: they record what the system is *not*, which matters for the
"AI product" framing.)

## 6. Alias map — which identifiers are the same defect

| Alias | Canonical | Why it exists |
|---|---|---|
| D-01 | **L-01** | Same data-rights defect, written as engineering risk (doc 07) and as legal exposure (doc 19) |
| SC-03 | **L-01** | `yfinance` is simultaneously the licence risk and the supply risk |
| L-02 | **VCS-01** | Public repo without a licence, seen from the legal side |
| SC-05 | **VCS-01** | No licence of its own, seen from the supply-chain side |
| D-01 duplicate mention | **L-01** | Doc 03 and doc 07 both reference it |
| Obs-01 | **IR-01** | "No alerts emitted" (doc 12) and "alert has no recipient" (doc 22) are one defect |
| Obs-05 | **IR-04** | Heartbeat freshness unchecked / watchdog unwatched |
| Risk-02 | **Ops-03** | Silent job failure is the same event as five agents exiting 78 |
| Risk-01 | **A-07** | `execution_enabled=False` as convention rather than one gate |
| API-05 | **Perf-01** | 24 requests is not a latency SLO |
| T-03 | **Perf-01** | No load regression test |
| T-05 | **A-04** | Untracked `conftest.py` |
| Pub-02 | **A-05** | Publication Studio uncommitted |
| SC-01 | **SEC-02** | The failing CVE gate, from the image side and the process side |
| SC-02 | **CI-03** | The Dependabot queue |
| DB-01 | **A-08** | No migration framework |
| Doc-02 | **Ops-01** | The release-document set is thin |
| Perf-04 | **A-02, A-03** | No horizontal scale because of in-process locks and caches |
| Ops-03 remark | **Risk-02** | Cross-reference |
| L-08 | **Doc-06** | No `SECURITY.md` |

**The thirteen alias rows that make 99 rows into 86 distinct issues** are, by canonical:

SC-02 → CI-03 · L-08 → Doc-06 · Obs-01 → IR-01 · Obs-05 → IR-04 · SC-03 → L-01 · Doc-02 → Ops-01 ·
Risk-02 → Ops-03 · API-05 and T-03 → Perf-01 · Pub-02 → A-05 · Risk-01 → A-07 · T-05 → A-04 ·
SC-05 → VCS-01.

Two notes on the map, so the arithmetic is auditable:

1. The A-07 / Risk-01 direction is stated both ways in this document: the §3 table flags A-07 as
   "alias of Risk-01", §6 lists Risk-01 as the alias of A-07. Either direction merges the same two
   rows, so the distinct count is unaffected; A-07 is used as the canonical name here.
2. Aliases that name a document rather than a register row (D-01, T-03's parenthetical, the
   "Ops-03 remark" cross-reference) merge nothing. `issue_register.json` carries the same edges in
   its per-row `aliases` lists, and the 86 figure above is what both sources produce when the edges
   are applied as an equivalence relation.

## 7. How to prioritise these 86 issues

The tier is a *severity*, not a schedule. Four rules order the work:

1. **Legal first, because it is unblockable by engineering.** VCS-01, L-01, L-03 are three
   conversations (licence choice, data provider, counsel) that take weeks of calendar time. Start
   them before writing any code, or they will be the only things left standing.
2. **One machine, one backup, one alert.** Host-01 and IR-01 are two days of work and convert the
   system from "demonstration" to "operable". They are the highest return per hour in this
   register, and they make every other operational finding measurable.
3. **Then close the release gate honestly.** At audit time SEC-02 looked like a base-image bump
   (SC-02's Dependabot PR #11 was already open). It was not: see the note below.
4. **Then the P1 list in document order** — they are ordered within each document by consequence,
   not alphabetically.

Two anti-priorities, stated because the register invites the opposite reading:

- **Do not start with P2 product-surface issues.** API-01, UX-01, Pub-04 and their neighbours are
  real, cheap, and will feel productive. None of them changes whether the product can be launched.
- **Do not "fix" the architecture.** A-02/A-03/Perf-03 describe a deliberate single-instance design
  that is correct at this scale. Rewriting for horizontal scale before the first user is a
  classic way to never have a first user.

---

The execution order for this register is `MASTER_PRODUCTION_EXECUTION_COMMAND.md`: Wave 0 legal,
Wave 1 release gate and repository, Wave 2 host, backup and alert, Wave 3 acceptance run, Wave 4
invited read-only users. The register tells you what is wrong; the master command tells you in what
order to fix it.

## Status, 30 December 2026

The rows above are the register as audited at revision `0bc55415` and are left as written. Later that
day the runtime base moved to Chainguard Wolfi and the locally built candidate cleared the image gate
with zero unresolved HIGH or CRITICAL findings. SEC-02 is therefore closed on a local candidate only:
Dependabot PR #11 (the Debian glibc bump) turned out not to be the path, because Debian 13 carries no
fix for `CVE-2026-146838`. What remains is to push the digest that ships, re-scan and re-gate it under
its registry identity. The evidence and the exact commands are in
`docs/production_readiness/LOCAL_EXECUTION_2026-12-30.md` and
`docs/release_v1/wolfi_candidate/README.md`. `conftest.py` is tracked as of commit `2654213` (A-04),
so A-05, Pub-02 and that part of Gate R are no longer open either; nothing else in the register has
been re-rated.

Later the same day `integration/sovereign-publications-v1` was pushed to origin
(`origin/integration/sovereign-publications-v1` at `b49e0e8`), which is what VCS-02 asked for, and PR
#11 was commented and closed as superseded rather than merged
(https://github.com/MichaelKazibwe/regime-switching/pull/11#issuecomment-8238279785). The five issues
Gate R lists — VCS-02, A-04, A-05, Pub-02 and REL-02 — are therefore all addressed on a commit that
exists on the remote. Gate R itself is still recorded as open, because the artefact that ships (the
image) has not been pushed or re-gated under its registry digest.

