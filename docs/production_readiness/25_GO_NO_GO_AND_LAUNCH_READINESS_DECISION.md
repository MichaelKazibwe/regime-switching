# 25 — Go / No-Go and Launch-Readiness Decision

**Decision as of 2026-12-30: NO-GO for any launch, invitation or public description of the system
as production-ready.**

**Conditional path forward:** a private, read-only beta of 3–5 invited users becomes acceptable the
moment Gates L, H and S below are closed. Nothing else in this audit blocks that step.

**Status, 31 December 2026 — the decision has not moved; W1 has been executed in part.** The runtime
base moved to Chainguard Wolfi (commit `721cbb1`, PR #11 commented and closed as superseded, not
merged) and the Wolfi candidate clears `verify_image_scan.py` at `unresolved_count: 0`,
`production_approval: true`, but on a **locally built** image only. The branch is on origin at
`b49e0e8`; a clone from origin installs from the four hashed lockfiles, `pip check` is clean, and the
suite gives **1780 passed in 202.59s, exit 0**, with `paper_release.manifest` reporting
`clean_commit: true`, `RELEASE_SOURCE`, 137 files. That is the repository side of Gate S/R discharged;
what still stands between here and the beta is unchanged in kind — the shipping image digest must be
pushed and re-gated (Gate S), and Gates L, H and O have not been touched. No score, tier, severity or
issue count was re-rated: **46/100, NO-GO**. The record is
`remediation_status_2026-12-30.json`, `LOCAL_EXECUTION_2026-12-30.md` and `readiness_scorecard.json`
under `remote_clone`.

---

## 1. The evidence the decision rests on

### The release record says no

`docs/release_v1/V1_PROGRESS.json:205-238`:

```json
"security_gate": "FAILED",
"findings": [{"id": "CVE-2026-146838", "severity": "HIGH",
              "package": "libc6", "version": "2.41-12+deb13u6"}],
"deployment": false,
"sbom_components": 63,
"qa_vm": "stopped"
```

and the file's own top-level assessment is `"classification": "C"` with **`"verified_sections": 0`
of 33**. The project's own gate record is already a NO-GO. This audit does not overrule it; it
confirms it and explains why.

### The system says yes

- **1,765 tests passed in 296.20 s, exit 0** (this audit, `/tmp/audit/pytest.out`).
- Three browser engines matched against the exact image digest (`missing: []`).
- Container hardening at or above typical industry practice (doc 20).
- Fail-closed on every data-integrity path (doc 22 §3).
- No trading, no custody, no order placement — `execution_enabled` is `False` by invariant.

### The operations say no

- Five of seven scheduled agents exiting **78 EX_CONFIG**; their logs frozen at Nov 17 / Nov 26.
- The daily publication `FAILED`; the weekly publication completed **five days late**.
- **79 incident records, all `OPEN`**, none ever closed.
- Alerts written to a file on the same machine, `external_delivery: false` — the operator is not
  told.
- Production state on a laptop with no offsite copy.

### The paperwork says nothing at all

- No `LICENSE`. Public remote. `licence: null`.
- No disclaimer, no terms, no privacy notice in a product that emits portfolio recommendations.
- Market data from a source whose terms forbid redistribution.

## 2. The five gates

Each gate is binary. It is closed when the named evidence exists in the repository, not when the
intention to close it does.

