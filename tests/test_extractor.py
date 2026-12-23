"""Offline tests against the same NSTool build used by the application."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

from fixtures import APP, generate, pfs
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from unfurlix.backend import BUNDLED_TOOL, NSTool, key_home
from unfurlix.extraction import Job, space, verify
from unfurlix.metadata import Cancelled, Problem, Report, Title, classify, read_cnmt
from unfurlix.settings import Options
from unfurlix.window import Window

qt = QApplication.instance() or QApplication([])
qt.setStyle("Fusion")


class LocalTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="Unfurlix test ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_xcz_member_paths(self):
        from fixtures import sparse_hfs

        from unfurlix.compression import unpack_xcz

        header = bytes(256) + b"HEAD" + bytes(0xF000 - 260)
        source = self.root / "Unsafe.xcz"
        for names in ({"../outside.nca": b"x"}, {"A.nca": b"x", "a.nca": b"y"}):
            source.write_bytes(header + sparse_hfs({"secure": sparse_hfs(names)}))
            with self.assertRaises(Problem):
                unpack_xcz(source, self.root / "files", lambda: None)
        self.assertFalse((self.root / "outside.nca").exists())

    def test_raw_block_and_truncation(self):
        from io import BytesIO
        from struct import pack

        from unfurlix.compression import chunks

        body = b"partial raw block"
        header = pack("<8sBBBBIQI", b"NCZBLOCK", 2, 1, 0, 14, 1, len(body), len(body))
        self.assertEqual(list(chunks(BytesIO(header + body), len(body), lambda: None)), [body])
        with self.assertRaises(Problem):
            list(chunks(BytesIO(header + body[:-1]), len(body), lambda: None))

    def test_settings_recovery(self):
        path = self.root / "opts.json"
        options = Options(exefs=False, dlc=["one.nsp"], dark=False)
        options.save(path)
        self.assertEqual(Options.load(path), options)
        path.write_text('{"dark":"false","dlc":[42]}')
        self.assertEqual(Options.load(path), Options())
        path.write_text("{")
        self.assertEqual(Options.load(path), Options())

    def test_cancellation_during_process(self):
        start = monotonic()
        ns = NSTool(
            Path(sys.executable),
            None,
            self.root,
            lambda _: None,
            lambda: monotonic() - start > 0.25,
        )
        with self.assertRaises(Cancelled):
            ns._run(["-c", "import time; time.sleep(30)"])
        self.assertLess(monotonic() - start, 5)

    def test_private_profile_cleanup_on_failure(self):
        file = self.root / "custom.keys"
        file.write_text("random test data")
        with self.assertRaises(Problem):
            with key_home(file) as home:
                self.assertTrue((home / ".switch" / "title.keys").is_file())
                raise Problem("Test")
        self.assertFalse(home.exists())
        self.assertTrue(file.exists())

    def test_mismatch(self):
        application = Title(APP, 0, 128, APP + 0x800, [], self.root, {}, [])
        for kind in (129, 130):
            other = Title(APP + 0x800, 1, kind, APP + 1, [], self.root, {}, [])
            with self.assertRaisesRegex(Problem, "another application"):
                classify([application, other])
        right = Title(APP + 0x800, 2, 129, APP, [], self.root, {}, [])
        newer = Title(APP + 0x800, 3, 129, APP, [], self.root, {}, [])
        self.assertEqual(classify([newer, application, right])[1], newer)

    def test_missing_outputs(self):
        with self.assertRaises(Problem):
            verify(self.root, [("missing",)], lambda: None, {self.root / "missing": 0})

    def test_exact_tree_and_lengths(self):
        marker = self.root / "marker"
        marker.touch()
        sizes = {marker: 0}
        expected = [("marker",)]
        verify(self.root, expected, lambda: None, sizes)
        for invalid in ([], expected * 2):
            with self.assertRaises(Problem):
                verify(self.root, invalid, lambda: None, sizes)
        with self.assertRaisesRegex(Problem, "Missing source"):
            verify(self.root, expected, lambda: None, {})
        for content in (b"", b"abc"):
            marker.write_bytes(content)
            with self.assertRaisesRegex(Problem, "Incomplete"):
                verify(self.root, expected, lambda: None, {marker: 4})
        (self.root / "unexpected").touch()
        with self.assertRaisesRegex(Problem, "Unexpected file"):
            verify(self.root, expected, lambda: None, {marker: 3})

    def test_truncated_cnmt(self):
        path = self.root / "bad.cnmt"
        path.write_bytes(bytes(14))
        with self.assertRaises(Problem):
            read_cnmt(path, path, {}, [])

    def test_disk_full(self):
        with patch("unfurlix.extraction.shutil.disk_usage") as mock:
            mock.return_value.free = 1
            with self.assertRaisesRegex(Problem, "Insufficient space"):
                space(self.root, 100)

    def test_warning_without_exit_error(self):
        logs = []
        ns = NSTool(Path(sys.executable), None, self.root, logs.append, lambda: False)
        with self.assertRaisesRegex(Problem, "Cannot access the base") as result:
            ns._run(
                ["-c", "print('[WARNING] NCA Partition 2 not readable. (secret)')"], merging=True
            )
        self.assertNotIn("secret", str(result.exception) + str(logs))
        self.assertIn("NCA Partition 2 not readable.", str(logs))

    def test_diagnostics_are_sanitized(self):
        logs = []
        ns = NSTool(Path(sys.executable), None, self.root, logs.append, lambda: False)
        warning = (
            "[WARNING] NCA Partition 1 not readable. (SparseStorage: Not currently supported.)"
        )
        lines = [
            warning,
            warning,
            '[nstool::KeyBagInitializer WARNING] TitleKey for "abc": "private" has incorrect length.',
            "[WARNING] title_key = hidden",
            "[WARNING] Ticket " + "ab" * 16 + " is corrupted.",
            "[nstool ERROR] Corrupt NCA: File too small.",
        ]
        with self.assertRaises(Problem):
            ns._run(["-c", f"print({chr(10).join(lines)!r}, end='')"])
        self.assertEqual(logs.count("NSTool " + warning), 1)
        self.assertIn("Corrupt NCA: File too small.", str(logs))
        for value in ("private", "hidden", "ab" * 16):
            self.assertNotIn(value, str(logs))

    def test_tree_and_traversal(self):
        r = Report()
        for line in (
            "[ContentArchive/Tree]",
            " program:/",
            "  1/",
            "   Data/",
            "    nested name",
            "   sibling/",
            "    file",
        ):
            r.feed(line)
        self.assertEqual(r.files, [("1", "Data", "nested name"), ("1", "sibling", "file")])
        for name in ("..", "../escape", r"D:\file", "NUL", "a:b"):
            with self.assertRaises(Problem):
                r.feed("   " + name)

    def test_old_executable_setting_and_drop_ignored(self):
        path = self.root / "prefs.json"
        path.write_text('{"tool":"untrusted.exe","keys":"sample.keys"}')
        w = Window(path)
        self.addCleanup(w.close)
        self.assertNotIn("tool", w.paths)
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.root / "nstool.exe"))])
        w.dropEvent(QDropEvent(QPointF(2, 2), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
        w.save()
        self.assertNotIn("tool", path.read_text())
        self.assertEqual(w.opts.keys, "sample.keys")
        self.assertEqual(
            BUNDLED_TOOL, Path(__file__).resolve().parents[1] / "unfurlix" / "native" / "nstool.exe"
        )

    def test_window(self):
        w = Window(self.root / "prefs.json")
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(800, 610)
        w.show()
        self.addCleanup(w.close)
        qt.processEvents()
        w.settings.click()
        self.assertEqual(w.pages.currentIndex(), 1)
        w.theme.click()
        self.assertFalse(w.opts.dark)
        QTest.keyClick(w, Qt.Key_Escape)
        qt.processEvents()
        if w.pages.currentIndex():
            w.settings.click()
        mime = QMimeData()
        mime.setUrls(
            [QUrl.fromLocalFile(str(self.root / x)) for x in ("a.XCZ", "b.nsz", "c.NSZ", "d.nsp")]
        )
        w.dropEvent(QDropEvent(QPointF(2, 2), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
        self.assertEqual(w.list.count(), 2)
        w.list.setCurrentRow(1)
        w.remove.click()
        w.save()
        self.assertEqual(len(Options.load(w.prefs).dlc), 1)
        self.assertTrue(w.start.isVisible())


class Integration(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="Generated sample ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        generate(self.root)
        self.logs = []
        self.o = Options(
            keys=self.file("test.keys"),
            base=self.file("Sample Game.nsp"),
            output=self.file("Result folder"),
        )

    def file(self, name):
        return str(self.root / name)

    def extract(self):
        self.job = Job(self.o, self.logs.append, lambda: False)
        return self.job.execute()

    def test_mixed_compressed(self):
        generate(self.root, compressed=True)
        self.o.base = self.file("Cartridge.xcz")
        self.o.update = self.file("Patch.nsz")
        self.o.dlc = [self.file("Extra One.nsz"), self.file("Extra Two.nsp")]
        dest = self.extract()
        self.assertEqual((dest / "romfs/note.txt").read_bytes(), b"Sample Test")
        self.assertEqual((dest / "exefs/main").read_bytes(), b"Patch")
        for i, name in enumerate(("Extra One", "Extra Two"), 1):
            self.assertEqual(
                (dest / "dlc" / f"{APP + 0x1000 + i:016X}" / "romfs/note.txt").read_text(), name
            )
        self.assertEqual(self.logs.count("Restored NCA content ID verified."), 3)
        self.assertIsNone(self.job.work)

    def test_normal_xcz_table(self):
        generate(self.root, compressed=True)
        self.o.base = self.file("Standard.xcz")
        self.assertEqual((self.extract() / "exefs/main").read_text(), "Sample Game")

    def test_damaged_nsz(self):
        generate(self.root, compressed=True)
        source = self.root / "Sample Game.nsz"
        self.o.base = str(source)
        data = bytearray(source.read_bytes())
        data[data.index(b"NCZSECTN") - 1] ^= 1
        source.write_bytes(data)
        with self.assertRaisesRegex(Problem, "content ID mismatch"):
            self.extract()
        self.assertIsNone(self.job.result)
        self.assertEqual(source.read_bytes(), data)

    def test_cancel_restore(self):
        generate(self.root, compressed=True)
        self.o.base = self.file("Cartridge.xcz")
        job = Job(
            self.o,
            self.logs.append,
            lambda: any("Restoring compressed" in line for line in self.logs),
        )
        with self.assertRaises(Cancelled):
            job.execute()
        self.assertIsNone(job.result)
        self.assertTrue(job.work.exists())

    def test_solid_nsz(self):
        generate(self.root, compressed=True)
        self.o.base = self.file("Sample Game.nsz")
        original = Path(self.o.base).read_bytes()
        dest = self.extract()
        self.assertEqual(dest.name, "Sample Game")
        self.assertEqual((dest / "romfs/note.txt").read_text(), "Sample Game")
        self.assertEqual(Path(self.o.base).read_bytes(), original)

    def test_truncated_dlc_retains_work(self):
        self.o.dlc = [self.file("Extra One.nsp")]
        original = NSTool.call

        def truncate(tool, path, **kwargs):
            report = original(tool, path, **kwargs)
            for output in report.sizes:
                if "dlc" in output.parts and output.name == "note.txt":
                    output.write_bytes(b"")
            return report

        with patch.object(NSTool, "call", truncate), self.assertRaisesRegex(Problem, "Incomplete"):
            self.extract()
        self.assertTrue(self.job.work.is_dir())
        self.assertIsNone(self.job.result)
        self.assertFalse((Path(self.o.output) / "Sample Game").exists())

    def test_zero_byte_dlc_markers(self):
        generate(self.root, markers=(b"e0", b"h0"))
        self.o.update = self.file("Patch.nsp")
        self.o.dlc = [self.file("Extra One.nsp"), self.file("Extra Two.nsp")]
        for cleanup in (True, False):
            self.o.cleanup = cleanup
            dest = self.extract()
            self.assertEqual((dest / "romfs/note.txt").read_bytes(), b"Sample Test")
            for i, name in enumerate(("e0", "h0"), 1):
                pack = dest / "dlc" / f"{APP + 0x1000 + i:016X}" / "romfs"
                self.assertEqual((pack / name).read_bytes(), b"")
            self.assertEqual(self.job.work is None, cleanup)
            self.assertEqual(len(list(dest.parent.glob(".unfurlix-*"))), int(not cleanup))

    def test_nsp_merge_and_dlc(self):
        self.o.update = self.file("Patch.nsp")
        self.o.dlc = [self.file("Extra One.nsp"), self.file("Extra Two.nsp")]
        original = Path(self.o.base).read_bytes()
        dest = self.extract()
        self.assertEqual((dest / "romfs/note.txt").read_bytes(), b"Sample Test")
        self.assertEqual((dest / "exefs/main").read_bytes(), b"Patch")
        self.assertFalse((dest / "exefs/logo.png").exists())
        for i, title in enumerate(("Extra One", "Extra Two"), 1):
            pack = dest / "dlc" / f"{APP + 0x1000 + i:016X}"
            self.assertEqual((pack / "romfs/note.txt").read_text(), title)
            self.assertFalse((pack / "note.txt").exists())
            self.assertFalse((pack / "exefs").exists())
        self.assertIsNone(self.job.work)
        self.assertEqual(Path(self.o.base).read_bytes(), original)
        for line in Path(self.o.keys).read_text().splitlines():
            self.assertNotIn(line.split(" = ")[1], str(self.logs))

    def test_dlc_romfs_with_exefs_only_base(self):
        self.o.romfs = False
        self.o.dlc = [self.file("Extra One.nsp")]
        dest = self.extract()
        self.assertFalse((dest / "romfs").exists())
        self.assertTrue((dest / "exefs/main").is_file())
        pack = dest / "dlc" / f"{APP + 0x1001:016X}"
        self.assertEqual((pack / "romfs/note.txt").read_text(), "Extra One")

    def test_xci_and_no_overwrite(self):
        self.o.base = self.file("Cartridge.xci")
        self.o.exefs = False
        self.o.cleanup = False
        dest = self.extract()
        self.assertTrue(self.job.work.is_dir())
        self.assertEqual((dest / "romfs/note.txt").read_text(), "Sample Game")
        self.assertFalse((dest / "exefs").exists())
        self.assertNotEqual(self.extract(), dest)

    def test_metadata_over_position(self):
        self.o.update, self.o.base = self.o.base, self.file("Patch.nsp")
        self.assertEqual((self.extract() / "romfs/note.txt").read_text(), "Sample Test")

    def test_loose_and_title_keys(self):
        self.o.base = self.file("Sample.nca")
        self.o.titles = self.file("local titles.keys")
        self.o.romfs = False
        dest = self.extract()
        self.assertFalse((dest / "romfs").exists())
        self.assertEqual((dest / "exefs/main").read_text(), "Sample Game")

    def test_inaccessible_base_kept(self):
        self.o.base = self.file("Sample.nca")
        self.o.update = self.file("Patch.nsp")
        with self.assertRaisesRegex(Problem, "Cannot access the base"):
            self.extract()
        self.assertTrue(self.job.work.exists())
        self.assertFalse((Path(self.o.output) / "Sample").exists())

    def test_invalid_keys(self):
        secret = "not-a-real-key"
        Path(self.o.keys).write_text("header_key = " + secret)
        with self.assertRaises(Problem) as result:
            self.extract()
        self.assertNotIn(secret, str(self.logs) + str(result.exception))
        self.assertTrue(self.job.work.exists())

    def test_empty_container(self):
        Path(self.o.base).write_bytes(pfs({"readme.txt": b"sample"}))
        with self.assertRaisesRegex(Problem, "metadata"):
            self.extract()

    def test_cancel_window(self):
        prefs = self.root / "prefs.json"
        self.o.save(prefs)
        w = Window(prefs)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        self.addCleanup(w.close)
        w.start.click()
        w.cancel.click()
        end = monotonic() + 10
        while w.worker and monotonic() < end:
            QTest.qWait(20)
        self.assertEqual(w.status.text(), "Cancelled")
        self.assertTrue(w.start.isEnabled())
        self.assertFalse((Path(self.o.output) / "Sample Game").exists())

    def test_gui_job(self):
        generate(self.root, compressed=True)
        self.o.base = self.file("Cartridge.xcz")
        self.o.update = self.file("Patch.nsz")
        self.o.dlc = [self.file("Extra One.nsz")]
        prefs = self.root / "prefs.json"
        self.o.save(prefs)
        w = Window(prefs)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        self.addCleanup(w.close)
        w.start.click()
        self.assertEqual(w.progress.maximum(), 0)
        self.assertTrue(w.cancel.isEnabled())
        end = monotonic() + 20
        while w.worker and monotonic() < end:
            QTest.qWait(20)
        self.assertEqual(w.status.text(), "Complete", w.log.toPlainText())
        self.assertEqual((w.destination / "romfs/note.txt").read_text(), "Sample Test")
        self.assertTrue(w.open_folder.isVisible())
        self.assertFalse(w.cancel.isEnabled())
