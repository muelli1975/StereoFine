"""Publish the tested 1.5 archives with verified SHA-256 values and bilingual notes."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

from release_checksums import ARCHIVES, write_manifest


def gh(*arguments):
    return subprocess.check_output(['gh', *map(str, arguments)], text=True).strip()


def main():
    if not all(name.startswith('StereoFine_1.5_') for name in ARCHIVES):
        raise RuntimeError('This historical publisher requires the 1.5 package set.')
    directory = Path('release')
    manifest = write_manifest(directory)
    repo = os.environ['GITHUB_REPOSITORY']
    commit = os.environ['GITHUB_SHA']
    tag = 'v1.5'
    base = f'https://github.com/{repo}/releases/download/{tag}'
    sums = {name: digest for digest, name in (line.split() for line in manifest.read_text().splitlines())}
    rows = [f'| [{name}]({base}/{name}) | `{sums[name]}` |' for name in ARCHIVES]
    notes = Path('docs/releases/1.5.md').read_text(encoding='utf-8').rstrip()
    notes += '\n\n## Downloads · SHA-256\n\n| Datei / File | SHA-256 |\n| --- | --- |\n'
    notes += '\n'.join(rows) + f'\n\n[Prüfsummen / Checksums]({base}/SHA256SUMS.txt).\n'
    notes_file = Path('build/release-notes.md')
    notes_file.parent.mkdir(exist_ok=True)
    notes_file.write_text(notes, encoding='utf-8')
    sums[manifest.name] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    api = f'repos/{repo}/releases'
    releases = json.loads(gh('api', api, '--paginate', '--slurp'))
    existing = next((release for page in releases for release in page if release['tag_name'] == tag), None)
    if existing is None:
        gh('release', 'create', tag, '--repo', repo, '--target', commit, '--draft',
           '--title', 'StereoFine 1.5', '--notes-file', notes_file)
        release_id = gh('release', 'view', tag, '--repo', repo, '--json', 'databaseId', '--jq', '.databaseId')
    else:
        if existing['target_commitish'] != commit or existing['body'].strip() != notes.strip():
            raise RuntimeError('A different release already uses v1.5')
        release_id = existing['id']
    release = json.loads(gh('api', f'{api}/{release_id}'))
    assets = {asset['name']: asset for asset in release['assets']}
    if assets.keys() - sums.keys():
        raise RuntimeError('Unexpected files on the release')
    for name, digest in sums.items():
        if name in assets:
            if assets[name]['digest'] != 'sha256:' + digest:
                raise RuntimeError(f'Existing asset differs: {name}')
        elif release['draft']:
            gh('release', 'upload', tag, directory/name, '--repo', repo)
    release = json.loads(gh('api', f'{api}/{release_id}'))
    if {a['name']: a['digest'] for a in release['assets']} != {n: 'sha256:'+d for n,d in sums.items()}:
        raise RuntimeError('Uploaded assets differ from tested files')
    if release['draft']:
        gh('release', 'edit', tag, '--repo', repo, '--draft=false', '--latest')
    published = json.loads(gh('api', api+'/latest'))
    tag_sha = gh('api', f'repos/{repo}/git/ref/tags/{tag}', '--jq', '.object.sha')
    if published['id'] != int(release_id) or published['prerelease'] or tag_sha != commit:
        raise RuntimeError('Published version or tag differs from the checked commit')
    print(published['html_url'])


if __name__ == '__main__':
    main()
