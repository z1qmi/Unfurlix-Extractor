# Verification record

Tested on Windows x64 with Python 3.12.10, PySide6 Essentials 6.12.1, PyInstaller 6.22.3 and NSTool v1.9.2 compiled locally from jakcron’s unmodified commit `e89ea84bd70c11b67ebec9153fb4a446f18a9d3d` and pinned submodules. No commercial games or console keys were used.

## v0.1.2 results

All 21 tests passed, including ten integration tests. The updated merge test checks that each of two DLC packs has its own `romfs/note.txt` and no loose copy or ExeFS folder. A new test checks that selecting ExeFS alone for the base game still exports DLC RomFS. These tests use synthetic data. FE3H Recomp and retail DLC have not been tested.

## v0.1.1 results

**20 tests passed** using the built-in backend. Eleven local tests cover preferences, rejection of legacy executable preferences and dropped executables, GUI selections and drag/drop, cancellation during a process, private profile cleanup, mismatch rejection, disk checks, truncated tables, unsafe paths, missing outputs and unreadable-partition warnings even with a zero exit code.

Nine integration tests cover a real QProcess job with generated NSP containers, two DLCs, encrypted Program NCAs and separate synthetic tickets, XCI secure extraction, existing destinations, standalone NCA title keys, incorrect keys, metadata-based package ordering, inaccessible base handling, incomplete packages and GUI completion and cancellation. Several checks share one test.

The fixture creates only synthetic unsigned archives with random test material and tiny text payloads. The test Program places RomFS at index 0, a logo at 1 and ExeFS at 2. An encrypted BKTR patch reads the prefix of a file from the base and replaces its ending. The test checks for `Sample Test` in RomFS, `Patch` in ExeFS, and distinct contents under two DLC title IDs. An expected signature warning is emitted for the unsigned base.

**Packaged build** — The v0.1.1 Windows executable passed its startup check. The check runs the PyInstaller bootloader, opens the Qt window and Settings offscreen with temporary preferences, and validates the bundled NSTool help output. Both Windows file and product versions read 0.1.1.

Launched the packaged Unfurlix Extractor EXE with temporary test settings and invoked Start extraction through Windows UI Automation. The generated XCI, patch and two DLCs produced the expected merged RomFS file, patch ExeFS and both DLC files. The application exited successfully.

Compared the embedded NSTool binary and license notices byte for byte with the build inputs. Inspected the PyInstaller archive for game files, tickets and key files. None were present. Extracted the packaged Python modules and backend to a fresh temporary folder and reran all nine integration tests there. Checked the settings and license dialog in the isolated copy.

**Still unverified** — retail dumps and real tickets, specific titles or versions including TOTK 1.4.3, multi-Program games, games with complex integrity or compression layers, very large file counts, lengthy extractions, nonstandard DLC, and operation on other Windows installations. The tests do not establish universal compatibility.

## Repeat the tests

Build the embedded backend as described in README.md, then run these commands.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Test data is generated under unique temporary folders. The cryptography package is used only for generating test inputs.
