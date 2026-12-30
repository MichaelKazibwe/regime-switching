# Wolfi candidate — Gate S evidence, 30 December 2026

Everything in this directory came out of one script run against one locally built image. The
numbers below are read out of the files beside them, not typed by hand.

| Fact | Value |
|---|---|
| Image under test | `regime-pilot:wolfi-cand2` |
| Image ID | `sha256:2155b52f9a0bfb5902dda79341bf37d82c1b5d66b8ee083cbb6c0941424841ca` |
| Identity the gate was bound to | `regime-pilot@sha256:2155b52f9a0bfb5902dda79341bf37d82c1b5d66b8ee083cbb6c0941424841ca` |
| Created | `2026-12-30T22:30:21.803672131+01:00` |
| Platform | `linux/arm64` |
| Size | 169.9 MB |
| Runtime user | `10001:10001` |
| OS reported by Trivy | `wolfi` `20230201` |
| Python / SQLite / OpenSSL | `3.12.16` / `3.54.1` / `OpenSSL 3.5.9 29 Sep 2026` |
| C library and companions | from Wolfi base `2784fca8e78c…`; 14 libraries in `os-libraries-from-base.json` |
| Gate verdict | `PASSED_IMAGE_VULNERABILITY_GATE`, `unresolved_count: 0`, `production_approval: true` |
| Scan sha256 | `1e5c5c82581142b3c59c2ef4fbfd6b6b71f6711b3d833c25faa792cf647a4caa` |
| SBOM sha256 | `c28901a1cc4c97a9b110a188304049d50f48bfd9d381e4e29598f743caf03323` |
| SBOM components | 80 |
| Targets scanned | wolfi 32 packages, python-pkg 47 packages |
| Findings of any severity | 1 |

## Files

| File | What it is |
|---|---|
| `trivy-scan.json` | `trivy image --format json` of the image above; the gate's only vulnerability input |
| `sbom.cdx.json` | `trivy image --format cyclonedx` of the same image; hashed by the gate |
| `image-scan-verdict.json` | The output of `verify_image_scan.py`, written by the gate itself |
| `image-probe.json` | What the image actually contains, read by running Python inside it: paths that should be gone, the OS-library manifest, `/usr/local/lib`, `/etc/os-release`, in-image SPDX records, an import probe |

## Reproduce

```sh
trivy image --format json      --output trivy-scan.json regime-pilot:wolfi-cand2
trivy image --format cyclonedx --output sbom.cdx.json  regime-pilot:wolfi-cand2
.venv/bin/python verify_image_scan.py --scan trivy-scan.json --sbom sbom.cdx.json \
  --image regime-pilot@sha256:2155b52f9a0bfb5902dda79341bf37d82c1b5d66b8ee083cbb6c0941424841ca --output image-scan-verdict.json   # expect exit 0
```

## Findings, as scanned

- `CVE-2026-137940` MEDIUM — `pillow` 13.0.0 (fixed: none), target `Python`

The gate blocks on HIGH or CRITICAL only; a MEDIUM is reported here and not waived. The scanner
rejects a scan older than 86,400 seconds or one whose `ArtifactName`/`ImageID`/`RepoDigests` do not
match the identity passed on the command line, so these files prove the state of this candidate on
this date and nothing more. The digest that ships must be pushed, re-scanned and re-gated.

## What the probe confirmed

- Paths that should be gone and are still present: none
- In-image SPDX records: 32 under `/var/lib/db/sbom`
- `/usr/share` retains: doc, licenses, locale, zoneinfo
- `/usr/local/lib`: cmake, engines-3, libcrypto.a, libcrypto.so, libcrypto.so.3, libpython3.12.so, libpython3.12.so.1.0, libpython3.so, libsqlite3.a, libsqlite3.so, libsqlite3.so.0, libsqlite3.so.3.54.1, libssl.a, libssl.so, libssl.so.3, ossl-modules, pkgconfig, python3.12
- Import probe: pilot_server, pilot_daily, pilot_release, pilot_readiness, observation_watchdog, strategy_integrity; numpy 2.4.4, pandas 3.0.2, scipy 1.17.1
- No shell, no package manager, no `dpkg` database; uid 10001; `Europe/London` resolves
