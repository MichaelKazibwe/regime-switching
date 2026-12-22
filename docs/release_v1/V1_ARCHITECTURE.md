# REGIME application boundaries

```mermaid
flowchart TD
  capture[Market captures and dated macro vintages] --> training[Sealed training and strategy evaluations]
  training --> cycle[Cycle test and later refit]
  training --> weekly[Weekly portfolios and archived PDF]
  weekly --> server[Authenticated pilot_server.py]
  cycle --> server
  server --> views[Decision workspace and investor dashboard]
  views --> funding[POST /api/funding]
  funding --> policy[global_mandate_research.py]
  policy --> ledger[portfolio_mandate_checks.priced_funding_ledger]
  funding --> private[Actor-scoped immutable JSON receipts]
  server --> reviews[review_workflow.py]
  paper[paper_service.py] --> storage[Paper state and audit log]
  storage --> backup[paper_backup.py]
```

Cash-only plans are dated research calculations. Paper account activity and research decisions have independent storage. The existing paper backup does not establish recovery of private pilot receipts. Both stores require explicit recovery evidence.
