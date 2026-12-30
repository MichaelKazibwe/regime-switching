# Making the Sovereign dashboard live

Recommendations for Michael Kazibwe, 30 December 2026. Prepared from the running local
preview on `http://localhost:8501` (branch `integration/sovereign-publications-v1`,
`pilot_server.py --live-ui --insecure-local`, process 68479, which has since exited), its
pipeline and launch-agent logs, and the release records in `docs/release_v1`.

Since that window the runtime base has moved from Debian 13 to Chainguard Wolfi and a locally
built candidate passes the image vulnerability gate (`docs/release_v1/wolfi_candidate/`). The
release-gate row below records the position during the evidence window, when the gate still failed.

| Field | Value |
| --- | --- |
| Subject | Sovereign Intelligence dashboard — live operation |
| Evidence window | 30 December 2026, 15:20–16:30 UTC (the host clock is CET, UTC+1; times in this note are UTC unless marked) |
| Data served | Daily snapshot session 2026-12-29; weekly research session 2026-12-24 |
| Readiness | `ready: true`, `stale: false`, `production_approval: false`, `execution_enabled: false` |
| Requested decision | Hold the word "live" until the conditions in section 7 are met |

## 1. Central recommendation

Treat the dashboard as a verified preview and repair the publication chain before adding
anything to the interface. As observed between 15:20 and 16:30Z the viewer is sound: it serves
a verified snapshot whose market session matches the expected completed session, it discloses
`Market close 2026-12-29` and names the four instruments with no verified close, and it reports
its own pipeline outcome through `/readyz` and `/api/dashboard-status`. What fails is behind it.
The daily publication stage has not delivered a new session since 21 December; the Colima
profile it publishes into is stopped; the collection stage defers itself on a busy machine;
and five of the seven `com.regime.*` launch agents are not running at all. Until those are
repaired, "live" describes one manually launched process rather than a service.

The recommendations that follow are engineering and governance recommendations. They do not
change the research stance: the weekly research of 24 December still carries status
`REVIEW_REQUIRED`, `promotion_enabled: false`, and 46.4%–53.2% USD cash across its four
candidates. The investment committee finding of 15 December — mandates and objective
functions first, more complexity later — is unaffected by how fresh the dashboard is.

## 2. What "live" is taken to mean

| Level | Meaning | Entry condition | Today |
| --- | --- | --- | --- |
| L0 | Record: issued PDFs and archive entries | — | met |
| L1 | Verified preview: a signed-in viewer over loopback serving a verified snapshot whose session equals the expected completed session | `/readyz` `ready: true`, `stale: false`, `market_session` equals `expected_market_session` | **met** 15:20–16:30Z |
| L2 | Supervised live view: the `OPERATIONS.md` launch under supervision, following `latest.json`, with each completed session published without operator action | R1, R3, R4 met, then three consecutive sessions | not met |
| L3 | Production: HTTPS origin, passing security gate, verified release runtime, `production_approval: true` | the whole of `docs/release_v1/V1_RELEASE_CHECKLIST.md` | not authorised |

The dashboard was at L1 for the evidence window, and nothing above L1 is claimed. Because the
scratch viewer has since exited (sections 3 and 8), even L1 is not observable at the moment of
writing; it is restored by performing R3. Nothing in this note proposes L3, and no level
changes `execution_enabled`, which is `false` on every surface that reports it.

## 3. Verified state on 30 December 2026

