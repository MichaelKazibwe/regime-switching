# 19 — Compliance, Legal and Data Protection Audit

Evidence: `requirements-paper.lock` / `requirements-*.hashed.lock`, `pilot_server.py` (routes,
cookies, CSP), `pilot_admin.py` (sub-commands), `pilot/` asset inventory, `pilot_auth.py`,
`pilot_auth` schema, `AFRICA_GLOBAL_LAUNCH_SCOPE.md`, absence of `LICENSE`/`SECURITY.md`, GitHub
metadata (`licence: null`, public remote — VCS-01), `publication_*.py`, `V1_PROGRESS.json`.

> Scope note: this document is an engineering and evidence audit, not legal advice. It records
> what the system does and does not state; qualified counsel must decide the consequences.

---

## 1. Findings

**L-01 (P0) — market data is obtained from a source that does not license redistribution.**
`yfinance==1.2.1` is an unofficial client over Yahoo Finance's undocumented endpoints, with no
agreement, no licence and terms that prohibit commercial use and redistribution. The system
nonetheless (a) screens a global multi-asset universe, (b) stores derived series under `var/`,
and (c) emits styled institutional publications and portfolio recommendations derived from them.
This is the same finding as D-01, seen from the legal side: it is the single largest unresolved
liability in the product and it is on the critical path to any external launch.

**L-02 (P0) — no licence, on a public repository, alongside L-01.** The GitHub metadata reports
`licence: null` and the remote is **public** (VCS-01). The repository therefore publicly displays
code whose principal data client's terms forbid redistribution, with no licence of its own to
clarify what anyone may do with it. Publishing the work without a licence grants no rights and
provides no protection; publishing the data pipeline before resolving L-01 creates a record that
is hard to unwind later.

**L-03 (P0) — no disclaimer, no terms of use, no regulatory-boundary statement anywhere in the
product.** A search across `pilot/` (HTML/JS/CSS), `pilot_server.py`, `publication_service.py`
and `sovereign_publications.py` for `disclaimer`, `not investment advice`, or
`informational purposes only` returns **zero matches**. The delivered product:

- produces named portfolio allocations with weights, expected returns and risk statistics;
- renders them in an "institutional" publication and decision workspace;
- serves them to authenticated users (`viewer` and `tester` roles).

Nothing in the interface, the generated documents, or the terms states that the output is not
personalised investment advice, that no fiduciary relationship exists, that past performance is
not indicative, or which jurisdiction's rules apply. A multi-asset allocation service delivered to
named individuals is, in most jurisdictions, at or across the boundary of regulated activity —
and the repository currently contains no document that even acknowledges the question. This must
be resolved by counsel **before** the first invited user, not after.

**L-04 (P1) — personal data is processed with no notice and no retention policy.** The account
model stores an email address and a scrypt password hash in `var/pilot/auth.sqlite3`
(`pilot_auth.py`), plus session state. Operational controls exist for access (`add-user`,
`revoke-user`, `reset-password`, `list-users` — `pilot_admin.py:55-63`) and for durability
(`backup`), but:

- there is **no delete/erasure command** — only revocation;
- there is no privacy notice, no stated lawful basis, no retention period, and no procedure for a
  subject access or erasure request;
- there is no record of where the database is hosted, who can read it, or how long backups are
  kept.

For a European operator serving European users this engages GDPR Articles 13–17 directly.

**L-05 (P2) — third-party API terms are not recorded.** `fredapi==0.5.2` requires an API key and
carries attribution and rate conditions. Neither the key-provisioning path, the attribution
requirement, nor the rate limits are documented anywhere in the repository. Any additional
provider credentials present in the environment are similarly undocumented (the secret-hygiene
scan in doc 11 found no committed secrets — good — but that is the opposite question).

**L-06 (P2) — no data-residency or sub-processor statement.** All state lives in `var/` on the
operator's machine or in the Docker volumes created by `compose.pilot.yaml`; TLS terminates at
Caddy with ACME. This is a coherent and privacy-respecting posture, but it is implicit. No document
states where data resides, who is a sub-processor (host, certificate authority, DNS), or what
happens on machine loss.

**L-07 (P2) — no breach-notification procedure.** GDPR Article 33 requires notification within
72 hours of becoming aware of a personal-data breach. There is no procedure identifying who
decides, who is notified, or how, because there is no on-call or escalation definition at all
(Ops-05, doc 16).

**L-08 (P3) — no coordinated vulnerability-disclosure policy.** No `SECURITY.md` (Doc-06). For a
service that authenticates users, a private reporting channel should exist before invitations
are issued.

**L-09 (P3) — no licence inventory for the dependency set.** See SC-05. Most of the 45 runtime
packages are permissive, but the portfolio-publication path (`reportlab`) and the market-data
client warrant explicit review before distribution.

## 2. What is genuinely good here

- **No third-party tracking in the browser.** The CSP locks resource loading to `'self'` with a
  server-computed script hash, and the pilot assets make no external requests. There is no
  analytics, no advertising pixel, no third-party font — which is a real compliance advantage:
  minimal personal data, minimal cookie surface beyond the `__Host-` session cookie.
- **Secure cookie hygiene.** `__Host-regime_session` in production, `Clear-Site-Data` on logout
  (`pilot_server.py:306,668-671`).
- **Password handling is defensible.** scrypt hashing, no plaintext recovery, `reset-password`
  rather than password disclosure.
- **The system is honest about limits.** `execution_enabled` is `False` by convention and by
  rejected snapshot invariant (doc 15); `local_research_only` is `true` in
  `implementation-status.json`. No order is ever placed. Whatever the regulatory position, the
  system does not trade, custody, or move money — which materially narrows the exposure.
- **Named roles.** `viewer` vs `tester` gives a minimum-accessible-privilege model.

## 3. Verdict

**Technically careful about data, silent about obligations.** The engineering posture is
privacy-minimising and safe by construction — no tracking, no third-party calls, no trading, no
custody. What is missing is the paperwork layer that an institutional or regulated counterparty
requires: no licence, no disclaimer, no terms, no privacy notice, no retention or erasure
procedure, no breach procedure — and, underneath all of it, an unlicensed market-data source (L-01)
that a lawyer will find in the first five minutes. L-01, L-02 and L-03 are **launch-blocking**
independently of every technical finding in this audit: they cannot be fixed by code.

