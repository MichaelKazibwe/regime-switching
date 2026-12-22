# Global investment research implementation

The first increment freezes the incumbent weekly revision. It uses the existing
weekly verifier to check artifact and source hashes, review-only state, and
capital and risk reconciliation. The optional reference PDF must match the
sealed dashboard PDF byte for byte. The export records the allocations,
benchmark rows, input hashes, and both full-precision and displayed spreads.
It is an offline research artifact. It does not update the incumbent, its
publication pointer, or the private dashboard.

## Reproduce the baseline

Run from the repository root at the source revision matching the archived seal.
The output path must be new.

```sh
.venv/bin/python global_investment_baseline.py \
  var/development-preview/weekly/6c85*/ \
  var/investment-redesign/global-incumbent-6c85a0b124db-verified.json \
  --reference-pdf ~/Downloads/weekly-research-6c85a0b124db.pdf \
  --replay-bundle var/pilot-daily/snapshots/164d*/evidence/original-bundle.json
.venv/bin/python -m pytest -q test_global_investment_baseline.py
```

The 18 December 2026 aggregate returned 3.7873520576% in the archived
matched benchmark, versus 3.9416799625% for the Treasury cash proxy. The
full-precision difference is approximately −15.43 basis points. The difference
between 3.79% and 3.94%, as displayed, is −15 basis points. The comparison
is historical and uses a cash yield proxy. The optional replay rebuilt the four incumbent candidates from the matching
market capture and point-in-time rate observations. Allocations, dated-cash
benchmark rows, zero-yield replays, and cash observation records matched. This
is reproducibility using the existing engine. Independent model validation
remains pending.

No migration is required. Rollback consists of reverting the offline utility
and removing its local export if it is no longer needed. The weekly seal and
the deployment are unaffected. The traceability CSV records the first increment.
PDF-specific rows will require an authenticated specification before numerical
mandate or stress parameters can be entered.

## Entered scenario validation

```sh
.venv/bin/python global_policy_research.py INPUT.json NEW_OUTPUT.json
.venv/bin/python -m pytest -q test_global_policy_research.py
```

The input requires schema version 1, reporting currency, frequency, explicit
decimal-fraction units, stated probability total, probabilities keyed by regime,
one complete allocation per regime, and named stress vectors. Fraction values
are decimal strings. Provide explicit zeros for assets with no shock in a case.
The export preserves the raw input, reconstructs the allocation at decimal
precision, and gives signed asset contributions. A stress is a direct portfolio
sensitivity to an entered return vector. It does not model indirect FX moves,
convexity, or second-round effects. The normalized input cannot select trades
or activate an overlay. This increment leaves existing calibration and trading
controls in place.

The weekly dashboard source now shows the unrounded-return spread alongside
the displayed benchmark returns. There is no state migration. Reverting the
view edit restores the earlier display. Reverting the offline utility removes
the entered-scenario feature without altering existing research evidence.

The recommendations PDF present locally still differs from the previously
requested revision. The traceability CSV is a working matrix against the
written brief. PDF page references and the full atomic inventory remain pending
the authenticated revision. No policy column or shock vector from that PDF
was loaded into platform configuration.
