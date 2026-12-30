"""The image vulnerability gate approves only recent, exact-digest, clean evidence."""

from datetime import datetime, timedelta, timezone
import json

import pytest

from strategy_integrity import file_hash
from verify_image_scan import verify

IMAGE = "registry.example/regime-pilot@sha256:" + "a" * 64
NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def document(created, findings=(), results=True):
    return dict(
        ArtifactName="regime-pilot:candidate",
        CreatedAt=created.isoformat().replace("+00:00", "Z"),
        Metadata=dict(ImageID="sha256:" + "b" * 64, RepoDigests=[IMAGE]),
        Results=[dict(Target="runtime", Vulnerabilities=list(findings))] if results else [],
    )


def write(path, value):
    path.write_text(json.dumps(value))
    return path


def finding(**overrides):
    return dict(
        VulnerabilityID="CVE-2026-146838",
        PkgName="libc6",
        InstalledVersion="2.41-12+deb13u6",
        Severity="HIGH",
        FixedVersion=None,
        **overrides,
    )


def test_clean_recent_scan_of_the_exact_digest_approves(tmp_path):
    scan = write(tmp_path / "scan.json", document(NOW - timedelta(hours=1)))
    result = verify(scan, IMAGE, now=NOW)
    assert result["status"] == "PASSED_IMAGE_VULNERABILITY_GATE"
    assert result["production_approval"] is True
    assert result["unresolved_count"] == 0
    assert result["sbom_generated"] is False and result["sbom_sha256"] is None
    assert result["scan_sha256"] == file_hash(scan)


def test_unresolved_high_finding_blocks_and_is_named(tmp_path):
    scan = write(
        tmp_path / "scan.json",
        document(NOW - timedelta(hours=1), findings=[finding()]),
    )
    result = verify(scan, IMAGE, now=NOW)
    assert result["status"] == "BLOCKED_SECURITY_FINDINGS"
    assert result["production_approval"] is False
    assert result["unresolved_count"] == 1
    assert result["findings"][0] == dict(
        id="CVE-2026-146838",
        package="libc6",
        installed="2.41-12+deb13u6",
        fixed=None,
        severity="HIGH",
        target="runtime",
    )


def test_supplied_sbom_is_recorded_not_assumed(tmp_path):
    scan = write(tmp_path / "scan.json", document(NOW - timedelta(hours=1)))
    sbom = tmp_path / "sbom.json"
    sbom.write_text("{}")
    result = verify(scan, IMAGE, now=NOW, sbom=sbom)
    assert result["sbom_generated"] is True and result["sbom_sha256"] == file_hash(sbom)
    empty = tmp_path / "empty.json"
    empty.write_text("")
    assert verify(scan, IMAGE, now=NOW, sbom=empty)["sbom_generated"] is False


def test_stale_or_mismatched_or_empty_evidence_is_rejected(tmp_path):
    stale = write(tmp_path / "stale.json", document(NOW - timedelta(hours=25)))
    with pytest.raises(ValueError):
        verify(stale, IMAGE, now=NOW)
    fresh = write(tmp_path / "fresh.json", document(NOW - timedelta(hours=1)))
    with pytest.raises(ValueError):
        verify(fresh, "registry.example/regime-pilot@sha256:" + "c" * 64, now=NOW)
    uncovered = write(tmp_path / "empty.json", document(NOW - timedelta(hours=1), results=False))
    with pytest.raises(ValueError):
        verify(uncovered, IMAGE, now=NOW)
