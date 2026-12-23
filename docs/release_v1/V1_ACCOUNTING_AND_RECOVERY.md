# Accounting and recovery verification

Managed-account journals must balance in each currency before insertion and on both balance-read paths. The shared validator checks each ledger identifier, uppercase currency and exact decimal amount. Existing immutable journal records are retained. Quarantine a failing book for investigation and reconcile to its source events before resuming paper activity. A digest alone cannot establish balance.

The Cycle reconciliation uses the held-out daily file, starts NAV and the high-water mark at one, compounds each net return and checks each recorded close and drawdown. It independently computes sample volatility times the square root of 252, annual turnover, CAGR, terminal return, maximum drawdown and mean loss in the lower 5% tail including ties. Tolerance is 1e-10 in fractional units. This checks internal consistency of the daily series. It cannot verify price-provider accuracy or independently reconstruct all trades.

## Reproduce

Use a fresh output filename on repeat runs.

```sh
.venv/bin/python cycle_reconciliation.py var/investment-redesign/global-master/cycle/reproduction var/investment-redesign/v1-checkpoint/cycle-daily-reconciliation.json
.venv/bin/python -m pytest -q test_cycle_reconciliation.py test_v1_pilot_recovery.py test_release_v1_evidence.py
.venv/bin/python -m pytest -q test_managed_positions.py test_managed_accounts.py test_managed_execution.py test_paper_backup.py
```

The disposable restore test creates a new application account, saves a dated funding plan, records a research decision, encrypts the quiescent state tree, and restores to an independent directory. It verifies the manifest, signs in again and checks the actor, role, funding receipt and decision. The separate paper tests exercise paper state restoration. These tests do not establish off-host recovery or production restore time.

## Discretionary research editor

In Weekly research, testers can pin a reference, copy the plan and compare
a new version without changing the saved reference. Tags belong to the
immutable version. Missing currencies and incomparable sleeves show a dash.
The comparison covers capital amounts, not investment returns. Both dates
and revisions remain visible. Clearing the reference removes it from the view.

The editor accepts percentages to two decimal places. The API accepts
integer basis points in each row. Manual weights must total 10,000.
Closest policy minimizes the sum of squared deviations from the selected
strategic weights, with a common shift clipped to each sleeve's limits.
One-point residual ties are assigned in alphabetical order. No forecast
or leverage is introduced. Zero policy sleeves stay excluded. Private
multi-goal limits must stay inside the configured horizon bands.

The original ledger checks funding first. A shortfall blocks allocation
across the entire plan. Currency amounts use largest remainders. Each
custom limit is checked again after rounding. A breach blocks the preview.
The model does not establish instrument eligibility or executable fills.
Old untagged receipts and unmodified strategic-policy previews retain
their original schema. Back up the private state before rollback. Preserve
custom receipts and use an editor-aware reader to open them.

## Current managed paper valuation

Use the existing authenticated ManagedPaperAPI boundary with action
`valuation` and an empty payload. The server must supply a valuation_reader
for the authorized account. It returns marks keyed by held instrument,
a USD, EUR, GBP or UGX reporting currency and direct FX quotes keyed by
(native currency, reporting currency). No client price, timestamp, identity
grant or conversion override is accepted. A missing reader disables the action.
The boundary is internal and starts no listener.

The report uses a single SQLite read transaction. Every nonzero position needs
an unadjusted mark in settlement units with a source and an aware observation
time. Foreign balances need direct rates with a source and a dated as_of.
Prices and rates must be positive, no later than the valuation clock and no
more than five minutes old. Unsettled payables and receivables affect NAV once.
Settled and available balances remain distinct. Native cash plus marked
positions is checked against native NAV. Translated cash plus translated
securities must equal the sum of translated account values.

