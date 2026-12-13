"""Build with the current 64-bit Windows interpreter, from this directory."""

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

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
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--windowed",
            "--onefile",
            "--add-binary",
            f"{BUNDLED_TOOL}:unfurlix/native",
            "--add-data",
            "notices:notices",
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
