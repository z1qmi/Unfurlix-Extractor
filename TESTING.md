# Verification record

Tested on Windows x64 with Python 3.12.10, PySide6 Essentials 6.12.1, PyInstaller 6.22.3 and the upstream NSTool v1.9.2 Windows x64 binary. No commercial games or console keys were used.

## Results

**19 tests passed** with the real backend enabled. Ten local tests cover preferences, GUI selections and drag/drop, cancellation during a process, private profile cleanup, mismatch rejection, disk checks, truncated tables, unsafe paths, missing outputs and unreadable-partition warnings even with a zero exit code.

Nine integration tests cover a real QProcess job with generated NSP containers, two DLCs, encrypted Program NCAs and separate synthetic tickets, XCI secure extraction, existing destinations, standalone NCA title keys, incorrect keys, metadata-based package ordering, inaccessible base handling, incomplete packages and GUI completion and cancellation. Several checks share one test.

The fixture creates only synthetic unsigned archives with random test material and tiny text payloads. The test Program places RomFS at index 0, a logo at 1 and ExeFS at 2. An encrypted BKTR patch reads the prefix of a file from the base and replaces its ending. The test checks for `Sample Test` in RomFS, `Patch` in ExeFS, and distinct contents under two DLC title IDs. An expected signature warning is emitted for the unsigned base.

**Packaged build** — Launched the single-file EXE and invoked its Start extraction button using Windows UI Automation with temporary test preferences. Checked the merged RomFS, patch ExeFS and both DLC files from a generated XCI plus three NSP inputs. Inspected the PyInstaller archive listing for game files, keys, tickets and NSTool. No such entries were present. Reviewed the application at full and reduced sizes in light and dark themes.

**Still unverified** — retail dumps and real tickets, specific titles or versions including TOTK 1.4.3, multi-Program games, games with complex integrity or compression layers, very large file counts, lengthy extractions, nonstandard DLC, and operation on other Windows installations. The tests do not establish universal compatibility.

## Repeat the tests

With the development environment in README.md, run these commands. Without the environment variable the real-backend cases are skipped.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
$env:NSTOOL_EXE = "C:\Tools\NSTool\nstool.exe"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Set the environment variable to the absolute path of your v1.9.2 executable. Test data is generated under unique temporary folders. The cryptography package is used only for generating test inputs.
