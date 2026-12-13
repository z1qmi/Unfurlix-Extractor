import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import QApplication

from unfurlix import __version__
from unfurlix.backend import BUNDLED_TOOL, NSTool
from unfurlix.window import Window


def self_test(app):
    """Exercise Qt and the bundled binary without loading the user's preferences."""
    with TemporaryDirectory(prefix="Unfurlix-check-") as temp:
        home = Path(temp)
        window = Window(home / "settings.json")
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        window.flip()
        app.processEvents()
        try:
            NSTool(BUNDLED_TOOL, None, home, window.write, lambda: False).probe()
            return 0 if window.pages.currentIndex() == 1 else 1
        except Exception:
            return 1
        finally:
            window.close()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Unfurlix Extractor")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    if sys.argv[1:] == ["--self-test"]:
        return self_test(app)
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    window = Window(folder / "settings.json")
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
