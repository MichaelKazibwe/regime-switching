# Visual regression review

The masked local evidence is under artifacts/ui-redesign. The before and after directories each contain 28 viewport captures, one per view and theme. The after directory also contains a chart detail. Dark-mode and light-mode directories index the respective final captures. The responsive directory contains 11 Chromium captures. The evidence is private and deliberately excluded from Git. Masking covered account identity and saved-review regions. Treat the remaining research content as private.

All 14 views loaded in dark and light mode in Chromium, Firefox and WebKit. Each run recorded a matching source, served revision and revision API digest, dark default, persisted light preference and no JavaScript or HTTP errors during the navigation sweep. The browser-specific JSON files also record checks of portfolio and perspective changes, rail toggle, currency report, allocation CSV, historical chart and comparison CSV. The dashboard ran in an isolated browser context with a local tester. No real approval or trade was submitted.

## Coverage

- Home, weekly portfolios, dynamic strategy, Growth & Resilience
- Proposal analysis, cycle benchmark, macro outlook, market intelligence
- Archived plan and scenarios, holdings, strategies and models, historical analysis, risk and evidence, operations and observations

The homepage was checked at 1920×1080, 1680×1050, 1440×900, 1366×768, 1280×800, 1024×768, 820×1180, 768×1024, 430×932, 390×844 and 360×800 in each engine. No page-level horizontal overflow was measured. Chromium also measured all 14 views at 360px in both themes. This does not measure clipping inside every control. Wide tables scroll within their regions.

Manual screenshot review covered the old and new Home, mobile navigation, historical chart, weekly portfolios, macro, proposal analysis, growth, benchmark, intelligence, strategies and archive examples. It identified low-contrast legacy gradients and a cut-off navigation item. Corrections were applied and retested. The browser screenshots sample the viewport, not every scroll position. There is no claim of pixel equivalence across engines or complete assistive technology coverage.

## Checkpoints

The initial browser pass stopped on a hidden Home tab. The tab now opens the weekly proposal section. The light theme contrast defect in the proposal date was resolved. The original temporary Python interpreter lost its package path. The final runs used the pinned repository Playwright and an isolated Mozilla application directory. The separate real-data acceptance run used a dated snapshot and encountered the expected calculation freshness restriction. That run does not count as a full acceptance pass.

## Repeatable local probe

The standalone pilot_ui_verification.py probe uses the existing localhost preview tester, the QA lock and the repository browser cache. Run one command at a time from the repository root after confirming the preview identity. A resource refusal returns 75. Generated screenshots, market readout hashes and checks go to a new private directory under var/investment-redesign/v1-checkpoint/restart. The script does not submit reviews. Its independent CSV comparison uses the service's Growth & Resilience and 60/40 US observations. It verifies every exported drawdown against the running peak over the selected window and every all-history return against the first multiple.

```sh
.venv/bin/python pilot_ui_verification.py chromium
.venv/bin/python pilot_ui_verification.py webkit
.venv/bin/python pilot_ui_verification.py firefox
```