Native cumulative income, expenses, withholding, realised gains and unrealised
gains remain in the currency in which they were recorded. Unknown disposal
costs suppress realised P&L. Unknown remaining cost suppresses unrealised P&L.
The 20% shock applies independently to each foreign settlement currency,
with local prices fixed. It is an illustration, not economic look-through.
The current spot report cannot establish historical FX attribution, net
conversion proceeds, time-weighted returns or investor IRR. The digest covers
the report excluding report_sha256. It is an integrity check, not an approval.

Managed backups verify foreign keys, currency-level balance, journal digests,
account ownership and two-way receipt linkage before acceptance. A failed
validation requires reconciliation against original evidence. Never repair by
removing a receipt or overwriting a historical journal.

## Observed performance history

The internal paper API accepts an empty payload for `seal_close`. It requires
both read and seal_close grants and uses the existing server valuation reader.
Only an authorised close operator should call it at the account's agreed
cutoff. No schedule or automatic grant is installed. There is one immutable
snapshot per account, reporting currency and UTC date. An identical replay
is safe. A conflicting or earlier close is refused. No synthetic history is
inserted during migration.

Use ManagedPaperStore.post_receipt for confirmed deposits and withdrawals.
Use cash as the instrument, zero withholding and the unadjusted basis.
The source ID must be stable. Withdrawals cannot exceed settled cash net of
commitments. The system blocks receipts that would restate a sealed day.
A later correction needs a separately reviewed process. Never delete closes.

The read-only `performance` action takes only base_currency. It returns
observed dates, source report digests, period contributions and returns.
For opening NAV B, ending NAV E and external flow F positive into the account,
the period return is (E − F) / B − 1. This convention assumes flows at the
close. Intraday sequencing is unavailable. Each external flow requires a
matching valuation date. Cash-flow ledger deltas must agree with the receipt
journal. Net time-weighted return links the period growth factors. Return
before recorded charges adds back the period's explicit fees, custody fees
and withholding before linking. Embedded expenses remain in prices.

Local result is the change in native NAV excluding external cash, translated
at closing FX. Currency effect is opening native NAV times the rate change.
This assigns the interaction to local result. Both contributions must sum
to the base-currency gain. Drawdown uses the linked wealth path only at
recorded closes and may miss intraperiod lows.

Annualisation is suppressed for histories shorter than 365 days. The ACT/365
investor return uses opening capital, dated external flows with reversed
signs and terminal proceeds. A single sign change and a bracketed solution
with checked NPV residual are required. Ambiguous cases remain unavailable.
An optional server reference_reader(scope, base) supplies benchmark and
inflation series, each with currency, source, index_id and observations
keyed by both exact ISO dates. Each observation contains a positive decimal
level and an aware published_at timestamp. Use a total-return benchmark
and a price index appropriate to the mandate. Active return is the arithmetic
difference, real return is the portfolio growth factor divided by price
index growth minus one. Missing series yield nulls. Future releases fail.

These are paper records only. Back up the database before migration. Opening
the store adds the close table and immutability triggers. An older reader
cannot enforce the close or external-flow restrictions. For rollback, freeze
writers, preserve the current database, and restore an independently verified
pre-migration copy in isolation before reconciling intervening events.

## Private dashboard history

The Weekly research page shows Paper account performance to testers.
The read-only GET /api/paper-history accepts no caller-specified account.
The authenticated internal user ID selects one assignment. Viewers receive
403. Missing assignments return an unavailable status without financial data.
The download uses the exact response text and the report digest in its name.

An operator with authority over both systems can provision a dedicated
snapshot in the private pilot state directory under paper-history. Use the
existing managed_disaster_recovery.backup function to create a fresh protected
directory with managed.sqlite3 and managed-backup.json. Keep it outside source
control. Do not mount live trading or operational databases. Use a dedicated
paper store with only the authorised scope. Add a private bindings.json object
keyed by internal pilot user ID. Values have exactly tenant, account and
base_currency. These assignments grant access to sensitive records. No binding
is created automatically. Review assignments before installation and remove
the binding when the corresponding authorisation ends. Refresh by replacing
the complete versioned snapshot under operator control. The route checks
the backup digest before and after the read and rejects active WAL or journal
sidecars. The checksum is not an independent signature.

