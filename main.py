import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from unfurlix.window import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Unfurlix Extractor")
    app.setStyle("Fusion")
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    window = Window(folder / "settings.json")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
