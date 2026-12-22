# Local release acceptance

Use the section 31 conditions in V1_REQUIREMENTS.csv. Keep the release blocked until every mandatory check has evidence against the same source, configuration, environment and data revisions.

- Run the pinned Python 3.12 release suite and verify installation in an isolated environment.
- Repeat desktop and mobile workflows across Chromium, WebKit and Firefox with disposable accounts.
- Reconcile ledger, model, UI and export values on the same revision.
- Restore a copy of each state store and verify isolation, saved decisions, funding plans and rollback.
- Record residual risks, open requirements and the exact installed image before release.
