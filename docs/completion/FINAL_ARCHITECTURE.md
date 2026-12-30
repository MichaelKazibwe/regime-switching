# Architecture at checkpoint

```
sealed capture + macro vintages -> weekly_portfolios.verify -> weekly evidence -> pilot/weekly.js
              |                         |
              +-> completion_research.inputs -> portfolio_research.replay
                                                 |         |
                                    independent simulate   +-> completion_scorecard
                                                 |
                                      completion_diagnostics -> completion_utility
```

pilot_server.py serves the authenticated preview. The UI reads the sealed benchmark rows. Experimental scores stay in private files. Each study writes to a new destination. The replay verifies capture hashes and cash vintages before computing matched controls. The dashboard hides the contribution chart on a failed reconciliation. No research process writes to the approved strategy registry.