No real account was mapped in development. The snapshot route supplies no
external index series, so benchmark and inflation results remain unavailable
there. The internal API supports dated references supplied by a trusted reader.

### Optional dated references for the dashboard

The optional reference_sha256 binding now enables the same benchmark and
inflation calculation as the managed API. Without the field, comparisons
remain unavailable. Place a reference record in the protected paper-history
directory. Its filename is the strategy_integrity.fingerprint of the parsed
record followed by .json. The binding contains just that lowercase digest.
The record has exactly tenant, account, base_currency, backup_sha256 and
series. The first three must match the assignment. The backup digest must
match managed-backup.json. Supply the benchmark and/or inflation series
using the endpoint schema above. Rebind the record after changing snapshots.
Do not enter substitute values for missing observations.

The panel displays each available index, source, currency, endpoint levels
and publication times. The export contains the same observations. A malformed
or misbound reference invalidates the request. A missing optional series
leaves only its comparisons unavailable. Assignment and backup integrity
are rechecked before returning the report. An operator must independently
verify licensing, index suitability and the identity of assigned users.

## Optional research profile and comparison

In Weekly research, name a funding plan and select an objective. Enter a base
currency, horizon in months and maximum acceptable loss in percent. The loss
preference is stored as integer basis points in the private revision. These
are preferences for review, not suitability checks or enforced portfolio
limits. Older versions without a profile still open. No balances are converted.

Pin a funded plan, then change its allocation method or sleeve weights and
preview again. The comparison only describes a hypothetical shift when the
mandate, profile, dates, currency accounts, reserve, settlement buffer and
payment schedule match. It reports positive differences once per currency.
For example, shifting five percentage points of USD 1,100 from equities to
cash moves USD 55. Gross changes across both sleeves total USD 110.
Changing capital alone is not a rebalance. Current holdings, exchange rates,
transaction costs, settlement feasibility and suitability are not assumed.
No instruction is sent to a broker.

### First local paper history

For a new local preview with no paper-history directory, an operator can run
`python pilot_admin.py --database var/development-preview/state/auth.sqlite3 init-paper-history USERNAME --base-currency USD`
after the tester has established a private password. Confirm the database,
tester and reporting currency first. This provisions one frozen, empty
account for that tester. It refuses to replace an existing history.
It records no opening capital, returns or closes. At least two verified
closes are needed to measure a return. Use the reviewed snapshot process
for subsequent history. Preserve the entire directory including its bindings
when backing up or restoring the state.

### Missing regime sensitivity

The performance view separates the observed quarterly average from the
probability-weighted scenario. The sensitivity adds the unsupported
probability mass times a user-entered quarterly return to the supported
contribution. The same assumption applies to all missing regimes.
This calculation stays in the browser and cannot fill gaps in published
history, validate a forecast or change a portfolio.

### Adjusted close recovery

If the provider omits the immediately preceding exchange session but supplies
the latest one, the USD collector requests four earlier sessions ending
before the latest close. It requires the same instruments and three matching
adjusted closes per instrument (relative tolerance 1e-7, no absolute tolerance).
If every instrument is blank on the omitted date, only a hash-checked USD
capture for that exact date linked to the prior dashboard bundle and training
report may supply the observation. The same overlap tests apply. Partial
blanks, conflicts and unresolved gaps fail validation. No forward fill is used.
The recovery CSV is included in the capture file hashes. An archive filename
contains the prior capture digest. Compare the latest price session with the
served dashboard status separately.

A changed collector alters the research source hashes. Keep existing sealed
reports with their original runtime until replacement daily and weekly
artifacts pass their checks. Never edit a stored digest to force a match.
A successful market capture does not establish model validation or publication.
If the local container runtime is unavailable, keep the previous verified
snapshot and stale indicator until the approved publication route is restored.
