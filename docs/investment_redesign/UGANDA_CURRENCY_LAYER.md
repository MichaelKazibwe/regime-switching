# Uganda currency layer

The **UGX / USD converter and FX stress** opens near the top of Home. Use **UGX / USD** in the toolbar from any authenticated view. The USD portfolio model, account balances and research evidence retain their original currency. The tool calculates an indicative conversion or a research scenario and exports the response that populated the dashboard as JSON.

| Mode | Inputs and evidence |
| --- | --- |
| Entered conversion | Original amount and currency, plus an entered UGX-per-USD rate. The output labels the rate as a user assumption. |
| Latest approved conversion | Original amount and currency, plus the identity of the current quote displayed by the server. If the identity changes or the rate becomes stale, refresh before calculating. |
| Historical conversion | Original amount and currency, plus the exact observation date. A missing date stays unavailable, including holidays and weekends without a recorded observation. |
| FX stress | Entered USD portfolio and benchmark returns, starting exchange rate, exchange-rate change and whole-shilling liability. The result preserves the UGX liability and shows its USD equivalent before and after the stress. |
| Historical translation | Entered USD portfolio and benchmark returns spanning the same period, plus two distinct approved FX observation dates. This computes currency translation of the entered returns and does not attest to the underlying performance. |

Amounts use decimal arithmetic and half-up reporting precision of two USD decimal places or whole shillings. A rate is expressed as UGX per one USD. Both portfolio and benchmark use the same ratio of closing to opening exchange rates. No FX fee, execution charge, management fee or tax is deducted by this tool. Return inputs are carried through on the supplied basis. The report identifies the quote and its timestamps, original input, modeled equivalent or translated returns, and calculation time. Settlement remains unavailable.

## Approved rate file

Manual illustrations work without a configured feed. To enable sourced modes, obtain documented rights for acquisition, storage, private display and export. Verify the source, approve an observation freshness limit, and supply an updated JSON file with operating-system write permissions restricted to the designated publisher. Set `PILOT_UGANDA_FX_RATES` in the pilot process to the file path. In a container deployment, provide the environment variable and mount the containing directory read-only into the application. Publish validated updates atomically. No provider is queried automatically and no rate is seeded as approved.

Example shape for isolated QA only. The figures and approvals below are synthetic.

```json
{
  "schema_version": 1,
  "pair": "UGX_PER_USD",
  "status": "APPROVED_FOR_PRIVATE_INDICATIVE_DISPLAY",
  "source": "Synthetic QA",
  "rights_reference": "QA-only fixture reference",
  "approved_by": "QA fixture",
  "freshness_hours": 24,
  "quotes": [
    {
      "date": "2026-12-17",
      "observed_at": "2026-12-17T14:00:00+03:00",
      "received_at": "2026-12-17T14:05:00+03:00",
      "rate": "3750"
    }
  ]
}
```

Record observation dates in Kampala local time, with offsets on both timestamps. The current quote expires after the declared elapsed-hour limit, measured from observation time. There is no implicit holiday extension. Reject duplicate dates, future observations, reversed timestamp order and invalid rates. Historical calculations use exact dates and include the approved quote IDs. Reconcile replacements with the source and archive copies under the approved retention policy.

The [Bank of Uganda rates page](https://bou.or.ug/interest_rates_exchange_rates) is a candidate reference source for indicative market rates. Actual conversion, custody and funding remain separate partner workflows and require their own authorization.
