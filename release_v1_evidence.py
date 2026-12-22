"""Reconcile historical claims by meaning without inheriting their certification."""

import csv
from pathlib import Path

from strategy_integrity import file_hash, strict_json


LEGACY = Path("docs/investment_redesign")
RELEASE = Path("docs/release_v1")
# Ordered by original source rows. Refuse edits or reorderings until reviewed.
MAP = {
    "global_implementation_traceability.csv": {
        "R01.1": 18, "R01.2": 28, "R01.3": 18, "R01.4": 18, "R02.1": 12,
        "R03.1": 9, "R04.1": 8, "R05.1": 10, "R06.1": 14, "R07.1": 10,
        "R08.1": 18, "R09.1": 11, "R10.1": 12, "R11.1": 11, "R12.1": 14,
        "R13.1": 17, "R14.1": 13, "R14.2": 28, "R14.3": 13, "R15.1": 15,
        "R15.2": 15, "R16.1": 18, "R17.1": 7, "R18.1": 22,
    },
    "RECOMMENDATION_TRACEABILITY_MATRIX.csv": {
        "R01.1": 18, "R01.2": 9, "R01.3": 18, "R02.1": 18, "R02.2": 18, "R02.3": 12,
        "R03.1": 9, "R03.2": 9, "R04.1": 8, "R04.2": 8, "R04.3": 9,
        "R05.1": 9, "R05.2": 10, "R06.1": 14, "R06.2": 10, "R07.1": 10,
        "R08.1": 16, "R08.2": 16, "R09.1": 11, "R09.2": 11, "R10.1": 12,
        "R10.2": 12, "R11.1": 11, "R11.2": 11, "R12.1": 14, "R12.2": 14,
        "R13.1": 17, "R13.2": 17, "R14.1": 19, "R14.2": 13, "R14.3": 13,
        "R15.1": 15, "R15.2": 15, "R16.1": 18, "R16.2": 18, "R17.1": 6,
        "R17.2": 12, "R18.1": 22, "R18.2": 18, "R18.3": 24, "R04.4": 8,
    },
}


def crosswalk():
    rows = []
    with (RELEASE / "V1_REQUIREMENTS.csv").open() as stream:
        sections = {row["id"]: row["description"] for row in csv.DictReader(stream)}
    for filename, mapping in MAP.items():
        path = LEGACY / filename
        digest = file_hash(path)
        with path.open() as stream:
            claims = list(csv.DictReader(stream))
        if [claim["id"] for claim in claims] != list(mapping):
            raise ValueError("Review changed historical requirement identifiers")
        for claim in claims:
            section = f"V1-{mapping[claim['id']]:02}"
            rows.append(dict(source=filename, source_sha256=digest, legacy_id=claim["id"],
                             claim=claim.get("requirement") or claim["current_behavior"],
                             section=section, section_title=sections[section],
                             original_status=claim["status"], certification="REQUIRES_REVALIDATION"))
    return rows


def check_browser(path):
    receipt = strict_json(path)
    if (receipt.get("status") != "PASSED_BROWSER_ACCEPTANCE" or receipt.get("execution_enabled") is not False
            or not receipt.get("browsers") or not receipt.get("source_hashes")):
        raise ValueError("Incomplete browser receipt")
    stale = [name for name, digest in receipt["source_hashes"].items()
             if not Path(name).is_file() or file_hash(name) != digest]
    return {"engines": sorted(receipt["browsers"]), "stale_sources": stale,
            "status": "STALE" if stale else "RECORDED_SOURCES_MATCH"}


