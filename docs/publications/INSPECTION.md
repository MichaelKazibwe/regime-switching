# Sovereign Intelligence dashboard inspection

Inspected 30 December 2026 against the local preview on `http://localhost:8501`
(branch `integration/sovereign-publications-v1`, started with the OPERATIONS.md
command and `--insecure-local`). Chromium through Playwright at 1440 × 900 and
390 × 844.

## Live result

| Check | Result |
| --- | --- |
| Sign-in and session | `/api/login`, `/api/session` 200; shell served with a matching CSP script digest |
| Data endpoints | `/api/weekly` 158 KB, `/api/macro-monitor` 569 KB, `/api/dashboard` 2.8 MB, `/api/workspace` 59 KB, `/api/reporting` 3.6 KB, `/api/uganda-fx` 41 B, `/api/observations` 9.9 KB — all 200 |
| Routes | 19 routes render their own heading and cards; no console or page error on any route |
| Layout | No horizontal overflow at 1440 px or 390 px |
| Publication Studio | Mounts on `#reports`; 25 controls, every one with an accessible name |
| Preview | 1.1 s; 25 pages; inspector reports *reconciled*; 25 thumbnails; snapshot `4567739486b26af9`; 740 KB preview payload |
| Availability disclosure | The markets page states `Market close 2026-12-29` and lists the four instruments with no verified close (ALLW, 7203.T, SHEL.L, XLV); no price is carried forward |
| Release staging | `pilot_release` stages 199 files: `runtime_sources` follows the import graph (including function-local imports) and picks up `publication_analytics`, `publication_design`, `publication_evidence`, `publication_schedule`, `publication_service`, `sovereign_publications` and `dashboard_publication`; the `pilot/*` glob covers `publication-studio.js` and `publication-math.json`; the eight font and licence files are listed explicitly. `publication_equations.py` and `publication_batch.py` stay outside the image, which is correct: both are operator CLIs run from a checkout against the running pilot |
| Regression suite | `.venv/bin/pytest -q` → 1764 passed in 214 s; ruff check and ruff format clean on the four touched test files |

## Preview fidelity

Previews are not rasters. `publication_design.finish` emits one SVG per page
(`viewBox` only, no `width`/`height`), the browser re-rasterises it at layout
size, and the pages stay sharp at 2× device pixel ratio. The 106 × 150
`naturalWidth` is only the A4 aspect ratio's intrinsic size, not a resolution
limit.

The preview preserves the PDF's measured text advances (`textLength` with
`lengthAdjust="spacingAndGlyphs"`) but substitutes browser fonts for Playfair
Display, Inter and DejaVu Sans Mono, which are embedded in the PDF only. The
pilot server serves no static assets, so the TTFs cannot reach the browser
without inlining them. The UI and OPERATIONS.md already say this
("Vector layout preview. Browser fonts may differ from the embedded PDF fonts."),
so the disclosure matches the implementation.

Recommendation: add `width`/`height` to the preview `<svg>` root so any future
canvas, export or print-of-thumbnail path is not silently 106 × 150. One line,
no visual change today.

## Defects fixed during the inspection

1. **Test isolation.** `pytest test_sovereign_publications.py test_publication_extensions.py`
   returned 20 passed and 4 errors (`fixture 'data' not found`): the extension file
   declared `pytest_plugins = ["test_sovereign_publications"]`, which pytest 9
   rejects once the module is already imported as a test module. Alphabetical
   collection in the full run hid it. The `data` fixture moved verbatim into a new
   root `conftest.py` and the `pytest_plugins` line was removed. Both file orders
   now give 24 passed; the extension file alone gives 5 passed.
2. **No parse check for the inline shell script.** `sovereign_shell()` concatenates
   `sovereign-data.js`, `sovereign-services.js`, `publication-studio.js`,
   `sovereign.js` and the currency IIFE into one `<script>`; one stray token blanks
   the whole authenticated UI and no test parsed it. `test_sovereign_shell_script_parses`
   now runs `node --check` over that assembled script, falling back to Playwright's
   bundled node the way `test_sovereign_adapters` already does. `node` is not
   installed on this machine, so this is the only local syntax gate.

## Open recommendations

| Priority | Item |
| --- | --- |
| Blocking | The feature is still untracked. `paper_release.manifest` refuses a dirty tree, so no release candidate can be cut until the seven publication modules, two test files, `pilot/publication-studio.js`, `pilot/publication-math.json`, the docs and the `design_reference/publications` fonts are committed |
| High | The browser evidence in VALIDATION.md (preview, validation, zoom, fit, thumbnails, template, issue, download, regeneration, CSV, technical preview) comes from throwaway scripts under the gitignored `var/` tree. Move the studio smoke script into the repository as an opt-in test that skips when Playwright or the preview is unavailable, so the Studio contract can be re-checked |
| Medium | VALIDATION.md still records 1,758 tests and a 23-test targeted suite; the current numbers are 1,764 and 24. Refresh the counts and the commands |
| Low | Remove the stray downloads in the repository root (`Investment_Committee_Portfolio_and_Strategy_Review (1).pdf`, `weekly-portfolio-research (1).pdf`) and `docs/release_v1/V1_REQUIREMENTS 2.csv` before committing |
| Low | If `node --check pilot/*.js` is ever wired into CI, exclude `pilot/bootstrap.js`: it is an intentional unterminated prelude (`(async()=>{try{`) closed by the concatenated page body |
