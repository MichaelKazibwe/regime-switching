# Test evidence

The first three lifecycle checks passed. The combined run of test_model_lifecycle.py, test_review_operations.py and test_local_observation_scheduler.py passed 20 tests. See var/lifecycle/phase1.log and targeted.log. Tests include simulated independent-authority decisions with a fixture-only verifier, failed approval, rollback eligibility, retirement, rejected transitions, changed artifacts, concurrent locks, duplicate ticks, failed jobs, cutoff and maturity, PSI, cooldown, effective observations, paired variance inference and stale UI rejection.

One genuine review created ten research version snapshots and 20 lifecycle events. The export generated a two-page PDF, six calendar snapshots, the scorecard and three histories. Both pages were rendered for visual inspection. No production recovery, certificate verification or human approval was reproduced.
