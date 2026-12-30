# 20 — Deployment Topology and Hosting Audit

Evidence: `compose.pilot.yaml` (read in full), `deploy/**` inventory (44 files),
`deploy/pilot/Caddyfile`, `deploy/pilot/compose.local.yaml`, `deploy/pilot/local-vm.sh`,
`deploy/pilot/*.plist`, `deploy/systemd/*`, `Dockerfile.pilot`, `launchctl list`,
`docs/release_v1/V1_PROGRESS.json` (`qa_vm: "stopped"`), live listener check (no process on
8780/8781/8782/8501; Colima VM not running at audit time).

---

## 1. The topology as deployed today

```
                      ┌──────────────────────────────────────────────┐
  invited user ──443──▶  Caddy (ACME TLS, 16 KB body cap,            │
                      │  Server header stripped)                     │
                      │  compose.pilot.yaml  proxy service           │
                      └───────────────┬──────────────────────────────┘
                                      │ pilot network (bridge, internal)
                      ┌───────────────▼──────────────────────────────┐
                      │  pilot  (FROM scratch, uid 10001, read_only, │
                      │  cap_drop ALL, no-new-privileges, pids 128,  │
                      │  mem 2g, cpus 2, /tmp tmpfs)                 │
                      │  :8780  HTTP server + API + publication UI   │
                      └───────────────┬──────────────────────────────┘
                                      │ bind mounts
                      ./runtime:/app/var:ro   +   ./runtime/pilot:rw
                                      │
                      ┌───────────────▼──────────────────────────────┐
                      │  validation profile (same image, same host)  │
                      │  entrypoint: python pilot_pipeline.py        │
                      │  mem 4g, ./runtime:/app/var, ./output        │
                      └──────────────────────────────────────────────┘

  scheduler (choose one, per host OS):
    macOS  → 3 launchd agents (deploy/pilot/*.plist)
    Linux  → 2 systemd units + timers (regime-pilot-validation.{service,timer})
             + 5 further paper-stack service/timer pairs in deploy/systemd/
```

**Every component runs on one host.** Today that host is a laptop running Colima; the alternative
is a Linux VM with systemd. In both cases the web service, the TLS terminator, the scheduler, the
state volume, and the backups (when they exist) share a single failure domain.

## 2. What the compose file gets right

Read line by line, `compose.pilot.yaml` is a security-conscious document, and worth crediting
precisely:

