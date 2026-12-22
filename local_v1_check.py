"""One foreground QA job at a time on the 8 GB Mac. No persistent service."""

import fcntl
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

BROWSERS = ("chromium", "firefox", "webkit")
ROOT = Path(__file__).resolve().parent
STATE = ROOT / "var/investment-redesign/v1-checkpoint/restart"
THREADS = (
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "RAYON_NUM_THREADS",
    "BLIS_NUM_THREADS",
    "NUMBA_NUM_THREADS",
    "LOKY_MAX_CPU_COUNT",
)


def sample():
    output = subprocess.check_output(
        ["/usr/bin/memory_pressure", "-Q"], text=True, timeout=5
    )
    free = int(re.search(r"(\d+)%", output)[1])
    return {"load": os.getloadavg()[0], "free_percent": free}


def safe(metrics):
    return metrics["load"] < 8 and metrics["free_percent"] >= 25


def run(args):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "qa.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 75
        metrics = sample()
        print(metrics, flush=True)
        if not safe(metrics):
            return 75
        if not args:
            return 0
        executable = sys.executable
        fixture = Path(
            os.environ.get("REGIME_QA_FIXTURE", str(STATE / "isolated-fixture"))
        ).resolve()
        if args[0] in ("linux-scan", "linux-sbom") and len(args) == 1:
            import shutil

            executable = shutil.which("trivy")
            if not executable:
                raise RuntimeError("Trivy unavailable")
            image = (STATE / "linux-image-id").read_text().strip()
            if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
                raise ValueError("Exact candidate ID required")
            command = [
                "image",
                "--image-src",
                "docker",
                "--docker-host",
                "unix://" + str(Path.home() / ".colima/regime-v1-qa/docker.sock"),
                "--parallel",
                "1",
                "--no-progress",
                "--scanners",
                "vuln",
                "--output",
                str(STATE / (args[0] + "-" + image[7:23] + ".json")),
            ]
            if args[0] == "linux-scan":
                command.extend(
                    [
                        "--format",
                        "json",
                        "--severity",
                        "CRITICAL,HIGH",
                        "--exit-code",
                        "1",
                    ]
                )
            else:
                command.extend(["--format", "cyclonedx"])
            command.append(image)
        elif args[0] == "linux-fixture" and args[1:] in ([], ["--resume"]):
            command = ["build_ci_fixture.py", "--output", str(fixture), *args[1:]]
        elif (
            args[0] in ("linux-build", "linux-runner", "linux-check") and len(args) == 2
        ):
            import shutil
            from pilot_release import verify_context

            source = Path(args[1]).resolve()
            if not source.is_relative_to(STATE.resolve()):
                raise ValueError("Isolated staged QA source required")
            manifest = verify_context(source)
            executable = shutil.which("docker")
            if not executable:
                raise RuntimeError("Docker CLI unavailable")
            command = [
                "--context",
                "colima-regime-v1-qa",
                "build",
                "--pull",
                "-f",
                str(source / "Dockerfile.pilot"),
                "-t",
                "regime-local-candidate:" + manifest["release_id"][:16],
                str(source),
            ]
            tag = manifest["release_id"][:16]
            app = "regime-local-candidate:" + tag
            runner = "regime-local-browser:" + tag
            if args[0] == "linux-runner":
                context = STATE / f"runner-{time.time_ns()}"
                context.mkdir(mode=0o700)
                for name in (
                    "Dockerfile.pilot-qa",
                    "requirements-browser.hashed.lock",
                    "pilot_browser_test.py",
                ):
                    shutil.copyfile(ROOT / name, context / name)
                command = [
                    "--context",
                    "colima-regime-v1-qa",
                    "build",
                    "--build-arg",
                    "PILOT_BASE_IMAGE=" + app,
                    "-f",
                    str(context / "Dockerfile.pilot-qa"),
                    "-t",
                    runner,
                    str(context),
                ]
            elif args[0] == "linux-check":
                executable = sys.executable
                command = [
                    "deploy/pilot/image-acceptance.py",
                    "--app-image",
                    app,
                    "--browser-image",
                    runner,
                    "--fixture",
                    str(fixture),
                    "--two-readers",
                    "--output",
                    str(STATE / f"image-check-{time.time_ns()}"),
                ]
        elif args[0] == "pytest":
            if any(
                a.startswith(("-n", "--numprocesses", "--workers")) for a in args[1:]
            ):
                raise ValueError("Serial runs only")
            command = ["-m", "pytest", "-p", "no:xdist", "-q", *args[1:]]
        elif args[0] in BROWSERS and args[1:] in ([], ["--full-fixture"]):
            if args[1:]:
                metadata = json.loads((fixture / "fixture.json").read_text())
                if (metadata.get("synthetic_fixture") is not True
                        or metadata.get("execution_enabled") is not False
                        or metadata.get("public_data_qualification") is not False):
                    raise ValueError("Require a disabled synthetic fixture")
                snapshot = fixture / "release/runtime/pilot-input/launch.json"
            else:
                (snapshot,) = (ROOT / "var/pilot-daily/snapshots").glob(
                    "ea055*/launch.json"
                )
            command = [
                "pilot_browser_test.py",
                "--snapshot",
                str(snapshot),
                "--benchmark",
                str(snapshot.with_name("benchmark.json")),
                "--origin",
                "http://127.0.0.1:8796",
                "--browsers",
                args[0],
                "--output",
                str(STATE / f"{args[0]}-{time.time_ns()}"),
            ]
        else:
            raise ValueError(
                "Expected pytest, linux-build with staged directory, or one supported browser"
            )
        env = dict(
            os.environ,
            **dict.fromkeys(THREADS, "1"),
            PYTEST_ADDOPTS="",
            OMP_THREAD_LIMIT="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        if args[0].startswith("linux-"):
            env.update(GOMAXPROCS="1", GOMEMLIMIT="450MiB")
            env["DOCKER_CONTEXT"] = "colima-regime-v1-qa"
            env.pop("DOCKER_HOST", None)
        if args[0] in BROWSERS:
            env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / "var/v1-qa-webkit"))
            env.update(
                PILOT_REQUIRE_WEEKLY="1",
                PILOT_WEEKLY_ROOT="var/development-preview/weekly",
            )
            if args[1:]:
                env.update(PILOT_ALLOW_SYNTHETIC_QA="1",
                           PILOT_DAILY_ROOT=str(fixture / "daily-published"),
                           PILOT_WEEKLY_ROOT=str(fixture / "weekly-published"))
                for flag in ("DAILY", "WORKSPACE", "MACRO_MONITOR", "MACRO_ALPHA", "RESEARCH_REVIEW"):
                    env["PILOT_REQUIRE_" + flag] = "1"
        path = STATE / f"{args[0]}-{time.time_ns()}.log"
        print(path, flush=True)
        with path.open("x") as log:
            print(json.dumps(command), file=log, flush=True)
            job = subprocess.Popen(
                [executable, *command],
                cwd=ROOT,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                while job.poll() is None:
                    try:
                        return job.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        metrics = sample()
                        print(metrics, flush=True)
                        if not safe(metrics):
                            print("Resource stop", metrics, file=log, flush=True)
                            return 75
                return job.returncode
            finally:
                if job.poll() is None:
                    os.killpg(job.pid, signal.SIGTERM)
                    try:
                        job.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(job.pid, signal.SIGKILL)
                        job.wait()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