| Gate | Closed when | Issues | Effort |
|---|---|---|---|
| **L — Legal** | (a) a `LICENSE` is committed and the remote's visibility is decided; (b) the data source is licensed for this use, or written advice says it need not be; (c) a disclaimer + terms + privacy notice ship in the UI and in every generated publication | VCS-01, L-01, L-03, L-04 | Weeks — **start today**, it is calendar time not effort |
| **H — Host and backup** | (a) the service runs on a host that is not the operator's laptop; (b) `runtime/` is backed up off that host; (c) a restore has been performed from that backup | Host-01, Ops-04 | 1–2 days |
| **S — Security gate** | `verify_image_scan.py` returns `production_approval: true` against a fresh scan of the digest to be shipped; the base image is bumped and the CVE is genuinely gone | SEC-02, SC-01 | Hours (PR #11 is open) |
| **O — Observability** | one alert delivery channel exists and a synthetic miss has reached the operator; heartbeats exist for all seven jobs; the watchdog is itself watched | IR-01, IR-04, Ops-03 | 1 day |
| **R — Release integrity** | the exact image digest is built from a commit that is on the remote, the suite passes on a clean clone, and `V1_PROGRESS.json` no longer reports `verified_sections: 0` | VCS-02, A-04, A-05, Pub-02, REL-02 | 1 day |

**Minimum for a 3–5 user private beta: L + H + S + O.** (R follows almost free from H, because a
hosted deployment cannot escape being built from a commit.)

## 3. The launch ladder

### Stage 0 — operated by the author only (now)

Nothing changes. This is the current state and it is honest: 1,765 passing tests, a hard
do-not-execute invariant, no external user, no external claim. **Status: permitted today.**

### Stage 1 — private beta, 3–5 invited users

| Prerequisite | Gate L, H, S, O closed |
|---|---|
| Users | 3–5, personally known, each told in writing what the system is and is not |
| Mode | **Read-only.** `viewer` role only. Publication delivery manual, not scheduled |
| Data | One market, one asset set, one publication cadence |
| Support | Named operator, personal contact, stated response expectation (not an SLA) |
| Monitoring | AT-32 proven — a silent failure will reach the operator |
| Rollback | Revoke users, stop the proxy, restore the pre-beta backup |
| Exit criteria | 4 consecutive weeks with: all scheduled jobs completing, zero unresolved incidents, no data incident, users reporting the numbers match the published methodology |

### Stage 2 — closed beta, 10–20 users

Adds: `tester` role, scheduled publication delivery, the P1 list closed or waived in writing,
metrics and an error sink (Obs-02, Obs-03), incident triage and closure (IR-02), a staging tier
(Host-03). **Status: requires Stage 1 to have run clean for a month.**

### Stage 3 — public / commercial

Adds: everything P1 and P2, a licensed data provider as a matter of contract, a second host or
managed platform, load evidence at target concurrency, and a regulatory opinion in writing covering
the jurisdictions the users are in. **Status: not assessable from this audit; the system is two
product stages away from it.**

## 4. What must never be relaxed

Three properties of the current design are launch-critical and must survive every stage:

1. **`execution_enabled` stays `False`.** No order placement, no broker credentials, no path from a
   publication to an order. This is what keeps the regulatory surface small and the failure mode
   harmless — see Risk-01 for how it is currently enforced (by convention, and it should become one
   gate).
2. **No partial or stale publication is ever served as current.** The daily job fails closed; the
   watchdog flags a missed deadline. Both behaviours are correct and both must be preserved even
   though they look like failures.
3. **The invite list stays explicit.** No self-service signup, no public origin, no indexing. The
   pilot is a private instrument with a known set of users, which is also what keeps SEC-01
   proportionate.

## 5. Reversal

The reason this decision is arguably generous rather than harsh is that every stage is
**reversible**: users are revoked with `pilot_admin revoke-user`, the proxy stops serving, state is
restored from a verified backup, and the system returns to Stage 0 in minutes. There is no
migration, no data export problem, no contractual entanglement. The only irreversible asset is
reputation — which is exactly why Stage 1 must not begin while L, H, S and O are open.

## 6. Re-assessment

This decision should be re-issued, dated, after: the CVE gate passes; a licence and a data
agreement exist; the service runs off the laptop with a tested restore; and one real alert has been
received by a human. At that point the honest answer to "can we invite five people?" changes from
no to yes — and this document, not a conversation, is where that answer should be recorded.

