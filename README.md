# Unfurlix Extractor

Unfurlix Extractor includes [NSTool v1.9.2](https://github.com/jakcron/nstool/tree/v1.9.2) inside one portable Windows x64 executable. You supply only the local dumps and key files you are authorized to use.

## First run

1. Open **Unfurlix Extractor.exe**. It includes Python, PySide6 and NSTool. The build is unsigned and requires no installation.
2. Open **Settings** and choose your **prod.keys** file.
3. Select your **title.keys** if needed, particularly for a loose NCA without a ticket. The theme button changes the appearance immediately.
4. Go **Back to extraction**. Select an NSP or XCI base, optionally add an update, and use **Add** to select multiple DLCs. To work on a single NCA, select it as the base. To remove a DLC, select it and press **Remove** or Delete. Clear old optional selections before starting a new game.
5. Pick a local destination, select RomFS, ExeFS or both, and choose whether to remove temporary extraction files after success. Keep the destination short and outside synced folders. Leave space for both unpacked archives and extracted content.
6. Click **Start extraction**. Watch the log, elapsed time and activity indicator. File counts come from NSTool. Large files can take a long time between log entries. Click **Cancel** to stop the job. Click **Open folder** after success.

Drag a group of files onto the window or target the base, update or DLC field. The names appear in drop order. Package roles are determined when you start the job, even if packages are out of order. A folder dropped on the window sets the output path. A loose NCA has no package CNMT, so place it in its intended field.

## Output and verification

The top-level name comes from the base file name without the extension. For example, `Game Name.nsp` produces the following layout when both filesystems and DLC are selected.

```text
Game Name/
  exefs/
  romfs/
  dlc/
    0100000000AB1001/
    0100000000AB1002/
```

Existing folders are preserved. Repeated runs add a numeric suffix such as `Game Name (2)`. Extra Program indices go under `programs/<index>`. DLC Data content is exported separately whenever a DLC is supplied, even for an ExeFS-only base job. Multiple Data indices within a DLC get subfolders.

The app compares each requested filesystem with NSTool's tree, checks that expected paths exist and rejects an all-empty result or colliding names. It checks referenced NCA sizes against package metadata. These checks do not authenticate the dump or perform a byte-for-byte integrity check of every extracted file.

## Local data and recovery

- Settings live at `%LOCALAPPDATA%\Unfurlix Extractor\settings.json`. They store file paths, selections and theme. Closing the app and removing that file resets preferences. The portable EXE can be moved. Preferences stay with the Windows account.
- PyInstaller unpacks the built-in backend into its private runtime directory on launch. QProcess uses that exact location. The app ignores any previous executable path and discards it on the next settings save. It does not download files or send telemetry. Raw NSTool output, key values, command lines and ticket contents are excluded from the UI log.
- NSTool reads the specified production keyset and package tickets. Its v1.9.2 title key lookup uses `HOME/.switch/title.keys`. A selected file already at that location is used directly. Other title key files are copied into a temporary local profile under `%LOCALAPPDATA%\Unfurlix-*` for the job. This profile is removed on normal completion, failure or cancellation, independently of the extraction cleanup option. An abrupt termination may leave it behind. Keep all paths on private local drives.
- Work is staged in a unique `.unfurlix-*` folder under the destination. It can contain **tickets, unpacked NCAs and plaintext files**. Do not share it. Failed and cancelled jobs retain this directory for inspection. With cleanup disabled, successful runs retain it too. After the job stops you can remove that specific work folder manually. A verified result is renamed into place before optional cleanup. Cancelling during final cleanup cannot undo a published result.
- The disk check reserves the total input size plus space for unpacking containers and 64 MiB of headroom. It checks again before extracting each filesystem. This estimate can be conservative, particularly for XCI or single-partition jobs, and cannot predict every filesystem overhead.

## How it works

The backend checks `--help` on each job. The official v1.9.2 Windows binary exits with status 1 for help. Supported options were checked against that binary and [the matching source](https://github.com/jakcron/nstool/tree/v1.9.2/src).

1. A worker thread owns QProcess and passes arguments as separate strings. The backend inspects NSP as PFS and XCI as XCI. It uses `--fstree` and `-x` for the NSP root or XCI secure partition.
2. It locates Meta NCAs, checks their headers and reads the extracted binary CNMT records. Application, Patch and AddOnContent records identify roles. Their content IDs and offsets identify Program and Data archives. The highest supplied version per title is used. A job must identify one base application.
3. The backend checks related title IDs, patch version, Program indices and NCA Program IDs. It checks the base independently and passes the base and patch tickets together via repeated `--tik` options when using `--basenca`. A merge error stops publication. The app never silently substitutes the unpatched base.
4. It uses `--showlayout` and `--fstree` to identify RomFs and PartitionFs partitions. ExeFS requires a root `main` or `main.npdm`. It passes the discovered virtual paths to `-x`. An unreadable-partition warning can fail the job even if NSTool exits normally.

## Troubleshooting and limits

- **Cannot access the base or patch** — Try the base alone. Check that both dumps are complete and from the same application, that your keys cover both key generations, and that both tickets or the corresponding title keys are available. Prefer packaged inputs when available. NSTool v1.9.2 does not import personalised tickets. Use your own matching title keys if required.
- **Missing metadata or ambiguous filesystems** — Use an intact NSP/XCI with standard content-ID file names. Only the secure XCI partition is used. Multi-game packages, sparse storage, compressed NSZ/XCZ, and split dumps are unsupported. An empty or ambiguous requested filesystem fails safely.
- **Loose NCAs** — Program archives support filesystem selection. A standalone Data or Control archive needs RomFS enabled. A Meta archive exports metadata under `metadata/`. For loose updates, use the update field with the correct base. Program IDs can be checked, but package version or role cannot be proven without CNMT. Loose DLC identification uses the standard title ID range. A DLC with a nonstandard ID should be supplied in its original package.
- **Path or write errors** — Try a short local destination with write access. Spaces are supported. Windows-reserved characters, case collisions, very long paths, unusual name encodings and names that conflict with NSTool's indented tree output may fail. The tree is kept in memory during inspection, so very large file counts use more RAM.
- **Scope of testing** — See [TESTING.md](TESTING.md). The tests used generated content. No commercial game, including Zelda TOTK 1.4.3, was used to validate this build.

## Development

These developer steps are unnecessary for the portable app. For a fresh checkout, use Windows x64 with Python 3.12, Git and the [LLVM-MinGW 20261202 UCRT x86_64 toolchain](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261202). Adjust the compiler folder below. The native build fetches [jakcron’s pinned commit](https://github.com/jakcron/nstool/commit/e89ea84bd70c11b67ebec9153fb4a446f18a9d3d) and its five submodules, compiles them and places the result in `unfurlix/native/nstool.exe`. The binary is excluded from Git. The script also accepts an existing clean checkout via `--source`.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe build_nstool.py --compiler "C:\Tools\llvm-mingw-20261202-ucrt-x86_64\bin"
.\.venv\Scripts\python.exe main.py
```

To build the windowed portable executable, run the following. The result is `dist\Unfurlix Extractor.exe`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe build_windows.py
```

The Qt window and settings live in `unfurlix/window.py`, `style.py` and `settings.py`. `worker.py` manages the background thread, `backend.py` owns process calls, `metadata.py` parses reports and metadata, and `extraction.py` stages and verifies jobs.

The built-in backend uses jakcron’s unmodified NSTool v1.9.2 source. See [third-party notices](notices/README.md) or open **Settings → Third-party notices** for the licenses.
