"""Build with the current 64-bit Windows interpreter, from this directory."""

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from unfurlix.style import mark

if __name__ == "__main__":
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Use 64-bit Windows Python.")
    os.chdir(Path(__file__).resolve().parent)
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
