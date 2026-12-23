# Changelog

## [0.2.1](https://github.com/z1qmi/Unfurlix-Extractor/releases/tag/v0.2.1) · 2026-12-23

- Accept zero-byte files, including entire DLC packs of empty markers, when each file matches its source length.
- Check extracted paths and lengths before publishing the result. A failed verification retains the work folder.
- Show distinct NSTool warnings and errors with sensitive fields redacted.

## [0.2.0](https://github.com/z1qmi/Unfurlix-Extractor/releases/tag/v0.2.0) · 2026-12-23

- Open NSZ and XCZ directly through the file pickers or drag and drop. Mix compressed and ordinary packages in one job.
- Restore compressed members locally with content ID verification, disk checks, byte counts and cancellation. Existing cleanup settings apply.
- Support solid Zstandard and NCZBLOCK v2 type 1 blocks up to 64 MiB. Standalone NCZ files are unsupported.

## [0.1.2](https://github.com/z1qmi/Unfurlix-Extractor/releases/tag/v0.1.2) · 2026-12-19

DLC files now go under `dlc/<TitleID>/romfs/`. Packs with multiple Data indices retain separate index folders above each `romfs`. Existing extractions are unchanged.

## [0.1.1](https://github.com/z1qmi/Unfurlix-Extractor/releases/tag/v0.1.1) · 2026-12-13

Renamed the app, executable and project to Unfurlix Extractor. The app uses a new settings folder. Select your key and input paths again when updating from v0.1.0. Existing settings and extracted files stay in place.

## [0.1.0](https://github.com/z1qmi/Unfurlix-Extractor/tree/v0.1.0) · 2026-12-13

First Windows x64 release.

- Bundled NSTool v1.9.2 compiled from jakcron’s source.
- File pickers and drag and drop for NSP, XCI and individual NCA files.
- Metadata checks for base, update and DLC compatibility, with separate RomFS and ExeFS options.
- Patch merging, automatic ticket handling and DLC output by title ID.
- Local key selection, saved preferences, two themes, live log, cancellation and elapsed time.
- Disk space checks and output verification before optional cleanup.

Generated test archives passed. Retail archives, real tickets and large multi-program dumps remain unverified.