| Check | Evidence | Verdict |
| --- | --- | --- |
| Readiness | `/readyz` 200: `readiness.ready: true`; `research_snapshot`, `cycle_benchmark`, `macro_alpha` and `weekly_portfolios` all `READY`; `production_approval: false`; `execution_enabled: false` | Pass |
| Session currency | `market_session 2026-12-29` equals `expected_market_session` on `/readyz` and `/api/dashboard-status`; `stale: false`, `error: null`; `/healthz` `{"status": "alive", "execution_enabled": false}` | Pass |
| Weekly research | `/api/weekly` 200: `research_id 64316bdc0e59778ade5684aa325c0cd9bd739c6445265d14ab7483e86b9269cf`, session `2026-12-24` (equal to `weekly_session(now)`), `stale: false`, `retained: false`; status `REVIEW_REQUIRED`; four candidates with 46.4%–53.2% USD cash (aggregate 49.3%), generated `2026-12-29T23:53:34Z` | Pass, research only |
| Macro monitor and observations | `/api/macro-monitor` 200, `stale: false`; `/api/observations` 200, cohorts through 2026-12-29 | Pass |
| Interface revision | `/api/ui-revision` 200: app `6a90062db31423786c12de75f1a77581de95b7dfcabb47e3174992b3bbc10633`, sovereign shell `844375aafbc66c6086c9e590ed0e34c6fb4a0d4c90ab1e72ebd2d758dd8c6a11` | Pass |
| Uganda FX and look-through | `/api/uganda-fx` 200 → `{"status": "UNCONFIGURED", "quote": null}` (`PILOT_UGANDA_FX_RATES` unset); weekly `holdings_diagnostics.status` is `UNAVAILABLE_OR_UNVERIFIED` (`PILOT_LOOKTHROUGH_ROOT` unset) | Disclosed gap |
| Pipeline | `var/pilot-pipeline/heartbeat.json` alternates between two outcomes because the resource gate decides which stage a tick reaches. The latest tick, `15:57:35Z`–`15:57:55Z`, stopped at `collection` with `status: WAITING` and `WAITING_FOR_RESOURCES` (20.3 s). The last tick that cleared the gate, `15:40:55Z`–`15:41:09Z`, reached `daily` and reported `status: FAILED`, `error_type: CalledProcessError`, with `collection` `CURRENT_SESSION_ALREADY_VALIDATED`, `bootstrap` `AVAILABLE`, `benchmark` `ALREADY_COMPLETED`, `alpha_training` `ALREADY_TRAINED` | Fail (B1, B2) |
| Pipeline history | 114 runs parsed from `pipeline.stdout.log`, 7–30 December. 74 daily `PUBLISHED`; the last was `2026-12-22T12:37:40Z` for session `2026-12-21` (`revision 04de86ec1b6656b36806cd70f10bec9e623e5953be32a94552205a2f1e8a1df8`). Runs after that report `daily: WAITING_FOR_COMPATIBLE_DAILY_IMAGE`. Today's 37 logged runs are all `status: WAITING`: 19 reached `daily` and recorded `WAITING_FOR_COMPATIBLE_DAILY_IMAGE`, 18 stopped at `collection` with `WAITING_FOR_RESOURCES` (the most recent, `15:57:35Z`). The `15:40:55Z` tick does not appear in the stdout log because it raised: its traceback is in `pipeline.stderr.log` (`pilot_daily.py:75` → `research_publisher.installed_image`) and its state is the `FAILED` heartbeat above | Fail (B1, B2) |
| Publication target | `colima list`: `regime-pilot` **Stopped**, `regime-v1-qa` **Stopped**. `docker --context colima-regime-pilot inspect regime-pilot-local-pilot-1` exits 1 with `cannot connect to the docker API at unix:///Users/michaelkazibwe/.colima/regime-pilot/docker.sock; … no such file or directory` | Fail (B1) |
| Preview mirror | `var/development-preview/daily-current/latest.json` → revision `882d7dab12ded6b931e4687c27b7746cfbda2899cff61f4c6282d954e2affa93` (session 2026-12-29); `pilot_daily.py:225-228` calls `mirror_preview` before the Docker delivery, so the mirror advances even when publication fails | Pass with caveat |
| Running instance | Process 68479 was started from a scratch script with `--snapshot var/development-preview/daily-current/a811a3df612c1091b48c4ffab649c78b11b48a9cf205ea546306b7c6a4ee385b/launch.json` and environment `PILOT_WEEKLY_ROOT` only. It therefore served a superseded revision of the current session and could not follow `latest.json`. It has since exited: `ps -p 68479` returns nothing and no process is listening on port 8501 | Fail (B3) |
| Launch agents | `launchctl list`: `observation-watchdog` 0, `pilot-daily-refresh` 1, and `live-observations`, `p1-research`, `daily-alpha-training`, `live-p1-monitor`, `weekly-portfolios` all 78. `launchctl print gui/501/com.regime.live-observations` reports `last exit code = 78: EX_CONFIG`, `job state = spawn failed`, `program = /Library/Frameworks/Python.framework/Versions/3.14/bin/python3`. `var/local-observation-scheduler/launchd.stdout.log` is 0 bytes dated 2 November; `var/live-upgrade-p1/launchd.stdout.log` was last written 27 November | Fail (B4) |
| Release gate | `V1_PROGRESS.json`: `section_count 33`, `verified_sections 0`; security gate failed (CVE-2026-146838, libc6 2.41-12+deb13u6); firefox `BLOCKED_PROFILE_CREATION`; `release_runtime UNVERIFIED`; working tree at `0bc5541` carries 10 modified and 18 untracked paths, so `paper_release.manifest` refuses to cut a candidate | Not authorised (B5) |
| Image provenance | `var/deployment/20261114/local.env` sets `PILOT_LOCAL_IMAGE=sha256:c85d1d7d23016f2e3530dde2d126482f4f9d9b033e23f82a8fdca0c5667f432e` and was last written `2026-12-22T00:20:20Z`. The recorded `image-identity.json`, build logs and vulnerability scans in the same directory describe `sha256:d5aaf77590ab3dae8bab65ef03cb19674ba95ff817596051baf289b4bbb42a27`, built 14 November. The image in use has no build record, identity record or scan in that directory | Gap (B1, B5) |

