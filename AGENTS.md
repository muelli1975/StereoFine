# Repository guidance

Before changing GUI appearance, labels, interaction, previews, output paths,
or supplied assets, read [DESIGN_STANDARD_STEREOTOOLS.txt](DESIGN_STANDARD_STEREOTOOLS.txt).
It defines the shared Stereo-Tool standard and explicit per-project differences.

Check the actual current implementation and distinguish agreed targets from
implemented and verified behavior. Preserve this project's processing math and
working workflows; documentation changes do not authorize unrelated runtime changes.
Keep user-supplied assets byte-for-byte unless the user explicitly requests conversion.
When revising the shared standard, synchronize the identical version in all five
repositories: StereoFine, SplatTricia, AnaChroma, Freeda, and AnaglyphBatch.

Public repository text uses English: the default README, changelog, release
titles and release notes. Keep localized documentation explicitly separate
(e.g. README_DE.md); README.md and README_EN.md must agree. Do not copy German
internal investigation or maintenance notes into a public release. Before
publishing, check language, version labels, download filenames and links against
the existing repository convention.

## Agreed decisions and application startup

Treat Christoph's explicit decisions as requirements for implementation, test builds and releases. Preserve their intent when choosing tools or languages. Before editing, check the relevant agreements. Before building, check the actual diff, entry point and build command against them. If a concrete technical obstacle requires a departure, explain the conflict and obtain Christoph's agreement before implementing it.

Use the existing Windows PyInstaller workflow (`build_windows.ps1` and `StereoFine.spec` for the portable build). Introducing an additional application starter, wrapper or bootstrap process requires Christoph's prior agreement in any language.
