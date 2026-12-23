# Local operation

For the existing installed pilot, start Colima with `colima start regime-pilot --activate=false` and run `sh deploy/pilot/local-vm.sh start` from the repository. Check `curl --fail http://127.0.0.1:8782/healthz` before signing in. The installed image can differ from working-tree QA.

At each refresh verify the completed market session, weekly revision, missing sources and stale warnings before reviewing results. Preserve prior evidence when a refresh fails. Before upgrades test the independent paper backup and recovery fixtures with `.venv/bin/python -m pytest -q test_paper_backup.py`. Preserve the separate private pilot state and verify its restore in isolation. Follow LOCAL_VM_PILOT.md for the existing VM lifecycle.

## 8 GB Mac recovery checks

Run one command at a time from the repository root. Start with
`.venv/bin/python local_v1_check.py` to sample memory and load.
Use `.venv/bin/python local_v1_check.py pytest test_managed_accounts.py test_managed_positions.py`
for a focused run. Omit the test filenames for a full serial run.
For the local disposable browser service use
`PLAYWRIGHT_BROWSERS_PATH="$PWD/var/v1-qa-webkit" .venv/bin/python local_v1_check.py webkit`.
The engine must already be installed with the same cache setting.

The runner serializes its own invocations with a file lock, disables pytest
xdist, and requests one thread from each listed numerical runtime. Other
programs are outside the lock. Check for independent work before starting.
Exit 75 means contention or a resource stop. At startup and every five
seconds the runner checks for one-minute load below 8 and macOS memory
free percentage of at least 25. These conservative local thresholds are
operating choices. A stopped run is incomplete. Inspect the timestamped
log in var/investment-redesign/v1-checkpoint/restart before retrying.
Never run training, backtesting or another browser alongside these checks.

## Python 3.12 qualification

Use a private temporary directory outside Documents for package caches and
the isolated environment. The installed QA interpreter is scoped to the Mac.
The Linux image requires separate verification. With the local uv tool and
the project-local 3.12.16 interpreter available, run the following serially.

```sh
export UV_PYTHON_INSTALL_DIR="$PWD/var/v1-qa-tools/python"
export UV_CONCURRENT_DOWNLOADS=1 UV_CONCURRENT_BUILDS=1 UV_CONCURRENT_INSTALLS=1
export RAYON_NUM_THREADS=1 MAKEFLAGS=-j1 CMAKE_BUILD_PARALLEL_LEVEL=1
QA=$(mktemp -d /private/tmp/regime312.XXXXXXXX)
export UV_CACHE_DIR="$QA/cache"
var/v1-qa-tools/bin/uv venv --python 3.12.16 "$QA/env"
var/v1-qa-tools/bin/uv pip install --python "$QA/env/bin/python" --require-hashes -r requirements-dev.hashed.lock -r requirements-ops.hashed.lock -r requirements-browser.hashed.lock
var/v1-qa-tools/bin/uv pip check --python "$QA/env/bin/python"
"$QA/env/bin/python" local_v1_check.py pytest
```

Run the same launcher with one of `chromium`, `webkit`, or `firefox`
in place of `pytest` when the Mac has cooled down. Leave room for the
browser startup spike. The project cache defaults to var/v1-qa-webkit.
Record only the completed acceptance.json from each output directory.
Use release_v1_evidence.reconcile_browser_runs with those three paths to
compare the tested funding version, downloaded benchmark, source digests,
role checks and all fourteen views. A partial set remains incomplete.
Keep alternate diagnostic browser runs separate from pinned release evidence.

### Pinned Firefox on macOS 27

The test driver passes an isolated temporary MOZ_APP_DATA directory only
to Firefox. It is removed at the end of the run. No permission to access
personal browser data is necessary. All three test contexts request en-US
so that assertions containing comma-grouped USD amounts have an explicit
locale. This does not alter dashboard locale selection. Check each browser
receipt against the source before comparing. Local results do not prove
that a particular application image ran. The Linux QA image must include
all three engines and separately verify each downloaded benchmark.