Three further observations are recorded for completeness. `var/pilot-daily/snapshots` holds two
snapshots for session 2026-12-29 (`7fefbf73…` at `23:35Z` and `abe92ff1…` at `00:25Z`), because the
snapshot key includes the macro alpha forecast and the forecast-coverage fingerprint; the
mirror pointer follows `latest.json`, so this is normal churn rather than a defect. The
pipeline heartbeat records `retained_revision: 882d7dab…`, which is the last verified daily
revision and is the one the mirror still serves. And the schedule is not continuous: the median
gap between today's ticks is 15.7 minutes, but there is a 333-minute hole from `05:53:08Z` to
`11:25:41Z`, where that cadence would have placed about 21 ticks, with no run recorded in that
time.

## 4. What still prevents a live claim

| Ref | Finding | Why it blocks | Priority |
| --- | --- | --- | --- |
| B1 | The daily publication channel is dead, in two stages. **From 22 December**, the container rejected the snapshot with `Artifact validation source mismatch`, exit 78, which `deliver_daily` maps to `DailyImageMismatch` and records as `WAITING_FOR_COMPATIBLE_DAILY_IMAGE`: the installed image (`regime-pilot-local-pilot-1`, image `sha256:c85d1d7d…`) was built from sources older than the tree. **At `15:10:42Z` today** the Colima profile went down: `~/.colima/regime-pilot` was last written then, `colima list` shows `regime-pilot` Stopped, and the profile's `docker.sock` no longer exists. The last Docker-backed stage in the log is the weekly publication that finished `12:51:17Z`, and the `15:02:23Z` collection tick is the last one before the switch. Since then `research_publisher.installed_image()` raises `CalledProcessError` before the container is even reached, so every tick that clears the resource gate reports `FAILED` at `daily` | No session has been published to the VM volume since 21 December. The preview stays current only because `mirror_preview` runs first; the release channel does not | Blocking |
| B2 | The collection stage defers itself: `local_v1_check.safe()` requires load below 8 and free memory at or above 25%, and `os.getloadavg()` on macOS counts runnable threads, including the browser audits. Sampled at `15:20Z`: load 8.51, free 28%. 18 runs had stopped there by `15:02:23Z` and later ticks keep doing so, including the `15:57:35Z` run; each deferral costs a 15-minute tick | A deferral that lands in the hours after the US close delays that session's validation and therefore its snapshot | Blocking |
| B3 | The instance that was serving on port 8501 was not the documented launch: it pinned `--snapshot …/a811a3df…/launch.json` for a session whose current revision is `882d7dab…`, and exported only `PILOT_WEEKLY_ROOT`. `PILOT_DAILY_ROOT` and `PILOT_TELEMETRY_ROOT` were unset, so `Pilot.refresh` had no pointer to follow | The viewer could not advance without a restart, and it was not supervised by launchd (`com.regime.investor-dashboard` is not loaded and also points at the system interpreter). It has now exited and nothing serves port 8501 | Blocking |
| B1a | The drift is datable. `local.env` last changed `2026-12-22T00:20:20Z`, when `PILOT_LOCAL_IMAGE` was set to `sha256:c85d1d7d…`; one further daily publication succeeded at 12:37Z that day for session 2026-12-21; the refusals begin with the next session | Ties the eight days of waiting to an image swap that was never followed by a recorded build, scan or acceptance | Blocking |
| B4 | Five of seven `com.regime.*` agents are in `spawn failed` / `78: EX_CONFIG` — the observation scheduler, alpha training, P1 research, the P1 monitor and the weekly portfolio job. They invoke `/Library/Frameworks/Python.framework/Versions/3.14/bin/python3` rather than `.venv/bin/python`. That interpreter exists and imports numpy and pandas, so this is a launchd execution or permission problem to diagnose (the job reports `needs LWCR update`), not a missing toolchain. Their own log files have not advanced since 2 and 27 November. The seventh agent, `pilot-daily-refresh`, reports 1: that is the pipeline's own failure surfacing, not a spawn failure | Unattended operation cannot be trusted if four research agents and the observation scheduler never start. Weekly research did reach `COMPLETED_REVIEW_ONLY` at 12:51Z today, but only because `pilot_pipeline` calls the same tick with `publish_vm=True`; its own agent did not run. The pipeline schedule itself lost about 21 ticks today between `05:53:08Z` and `11:25:41Z` | Blocking |
| B5 | The release gate is open on three counts: 0 of 33 sections verified, security gate failed on CVE-2026-146838, and `release_runtime` unverified. The working tree is dirty, so no candidate can be cut | Prevents any description of the dashboard as production, and prevents the `production_approval` flag from being set honestly | Blocking for L3 |

