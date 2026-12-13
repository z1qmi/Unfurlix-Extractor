"""Build with the current 64-bit Windows interpreter, from this directory."""

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from unfurlix import __version__
from unfurlix.backend import BUNDLED_TOOL
from unfurlix.style import mark

if __name__ == "__main__":
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Use 64-bit Windows Python.")
    os.chdir(Path(__file__).resolve().parent)
    if not BUNDLED_TOOL.is_file():
        raise SystemExit("Build NSTool first with build_nstool.py. See README.md.")
    if not Path("notices/NSTool.txt").is_file():
        raise SystemExit("Missing NSTool license")
    app = QApplication([])
    icon = Path("build/Unfurlix.ico")
    icon.parent.mkdir(exist_ok=True)
    if not mark(256).save(str(icon), "ICO"):
        raise SystemExit("Could not generate Windows icon")
    version = tuple(map(int, __version__.split("."))) + (0,)
    info = Path("build/version.txt")
    info.write_text(
        f"""VSVersionInfo(
        ffi=FixedFileInfo(filevers={version}, prodvers={version}, mask=0x3f,
                          flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
        kids=[StringFileInfo([StringTable('040904B0', [
            StringStruct('FileDescription', 'Unfurlix Extractor'),
            StringStruct('ProductName', 'Unfurlix Extractor'),
            StringStruct('FileVersion', '{__version__}'),
            StringStruct('ProductVersion', '{__version__}'),
            StringStruct('OriginalFilename', 'Unfurlix Extractor.exe')
        ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])""",
        encoding="utf8",
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--windowed",
            "--onefile",
            "--version-file",
            str(info),
            "--add-binary",
            f"{BUNDLED_TOOL}:unfurlix/native",
            "--add-data",
            "notices:notices",
            "--add-data",
            "LICENSE:.",
            "--noupx",
            "--name",
            "Unfurlix Extractor",
            "--icon",
            str(icon),
            "--exclude-module",
            "cryptography",
            "--exclude-module",
            "PySide6.QtTest",
            "main.py",
        ],
        check=True,
    )
