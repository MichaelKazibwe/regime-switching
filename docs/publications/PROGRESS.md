# Sovereign Publications • implementation record

Branch integration/sovereign-publications-v1 from 0bc55415e2ab7d758318ebb97b155f9f337db9b5. Initial status had two untracked private PDFs and docs/release_v1/V1_REQUIREMENTS 2.csv. None are migration inputs.

1. Verified the Downloads ZIP CRC and eight SHA-256 entries. Extracted 14 exclusive files into design_reference/publications/sovereign_hybrid_v1. Font licences accompany the resources. The generator writes a fixture, so only run it in a copy.
2. Baseline 1,738 tests passed in 155.30 s. var/pub/baseline.xml and var/pub/before.json contain local evidence. Captured hashes and text of 22 reports (194 pages) from two daily and two weekly snapshots. var/pub/*.audit records generator calls with line references. No AGENTS.md found. See PRESERVATION.csv.
3. Isolated reference environment installed with exact pinned versions. See render results below.


## Integration choices

Use existing verified weekly, daily training and macro evidence through the authenticated pilot. Keep sealed legacy writers intact. Mutating the weekly writer invalidates the historical source manifest. Use an additional versioned rendering path for new editions. Separate historical reference replay from live approval. Do not mix the zero-cash sensitivity with the dated Treasury replay. Store publications per authenticated principal outside Git. Keep automatic publication schedules and recipients unchanged. Avoid adding a second forecasting or accounting implementation.

3. Reference rebuilt in var/pub/reference with numpy 2.3.5, matplotlib 3.10.8 and reportlab 4.4.10. All 13 full-page unmasked 96 DPI Poppler comparisons returned zero different pixels (var/pub/gold.png). Only monthly returns differed in the recomputed JSON, by a maximum of 2.43e-17. This result applies only to the reference rebuild.

4–5. Shared vector primitives, original covers, chapter layouts, tables and technical pages implemented in publication_design.py. All representative pages were rendered.
6–8. Sealed data adapter, validation, registry, editions and appearances in sovereign_publications.py. All 126 combinations rendered using the original server snapshot.
9. Authenticated Intelligence Publications workspace in pilot/publication-studio.js and pilot_server.py. Browser checks passed. Fixed fields and browser font limitations are documented.
10–12. Core financial exhibits, vector math, source-based narrative, pagination, links, methodology and evidence implemented. Chart breadth remains partial as described in VALIDATION.md.
13. Versioned private archives, verification and batch integration implemented. Existing automation retained. No external delivery.
14–15. Targeted, full, browser, mathematical, archive and artifact checks completed locally. See VALIDATION.md for the precise limits.
16. Six publication families in three appearances are in var/pub/Sovereign-Editions.zip. These are private examples.
17. OPERATIONS.md records launch, commands, safety, and rollback. VALIDATION.md records remaining work. No deployment or external release approval.