## 5. Recommendations

**R1 — Restore the daily publication channel.** *Blocking; clears B1.* Rebuild the pilot image
from `Dockerfile.pilot` at the current tree, record its identity, build log and scan beside
the existing ones under `var/deployment/`, put the new image id in
`var/deployment/20261114/local.env` as `PILOT_LOCAL_IMAGE`, then `colima start regime-pilot`
and `sh deploy/pilot/local-vm.sh start`. Note that `local-vm.sh` starts and inspects the stack
but does not build it; the build is `docker build -f Dockerfile.pilot` against the same
Colima profile, with the base image and libc pin as arguments. The code also offers a
filesystem channel, `PILOT_DAILY_PUBLISH_ROOT`, which `deliver_daily` and `publish` take in
preference to Docker (`pilot_daily.py:74`, `:92-93`); use it only as a labelled interim and
never as evidence that the VM gate is met. Acceptance: `var/pilot-daily/heartbeat.json` shows
`status: PUBLISHED`, `market_session` equal to the expected session and
`telemetry_status: PUBLISHED`; `var/pilot-pipeline/heartbeat.json` shows
`status: COMPLETED` with `stages.daily.status: PUBLISHED`.

**R2 — Close the image/source drift, and make it loud when it reopens.** *Blocking; clears
B1, B1a.* The eight-day silence was a mismatch between the installed image and the sources,
reported only as `WAITING_FOR_COMPATIBLE_DAILY_IMAGE` in a log line. Compare the installed
image's source hashes against `pilot_daily.py` and `research_publisher.py` before the publish
attempt and fail with a sentence an operator can act on. Two pieces of hygiene belong with
the rebuild: keep the image identity, build log and scan in the deployment directory that
`local.env` names, so the image in use is the image on record; and move the libc pin in
`Dockerfile.pilot` (`GLIBC_SECURITY_VERSION=2.41-12+deb13u6`), which is the version the
release security gate records against CVE-2026-146838. Acceptance: `deliver_daily` returns
`PUBLISHED` for an unchanged session without a rebuild; no `Artifact validation source
mismatch` and no `WAITING_FOR_COMPATIBLE_DAILY_IMAGE` in the trailing 24 hours of
`~/Library/Logs/RegimePilot/pipeline.stderr.log`; `image-identity.json` in the deployment
directory matches `PILOT_LOCAL_IMAGE`.

