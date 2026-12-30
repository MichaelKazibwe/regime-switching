# 13 — CI/CD and DevOps Audit

Evidence: `.github/workflows/{pilot-ci,paper-ci,managed-paper-ci,recommendation-ci}.yml` (read in
full), `.github/dependabot.yml`, `git remote -v`, `git branch -a`, `git log`, GitHub REST API
(repo metadata, `/issues`, `/branches`), `pilot_release.py`, `product_build.py`,
`managed_release.py`, `deploy/pilot/`.

---

## 1. Continuous integration — measured

Four workflows, all with `permissions: contents: read`, `persist-credentials: false`, explicit
timeouts, and **every third-party action pinned to a commit SHA**:

| Workflow | Trigger | What it proves |
|---|---|---|
| `pilot-ci.yml` | PR, push to `main`, dispatch | locked install → full `pytest` (junitxml) → ruff + `node --check` on every frontend file *and* on the server-substituted inline script → `pilot_release.py --source-only` (proves no private data is staged) → `docker build` → in-image import + `verify_context` check → CLI smoke → synthetic fixture → **Chromium, WebKit and Firefox acceptance against the exact app image** → branch coverage of 5 critical modules → **Trivy CRITICAL/HIGH gate, `exit-code: '1'`** → optional SBOM → artefact upload |
| `paper-ci.yml` | PR, push, Monday cron, dispatch | pip check, ruff, pytest, `e2e_proof_runner`, **`pypa/gh-action-pip-audit`** on locked deps, Trivy gate, SBOM |
| `managed-paper-ci.yml` | PR, push, dispatch | `managed_release.py stage` → pytest → ruff → build → `docker run --read-only --cap-drop ALL --no-new-privileges` smoke → Trivy gate |
| `recommendation-ci.yml` | PR, push, dispatch | product regression → `product_build.py stage` → build → `paper_release.verify()` inside the image → **exact replay smoke** → Trivy gate |

This is **not a toy CI**: it builds the real image, runs the real browser suite against it, scans
that same image, and fails on a HIGH finding. Source-only staging before build is a deliberate
control keeping market and account data out of image layers.

**CI-01 (P1) — CI results are not evidenced in this repository.** No run log, badge or artefact is
committed or referenced, and the decisive gate in `V1_PROGRESS.json` (`security_gate: FAILED`)
comes from a **local** `local_v1_check.py` run, not from CI. The auditor cannot confirm that
`main` is green today. Everything above describes what the workflow files *do* — verified by
reading them — not a completed run.

**CI-02 (P1) — no continuous delivery.** No workflow pushes, signs or deploys an image.
Deployment is manual (`docker compose -f compose.pilot.yaml up` on one host, or the launch
agents). No staging environment, no blue/green, no rollback job. For a private beta that is
workable — but it means every production action is a human command sequence, which is exactly
what `MASTER_PRODUCTION_EXECUTION_COMMAND.md` must codify.

**CI-03 (P2) — dependency upgrades accumulate instead of being applied.** Nine Dependabot PRs are
open (#2–#11): `pandas >=3.1.1` (#6), `scikit-learn >=1.9.1` (#9), `scipy >=1.18.1` (#8),
`pytest >=9.2.0` (#5), `pydantic-settings >=2.16.2` (#7), three GitHub Actions majors (#2, #3,
#4) and — **directly relevant to SEC-02** — `distroless/base-nossl-debian13` `4006ac9` → `a6d287e`
(#11). That last PR looked like the cheapest path to a fix for the blocking libc6 advisory; the fix
that landed instead moved the runtime base to Chainguard Wolfi (doc 17 §5, 2026-12-30). None of the
nine is merged.

**CI-04 (P2) — two feature PRs are open and unmerged**: #12 "Persist research reviews and
portfolio decisions" and #13 "Repair historical analysis and regime scenario evidence".

## 2. Version control state — measured

| Fact | Value |
|---|---|
| Remote | `https://github.com/MichaelKazibwe/regime-switching.git` |
| **Visibility** | **PUBLIC** — API returns `"private": false`, `"visibility": "public"`, 0 forks, 0 stars |
| Licence | **`null`** — no licence file, no licence metadata |
| Default branch | `main` |
| `main` HEAD | `0bc55415` — identical to local `HEAD` and to `origin/integration/sovereign-prototype-v1` |
| Local branches | 8, including the **current `integration/sovereign-publications-v1`, which has no remote counterpart** |
| Tags | 10 (`execution-v1`, `phase-iv-b` … `phase-iv-h`, `phase-iv-d-baseline`, `phase-iv-b-green`) |
| Commits | 112; one person in three author identities (two spellings plus a machine-generated `.lan` address) |
| Working tree | 10 modified, 18 untracked — see A-04, A-05, Pub-02 |

**VCS-01 (P0, legal exposure) — the source is public with no licence.** The whole platform
(219,937 LOC including strategy logic, publication design and internal release documents under
`docs/release_v1/`) is world-readable while granting no rights. Two distinct problems:
(a) *no licence means no permission* — nobody, including the author's own future company, holds a
documented grant to use or redistribute it; (b) any future commercial plan is compromised by
prior public disclosure. Fixable in minutes (set the repository private, or add a licence and
decide deliberately what stays public). See also document 19.

**VCS-02 (P1) — the current work is not on the remote.** The publication work lives only in the
working tree plus one local branch. Machine loss = loss of the last several days of work.

**VCS-03 (P2) — repository hygiene.** Git warns `garbage found: .git/objects/f8/tmp_obj_JlHysu`
(an interrupted object write), and three stray files sit untracked in the repository root:
`Investment_Committee_Portfolio_and_Strategy_Review (1).pdf`,
`weekly-portfolio-research (1).pdf`, `docs/release_v1/V1_REQUIREMENTS 2.csv` — browser-renamed
duplicates of documents already under version control. None affects correctness; all would be
swept in by a careless `git add -A`.

## 3. DevOps maturity verdict

| Practice | State |
|---|---|
| Automated build | **Yes** — reproducible, digest-pinned |
| Automated test in CI | **Yes** — full suite + three-engine browser acceptance |
| Automated security gate | **Yes** — fails on HIGH/CRITICAL, no waiver path |
| Dependency update automation | **Configured** — 9 PRs unmerged |
| SBOM generation | **Yes**, on explicit dispatch |
| Artefact retention | 30–90 days |
| Continuous delivery | **No** |
| Staging environment | **No** |
| Rollback automation | **No** — manual: restore previous `var/pilot` backup + prior image tag |
| Repository access control | **Inverted** — public, unlicensed |

**Verdict: strong CI, absent CD, inverted access control.** The build pipeline is more mature than
the product stage warrants; deployment and repository access are the weakest links. Fix VCS-01
first — it is the cheapest P0 in the entire audit.

