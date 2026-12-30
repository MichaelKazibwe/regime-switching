# Sovereign Publications 1.0

## Local use

Run from the checkout with the existing pilot environment and its verified daily and weekly roots. If localhost port 8501 already serves this checkout, use that instance. Do not start a second pilot against the same state.

```zsh
export PILOT_DAILY_ROOT="$PWD/var/development-preview/daily-current" PILOT_WEEKLY_ROOT="$PWD/var/development-preview/weekly-current" PILOT_TELEMETRY_ROOT="$PWD/var/pilot-telemetry"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1; 
snap="$(.venv/bin/python -c 'from pilot_daily import revision_directory; import os; print(revision_directory(os.environ["PILOT_DAILY_ROOT"])[1])')" || exit 1
exec .venv/bin/python pilot_server.py --snapshot "$snap/launch.json" --benchmark "$snap/benchmark.json" --state "$PWD/var/development-preview/state" --origin http://localhost:8501 --port 8501 --bind 127.0.0.1 --insecure-local --live-ui
```

Open [Intelligence Publications](http://localhost:8501/#reports), sign in and choose Publication Studio. Select type and edition first. Executive selects required sections, Professional adds optional exhibits, and Technical adds available methods and source notes. Reordering controls move included sections. Performance history follows its strategy table. The briefing, contents, disclosures and evidence passport stay in the document. The inspector reports the actual page count after rendering. Use the thumbnails and zoom to review layout. The vector preview shares the PDF drawing operations but browser font substitution is possible. Use the original PDF to check print layout.

Validate and preview, then generate. The tester role may archive and save templates. Viewer previews use the same common research evidence and do not write to the archive. Open archive to download an issued copy, verify a regeneration, search records, compare two editions or export the summary CSV. A saved template refreshes data when reused. Regeneration instead uses its recorded snapshot and must match the original SHA-256. A changed renderer may prevent regeneration. The recorded PDF remains downloadable if its checksum passes.

## Manual batches

Use an existing local editor account. The batch command prompts interactively, signs out and leaves archives under that editor. The authenticated loopback API reads existing scheduled pipeline publications. No scheduler, remote target, secrets file or recipient is created. This does not switch existing scheduled PDFs to a new format.

```zsh
for appearance in 'Signature Hybrid' 'Immersive Digital' 'Professional Print'; do
  .venv/bin/python publication_batch.py weekly portfolio risk --appearance "$appearance" || break
  .venv/bin/python publication_batch.py wealth --edition Executive --appearance "$appearance" || break
  .venv/bin/python publication_batch.py validation quant --edition Technical --appearance "$appearance" || break
done
```

The versioned exports go to var/private-publications. Regenerating on another day may use different inputs. Compare the source IDs and warnings. For identical historical bytes use the Studio archive. Do not submit a personal portfolio, network URL, path, HTML, external dataset or benchmark through the API. Only the server selects financial data. Existing report links, classic dashboard and legacy artifact contracts remain intact.

## Verification

```zsh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
.venv/bin/python -m pytest -q test_sovereign_publications.py test_sovereign.py test_pilot.py::test_publication_session_and_writer_boundary
.venv/bin/python -m pytest -q
.venv/bin/ruff check publication*.py sovereign_publications.py test_sovereign_publications.py
```

Run jobs sequentially. Keep the local archive private. Stop heavy work under elevated memory pressure. Rebuild equation outlines only with the isolated reference dependencies, using publication_equations.py from the repository root. Do not run the reference generator in its source folder. It writes its synthetic fixture.

```zsh
gold=design_reference/publications/sovereign_hybrid_v1
( cd "$gold" && shasum -a 256 -c SHA256SUMS.txt ) || exit 1
scratch=$(mktemp -d)
cp -R "$gold" "$scratch/reference"
chmod u+w "$scratch/reference/synthetic_fixture.json"
python3 -m venv "$scratch/env"
"$scratch/env/bin/python" -m pip install -r "$gold/requirements.txt"
"$scratch/env/bin/python" "$scratch/reference/generate_publication.py" "$scratch/rebuilt.pdf"
pdftoppm -r 96 -png "$gold/REGIME_Sovereign_Hybrid_Publication.pdf" "$scratch/reference-page"
pdftoppm -r 96 -png "$scratch/rebuilt.pdf" "$scratch/rebuilt-page"
```

## Privacy and rollback

The service accepts session-bound JSON POSTs with existing CSRF checks. A per-process nonblocking lock bounds rendering. Inputs are limited by the pilot body limit, template allowlists, 120 body pages, 500 positions and measured text bounds. There are at most 100 records per account, with a 16 MB limit per stored PDF and snapshot. Content hashes detect accidental changes. They are not independent signatures. Each user directory is private to the pilot OS account. Apply normal encrypted state backup, retention, disk capacity and access controls before distribution. Archives retain research data and are excluded from Git. Failed jobs log a pseudonymous actor and status using the application logger. Off-host log retention is an operator responsibility.

Rollback by stopping only this local preview, preserving pilot state and using a separate clean checkout of 0bc55415e2ab7d758318ebb97b155f9f337db9b5 with the original pilot environment, absolute data and state paths. Use the previous reviewed image for any separately managed installation. No changes were made to historical PDFs, database schemas, approval policy, trading, scheduled recipients or live investment engines. Do not reset the working tree or remove publication records. Older builds will not display the new archive. Re-enable this version to access it.