| Control | Line evidence |
|---|---|
| Image must be an **immutable digest** | `image: ${PILOT_IMAGE:?Set the reviewed immutable pilot image digest}`, same for the proxy |
| No silent defaults for secrets or origin | `${PILOT_PUBLIC_ORIGIN:?…}`, `${PILOT_DOMAIN:?…}`, `${ACME_EMAIL:?…}` all fail fast |
| Server not exposed directly | `pilot` publishes **no ports**; only `proxy` publishes 80/443 |
| Read-only root filesystem | `read_only: true` on both `pilot` and `validation` |
| Non-root, dropped capabilities | `user: "10001:10001"`, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]` |
| Resource bounds | `pids_limit: 128`, `mem_limit: 2g`, `cpus: 2` (4g for the batch job) |
| Writable surface minimised | `./runtime:/app/var:ro` with a single rw exception `./runtime/pilot`; `/tmp` on tmpfs with `mode=1777` |
| Correct init/reap behaviour | `init: true` on both long-running and batch containers |
| Restart policy differentiated | `unless-stopped` for services, `restart: "no"` for the one-shot validation job |
| Batch job isolated behind a profile | `profiles: [jobs]` so `docker compose up` never starts the pipeline |
| Secrets by file, not env literal | `env_file: ./.secrets/market.env` on the job only; the web service does not receive data-provider keys |
| Networks isolated | a dedicated `pilot` network; Caddy state on named volumes |

That last row deserves emphasis: **the web-facing process never receives the market-data
credentials.** The job container that talks to providers is separate, profile-gated, and has a
different mount set. This is the correct blast-radius design and it is rare.

## 3. Findings

**Host-01 (P0) — the production failure domain is a laptop.** Web service, scheduler, state
volume, TLS terminator and the only copy of the data reside on one machine that sleeps, roams
between networks, and is not backed up off-device (Ops-04). There is no second host, no managed
database, no object storage, no offsite backup. A single disk failure, theft, or an OS upgrade
reverts the product to the last manual copy. This is the binding constraint on "production"
regardless of code quality, and no amount of CI discipline changes it.

The size of that single point of failure is measurable. `var/` on the same machine is **34 GB**: it
holds dozens of complete historical copies of this repository (`var/project-review/*`,
`var/investment-redesign/v1-checkpoint`, `var/cleanup/20261115/`), 39,920 `.py` files that belong to
those copies rather than to the product, and 897 SQLite files. Nothing in that tree is versioned,
pruned or backed up; it is the accumulation of every release candidate the project has staged. The
good news is that a scan for credential material there came back clean — no `.env`, no `market.env`
and no `.secrets` directory anywhere under `var/`; the 115 `market.env*` matches are all
`market.env.example` templates. The bad news is that the only copy of production state lives on the
same disk as 34 GB of disposable relics, so the backup and restore surface is 34 GB wider than it
needs to be, and "what is the current state of this system" has dozens of stale answers on disk.

**Host-02 (P1) — two parallel schedulers, neither exercised in its target environment.** macOS
launchd agents (`deploy/pilot/*.plist`, `deploy/*.plist`) and Linux systemd units
(`deploy/pilot/regime-pilot-validation.{service,timer}`, `deploy/systemd/*.{service,timer}`) exist
side by side. The Linux units have never run in the environment where they would matter, and the
macOS agents are, at this moment, in the state described in doc 16: **five of seven exiting 78**
because the plist interpreter path no longer exists. `deploy/__pycache__/*.cpython-314.pyc`
files are also present in the tree — compiled by the Python 3.14 interpreter that has since gone
missing — which is both repository noise (VCS-03) and a fossil of the exact drift that broke the
agents.

**Host-03 (P1) — no staging environment.** The `validation` profile reuses the same image and the
same host as production; the QA browser runs used an exact-image harness on the same machine. This
is excellent *fidelity* and it is why the browser evidence is credible — but it provides no second
environment in which a change can be tried without touching production state. A `compose.local.yaml`
exists for local work; there is nothing between "my laptop" and "invited users".

**Host-04 (P2) — ACME and inbound reachability are unstated.** Caddy needs inbound 80/443 for
certificate issuance and renewal. On a laptop behind a residential connection that means port
forwarding and a dynamic DNS arrangement that no document mentions. If the host is a cloud VM,
that is straightforward — but then Host-01's single-machine risk is cheapest to fix, and the
README does not say which shape is intended.

**Host-05 (P2) — no infrastructure as code and no host build record.** Provisioning is a set of
scripts (`deploy/pilot/local-vm.sh`, `install_local_observations.py`,
`install_live_dashboard.py`, `render_launch_agent.py`) plus hand-edited env files from
`*.example` templates. There is no declared OS version, Docker/Colima version, kernel or disk
layout for the host, so "rebuild the production host" is not a reproducible procedure. The 34 GB
`var/` tree described under Host-01 makes this worse: rebuilding means knowing which of dozens of
nested copies is the real state, and no document says.

**Host-06 (P3) — six `.example.json` configuration templates with no validator.** `operator`,
`monthly-recipients`, `integrated-monthly-recipients`, `live-p1-monitor`,
`managed-paper-capture`, `release-acceptance-browser`. They are good artefacts; nothing checks a
real config against them, so a typo is discovered at runtime (see Risk-02, silent job failure).

## 4. Verdict

**Excellent container craft on a single point of failure.** The container topology would pass a
security review: immutable digests, no published backend port, read-only rootfs, dropped
capabilities, resource caps, credential separation between web and batch. Every one of those
choices is right and several are better than typical. Underneath it, the *hosting* answer is
"one laptop", with two duelling schedulers, no offsite copy, no staging tier and no rebuild
procedure. Making this production-grade is not a rewrite: it is one small VM or managed container
host, one scheduler (not two), and an offsite backup of `runtime/` — a day or two of work that
addresses the only finding in this audit that no amount of code can compensate for.

