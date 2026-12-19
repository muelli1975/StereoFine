"""Recover the pinned ExifTool distribution from a verified StereoFine 1.4 archive."""
import hashlib
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

WINDOWS = sys.platform == 'win32'
PACKAGE = ('StereoFine_1.4_Windows_x64.zip' if WINDOWS else 'StereoFine_1.4_Linux_x64.tar.gz')
def recover(package, digest):
    with package.open('rb') as src:
        if hashlib.file_digest(src, 'sha256').hexdigest() != digest.removeprefix('sha256:'):
            raise ValueError('Previous release checksum mismatch')
    archive = zipfile.ZipFile(package) if WINDOWS else tarfile.open(package)
    with archive:
        for entry in archive.infolist() if WINDOWS else archive:
            if entry.is_dir() if WINDOWS else not entry.isfile():
                continue
            path = PurePosixPath(entry.filename if WINDOWS else entry.name)
            if path.parts[:2] != ('StereoFine','tools') or '..' in path.parts:
                continue
            if len(path.parts)<3 or path.parts[2] not in ('exiftool','exiftool.exe','exiftool_files','lib','EXIFTOOL_README'):
                continue
            target=Path(*path.parts[1:])
            target.parent.mkdir(parents=True,exist_ok=True)
            with (archive.open(entry) if WINDOWS else archive.extractfile(entry)) as source, target.open('wb') as out:
                shutil.copyfileobj(source,out)
    if not WINDOWS:Path('tools/exiftool').chmod(0o755)
    cmd=['tools/exiftool.exe'] if WINDOWS else ['perl','tools/exiftool']
    if subprocess.check_output([*cmd,'-ver'],text=True).strip()!='13.59':
        raise ValueError('Unexpected ExifTool version')

if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as folder:
        digest = subprocess.check_output(['gh','api','repos/muelli1975/StereoFine/releases/tags/v1.4','--jq',
             f'.assets[] | select(.name == "{PACKAGE}") | .digest'],text=True).strip()
        subprocess.run(['gh','release','download','v1.4','-R','muelli1975/StereoFine','-p',PACKAGE,'-D',folder],check=True)
        recover(Path(folder)/PACKAGE, digest)
