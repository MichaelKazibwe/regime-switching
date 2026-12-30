# Recalibration policy

Refresh prices and signals separately from parameter fitting. Review the minimum intervention first. Preserve the reference model, feature definitions, cutoff, eligible label set, costs and holdout. Record the hypothesis and why it matters economically. Only a separate challenger can be fitted. No changes to mandates, orders, risk limits or account permissions follow from monitoring.

RECALIBRATION_SCHEDULE.yaml is JSON-compatible YAML. Its calendars are review periods in UTC. The shadow study requires at least 13 new eligible weeks for review. Calendar passage cannot supply observations. The first run credits zero new data beyond the snapshot. At present no independent attestation of matured incremental training data, scope or holdout separation is connected. Keep retraining disabled.

Use operational_model_review.record for named review requests. The existing strategy_promotion.py and prospective ledgers retain their separate requirements. A candidate refit requires independent validation and approval before any activation.
