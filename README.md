# Unfurlix Extractor

Extract RomFS, ExeFS and DLC from your own Nintendo Switch dumps on Windows x64. Unfurlix Extractor includes [NSTool v1.9.2](https://github.com/jakcron/nstool/tree/v1.9.2) in a portable app. No command line or separate installation is required.

**[Download v0.2.1 for Windows x64](https://github.com/z1qmi/Unfurlix-Extractor/releases/download/v0.2.1/Unfurlix-Extractor-v0.2.1-windows-x64.zip)** · [SHA-256 checksum](https://github.com/z1qmi/Unfurlix-Extractor/releases/download/v0.2.1/Unfurlix-Extractor-v0.2.1-windows-x64.zip.sha256) · [Release notes](https://github.com/z1qmi/Unfurlix-Extractor/releases/tag/v0.2.1) · [Changelog](CHANGELOG.md) · [Testing](TESTING.md)

> **Early release.** All 32 tests passed using synthetic inputs. Retail archives, real tickets and multi-gigabyte packages remain unverified. Use trusted local dumps and keys you are authorized to use. No keys, tickets or archive contents are included.

![Unfurlix Extractor showing input files, filesystem options and the extraction log](docs/extractor.png)

[View the light theme](docs/light.png)

## Supported inputs

| Format | How Unfurlix handles it |
| --- | --- |
| `.nsp` | Reads the package and identifies the base, update or DLC from metadata. |
| `.xci` | Reads the secure partition only. |
| `.nsz`, `.xcz` | Automatically restores compressed entries locally and verifies their content IDs. XCZ uses only the secure partition. |
| `.nca` | Reads an individual archive. Place it in the field that matches its role. |

You can mix formats in a single job. For example, select an XCZ base, an NSZ update and both NSP and NSZ DLC. The portable app includes the decompressor.

## First run

1. Extract the Windows x64 ZIP and open **Unfurlix Extractor.exe**. The build is unsigned. The source code ZIP is for developers.
2. Open **Settings** and choose your **prod.keys** file.
3. Select your **title.keys** if needed, particularly for a loose NCA without a ticket. The theme button changes the appearance immediately.
4. Go **Back to extraction**. Select an NSP, NSZ, XCI or XCZ base, optionally add an update, and use **Add** to select multiple DLCs. To work on a single NCA, select it as the base. To remove a DLC, select it and press **Remove** or Delete. Clear old optional selections before switching to a different base package.
5. Pick a local destination, select RomFS, ExeFS or both, and choose whether to remove temporary extraction files after success. Keep the destination short and outside synced folders. Leave space for both unpacked archives and extracted content.
6. Click **Start extraction**. Watch the log, elapsed time and activity indicator. File counts come from NSTool. Large files can take a long time between log entries. Click **Cancel** to stop the job. Click **Open folder** after success.

Drag a group of files onto the window or target the base, update or DLC field. The names appear in drop order. Package roles are determined when you start the job, even if packages are out of order. A folder dropped on the window sets the output path. A loose NCA has no package CNMT, so place it in its intended field.

### Large NSZ and XCZ files

**The 64 MiB limit applies to each block in block-compressed data.** A 10 GB package can fit within this limit because it can contain thousands of smaller blocks. Solid compression uses a stream instead. See [format limits](#troubleshooting-and-limits) for details.

Allow space for compressed entries, restored archives and the final output. The initial estimate uses the input sizes. Unfurlix checks free space again as it reads the expanded sizes. During restoration, the log reports byte counts for large entries. The activity indicator shows that the job is running.

## Output and verification

The top-level name comes from the base file name without the extension. For example, `Sample.nsp` produces the following layout when both filesystems and DLC are selected.

```text
Sample/
  exefs/
  romfs/
  dlc/
    0100000000AB1001/romfs/
    0100000000AB1002/romfs/
```

Existing folders are preserved. Repeated runs add a numeric suffix such as `Sample (2)`. Extra Program indices go under `programs/<index>`. DLC Data content is exported separately whenever a DLC is supplied, even for an ExeFS-only base job. If a DLC has multiple Data indices, each gets its own `dlc/<TitleID>/<index>/romfs/` folder to prevent file collisions.

For a single-index pack extracted with v0.1.1, move its loose contents into a new `romfs` folder inside its title ID folder, or extract again with v0.2.1. Existing output is never migrated automatically.

The app compares each requested filesystem with NSTool's tree, checks for missing, unexpected or colliding file paths and compares each file’s length with its source. Zero-byte files are valid when the source length is zero, including DLC made entirely of empty markers. It checks referenced NCA sizes against package metadata. These checks do not authenticate the dump or perform a byte-for-byte integrity check of every extracted file.

## Local data and recovery

- Settings live at `%LOCALAPPDATA%\Unfurlix Extractor\settings.json`. They store file paths, selections and theme. Closing the app and removing that file resets preferences. The portable EXE can be moved. Preferences stay with the Windows account.
- PyInstaller unpacks the built-in backend into its private runtime directory on launch. QProcess uses that exact location. The app ignores any previous executable path and discards it on the next settings save. It does not download files or send telemetry. The log shows distinct NSTool warnings and errors with sensitive fields redacted. It excludes raw process output and command lines.
- NSTool reads the specified production keyset and package tickets. Its v1.9.2 title key lookup uses `HOME/.switch/title.keys`. A selected file already at that location is used directly. Other title key files are copied into a temporary local profile under `%LOCALAPPDATA%\Unfurlix-*` for the job. This profile is removed on normal completion, failure or cancellation, independently of the extraction cleanup option. An abrupt termination may leave it behind. Keep all paths on private local drives.
- Work is staged in a unique `.unfurlix-*` folder under the destination. It can contain **tickets, compressed members with sensitive section data, unpacked NCAs and plaintext files**. Do not share it. Failed and cancelled jobs retain this directory for inspection. With cleanup disabled, successful runs retain it too. After the job stops you can remove that specific work folder manually. A verified result is renamed into place before optional cleanup. Cancelling during final cleanup cannot undo a published result.
- The initial disk check looks for the total input size plus space for unpacking containers and 64 MiB of headroom. Before restoring each NCZ member it checks for twice its expanded size and the same headroom. It checks again before extracting each filesystem. This estimate can be conservative, particularly for XCI or single-partition jobs, and cannot predict every filesystem overhead.

## How it works

The backend checks `--help` on each job. The official v1.9.2 Windows binary exits with status 1 for help. Supported options were checked against that binary and [the matching source](https://github.com/jakcron/nstool/tree/v1.9.2/src).

1. A worker thread owns QProcess and passes arguments as separate strings. NSTool uses `--fstree` and `-x` to read the NSP or NSZ root and the XCI secure partition. The built-in XCZ reader uses the secure partition table directly. For compressed members, Unfurlix restores the original NCA and compares the first 16 bytes of its SHA-256 digest with its content ID.
2. It locates Meta NCAs, checks their headers and reads the extracted binary CNMT records. Application, Patch and AddOnContent records identify roles. Their content IDs and offsets identify Program and Data archives. The highest supplied version per title is used. A job must identify one base application.
3. The backend checks related title IDs, patch version, Program indices and NCA Program IDs. It checks the base independently and passes the base and patch tickets together via repeated `--tik` options when using `--basenca`. A merge error stops publication. The app never silently substitutes the unpatched base.
4. It uses `--showlayout` and `--fstree` to identify RomFs and PartitionFs partitions. ExeFS requires a root `main` or `main.npdm`. It passes the discovered virtual paths to `-x`. An unreadable-partition warning can fail the job even if NSTool exits normally.

## Troubleshooting and limits

- **Cannot access the base or patch** — Try the base alone. Check that both dumps are complete and from the same application, that your keys cover both key generations, and that both tickets or the corresponding title keys are available. Prefer packaged inputs when available. NSTool v1.9.2 does not import personalised tickets. Use your own matching title keys if required.
- **Missing metadata or ambiguous filesystems** — Use an intact NSP, NSZ, XCI or XCZ with standard content-ID file names. Only the secure partition of XCI and XCZ files is used. Packages with multiple base applications, sparse storage and split dumps are unsupported. A requested filesystem with no files or an ambiguous layout fails safely.
- **Loose NCAs** — Program archives support filesystem selection. A standalone Data or Control archive needs RomFS enabled. A Meta archive exports metadata under `metadata/`. For loose updates, use the update field with the correct base. Program IDs can be checked, but package version or role cannot be proven without CNMT. Loose DLC identification uses the standard title ID range. A DLC with a nonstandard ID should be supplied in its original package.
- **Compressed format limits** — Solid Zstandard streams support a window of up to 256 MiB. NCZBLOCK v2 type 1 supports block sizes from 16 KiB to 64 MiB. Use standard content-ID names. Loose NCZ files, larger blocks and nonstandard layouts are unsupported. A content ID mismatch stops extraction.
- **Path or write errors** — Try a short local destination with write access. Spaces are supported. Windows-reserved characters, case collisions, very long paths, unusual name encodings and names that conflict with NSTool's indented tree output may fail. The tree is kept in memory during inspection, so very large file counts use more RAM.
- **Scope of testing** — See [TESTING.md](TESTING.md). This build was tested only with generated archives.

## Development

These developer steps are unnecessary for the portable app. For a fresh checkout, use Windows x64 with Python 3.12, Git and the [LLVM-MinGW 20261202 UCRT x86_64 toolchain](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261202). Adjust the compiler folder below. The native build fetches [jakcron’s pinned commit](https://github.com/jakcron/nstool/commit/e89ea84bd70c11b67ebec9153fb4a446f18a9d3d) and its five submodules, compiles them and places the result in `unfurlix/native/nstool.exe`. The binary is excluded from Git. The script also accepts an existing clean checkout via `--source`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build_nstool.py --compiler "C:\Tools\llvm-mingw-20261202-ucrt-x86_64\bin"
.\.venv\Scripts\python.exe main.py
```

To run the automated tests with generated inputs, use the same environment after building NSTool.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

To build the windowed portable executable, run the following. The result is `dist\Unfurlix Extractor.exe`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_windows.py
.\.venv\Scripts\python.exe package_release.py
```

The packaging script runs the startup and decompression checks, verifies the embedded backend and license files and creates a ZIP with a SHA-256 checksum under `release/`.

The Qt window and settings live in `unfurlix/window.py`, `style.py` and `settings.py`. `worker.py` manages the background thread, `backend.py` owns process calls, `metadata.py` parses reports and metadata, `compression.py` handles XCZ partitions and NCZ restoration, and `extraction.py` stages and verifies jobs.

## Contributors

- [@z1qmi](https://github.com/z1qmi) — Project creator and maintainer. Defined the extraction workflow and feature requirements.
- [@codex](https://github.com/codex) — OpenAI coding agent. Implemented the Windows app, automated tests and release tooling.

## Thanks

Thanks to [nicoboss and NSZ contributors](https://github.com/nicoboss/nsz) for the compression format and reference implementation. Thank you to [jakcron](https://github.com/jakcron) for [NSTool](https://github.com/jakcron/nstool), which reads and extracts the archives. The build script instruments a temporary copy of v1.9.2 to report source file sizes. Rebuild the bundled backend when upgrading a source checkout from v0.2.0. Thanks also to the contributors to Qt for Python, PyInstaller and the libraries listed in the [third-party notices](notices/README.md).

## Contributing and licensing

See [Contributing](CONTRIBUTING.md) for tests and bug reports. Never post keys, tickets, source archives or work folders. For sensitive issues, follow the [security reporting instructions](SECURITY.md).

Unfurlix Extractor is released under the [MIT License](LICENSE). NSTool and other bundled components retain their own licenses, also available in **Settings → Third-party notices**. This is an independent project with no affiliation with Nintendo.
