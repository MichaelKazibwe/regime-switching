# Research lifecycle

```
verified weekly manifest + checked bundle + training capture
                 |
      completion_research.inputs
                 |
        scheduled_model_review.tick
           /                  \
versioned snapshots        QLIKE and drift
      |                         |
append-only events       checked job receipt
                                |
                 pilot_server + model_review_report
```

The existing strategy_degradation.feature_drift computes daily macro PSI. The supplemental diagnostics study weekly asset returns at a different frequency. Daily forecasts and risk registration stay in daily_alpha_training and risk_forecast_registry. This registry indexes the monitored research artifacts. It does not import unverified legacy model approval.

The model snapshot key covers the data, configuration, commit and source hashes. The local project may contain uncommitted changes. A Git commit alone cannot identify this build. Job receipts use exclusive writes. The latest pointer is separately replaced only after a complete report. Hashes detect inconsistent files. Independent signatures and external immutable storage are separate controls.
