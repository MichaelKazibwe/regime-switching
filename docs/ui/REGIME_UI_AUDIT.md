# UI audit

Baseline commit 2faff25 on release/regime-v1-20261223. The two untracked user PDFs were excluded. The pre-edit archive is var/development-preview/ui-2faff25.tar. No financial, API, authorization, database, report-generation or scheduled-job code changed.

The active loopback preview runs pilot_server.py with the previously matched research runtime in var/development-preview/verified-runtime-d16d20f. Its dashboard and pilot directories link to the canonical repository assets. The development server recomputes the shell digest. Generated research snapshots and the runtime copy are not UI editing targets. The separate archival dashboard/index.html is not the authenticated pilot entry point.

The baseline placed an expanded converter and reporting calendar ahead of the portfolio. Navigation repeated Home. Dark mode left pale cards, chart labels and some controls mismatched. Initial browser inspection recorded both themes before replacing the older decorative palette. The new overview separates proposal metrics, reporting, historical comparison, allocation, risk, review queue and evidence.

The preview retains older evidence. The local observation scheduler reported RETRY_BUDGET_EXHAUSTED for the expected 24 December session during the handover check. No validation gate was disabled and no current-market claim follows from UI tests.
