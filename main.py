import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import QApplication

from unfurlix import __version__
from unfurlix.backend import BUNDLED_TOOL, NSTool
from unfurlix.compression import restore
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
            # Exercise the frozen Zstandard and AES native modules on synthetic data.
            from hashlib import sha256
            from struct import pack

            import zstandard

            header = bytes(0x4000)
            # AES-128 zero key, zero nonce at offset 0x4000.
            from Crypto.Cipher import AES

            body = AES.new(bytes(16), AES.MODE_ECB).encrypt((1024).to_bytes(16, "big"))
            cid = sha256(header + body).hexdigest()[:32]
            member = home / (cid + ".ncz")
            section = pack("<8sQQQQ40x", b"NCZSECTN", 1, len(header), 16, 3)
            member.write_bytes(header + section + zstandard.ZstdCompressor().compress(bytes(16)))
            restore(member, lambda: None, lambda *_: None, window.write)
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
