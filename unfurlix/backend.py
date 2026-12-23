"""Run the bundled backend. Raw process output never reaches the UI."""

import os
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QProcess, QProcessEnvironment

from .metadata import Cancelled, Problem, Report

# PyInstaller resolves __file__ inside its private bundle directory.
BUNDLED_TOOL = Path(__file__).resolve().parent / "native" / "nstool.exe"


@contextmanager
def key_home(title_path):
    # v1.9.2 looks in HOME/.switch/title.keys and has no --titlekeyset option.
    if (
        title_path
        and title_path.name.lower() == "title.keys"
        and title_path.parent.name == ".switch"
    ):
        yield title_path.parent.parent
        return
    with tempfile.TemporaryDirectory(
        prefix="Unfurlix-", dir=os.environ.get("LOCALAPPDATA")
    ) as temp:
        home = Path(temp)
        if title_path:
            target = home / ".switch" / "title.keys"
            target.parent.mkdir()
            shutil.copyfile(title_path, target)
        yield home


FORMATS = {".xci": "xci", ".xcz": "xcz", ".nsp": "pfs", ".nsz": "pfs", ".nca": "nca"}


class NSTool:
    def __init__(self, executable, keys, home, log, interrupted):
        self.executable = executable
        self.keys = keys
        self.home = home
        self.log = log
        self.interrupted = interrupted

    def check(self):
        if self.interrupted():
            raise Cancelled()

    def probe(self):
        result = self._run(["--help"], probe=True)
        if not re.search(r"^NSTool v1\.9\.2\b", result.text, re.M) or not all(
            arg in result.text
            for arg in ["--basenca", "--tik", "--fstree", "--showlayout", "--extract"]
        ):
            raise Problem("The bundled NSTool version check failed. Restore the original app.")
        self.log("NSTool v1.9.2 verified.")

    def call(self, path, *, tickets=(), base=None, extracts=(), merging=False):
        kind = FORMATS[path.suffix.lower()]
        args = ["-k", self.keys, "-t", kind]
        for ticket in dict.fromkeys(tickets):
            args += ["--tik", ticket]
        if base:
            if not base.is_file():
                raise Problem("Base NCA is no longer available. Check the drive and retry.")
            args += ["--basenca", base]
        if extracts:
            for virtual, folder in extracts:
                args += ["-x", virtual, folder]
        else:
            args += ["--fstree"]
            if kind == "nca":
                args += ["--showlayout"]
        args.append(path)
        return self._run(list(map(str, args)), merging=bool(base or merging))

    def _run(self, args, probe=False, merging=False):
        self.check()
        p = QProcess()
        env = QProcessEnvironment.systemEnvironment()
        env.insert("HOME", str(self.home))
        env.insert("USERPROFILE", str(self.home))
        p.setProcessEnvironment(env)
        p.setWorkingDirectory(str(self.executable.parent))
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.start(str(self.executable), args)
        if not p.waitForStarted(8000):
            raise Problem(
                "Bundled NSTool could not start. Check local permissions or restore the app."
            )
        report = Report()
        pending = b""
        started = last = monotonic()
        try:
            while True:
                done = p.waitForFinished(120)
                self.check()
                data = pending + bytes(p.readAllStandardOutput())
                lines = data.split(b"\n")
                pending = lines.pop()
                if done and pending:
                    lines.append(pending)
                for raw in lines:
                    report.feed(raw.rstrip(b"\r").decode("utf8", errors="replace"))
                if len(pending) > 1048576:
                    raise Problem("Unexpected output from NSTool.")
                if done or p.state() == QProcess.NotRunning:
                    break
                if probe and monotonic() - started > 10:
                    raise Problem("NSTool did not return version information.")
                if monotonic() - last >= 5:
                    last = monotonic()
                    if report.writes:
                        self.log(f"Writing files · {report.writes:,} started in this step.")
                    else:
                        self.log("Waiting for NSTool to finish this step…")
        finally:
            if p.state() != QProcess.NotRunning:
                p.kill()
                p.waitForFinished(-1)
        if p.exitStatus() != QProcess.NormalExit:
            raise Problem("NSTool stopped unexpectedly. Check the dump, paths and free space.")
        # Official --help prints 'Help required' and exits 1.
        if probe:
            return report
        if "Personalised tickets are not supported" in report.text:
            self.log("NSTool skipped a personalised ticket. A matching title key may be required.")
        if "NCA Header Main Signature: FAIL" in report.text:
            self.log("Warning · NSTool could not verify the base NCA signature.")
        if p.exitCode() != 0 or report.unreadable or report.bad_extract or " ERROR]" in report.text:
            message = report.text.lower()
            if "programid diferent" in message:
                raise Problem("NSTool rejected the base NCA. Program IDs differ.")
            if "sparsestorage" in message:
                raise Problem("NSTool v1.9.2 cannot read sparse storage in this dump.")
            if "space" in message or "disk full" in message:
                raise Problem("NSTool could not write output. Check free disk space.")
            if merging:
                raise Problem(
                    "Cannot access the base or patch NCA during merging. Check both tickets, title keys, key generation and matching Program IDs. Try the base alone."
                )
            if "ticket" in message or "tikprocess" in message:
                raise Problem(
                    "NSTool could not import a ticket. Check the dump and local title keys."
                )
            if (
                "key" in message.replace('failed to load "title.keys" keyfile.', "")
                or report.unreadable
            ):
                raise Problem(
                    "NSTool could not read the archive. Check the keyset, ticket and dump integrity."
                )
            raise Problem(
                "NSTool failed. Check the selected file, free space and folder permissions."
            )
        return report
