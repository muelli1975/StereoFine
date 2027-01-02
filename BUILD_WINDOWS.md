# Building StereoFine 1.6 on Windows

Use a clean checkout of the intended commit on Windows x64 with 64-bit Python 3.12.10, Git, PowerShell and the GitHub CLI. The build downloads pinned dependencies and native sources. Run the following in the repository root with GitHub CLI read access to public releases.

```powershell
python scripts/restore_exiftool.py
python scripts/prepare_lcms.py
.\build_windows.ps1
```

The first command verifies the earlier 1.4 archive and restores only the pinned ExifTool 13.59 distribution. LittleCMS is needed by the tests. The PowerShell script recreates the build environment, installs the dependencies in `requirements-build.txt`, runs tests, builds the separate HEIF reader and packages `StereoFine.py` with `StereoFine.spec`. Use the repository checkout for a full build. The portable source snapshot omits development tests and CI workflows.

## Files and verification

- `dist/StereoFine/` contains the executable, runtime, native tools, both guides, licenses and the source snapshot.
- `release/StereoFine_1.6_Windows_x64.zip` contains that complete folder. Keep the files together.
- `release/SHA256SUMS.txt` records the SHA-256 of the ZIP. Compare it with `Get-FileHash -Algorithm SHA256 release/StereoFine_1.6_Windows_x64.zip`.
- `Source/SOURCE_COMMIT.txt` identifies the source revision inside the package. The version notes are in `Source/docs/releases/1.6.md`.

The build checks the staging folder and the finished ZIP against the reviewed package inventory. Extract the archive into a new writable directory before testing. Keep original images and their `_stereofine` folder backed up when comparing versions.

## GitHub Actions

The regular Windows test in `windows-ui04.yml` runs the PowerShell build and exercises the extracted EXE. The test artifact contains the unchanged application ZIP, its checksum and build identity. The separate UI evidence artifact contains test results only.

For all four platforms, `release-16.yml` calls `validate-development.yml` with candidate mode enabled. It stages the checked files and tests them on native desktops. This workflow has read-only repository permissions. No tag or release is created. A public release requires separate authorization and successful native checks of the exact archives being distributed. Historical maintenance workflows apply to their original versions only.

## Manual Windows checks

1. Start the extracted EXE and check the first visible window, title bar and icon.
2. Open F1 and Output options in German and English. Check that the selected values remain visible.
3. Load a stereo pair, align it, inspect the near and far markers and browse forward and back.
4. Save the selected SBS format. Check that anaglyph and cross-eye export choices work independently of preview mode. Check suffixes and metadata.
5. Confirm that a successful save plays the ready sound once. Cancel a job and check that the controls become available again.
6. Close and reopen the program. Check that saved preferences and pair adjustments are retained.