if __name__ == "__main__":
    records = crosswalk()
    with (RELEASE / "V1_LEGACY_CROSSWALK.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    print(check_browser(Path("var/investment-redesign/v1-checkpoint/acceptance.json")))


def reconcile_browser_runs(paths):
    """Compare separately run local engines without implying image qualification."""
    engines = {}
    sections = set("decision-home proposal-analysis weekly overview portfolio dynamic growth "
                   "engines benchmark macro performance news risk observations".split())
    mandatory = {"pilot_funding.py", "global_mandate_research.py", "global_policy_research.py",
                 "portfolio_mandate_checks.py", "research/global_mandate_research_v1.json",
                 "pilot/weekly.html", "pilot/weekly.js", "pilot_browser_test.py", "pilot_server.py"}
    reference = None
    for path in paths:
        result = check_browser(path)
        receipt = strict_json(path)
        sources = receipt["source_hashes"]
        if result["stale_sources"] or not mandatory.issubset(sources):
            raise ValueError("Incomplete or stale browser source evidence")
        for engine, row in receipt["browsers"].items():
            if engine not in {"webkit", "chromium", "firefox"} or engine in engines:
                raise ValueError("Unexpected or duplicate engine")
            visited = row.get("sections", [])
            if (set(visited) != sections or len(visited) != len(sections)
                    or row.get("page_errors") != []
                    or row.get("logout_revoked") is not True
                    or row.get("viewer_controls_disabled") is not True):
                raise ValueError("Incomplete dashboard or role verification")
            revision = row.get("funding_revision")
            if not isinstance(revision, str) or len(revision) != 64 or set(revision) - set("0123456789abcdef"):
                raise ValueError("Missing funding revision")
            download = Path(path).parent / f"{engine}-benchmark.json"
            if not download.is_file() or file_hash(download) != row.get("benchmark_download_sha256"):
                raise ValueError("Benchmark download mismatch")
            identity = (sources, revision, row["benchmark_download_sha256"], receipt.get("image_digest"))
            if reference is not None and reference != identity:
                raise ValueError("Browser evidence differs across runs")
            reference = identity
            engines[engine] = file_hash(path)
    missing = sorted({"webkit", "chromium", "firefox"} - engines.keys())
    return dict(status="INCOMPLETE" if missing else "MATCHED_BROWSER_RUNS",
                engines=engines, missing=missing, execution_enabled=False)


def verify_full_workflow(paths):
    """Check isolated local receipts, including fresh sessions and export replay."""
    import runpy
    import shutil
    import tempfile

    paths = list(paths)
    result = reconcile_browser_runs(paths)
    if result["missing"]:
        raise ValueError("Three successful engines required")
    verifier = runpy.run_path("deploy/pilot/image-acceptance.py")["reconcile_exports"]
    browsers = {}
    files = {}
    with tempfile.TemporaryDirectory() as work:
        for path in paths:
            path = Path(path)
            receipt = strict_json(path)
            if receipt.get("image_digest") is not None:
                raise ValueError("Use image acceptance for container evidence")
            for name, row in receipt["browsers"].items():
                if any(row.get(k) is not True for k in (
                        "fresh_session_restore", "tester_list_isolated", "review_reopened")):
                    raise ValueError("Missing new-session evidence")
                browsers[name] = row
                for suffix in ("benchmark.json", "comparison.csv", "currency-report.json",
                               "daily-macro.csv", "weekly.pdf", "saved-plan.pdf", "scenario.pdf",
                               "restored.png", "decision-mobile.png", "weekly-mobile.png"):
                    artifact = path.parent / f"{name}-{suffix}"
                    if artifact.is_symlink() or not artifact.is_file():
                        raise ValueError(f"Missing or linked artifact {artifact}")
                    data = artifact.read_bytes()
                    if suffix.endswith(".pdf"):
                        if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
                            raise ValueError("Incomplete PDF")
                    elif suffix.endswith(".png"):
                        if not data.startswith(b"\x89PNG\r\n\x1a\n") or not data.endswith(b"IEND\xaeB`\x82"):
                            raise ValueError("Incomplete screenshot")
                    else:
                        shutil.copyfile(artifact, Path(work) / artifact.name)
                    files[str(artifact)] = file_hash(artifact)
        exports = verifier(work, dict(image_digest=None, browsers=browsers))
    return dict(result, exports=exports, artifact_hashes=files,
                receipts=[str(p) for p in paths], synthetic_only=True,
                scope="Local workflow checks, no production or financial qualification")