**R3 — Run the viewer as the documented instance, under supervision.** *Blocking; clears B3.*
Replace the scratch launch (process 68479, now exited) with the command in `OPERATIONS.md`, which
resolves the newest verified revision through `revision_directory` and exports
`PILOT_DAILY_ROOT`, `PILOT_WEEKLY_ROOT` and `PILOT_TELEMETRY_ROOT`, and keep it alive from a
launchd job whose `ProgramArguments` uses `.venv/bin/python` and whose working directory is
the checkout. Acceptance: `ps eww <pid>` shows the three roots; `launchctl print` shows
`state = running`; after `daily-current/latest.json` moves, the served payload reflects the
new revision within 60 s without a restart — `/readyz` stays 200 with `stale: false` and
`error: null`, and the `forecast_coverage` and `monitoring-runtime` values that distinguish
`a811a3df…` from `882d7dab…` change.

**R4 — Make the launch agents spawn again, and give their exit codes a meaning.** *Blocking;
clears B4.* Repoint the five failing jobs at `.venv/bin/python`, as `observation-watchdog`
and `pilot-daily-refresh` already are, then diagnose what launchd objects to: the job reports
`needs LWCR update` and `spawn failed` although the system interpreter runs 3.14.3 and
imports numpy and pandas. Record the contract in `OPERATIONS.md`, because today `78` means two
opposite things: launchd's own `EX_CONFIG` for a job that never spawned, which is what the
five agents return, and `sys.exit(78)` inside `scheduled_weekly_portfolios.py:58` for a worker
that started and refused its payload. The other codes are already settled in
`local_observation_scheduler.py`: 0 for a completed or deferred tick (`WAITING_FOR_RESOURCES`
returns 0 at line 57), 1 for an exception (line 131), 75 when another tick holds the lock
(line 156). Acceptance: `launchctl list | grep com.regime` shows 0 for a tick with nothing to
do and no job in `spawn failed`; the agents' own stdout logs advance with each tick; and
`OPERATIONS.md` states the codes.

**R5 — Move the pipeline, do not weaken the resource gate.** *Blocking; clears B2.*
`local_observation_scheduler.resource_ready` applies `local_v1_check.safe` on macOS —
`load < 8` and `free_percent >= 25` — and returns `WAITING_FOR_RESOURCES` with exit 0 when it
fails, so the condition is invisible except in the report. On this machine `os.getloadavg()`
counts runnable threads, and a browser audit or a build on the same host will cross 8 on its
own; the sample taken at `15:20Z` was load 8.51, free 28%. Move the audits and any heavy
local work out of the three hours after the 21:00Z US close — local time 22:00–01:00 on this
CET host — and keep the thresholds as they are. Acceptance: zero `WAITING_FOR_RESOURCES`
collection runs in the 22:00–01:00 local window on a close night, and `local_v1_check.safe`
still refuses when the machine is genuinely loaded.

