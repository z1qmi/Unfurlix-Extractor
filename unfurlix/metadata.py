"""CNMT records and the subset of NSTool's text report we rely on."""

import re
import struct
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath


class Problem(Exception):
    """Safe, application-authored messages for the log."""


class Cancelled(Exception):
    pass


APP, PATCH, DLC = 0x80, 0x81, 0x82


@dataclass(frozen=True)
class Record:
    cid: str
    size: int
    kind: int
    index: int


@dataclass
class Title:
    tid: int
    version: int
    kind: int
    related: int
    records: list[Record]
    source: Path
    files: dict[str, Path]
    tickets: list[Path]

    def content(self, kind):
        records = [r for r in self.records if r.kind == kind]
        if not records:
            raise Problem("No matching Program or Data content in this title.")
        found = {}
        for r in records:
            path = self.files.get(r.cid)
            if not path or path.stat().st_size != r.size:
                raise Problem("A referenced NCA is missing or incomplete. Check your dump.")
            if r.index in found:
                raise Problem("Duplicate content index. Cannot choose a unique NCA.")
            found[r.index] = path
        return found


def read_cnmt(path, source, files, tickets):
    with path.open("rb") as f:
        header = f.read(32)
        if len(header) != 32:
            raise Problem("Truncated CNMT header.")
        tid, version, kind, size, count = struct.unpack_from("<QIBxHH", header)
        if kind not in (APP, PATCH, DLC):
            return None
        ext = f.read(size)
        if not tid or size < 8 or len(ext) != size or not count:
            raise Problem("Incomplete title metadata.")
        related = int.from_bytes(ext[:8], "little")
        records = []
        for _ in range(count):
            buf = f.read(56)
            if len(buf) != 56:
                raise Problem("Truncated CNMT content table.")
            records.append(
                Record(buf[32:48].hex(), int.from_bytes(buf[48:54], "little"), buf[54], buf[55])
            )
        return Title(tid, version, kind, related, records, source, files, tickets)


def classify(titles):
    if len({t.tid for t in titles if t.kind == APP}) != 1:
        raise Problem("Select exactly one base application. Its Application CNMT is required.")
    base = max((t for t in titles if t.kind == APP), key=lambda t: t.version)
    latest = {}
    for t in titles:
        if t.kind == APP:
            continue
        if t.related != base.tid or (
            t.kind == PATCH and t.tid != (base.related or base.tid + 0x800)
        ):
            raise Problem("Update or DLC belongs to another application. Check the title IDs.")
        key = t.kind, t.tid
        if key not in latest or latest[key].version < t.version:
            latest[key] = t
    patch = next((t for t in latest.values() if t.kind == PATCH), None)
    if patch and patch.version <= base.version:
        raise Problem("The patch version is not newer than the base game.")
    return base, patch, [t for t in latest.values() if t.kind == DLC]


def valid_name(name):
    return (
        name not in ("", ".", "..")
        and not re.search(r'[<>:"/\\|?*\x00-\x1f]|[ .]$', name)
        and not PureWindowsPath(name).is_reserved()
    )


@dataclass
class Report:
    header: list[str] = field(default_factory=list)
    files: list[tuple[str, ...]] = field(default_factory=list)
    tree: bool = False
    stack: list[str] = field(default_factory=list)
    writes: int = 0
    sizes: dict[Path, int] = field(default_factory=dict)
    unreadable: bool = False
    bad_extract: bool = False

    def feed(self, line):
        if line.startswith("Saving "):
            match = re.fullmatch(r"Saving \[([0-9]{1,19})\] (.+)", line)
            if match:
                path = Path(match[2])
                if path in self.sizes:
                    raise Problem("NSTool reported colliding extraction paths.")
                self.sizes[path] = int(match[1])
            self.writes += 1
            return
        if self.tree and line.startswith(" "):
            item = line.lstrip(" ")
            indent = len(line) - len(item)
            if indent == 1 and item.endswith(":/"):
                return
            directory = item.endswith("/")
            name = item.removesuffix("/")
            depth = indent - 2
            if depth < 0 or depth > len(self.stack) or not valid_name(name):
                raise Problem("The archive contains an unsafe or unsupported Windows path.")
            del self.stack[depth:]
            if directory:
                self.stack.append(name)
            else:
                self.files.append((*self.stack, name))
            return
        if line.endswith("/Tree]"):
            self.tree = True
        if line.startswith("[WARNING]"):
            self.unreadable |= "not readable" in line
            self.bad_extract |= "extract" in line.lower() and "deprecated" not in line
        if len(self.header) < 1000:
            self.header.append(line)

    @property
    def text(self):
        return "\n".join(self.header)

    def layout(self):
        text = self.text
        content = re.search(r"Content Type:\s+(\w+)", text)
        prog = re.search(r"ProgID:\s+0x([0-9a-fA-F]{16})", text)
        if not content or not prog or not self.tree:
            raise Problem("Missing NCA metadata. Check your keys and NSTool version.")
        formats = {
            int(n): fmt
            for n, fmt in re.findall(
                r"(?m)^    ([0-3]):\n      Offset:[^\n]*\n      Size:[^\n]*\n      Format Type: +(\w+)",
                text,
            )
        }
        return Layout(content[1], int(prog[1], 16), formats, self.files)


@dataclass
class Layout:
    kind: str
    program: int
    formats: dict[int, str]
    files: list[tuple[str, ...]]

    def locate(self, target):
        choices = []
        for i, fmt in self.formats.items():
            paths = [p[1:] for p in self.files if p[0] == str(i)]
            roots = {p[0].lower() for p in paths if len(p) == 1}
            if not paths:
                continue
            if target == "romfs" and fmt == "RomFs":
                choices.append((i, paths))
            if (
                target == "exefs"
                and fmt == "PartitionFs"
                and ("main.npdm" in roots or "main" in roots)
            ):
                choices.append((i, paths))
        if len(choices) != 1:
            raise Problem(
                f"Could not identify one readable {target} partition. Check your selection and keys."
            )
        return choices[0]