## Isolated Linux diagnostics

Use a dedicated Colima profile named regime-v1-qa with one CPU, two GiB
of memory, no host mounts and no automatic context switching. Keep the
installed pilot profile stopped during this check. Stage only the validated
source tree under the restart evidence directory. Never include a private
account, real market snapshot or credentials in the build context.

Run local_v1_check.py with linux-build and the staged image directory.
Use linux-runner with the same argument to create the browser image from
the application and the hash-locked browser requirements. Set
REGIME_QA_FIXTURE to a fresh absolute temporary directory. Run linux-fixture
and then linux-check with the staged image directory. Only resume a
fixture if its training report is complete, source-matched and covers the
required week. Never change a date to force a stale fixture through a gate.

The diagnostic uses two concurrent readers. The CI default is four.
These are different measurements. Record the cold requests and warm p95
along with the image ID. WebKit, Firefox and Chromium run sequentially.
The read-only QA container uses disposable HOME, XDG config and XDG cache
paths in its tmpfs. The loopback server and PILOT_PUBLIC_ORIGIN use port
8780 to exercise the image health check. Inspect the health, native-runtime,
performance and browser evidence together. Stop the dedicated QA VM after
testing. A source candidate from a dirty working tree cannot be promoted.

### Replay financial exports without starting the VM

Run from the repository root with the archived synthetic check directory.
This reads the saved files only. Require the candidate digest recorded in
the progress file and the original receipt hash in the journey evidence.

```sh
.venv/bin/python - <<'PY'
import csv, hashlib, json, runpy
from pathlib import Path
with open("docs/release_v1/V1_JOURNEY_EVIDENCE.csv") as f:
    first = next(csv.DictReader(f))
path = Path(first["receipt"])
raw = path.read_bytes()
if hashlib.sha256(raw).hexdigest() != first["receipt_sha256"]:
    raise ValueError("Archived acceptance receipt changed")
receipt = json.loads(raw)
image = "sha256:82ede712adb36abeb1321328e6b6c0651737769eaf2d612a85695684b1f8d942"
checks = runpy.run_path("deploy/pilot/image-acceptance.py")
checks["verify_image_downloads"](receipt, image, path.parent)
print(checks["reconcile_exports"](path.parent, receipt))
PY
```

Future exact-image runs write financial-exports.json alongside acceptance.json.
Use new evidence directories for new builds. Keep the archived fixture immutable.

### Local full workflow verification

Use a sealed synthetic build_ci_fixture.py output directory as REGIME_QA_FIXTURE.
Run each engine separately with the pinned QA environment. Wait for the load
to settle between runs. Exit code 75 means stop and inspect resource pressure
or the QA lock. Never count an incomplete output directory.

```sh
"$QA/env/bin/python" local_v1_check.py firefox --full-fixture
"$QA/env/bin/python" local_v1_check.py webkit --full-fixture
"$QA/env/bin/python" local_v1_check.py chromium --full-fixture
```

Pass the three acceptance.json paths to release_v1_evidence.verify_full_workflow.
This checks current source hashes, matching receipts, exports, new sessions and
file boundaries. PDF boundaries do not verify page contents. Use V1_JOURNEY_LOCAL.csv
for the newer local run. V1_JOURNEY_EVIDENCE.csv retains the older Linux evidence.
The first Firefox navigation wait returned NS_ERROR_UNEXPECTED. The revised test
waits for the weekly view, uses the real refresh interval and verifies a completed reload, replacement
of a DOM marker, authentication and weekly data. Each hosted engine receives
a separate 60-second peer budget after the load probe. Security evidence is
collected whenever the image builds, even if a later functional gate fails.
One WebKit run stopped for resource pressure and was discarded from acceptance.
No release build or production route is qualified by these checks.
