"""Build checked development or final-candidate packages without publishing."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
RELEASE_VERSION = '1.6'
RELEASE_NOTES = f'docs/releases/{RELEASE_VERSION}.md'
# Public filenames and the corresponding binary header checks.
TARGETS = {
    'windows': ('Windows_x64', 'zip'),
    'linux': ('Linux_x64', 'tar.gz'),
    'arm64': ('macOS_AppleSilicon', 'zip'),
    'intel': ('macOS_Intel', 'zip'),
}
PACKAGES = {f'StereoFine_{RELEASE_VERSION}_{target}.{ext}': platform_id
            for platform_id, (target, ext) in TARGETS.items()}


def archive_spec(candidate, commit, system, machine, version=RELEASE_VERSION):
    if not candidate:
        return f'StereoFine_{version}-dev_{commit[:8]}_{system}_{machine}', 'zip'
    if version != RELEASE_VERSION:
        raise ValueError(f'Unexpected candidate version: {version}')
    machine = machine.lower()
    if system in ('Windows', 'Linux') and machine in {'amd64', 'x86_64'}:
        key = system.lower()
    elif system == 'macOS' and machine in {'arm64', 'aarch64', 'x86_64'}:
        key = 'intel' if machine == 'x86_64' else 'arm64'
    else:
        raise ValueError(f'Unsupported release target: {system}/{machine}')
    target, extension = TARGETS[key]
    return f'StereoFine_{version}_{target}', 'gztar' if extension == 'tar.gz' else 'zip'


def application_version(root):
    import ast
    values = {}
    for statement in ast.parse((root/'src/stereofine/config.py').read_text('utf-8')).body:
        if isinstance(statement, ast.Assign):
            for target in statement.targets:
                if isinstance(target, ast.Name) and target.id == 'APP_VERSION':
                    values[target.id] = ast.literal_eval(statement.value)
    return values.get('APP_VERSION')


def require_candidate_version(root):
    # Check both displayed versions before downloading or building anything.
    info = (root/'version_info.txt').read_text('utf-8')
    version = RELEASE_VERSION
    numeric = tuple(map(int, version.split('.'))) + (0, 0)
    if (application_version(root) != version
            or any(f"StringStruct('{field}', '{version}')" not in info
                   for field in ('FileVersion', 'ProductVersion'))
            or any(f'{field}={numeric},' not in info for field in ('filevers', 'prodvers'))
            or 'flags=0x0,' not in info):
        raise RuntimeError(f'Expected version {version} in the app and Windows metadata without prerelease flags.')


def run(*arguments):
    subprocess.run([str(a) for a in arguments], cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-helper-build', action='store_true')
    parser.add_argument('--reuse-native-tools', action='store_true',
                        help='Reuse an already prepared complete native tools tree')
    parser.add_argument('--candidate', action='store_true', help='Require final version metadata and build without publishing')
    parser.add_argument('--fixtures', type=Path, default=ROOT/'tests/fixtures/heif')
    args = parser.parse_args()
    if args.candidate:
        require_candidate_version(ROOT)
    version = application_version(ROOT)
    build_kind = 'candidate' if args.candidate else 'development'
    if args.reuse_native_tools:
        cms_name = ('lcms2.dll' if sys.platform == 'win32' else
                    'liblcms2.dylib' if sys.platform == 'darwin' else 'liblcms2.so')
        helper_name = 'StereoFine-HEIF.exe' if sys.platform == 'win32' else 'StereoFine-HEIF'
        for relative in ('lcms/'+cms_name, 'heif/'+helper_name,
                         'heif/BUILD_SOURCES.json', 'heif/BUILD_READER.json'):
            if not (ROOT/'tools'/relative).is_file():
                raise RuntimeError('Prepared native tool is missing: '+relative)
    else:
        run(sys.executable, 'scripts/prepare_lcms.py')
        if not args.skip_helper_build:
            run(sys.executable, 'scripts/prepare_heif.py')
    # Snapshot before PyInstaller touches generated files. Canonical tracked blobs.
    snapshot = ROOT/f'build/{build_kind}-source'
    if snapshot.exists(): shutil.rmtree(snapshot)
    run(sys.executable, 'scripts/package_source.py', snapshot)
    from embed_start_image import embed_start_image
    embedded = embed_start_image(ROOT, ROOT/'build'/f'{build_kind}-embedded-start-image')
    arguments = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
                 '--windowed', '--name', 'StereoFine', '--collect-data', 'customtkinter',
                 '--exclude-module', 'pillow_heif', '--add-data', str(ROOT/'assets')+':assets',
                 '--paths', str(ROOT/'src'), '--paths', str(embedded),
                 '--specpath', f'build/{build_kind}-spec']
    if sys.platform.startswith('linux'):
        arguments += ['--hidden-import', 'PIL._tkinter_finder']
    if sys.platform == 'darwin': arguments += ['--icon', str(ROOT/'assets/stereofine.icns')]
    if sys.platform == 'win32':
        run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', 'StereoFine.spec')
    else:
        run(*arguments, 'StereoFine.py')
    package = ROOT/f'build/{build_kind}-package/StereoFine'
    if package.exists(): shutil.rmtree(package)
    package.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'darwin':
        shutil.copytree(ROOT/'dist/StereoFine.app', package/'StereoFine.app', symlinks=True)
        executable_root = package/'StereoFine.app/Contents/MacOS'
        tools_root = package/'StereoFine.app/Contents/Resources/tools'
        tools_root.mkdir(parents=True, exist_ok=True)
        (executable_root/'tools').symlink_to('../Resources/tools', target_is_directory=True)
    else:
        shutil.copytree(ROOT/'dist/StereoFine', package)
        executable_root = package
        tools_root = executable_root/'tools'
    shutil.copytree(ROOT/'tools/heif', tools_root/'heif', symlinks=sys.platform == 'darwin')
    # Build CI supplies the official ExifTool tree before calling this script.
    for path in (ROOT/'tools').iterdir():
        if path.name == 'heif': continue
        target = tools_root/path.name
        if path.is_dir(): shutil.copytree(path, target)
        else: shutil.copy2(path, target)
    shutil.copy2(ROOT/'THIRD_PARTY_NOTICES.md', package/'THIRD_PARTY_NOTICES.md')
    shutil.copytree(ROOT/'licenses', package/'licenses')
    python_license = next((path for path in (
        Path(sys.base_prefix)/'LICENSE.txt',
        Path(sys.base_prefix)/'LICENSE',
        Path(sysconfig.get_path('stdlib'))/'LICENSE.txt',
    ) if path.is_file()), None)
    if python_license is None:
        raise RuntimeError('The build Python installation is missing its runtime license.')
    shutil.copy2(python_license, package/'licenses/Python-3.12.10-LICENSE.txt')
    shutil.copytree(snapshot, package/'Source')
    run(sys.executable, 'scripts/package_source.py', '--verify', package/'Source')
    if args.candidate and sys.platform == 'darwin':
        info = package/'StereoFine.app/Contents/Info.plist'
        data = plistlib.loads(info.read_bytes())
        data.update(CFBundleShortVersionString=version, CFBundleVersion=version+'.0',
                    CFBundleIdentifier='org.stereotools.stereofine')
        info.write_bytes(plistlib.dumps(data))
        run('codesign', '--force', '--deep', '--sign', '-', package/'StereoFine.app')
        run('codesign', '--verify', '--deep', '--strict', package/'StereoFine.app')
    executable = executable_root/('StereoFine.exe' if sys.platform == 'win32' else 'StereoFine')
    report = ROOT/f'build/{build_kind}-input-check.json'
    run(executable, '--check-inputs', report, args.fixtures.resolve())
    checked = json.loads(report.read_text('utf-8'))
    if not checked['ok']: raise RuntimeError('Packaged inputs failed')
    expected_image = hashlib.sha256((ROOT/'assets/stereofine.jpg').read_bytes()).hexdigest()
    if checked['start_image']['sha256'] != expected_image:
        raise RuntimeError('Embedded start image differs from the original JPEG')
    if not all(row.get('metadata_success', True) for row in checked['checks']):
        raise RuntimeError('Packaged metadata export failed')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    from portable_layout import install
    install(package)
    marker = 'BUILD_INFO.txt' if args.candidate else 'DEVELOPMENT_BUILD.txt'
    (package/marker).write_text(
        f'StereoFine {version}\nCommit: {commit}\nPlatform: {platform.system()} {platform.machine()}\n'
        'Build checks and SHA-256 manifest accompany the release.\n', 'utf-8')
    label = {'win32': 'Windows', 'darwin': 'macOS'}.get(sys.platform, 'Linux')
    name, archive_format = archive_spec(args.candidate, commit, label, platform.machine(), version)
    output = ROOT/'release'; output.mkdir(exist_ok=True)
    if args.candidate and sys.platform == 'darwin':
        archive = output/(name+'.zip')
        run('ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', package, archive)
    else:
        archive = Path(shutil.make_archive(str(output/name), archive_format, package.parent, 'StereoFine'))
    from package_guard import verify
    verify(archive)
    archive.with_name(archive.name+'.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n', 'utf-8')
    if args.candidate:
        from package_source import committed_sources
        from verify_release_packages import verify_archive
        _, expected = committed_sources()
        expected['SOURCE_COMMIT.txt'] = (commit+'\n').encode()
        verified = verify_archive(archive, PACKAGES[archive.name], expected)
        with tempfile.TemporaryDirectory(prefix='sf-extracted-release-') as temporary:
            destination = Path(temporary)
            if sys.platform == 'darwin':
                run('ditto', '-x', '-k', archive, destination)
            else:
                shutil.unpack_archive(archive, destination)
            extracted = destination/'StereoFine'
            executable = (extracted/'StereoFine.app/Contents/MacOS/StereoFine' if sys.platform == 'darwin'
                          else extracted/('StereoFine.exe' if sys.platform == 'win32' else 'StereoFine'))
            extracted_report = ROOT/'build/candidate-extracted-input-check.json'
            subprocess.run([str(executable), '--check-inputs', str(extracted_report), str(args.fixtures.resolve())],
                           cwd=extracted, check=True)
            if json.loads(extracted_report.read_text('utf-8')) != checked:
                raise RuntimeError('Extracted application differs from the pre-archive input checks')
            for language in ('de', 'en'):
                settings = executable.parent/'settings.json'
                settings.write_text(json.dumps({'language': language}), encoding='utf-8')
                evidence = ROOT/f'build/candidate-batch-{language}.json'
                batch_check = [str(executable), '--check-batch-display', str(evidence)]
                if sys.platform.startswith('linux'):
                    batch_check = ['xvfb-run', '-a', *batch_check]
                process = subprocess.run(batch_check, cwd=extracted, timeout=360)
                result = json.loads(evidence.read_text('utf-8'))
                if process.returncode or not result.get('ok') or result.get('language') != language:
                    raise RuntimeError(f'Extracted batch check failed ({language}): {result}')
                settings.unlink(missing_ok=True)
            command = [str(executable)]
            if sys.platform.startswith('linux'):
                command = ['xvfb-run', '-a', *command]
            with (ROOT/'build/candidate-startup.log').open('wb') as log:
                process = subprocess.Popen(command, cwd=extracted, stdout=log, stderr=log,
                                           start_new_session=sys.platform.startswith('linux'))
                try:
                    deadline = time.monotonic()+6
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            raise RuntimeError('Extracted GUI exited during startup; see candidate-startup.log')
                        time.sleep(.2)
                    verified.update(extracted_input_checks=True, gui_startup_survived_seconds=6)
                finally:
                    if process.poll() is None:
                        if sys.platform.startswith('linux'):
                            import signal
                            os.killpg(process.pid, signal.SIGTERM)
                        else:
                            process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
        (ROOT/'build/candidate-archive-check.json').write_text(json.dumps(verified, indent=2)+'\n', 'utf-8')
    print(f'{build_kind.capitalize()} artifact:', archive)


if __name__ == '__main__': main()

