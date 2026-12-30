"""Copy required native libraries with permissions and Debian scan metadata."""
from pathlib import Path
import json
import os
import shutil
import subprocess

EXCLUDED_EXTENSIONS = ('_curses', '_curses_panel', 'readline', '_uuid', '_tkinter')

# An alternative runtime base (Chainguard Wolfi, glibc 2.44) supplies these
# shared objects and the loader itself. Copying the build image's glibc into
# that base would shadow the newer, patched C library, so the base's copies are
# kept and the build image's copies are neither shipped nor registered as
# Debian packages. Every other OS library still requires Debian provenance.
OS_LIBS_FROM_BASE = os.environ.get('RUNTIME_OS_LIBS_FROM_BASE') == '1'
BASE_PROVIDED_LIBRARIES = frozenset({
    'ld-linux-aarch64.so.1', 'ld-linux-x86-64.so.2',
    'libc.so.6', 'libm.so.6', 'libdl.so.2', 'libpthread.so.0', 'librt.so.1',
    'libresolv.so.2', 'libutil.so.1', 'libnsl.so.1', 'libanl.so.1',
    'libBrokenLocale.so.1', 'libthread_db.so.1', 'libcrypt.so.1',
    'libgcc_s.so.1', 'libstdc++.so.6', 'libz.so.1', 'libffi.so.8',
    'libbz2.so.1.0', 'liblzma.so.5', 'libgdbm.so.6', 'libdb-5.3.so',
    'libnss_compat.so.2', 'libnss_dns.so.2', 'libnss_files.so.2',
    'libnss_hesiod.so.2',
})


def provided_by_base(source):
    return source.name in BASE_PROVIDED_LIBRARIES


def dependencies(text):
    if 'not found' in text:
        raise ValueError('Unresolved native runtime dependency: ' + text)
    return {Path(word) for line in text.splitlines() for word in line.strip().split() if word.startswith('/')}


def copy_native(source, root):
    """Preserve loader execution permission and merged-/usr SONAME aliases."""
    target = root/str(source.resolve()).lstrip('/')
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    relative = str(source).lstrip('/')
    if source.parts[1] in {'lib', 'lib64', 'lib32'}:
        relative = 'usr/' + relative
    alias = root/relative
    alias.parent.mkdir(parents=True, exist_ok=True)
    if alias != target:
        shutil.copy2(source, alias)
    return target


def collect(root=Path('/runtime'), local=Path('/usr/local')):
    root.mkdir(exist_ok=False)
    for stem in EXCLUDED_EXTENSIONS:
        for path in (local/'lib/python3.12/lib-dynload').glob(stem+'.*.so'):
            path.unlink()
    shutil.copytree(local, root/'usr/local', symlinks=True)
    # CPython uses the SQLite library. The application never invokes the
    # standalone recovery shell, so keep it out of the shipped runtime.
    (root/'usr/local/bin/sqlite3').unlink()
    # Installation stays in the build/QA stages, never in the application image.
    for path in (root/'usr/local/bin').glob('pip*'):
        path.unlink()
    for path in (root/'usr/local/lib/python3.12/site-packages').glob('pip*'):
        if path.is_dir():
            shutil.rmtree(path)
    packages, copied, base_required = set(), set(), set()
    native = [*local.rglob('*.so'), *local.rglob('*.so.*')]
    # Wheel-internal libraries may resolve siblings via their loading parent.
    # Give standalone ldd inspection those existing bundled directories too;
    # this environment is never installed as the application's search path.
    inspect_environment = dict(os.environ)
    inspect_environment['LD_LIBRARY_PATH'] = os.pathsep.join([
        str(local/'lib'), *sorted({str(path.parent) for path in native}),
    ])
    for path in [local/'bin/python3.12', *native]:
        if not path.is_file():
            continue
        linked = subprocess.run(['ldd', str(path)], text=True, capture_output=True, timeout=30, env=inspect_environment)
        try:
            required = dependencies(linked.stdout)
        except ValueError as error:
            raise ValueError(str(path)+': '+str(error)) from error
        for source in required:
            if str(source).startswith('/usr/local/') or source in copied:
                continue
            if OS_LIBS_FROM_BASE:
                # The runtime base is the only licensed provenance for OS
                # libraries. A dependency it does not supply must stop the
                # build; importing Debian package metadata into a
                # non-Debian base would be a false record of what ships.
                if not provided_by_base(source):
                    raise ValueError('Runtime base does not supply native dependency: '+str(source))
                base_required.add(source.name)
                continue
            copy_native(source, root)
            copied.add(source)
            result = subprocess.run(['dpkg-query', '-S', str(source.resolve())], text=True, capture_output=True, timeout=30)
            if result.returncode:
                result = subprocess.run(['dpkg-query', '-S', str(source)], text=True, capture_output=True, timeout=30)
            if result.returncode:
                raise ValueError('OS library lacks package provenance: '+str(source))
            packages.update(row.split(': /')[0] for row in result.stdout.splitlines())
    # Distroless also supplies libc files that aren't direct ldd dependencies
    # (including conversion modules). Overlay the patched package's libraries
    # and its inherited metadata together.
    libc = next((package for package in packages if package.split(':', 1)[0] == 'libc6'), None)
    libc_paths = subprocess.check_output(['dpkg-query', '-L', libc], text=True, timeout=30) if libc else ''
    for path in map(Path, libc_paths.splitlines()):
        if str(path).startswith(('/usr/lib/', '/usr/lib64/', '/lib/', '/lib64/')) and path.is_file():
            copy_native(path, root)
    for package in sorted(packages):
        metadata = subprocess.run(['dpkg-query', '-s', package], check=True, text=True, capture_output=True, timeout=30).stdout
        name = package.split(':', 1)[0]
        metadata_name = name if package == libc else package.replace(':', '_')
        path = root/'var/lib/dpkg/status.d'/metadata_name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(metadata)
        if libc and package == libc:
            shutil.copy2(Path('/var/lib/dpkg/info')/(libc+'.md5sums'), path.parent/'libc6.md5sums')
        copyright_file = Path('/usr/share/doc')/name/'copyright'
        if copyright_file.is_file():
            target = root/'usr/local/share/regime/licenses'/name/'copyright'
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(copyright_file, target)
    if OS_LIBS_FROM_BASE:
        # Audit record: the shipped image resolves these from the pinned base
        # image instead of carrying the build image's (older) copies.
        manifest = root/'usr/local/share/regime/os-libraries-from-base.json'
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps(dict(
            supplied_by='pinned runtime base image',
            libraries=sorted(base_required)), indent=2) + '\n')
    print(json.dumps(dict(packages=sorted(packages), libraries=sorted(map(str, copied)),
                          base_libraries=sorted(base_required))))


if __name__ == '__main__':
    collect()
