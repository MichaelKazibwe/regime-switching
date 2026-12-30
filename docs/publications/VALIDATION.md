# Sovereign Hybrid acceptance record · 30 December 2026

## Scope and evidence

This is a local research release on the integration branch. It does not certify external distribution, financial suitability, a production container or model promotion. See OPERATIONS.md and PRESERVATION.csv. Private artifacts are intentionally excluded from source control.

| Verification | Observed result | Local evidence under var/pub |
|---|---|---|
| Before changes | 1,738 tests passed in 155.30 seconds | baseline.xml |
| Golden rebuild | All 13 pages equal at 96 DPI without masks. Synthetic monthly return recomputation differed by at most 2.43 × 10⁻¹⁷ | rebuilt.pdf, gold.png |
| Targeted suite | 23 passed including authentication, role, archive and UI contracts | target.log |
| Final regression | 1,758 passed in 143.89 seconds | accepted.log, accepted.xml |
| Genuine archive | 14 templates × 3 editions × 3 appearances rendered. Weekly also exercised all four portfolios in each edition | exact.py, samples.py |
| Six report families | 18 PDFs, 279 rendered pages, 417 resolved internal link destinations. A4 width, extractable text, font embedding, ordered page numbers on interior pages, page bounds of extracted words, outline count and evidence pages checked | verify.py, verification.log, Sovereign-Editions.zip |
| Visual checks | Reviewed all 279 pages as overview sheets. Weekly layouts and technical math checked on larger sheets. No blank pages or gross layout failures observed. This is not a full-size manual proof of every glyph | Signature-Hybrid.png, Immersive-Digital.png, Professional-Print.png, contact.png |
| Original artifacts | 22 original file hashes unchanged across 194 pages | before.json, verification.log |
| Browser | One Chromium instance. Authenticated preview, validation, jump to briefing, zoom, fit, thumbnail, template, issue, download, regeneration, CSV and technical print preview passed. Body width 390 at 390 px viewport. No page errors in the passing run | retest.log, studio.png, jump.png |
| Lint | Ruff passed for new Python modules and publication tests. Git diff whitespace check passed | Commands in OPERATIONS.md |

A blank headless PDF frame prompted the shared vector preview. The first archive browser test checked for the next preview while it was still rendering. The final test waits on the fieldset disabled attribute. A previous 422 for a viewer write now returns 403. The title validator rejects traversal-like double dots. Early API JSON serialisation converted 999 integral floats into numerically equal integers. This changed the snapshot digest. The final examples use the actual private archive record and preserve those types. The weekly sample, browser download and regenerated file all have SHA-256 bebaa21a3369a2f73e8d4f3e28e2b0bfedb582ac097331e9e29589e99c1129b4.

## Financial verification

The 24 December weekly source is separate from the 29 December daily run. The verified 52-week aggregate historical replay returned 3.4549048903% versus 3.9441272909% for the matched USD Treasury proxy, a difference of −48.92224 basis points. Invested P&L of 2.6025081 percentage points plus 1.2879582 points of interest less 0.4355615 points in trading costs explains the candidate return within display rounding. Short, medium and long returned 3.22186%, 2.86059% and 2.54868%. These are diagnostics with hypothetical execution.

The independent checks in sovereign_publications.validate_history rebuild daily returns from NAV, check common dates and initial capital, geometric growth, annualised sample volatility, drawdown and available zero-cash Sharpe values. The daily sample contains 252 sessions. prepare checks weights, signed risk shares, finite values, cash reconciliation, scenario ordering and score bounds. Validation does not recompute the covariance fit, simulation paths or classifier training. The 77 mature evaluation forecasts have supplied multiclass Brier scores 0.78427319 versus 0.63299953. Lower is better. Live activation remains disabled. No independently reconstructed label-by-label Brier series is claimed.

## Boundaries for release

- The catalogue consumes verified common research. Personal cash flows, issuer look-through, verified factor matrices, calibrated forward losses and individual client holdings are unavailable in this contract. Planning and private wealth editions describe scenarios only. Monthly and annual outlooks use dated evidence, without invented calendar performance. Recalibration reports record lifecycle decisions and do not retrain models.
- The Studio binds dates, universe, benchmark, frequency, private classification, USD and branding to authoritative data. It does not accept arbitrary historical ranges, alternate currencies, strategy selections or custom branding. A saved historical PDF and its source snapshot can be regenerated independently of later daily data.
- Vector charts cover allocations, signed contributions, matched return comparisons, regime differences, dated wealth and drawdown paths, stress bars and percentile intervals. The complete aspirational chart inventory is not implemented. Frontier, correlation and covariance surfaces, geographic look-through, calibration curves, factor charts, rolling ratios, full drift diagnostics and a time-continuous fan chart are not supplied in these editions. The pre-existing dashboard remains available. Summary CSV contains five weekly metrics. No new workbook exporter was introduced.
- The private archive records actor hash, configuration, source IDs, snapshot, version, timestamps, validation, restrictions, warnings and PDF digest. The API supports repeatable jobs through the current pilot. Existing schedules still issue their established formats. No automatic switch, delivery, external recipient or new job was authorised. Failed job retention depends on operator log configuration. Authentication, CSRF, private read isolation, immutable replay and contention checks passed locally. This is not a penetration test.
- The batch logic was tested through the same service with temporary fixtures. Actual end-to-end issuance used Chromium. Production Docker staging was updated but a new image, cross-browser accessibility sign-off, physical print proof and hosted CI were not qualified here.