**R6 — Put the disclosure and the failure state on the live view.** *High.* The interface
already discloses the market close and names the four instruments without a verified close;
extend that to the session verdict: the verified session, the weekly session, the pipeline
outcome, and the sentence "research only — execution not authorised". Where
`PILOT_UGANDA_FX_RATES` and `PILOT_LOOKTHROUGH_ROOT` are unset, show `UNCONFIGURED` and
`UNAVAILABLE_OR_UNVERIFIED` rather than an empty card, and link
`docs/release_v1/V1_KNOWN_LIMITATIONS.md`. Acceptance: with the daily stage failing as it does
today, the page states the failure in plain words and continues to serve the retained
verified snapshot.

**R7 — Define "live" in the record, and hold the word to it.** *Medium.* Add the L1/L2/L3
table from section 2 to `docs/publications/PROGRESS.md`, with the rule that L2 requires R1,
R3 and R4 and three consecutive sessions without operator action. Acceptance: PROGRESS.md
carries the levels and the date each was first met; `V1_PROGRESS.json` keeps
`verified_sections: 0` until the release checklist is genuinely met.

**R8 — Keep the release gate and the execution switch where they are.** *Blocking for L3.*
Commit the publication work so a candidate can be cut, rebuild the three-engine Linux
candidate (`sha256:82ede712adb36abeb1321328e6b6c0651737769eaf2d612a85695684b1f8d942` in
`V1_PROGRESS.json`) on a libc base that clears CVE-2026-146838, re-run the engine checks
(chromium and webkit passed, firefox `BLOCKED_PROFILE_CREATION`), verify the runtime, and
only then ask for `production_approval`. The local publication image and the release
candidate are different images, so rebuilding the first does not rehabilitate the second.
None of those steps follows automatically from the dashboard being fresh. Acceptance: clean
tree; `pilot_release` manifest cut; three engines passed; `release_runtime VERIFIED`;
`production_approval` set by an explicit recorded decision with `execution_enabled` left
`false`.

| Ref | Recommendation | Priority | Clears |
| --- | --- | --- | --- |
| R1 | Restore the daily publication channel | Blocking | B1 |
| R2 | Close the image/source drift, and make it loud | Blocking | B1, B1a |
| R3 | Run the documented viewer under supervision | Blocking | B3 |
| R4 | Repair the five launch agents and their exit codes | Blocking | B4 |
| R5 | Move the pipeline off the audit window | Blocking | B2 |
| R6 | Disclose failure state and unconfigured inputs on the page | High | — |
| R7 | Define L1–L3 in the record | Medium | — |
| R8 | Keep the release gate and execution switch closed | Blocking for L3 | B5 |

## 6. What is not recommended

- **Do not paper over the daily channel.** Setting `PILOT_DAILY_PUBLISH_ROOT` and then
  describing the VM release gate as met would be the one change that makes the dashboard look
  healthier than it is. `filesystem_publish` and `mirror_preview` are both labelled local, and
  `mirror_preview` states in its own docstring that it never satisfies the VM release gate.
- **Do not relax `local_v1_check.safe()` to make the pipeline green.** Move the schedule and
  keep the gate. Today's 18 refusals are the gate doing its job, and a release profile that
  ignores them would collect under the load it was written to avoid.
- **Do not expose this instance beyond loopback.** `--live-ui` is permitted only alongside
  `--insecure-local`, which implies the loopback origin and the test sign-in path. Any wider
  exposure is the release checklist, not a port forward.
- **Do not read freshness as approval.** The weekly research served today is
  `REVIEW_REQUIRED`, `promotion_enabled: false`, with 46.4%–53.2% USD cash in a
  `CURRENT_MARKET_OPTIMIZED` allocation. The investment committee review of 15 December asked
  for mandate and objective-function redesign before more algorithmic complexity, and nothing
  in this note reopens that finding.

## 7. Conditions before the dashboard may be described as live

1. `var/pilot-daily/heartbeat.json` reads `status: PUBLISHED`, with `market_session` equal to
   the expected session and `telemetry_status: PUBLISHED`. (R1)
