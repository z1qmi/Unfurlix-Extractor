"""Native Qt views. The worker owns all backend and filesystem operations."""

from pathlib import Path
from time import monotonic, strftime

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QStyleOptionButton,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .backend import FORMATS
from .settings import Options
from .style import apply_theme, mark
from .worker import Worker

GAME_FILTER = "Game files (" + " ".join("*" + ext for ext in FORMATS) + ")"


class CheckBox(QCheckBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isChecked():
            opt = QStyleOptionButton()
            self.initStyleOption(opt)
            box = self.style().subElementRect(QStyle.SE_CheckBoxIndicator, opt, self)
            painter = QPainter(self)
            painter.drawPixmap(box.center().x() - 8, box.center().y() - 8, self.window().checkmark)
            painter.end()


def label(text="", role="label", icon=None):
    w = QLabel(text)
    w.setObjectName(role)
    w.setTextFormat(Qt.PlainText)
    w.setProperty("symbol", icon)
    return w


def button(text, action, icon=None, role="", tip=""):
    b = QPushButton(text)
    b.setObjectName(role)
    b.setProperty("symbol", icon)
    b.clicked.connect(action)
    b.setCursor(Qt.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    return b


def row(*items, spacing=10):
    line = QHBoxLayout()
    line.setSpacing(spacing)
    for item in items:
        if item is None:
            line.addStretch()
        else:
            line.addWidget(item)
    return line


def panel():
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(20, 16, 20, 18)
    layout.setSpacing(9)
    return frame, layout


def rule():
    w = QFrame()
    w.setObjectName("rule")
    return w


def page():
    w = QWidget()
    w.setObjectName("page")
    layout = QVBoxLayout(w)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(14)
    return w, layout


class Window(QMainWindow):
    def __init__(self, prefs):
        super().__init__()
        self.prefs = prefs
        self.opts = Options.load(prefs)
        self.worker = None
        self.closing = False
        self.paths = {}
        self.checks = {}
        self.setWindowTitle("Unfurlix Extractor")
        self.setWindowIcon(QIcon(mark(128)))
        self.setAcceptDrops(True)
        self.resize(1030, min(776, self.screen().availableGeometry().height() - 60))
        self.setMinimumSize(790, 510)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container.setObjectName("body")
        self.setCentralWidget(container)
        outer = QVBoxLayout(container)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll, 1)
        body = QWidget()
        body.setObjectName("body")
        scroll.setWidget(body)
        v = QVBoxLayout(body)
        v.setContentsMargins(24, 16, 24, 0)
        v.setSpacing(16)
        logo = label()
        logo.setPixmap(mark(108).scaled(36, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.theme = button("", self.toggle_theme, role="flat")
        self.settings = button(" Settings", self.flip, "settings")
        v.addLayout(
            row(
                logo,
                label("Unfurlix Extractor", "brand"),
                label(f"v{__version__}", "hint"),
                None,
                self.theme,
                self.settings,
            )
        )
        self.pages = QStackedWidget()
        self.pages.addWidget(self.extraction_page())
        self.pages.addWidget(self.settings_page())
        v.addWidget(self.pages, 1)
        outer.addWidget(self.footer)
        QShortcut(QKeySequence("Esc"), self, activated=self.escape)
        self.timer = QTimer(self, interval=250)
        self.timer.timeout.connect(self.tick)
        self.save_timer = QTimer(self, interval=500, singleShot=True)
        self.save_timer.timeout.connect(self.save)
        for w in self.paths.values():
            w.textChanged.connect(lambda: self.save_timer.start())
        for w in self.checks.values():
            w.toggled.connect(lambda: self.save_timer.start())
        self.add_paths(self.opts.dlc)
        self.set_theme()
        self.log.setPlaceholderText("Extraction steps and warnings will appear here.")
        if not self.opts.keys:
            self.write("Select your production keyset in Settings to get started.")
        self.start.setFocus()

    def picker(self, layout, name, title, placeholder, pattern=None):
        entry = QLineEdit(getattr(self.opts, name))
        entry.setAccessibleName(title)
        entry.setClearButtonEnabled(True)
        entry.setAcceptDrops(False)
        entry.setPlaceholderText(placeholder)
        entry.setMinimumWidth(120)
        self.paths[name] = entry

        def browse():
            current = entry.text()
            if not pattern:
                value = QFileDialog.getExistingDirectory(self, title, current)
            else:
                value = QFileDialog.getOpenFileName(self, title, current, pattern)[0]
            if value:
                entry.setText(str(Path(value)))

        layout.addWidget(label(title))
        layout.addLayout(
            row(
                entry,
                button(" Browse", browse, "folder", tip="Browse for " + title.lower()),
                spacing=8,
            )
        )

    def check(self, layout, name, text, detail=""):
        w = CheckBox(text)
        w.setChecked(getattr(self.opts, name))
        w.setCursor(Qt.PointingHandCursor)
        self.checks[name] = w
        layout.addWidget(w)
        if detail:
            hint = label(detail, "hint")
            hint.setIndent(31)
            layout.addWidget(hint)

    def extraction_page(self):
        w, v = page()
        self.inputs = QWidget()
        columns = QHBoxLayout(self.inputs)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(14)
        left, a = panel()
        right, b = panel()
        columns.addWidget(left, 13)
        columns.addWidget(right, 10)
        a.addLayout(
            row(
                label(icon="files"),
                label("Game files", "heading"),
                None,
                label("Drag and drop files here", "hint"),
            )
        )
        a.addSpacing(3)
        self.picker(
            a,
            "base",
            "Base game",
            "Select an NSP, NSZ, XCI, XCZ or NCA file",
            GAME_FILTER,
        )
        a.addSpacing(3)
        self.picker(
            a,
            "update",
            "Update (optional)",
            "Select an update file",
            GAME_FILTER,
        )
        self.remove = button(" Remove", self.remove_dlc, "remove", "small")
        self.remove.setEnabled(False)
        add = button(" Add", self.pick_dlc, "add", "small")
        a.addSpacing(4)
        a.addLayout(row(label("DLC (optional)"), None, add, self.remove, spacing=7))
        self.list = QListWidget()
        self.list.setAcceptDrops(False)
        self.list.setAccessibleName("DLC files")
        self.list.setMinimumHeight(76)
        self.list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.list.itemSelectionChanged.connect(
            lambda: self.remove.setEnabled(bool(self.list.selectedItems()))
        )
        QShortcut(
            QKeySequence.Delete, self.list, activated=self.remove_dlc, context=Qt.WidgetShortcut
        )
        self.empty = label("Add one or more DLC files", "hint")
        self.empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        empty_layout = QVBoxLayout(self.list.viewport())
        empty_layout.addWidget(self.empty, alignment=Qt.AlignCenter)
        a.addWidget(self.list, 1)
        b.addLayout(row(label(icon="folder"), label("Output", "heading"), None))
        b.addSpacing(3)
        self.picker(b, "output", "Destination folder", "Choose a folder")
        b.addSpacing(7)
        b.addWidget(rule())
        b.addSpacing(3)
        b.addWidget(label("Filesystems"))
        self.check(b, "romfs", "RomFS", "Game data and assets")
        self.check(b, "exefs", "ExeFS", "Executables and program metadata")
        b.addStretch()
        b.addWidget(rule())
        self.check(b, "cleanup", "Clean up temporary files", "Only after successful extraction")
        v.addWidget(self.inputs)
        log_frame, c = panel()
        self.elapsed = label("00:00:00", "time")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setTabChangesFocus(True)
        self.log.setAccessibleName("Extraction log")
        self.log.setMaximumBlockCount(3000)
        self.log.setMinimumHeight(82)
        self.log.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        c.addLayout(
            row(
                label(icon="log"),
                label("Extraction log", "heading"),
                None,
                button("", self.copy_log, "copy", "flat", "Copy log"),
                button("", self.log.clear, "clear", "flat", "Clear log"),
                spacing=5,
            )
        )
        c.addWidget(self.log, 1)
        v.addWidget(log_frame, 1)
        self.status = label("Idle", "status")
        self.progress = QProgressBar()
        self.progress.setAccessibleName("Extraction progress")
        self.progress.setTextVisible(False)
        self.progress.setValue(0)
        self.start = button(" Start extraction", self.run_job, "start", "primary")
        self.cancel = button(" Cancel", self.cancel_job, "cancel")
        self.cancel.setEnabled(False)
        self.open_folder = button(" Open folder", self.reveal, "open")
        self.open_folder.hide()
        self.footer = QWidget()
        bar = row(
            self.status,
            label(icon="clock"),
            self.elapsed,
            self.progress,
            self.open_folder,
            self.cancel,
            self.start,
        )
        bar.setContentsMargins(24, 14, 24, 20)
        self.footer.setLayout(bar)
        return w

    def settings_page(self):
        w, v = page()
        frame, layout = panel()
        layout.addWidget(label("Settings", "heading"))
        layout.addWidget(label("Changes are saved automatically on this computer.", "hint"))
        layout.addSpacing(10)
        self.picker(
            layout,
            "keys",
            "Production keyset",
            "Choose prod.keys",
            "Key files (*.keys *.txt);;All files (*)",
        )
        self.picker(
            layout,
            "titles",
            "Title keys (optional)",
            "Choose title.keys",
            "Key files (*.keys *.txt);;All files (*)",
        )
        layout.addWidget(label("Tickets from your packages are passed directly to NSTool.", "hint"))
        layout.addSpacing(8)
        layout.addWidget(rule())
        layout.addLayout(
            row(label("Appearance"), None, button(" Switch theme", self.toggle_theme, "light"))
        )
        layout.addLayout(
            row(label("Built-in NSTool v1.9.2"), None, button("Third-party notices", self.notices))
        )
        layout.addWidget(
            label(
                "Use trusted local files. Only paths and preferences are saved in settings.", "hint"
            )
        )
        v.addWidget(frame)
        v.addStretch()
        return w

    def notices(self):
        directory = Path(__file__).resolve().parents[1] / "notices"
        dialog = QDialog(self)
        dialog.setWindowTitle("Third-party notices")
        dialog.resize(700, 500)
        view = QPlainTextEdit(dialog)
        view.setReadOnly(True)
        view.setAccessibleName("Third-party notices")
        try:
            files = [directory / "README.md", *sorted(directory.glob("*.txt"))]
            view.setPlainText(
                "\n\n".join(
                    p.name + "\n\n" + p.read_text(encoding="utf-8-sig", errors="replace")
                    for p in files
                )
            )
        except OSError:
            view.setPlainText(
                "Notices could not be opened. Check the notices folder in the source project."
            )
        layout = QVBoxLayout(dialog)
        layout.addWidget(view)
        layout.addLayout(row(None, button("Close", dialog.accept)))
        dialog.exec()

    def set_theme(self):
        self.theme.setProperty("symbol", "light" if self.opts.dark else "dark")
        action = "Use light theme" if self.opts.dark else "Use dark theme"
        self.theme.setToolTip(action)
        self.theme.setAccessibleName(action)
        apply_theme(self, self.opts.dark)

    def toggle_theme(self):
        self.opts.dark = not self.opts.dark
        self.set_theme()
        self.save()

    def flip(self):
        show = not self.pages.currentIndex()
        self.pages.setCurrentIndex(int(show))
        self.footer.setVisible(not show)
        self.settings.setText(" Back to extraction" if show else " Settings")
        self.settings.setProperty("symbol", "back" if show else "settings")
        self.set_theme()
        self.paths["keys" if show else "base"].setFocus()
        self.save()

    def escape(self):
        if self.pages.currentIndex():
            self.flip()

    def pick_dlc(self):
        self.add_paths(QFileDialog.getOpenFileNames(self, "Add DLC", "", GAME_FILTER)[0])

    def add_paths(self, paths):
        seen = {Path(p) for p in self.dlc_paths()}
        for value in paths:
            p = Path(value)
            if p not in seen:
                seen.add(p)
                item = QListWidgetItem(p.name)
                item.setToolTip(str(p))
                self.list.addItem(item)
        self.empty.setVisible(not self.list.count())
        if paths:
            self.save_timer.start()

    def dlc_paths(self):
        return [self.list.item(i).toolTip() for i in range(self.list.count())]

    def remove_dlc(self):
        for item in self.list.selectedItems():
            self.list.takeItem(self.list.row(item))
        self.empty.setVisible(not self.list.count())
        self.save_timer.start()

    def dragEnterEvent(self, event):
        if not self.worker and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.worker:
            return
        values = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        games = []
        for p in values:
            ext = p.suffix.lower()
            if p.is_dir():
                self.paths["output"].setText(str(p))
            elif ext in FORMATS:
                games.append(str(p))
            elif ext == ".keys":
                key = "titles" if "title" in p.stem.lower() else "keys"
                self.paths[key].setText(str(p))
            else:
                self.write(
                    "Skipped an unsupported file. Choose NSP, NSZ, XCI, XCZ, NCA or a key file."
                )
        pos = event.position().toPoint()

        def over(widget):
            return widget.isVisible() and widget.rect().contains(widget.mapFrom(self, pos))

        if games:
            if self.pages.currentIndex():
                self.flip()
            if over(self.paths["update"]):
                self.paths["update"].setText(games.pop(0))
            elif not over(self.list) and (
                over(self.paths["base"]) or not self.paths["base"].text()
            ):
                self.paths["base"].setText(games.pop(0))
            if games and not over(self.list) and not self.paths["update"].text():
                self.paths["update"].setText(games.pop(0))
            self.add_paths(games)
            self.write("File roles will be checked against content metadata at extraction.")
        event.acceptProposedAction()

    def save(self):
        for key, w in self.paths.items():
            setattr(self.opts, key, w.text().strip().strip('"'))
        for key, w in self.checks.items():
            setattr(self.opts, key, w.isChecked())
        self.opts.dlc = self.dlc_paths()
        try:
            self.opts.save(self.prefs)
        except OSError:
            self.write("Could not save preferences. Check local folder permissions.")

    def copy_log(self):
        QApplication.clipboard().setText(self.log.toPlainText())

    def write(self, text):
        self.log.appendPlainText(strftime("%H:%M:%S") + "   " + text)

    def tick(self):
        seconds = int(monotonic() - self.started)
        self.elapsed.setText(f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}")

    def run_job(self):
        from copy import deepcopy

        self.save()
        self.open_folder.hide()
        self.started = monotonic()
        self.tick()
        self.timer.start()
        self.progress.setRange(0, 0)
        self.status.setText("Running")
        self.inputs.setEnabled(False)
        self.settings.setEnabled(False)
        self.start.setEnabled(False)
        self.cancel.setEnabled(True)
        self.worker = Worker(deepcopy(self.opts))
        self.log.setFocus()
        self.centralWidget().findChild(QScrollArea).ensureWidgetVisible(self.log)
        self.worker.message.connect(self.write)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def cancel_job(self):
        if self.worker:
            self.worker.requestInterruption()
            self.status.setText("Stopping")
            self.cancel.setEnabled(False)

    def reveal(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.destination)))

    def finished(self):
        self.timer.stop()
        self.tick()
        self.progress.setRange(0, 1)
        self.destination = self.worker.destination
        self.progress.setValue(int(bool(self.destination)))
        self.status.setText(self.worker.outcome)
        self.worker.deleteLater()
        self.worker = None
        self.open_folder.setVisible(bool(self.destination))
        if self.destination:
            self.open_folder.setToolTip(str(self.destination))
        self.cancel.setEnabled(False)
        self.start.setEnabled(True)
        self.inputs.setEnabled(True)
        self.settings.setEnabled(True)
        if self.closing:
            self.close()

    def closeEvent(self, event):
        if self.worker:
            self.closing = True
            self.cancel_job()
            event.ignore()
        else:
            self.save()
            event.accept()
