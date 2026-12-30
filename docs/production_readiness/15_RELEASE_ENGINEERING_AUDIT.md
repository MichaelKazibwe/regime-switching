# 15 — Release Engineering and Version Control Audit

Evidence: `pilot_release.py`, `paper_release.py`, `managed_release.py`, `product_build.py`,
`signing.py`, `verify_image_scan.py`, `Dockerfile.pilot`, `compose.pilot.yaml`,
`git log/branch/status`, GitHub REST API, `docs/release_v1/V1_PROGRESS.json`.

---

## 1. The four release paths

| Path | Staging command | Manifest | Verifier |
|---|---|---|---|
| Pilot | `python pilot_release.py --source-only --destination <dir>` | `pilot-release.json` | `pilot_release.verify_context()` |
| Managed paper | `python managed_release.py stage --destination <dir>` | `Dockerfile.managed-paper` + manifest | `managed_release` stage + `paper_release.verify()` |
| Paper runtime | `paper_release.py` | release manifest | `paper_release.verify()` |
| Recommendation product | `python product_build.py --destination <dir>` | `release-manifest.json` | `paper_release.verify()` inside the image (CI) — proven by `recommendation-ci.yml:42` |

Every one of these is **staged, then built, then verified inside the built image** — the shipped
artefact proves its own identity.

## 2. Controls verified in `pilot_release.py`

| Control | Source | Effect |
|---|---|---|
| Contained artefact paths | `contained(root, name)` `:18-25` | refuses absolute paths, `..`, empty paths, and **any symlink** in the path chain |
| Snapshot schema + trading lock | `verify_snapshot()` `:28-36` — requires `schema_version == 1` **and** `execution_enabled is False`, then re-hashes every listed file | a snapshot that claims execution is enabled **cannot be materialised** |
| Source identity | `verify_context()` `:75-85` — `release_id == fingerprint({schema_version, source_commit, clean_commit, files})` and `broker_submission_enabled is False` | the release id is a hash of the manifest identity, not a label |
| Byte-preserving relocation | `materialize_snapshot()` `:39-72` — copies the dashboard view, rewrites **only** the main-PDF path, writes a `derivation.json` receipt binding original seal, derived seal and snapshot-manifest hash; records `transformation` in prose and `release_approved=False` | the only mutation permitted at deploy time is a path; content is hash-bound |
| Idempotent derivation | `:47-52` — a re-existing destination is re-verified, not overwritten | repeated deploys cannot fork state |
| Private file modes | `private_copy()` `:88-94` — refuses symlinks/non-files, `0o600`, dirs `0o700` | no world-readable release data |
| Atomic manifest writes | `atomic_json` (strategy_receipts) | no partial manifests |

Additionally, `pilot_server.py:1164-1170` makes these **mandatory at runtime**: a deployed pilot
verifies the snapshot manifest and the source context on start-up and raises rather than serving
if either fails.

## 3. Version-control state and its consequences

Measured (see 13 §2): remote is a **public** GitHub repository with **no licence**; `main` is at
`0bc55415`; the current branch `integration/sovereign-publications-v1` is **local only**; working
tree has 10 modified and 18 untracked files.

| Finding | Severity | Consequence |
|---|---|---|
| VCS-01 public repo, no licence | **P0** | No grant of rights; prior public disclosure; internal release docs world-readable |
| VCS-02 work not on remote | P1 | Machine loss destroys the Publication Studio |
| Pub-02 Studio uncommitted | P1 | No reproducible build from `HEAD` contains it |
| A-04 `conftest.py` untracked | P1 | Clean-clone test run differs from the audited one |
| VCS-03 stray PDFs / git garbage | P2 | Risk of sweeping junk into a release commit |
| Single author identity ×3 | P3 | Attribution ambiguity in signed history |

**REL-01 (P1) — no release versioning scheme.** Ten tags exist, all `phase-*` or `execution-v1`
— development phase markers rather than semantic versions of the pilot. There is no
`v1.0.0`, no changelog, and no mapping from a tag to a released image digest. Given that release
identity is hash-based this is not dangerous, but a human cannot answer "which release is
running?" without reading `pilot-release.json` inside the image.

**REL-02 (P2) — `pilot_release.py` is modified but uncommitted.** The diff (per 01) is small, but
the deploy-time gate a reader reviews is therefore not the gate that runs.

## 4. Reproducibility assessment

| Property | Achieved |
|---|---|
| Deterministic dependency set | **Yes** — hashed lockfiles (`--require-hashes`) for browser/dev/ops/paper |
| Pinned base images | **Yes** — by digest |
| Source-identity manifest | **Yes** — `release_id` = fingerprint of file hashes + commits |
| In-image verification | **Yes** — CI runs `verify_context` inside the built image |
| Artefact integrity at rest | **Yes** — snapshot manifest re-hashed at every start |
| Bit-for-bit reproducible build | **No** — `docker build` is not reproducible (layer timestamps), nor claimed to be; identity is established by manifest hashing instead, which is the correct trade |
| Clean-clone reproducibility | **Not today** — the Publication Studio (Pub-02) and `conftest.py` (A-04) are not in git |

## 5. Verdict

Release engineering is **the platform's most disciplined process** after testing: staged source,
hash-bound identity, refusal of symlinks and absolute paths, a hard `execution_enabled is False`
assertion in the snapshot gate, in-image verification, digest-pinned images, hashed locks, and
signed artefacts. Two things prevent a reproducible release right now, and neither is in the
design: **the studio is uncommitted (Pub-02/A-04)** and **the repository is public with no licence
(VCS-01)**. Closing those two makes a release reproducible for the first time.