2. `var/pilot-pipeline/heartbeat.json` reads `status: COMPLETED` with
   `stages.daily.status: PUBLISHED` on three consecutive US closes, each reached without
   operator action. (R1, R4)
3. `ps eww <pid>` shows `PILOT_DAILY_ROOT`, `PILOT_WEEKLY_ROOT` and `PILOT_TELEMETRY_ROOT`,
   and `launchctl print` shows the viewer running from `.venv/bin/python` in the checkout.
   (R3)
4. `launchctl list | grep com.regime` shows no 78 and no job in `spawn failed`, and each
   agent's own log advances with its tick. (R4)
5. Zero `WAITING_FOR_RESOURCES` collection runs in the 22:00–01:00 local window after a US
   close. (R5)
6. When the daily stage fails, the view says so in plain words and keeps serving the retained
   verified snapshot. (R6)
7. `/readyz` still reports `production_approval: false` and `execution_enabled: false`. (R8)

Until all seven hold, the accurate description is the one used throughout this note: a
verified preview at L1, refreshed by hand.

## 8. Scope, limitations and source record

This note assesses whether the dashboard can be described as live and what would have to
change. It reads the running instance, its endpoints, the pipeline and launch-agent logs, the
preview mirror pointers and the release records. No code, configuration or launch agent was
changed, and none of the recommendations has been implemented.

Limitations. The Docker volumes `regime-pilot-local-daily` and `regime-pilot-local-weekly`
could not be inspected because the profile is stopped; statements about their contents rest on
the pipeline log and on `var/weekly-portfolios/latest.json`, which records the 12:51Z
publication as `COMPLETED_REVIEW_ONLY`. The weekly research of 24 December was read for status
and weights only; the quality of its recommendations is a separate review. Browser evidence
for this instance is the Chromium pass recorded in `INSPECTION.md`; the endpoints listed above
were re-read over an authenticated HTTP session at about 15:50Z, not through a browser. The
scratch viewer had exited by 16:03Z, so those endpoints cannot be re-read now; reproducing
them means performing R3. Counts and statuses move every 15 minutes because the pipeline is
scheduled — `var/pilot-pipeline/heartbeat.json` was rewritten twice inside the evidence window,
at `15:41Z` and `15:58Z` — so the identifiers are the stable references. The host clock is CET
(UTC+1); file modification times were converted to UTC before being quoted.

Source record:

- Endpoints on `http://localhost:8501`: `/healthz`, `/readyz`, `/api/dashboard-status`,
  `/api/ui-revision`, `/api/uganda-fx`, `/api/weekly`, `/api/macro-monitor`,
  `/api/observations`.
- State: `var/pilot-daily/heartbeat.json`, `var/pilot-pipeline/heartbeat.json`,
  `var/development-preview/daily-current/latest.json`,
  `var/development-preview/weekly-current/latest.json` and
  `64316bdc0e59778ade5684aa325c0cd9bd739c6445265d14ab7483e86b9269cf/recommendations.json`,
  `var/weekly-portfolios/latest.json`.
- Logs: `~/Library/Logs/RegimePilot/pipeline.stdout.log` (114 runs, 7–30 December) and
  `pipeline.stderr.log`; `var/local-observation-scheduler/launchd.stdout.log`;
  `var/live-upgrade-p1/launchd.stdout.log`.
- Deployment: `var/deployment/20261114/local.env`, `image-identity.json`,
  `deployment-status.json`, `application-build-v3.log`; `Dockerfile.pilot`; `colima list`;
  `launchctl list`; `launchctl print gui/501/com.regime.live-observations`.
- Records: `docs/release_v1/V1_PROGRESS.json`, `V1_REMAINING_DEPENDENCIES.md`,
  `V1_KNOWN_LIMITATIONS.md`, `V1_RELEASE_CHECKLIST.md`; `docs/publications/INSPECTION.md`,
  `OPERATIONS.md`, `PROGRESS.md`; `Investment_Committee_Portfolio_and_Strategy_Review (1).pdf`,
  15 December 2026.

Research only — not authorised for execution.
