"""Native packaging must reject missing links and corrupted upstream inputs."""
import pytest
from deploy.runtime.collect_runtime import dependencies, copy_native
from deploy.runtime.build_sqlite import verified_source


def test_missing_shared_library_is_a_hard_failure():
    with pytest.raises(ValueError, match='Unresolved'):
        dependencies('libsqlite3.so.0 => not found')


def test_real_ldd_addresses_are_not_library_paths():
    paths = dependencies('linux-vdso.so.1 (0x000f)\nlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x001)\n/lib64/ld-linux-x86-64.so.2 (0x000)')
    assert {str(p) for p in paths} == {'/lib/x86_64-linux-gnu/libc.so.6','/lib64/ld-linux-x86-64.so.2'}


def test_bad_sqlite_source_is_never_compiled():
    with pytest.raises(ValueError, match='checksum mismatch'):
        verified_source(b'corrupted release bytes')


def _runtime_local(tmp_path):
    local = tmp_path/'usr/local'
    (local/'bin').mkdir(parents=True)
    (local/'bin/python3.12').write_bytes(b'python')
    (local/'bin/sqlite3').write_bytes(b'sqlite shell')
    return local


def test_base_supplied_os_libraries_are_recorded_not_copied(tmp_path, monkeypatch):
    from subprocess import CompletedProcess
    from strategy_integrity import strict_json
    from deploy.runtime import collect_runtime
    local = _runtime_local(tmp_path)
    monkeypatch.setattr(collect_runtime, 'OS_LIBS_FROM_BASE', True)
    monkeypatch.setattr(collect_runtime.subprocess, 'run', lambda command, **kwargs: CompletedProcess(
        command, 0, stdout='libc.so.6 => /lib/aarch64-linux-gnu/libc.so.6 (0x001)\n'
                            'libz.so.1 => /lib/aarch64-linux-gnu/libz.so.1 (0x002)\n', stderr=''))
    root = tmp_path/'runtime'
    collect_runtime.collect(root=root, local=local)
    assert not list(root.rglob('libc.so.6')) and not list(root.rglob('libz.so.1'))
    assert not (root/'var/lib/dpkg').exists()
    assert strict_json(root/'usr/local/share/regime/os-libraries-from-base.json') == dict(
        supplied_by='pinned runtime base image', libraries=['libc.so.6', 'libz.so.1'])


def test_runtime_base_refuses_a_library_it_does_not_supply(tmp_path, monkeypatch):
    from subprocess import CompletedProcess
    from deploy.runtime import collect_runtime
    local = _runtime_local(tmp_path)
    monkeypatch.setattr(collect_runtime, 'OS_LIBS_FROM_BASE', True)
    monkeypatch.setattr(collect_runtime.subprocess, 'run', lambda command, **kwargs: CompletedProcess(
        command, 0, stdout='libssl.so.3 => /usr/lib/aarch64-linux-gnu/libssl.so.3 (0x001)\n', stderr=''))
    with pytest.raises(ValueError, match='Runtime base does not supply'):
        collect_runtime.collect(root=tmp_path/'runtime', local=local)


def test_debian_provenance_still_applies_when_the_base_does_not_supply_libraries(tmp_path, monkeypatch):
    from subprocess import CompletedProcess
    from deploy.runtime import collect_runtime
    local = _runtime_local(tmp_path)
    monkeypatch.setattr(collect_runtime, 'OS_LIBS_FROM_BASE', False)
    monkeypatch.setattr(collect_runtime.subprocess, 'run', lambda command, **kwargs: CompletedProcess(
        command, 0 if command[0] == 'ldd' else 1,
        stdout='libssl.so.3 => /usr/lib/aarch64-linux-gnu/libssl.so.3 (0x001)\n' if command[0] == 'ldd' else '',
        stderr='dpkg-query: no path found matching pattern'))
    monkeypatch.setattr(collect_runtime, 'copy_native', lambda source, root: root/str(source).lstrip('/'))
    with pytest.raises(ValueError, match='lacks package provenance'):
        collect_runtime.collect(root=tmp_path/'runtime', local=local)


def test_dynamic_loader_retains_execution_permission(tmp_path):
    source = tmp_path/'loader.so'
    source.write_bytes(b'executable-loader-fixture')
    source.chmod(0o755)
    target = copy_native(source, tmp_path/'runtime')
    assert target.stat().st_mode & 0o111 == 0o111
    assert target.read_bytes() == source.read_bytes()


def test_bad_openssl_release_and_patch_are_never_compiled():
    from deploy.runtime.build_openssl import verified
    with pytest.raises(ValueError, match='checksum mismatch'):
        verified(b'corrupted native source', 'a'*64)


def test_snapshot_import_uses_the_same_configured_macro_stream_as_its_forecast(tmp_path,monkeypatch):
    from pilot_release import seed_runtime
    from strategy_receipts import atomic_json
    from strategy_integrity import strict_json,file_hash
    root=tmp_path/'source'
    runtime=tmp_path/'runtime'
    inputs=runtime/'pilot-input'
    atomic_json(inputs/'market/capture.json',dict(macro_manifest='macro-manifest.json',price_session='2026-11-24'))
    atomic_json(inputs/'market/macro-manifest.json',dict(series={}))
    atomic_json(inputs/'snapshot-manifest.json',dict(files={}))
    atomic_json(root/'var/macro-alpha/latest.json',dict(scope='wrong default stream'))
    configured=tmp_path/'configured-monitor'
    atomic_json(configured/'latest.json',dict(scope='configured stream'))
    monkeypatch.setenv('PILOT_MACRO_ALPHA_STATE_ROOT',str(configured))
    seed_runtime(root,runtime,inputs)
    copied=runtime/'macro-alpha/latest.json'
    assert strict_json(copied)['scope']=='configured stream'
    assert file_hash(copied)==file_hash(configured/'latest.json')
    assert strict_json(inputs/'cohort-import.json')['monitoring_streams']['macro-alpha/latest.json']==file_hash(copied)


def test_pilot_native_converter_acceptance(monkeypatch):
    import ctypes
    import errno
    from pathlib import Path
    import runpy
    from unittest.mock import Mock

    check = runpy.run_path("deploy/pilot/image-acceptance.py")["check_native_encoding"]
    library = Mock()
    monkeypatch.setattr(ctypes, "CDLL", lambda *args, **kwargs: library)
    monkeypatch.setattr(ctypes, "get_errno", lambda: errno.EINVAL)
    monkeypatch.setattr(Path, "rglob", lambda self, pattern: iter(()))
    monkeypatch.setattr(Path, "read_text", lambda self: "Package: libc6\nVersion: fixture")
    invalid = ctypes.c_void_p(-1).value
    library.iconv_open.side_effect = lambda target, source: 1 if target == source else invalid
    checks = check()
    assert checks["UTF-8 to UTF-8"] and sum(checks.values()) == 1 and len(checks) == 5
    library.iconv_open.side_effect = lambda target, source: 1
    with pytest.raises(RuntimeError, match="Unexpected native converter"):
        check()
    library.iconv_open.side_effect = lambda target, source: 1 if target == source else invalid
    monkeypatch.setattr(ctypes, "get_errno", lambda: errno.ENOMEM)
    with pytest.raises(RuntimeError, match="Indeterminate"):
        check()
