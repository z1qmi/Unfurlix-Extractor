"""Job planning, staging, extraction and publication. No GUI dependencies."""

import os
import shutil
import tempfile
from pathlib import Path

from .backend import BUNDLED_TOOL, FORMATS, NSTool, key_home
from .compression import restore, unpack_xcz
from .metadata import APP, DLC, PATCH, Problem, Title, classify, read_cnmt, valid_name


def file_path(value, description):
    if not value or not Path(value).is_file():
        raise Problem(f"Select a valid {description}.")
    return Path(value).resolve()


def space(folder, estimate):
    free = shutil.disk_usage(folder).free
    need = estimate + 64 * 1024**2
    if free < need:
        raise Problem(
            f"Insufficient space. Allow about {need / 1024**3:.2f} GiB, with {free / 1024**3:.2f} GiB available."
        )


def verify(folder, expected, check, sizes):
    """Match every regular output to both the inspected tree and its source length."""
    if not expected:
        raise Problem("The selected archive has no files to extract.")
    remaining = set()
    for index, parts in enumerate(expected):
        if index % 256 == 0:
            check()
        key = tuple(part.casefold() for part in parts)
        if key in remaining:
            raise Problem("Colliding output paths in the filesystem tree.")
        remaining.add(key)

    def fail(error):
        raise Problem("Could not inspect the extracted folder.") from error

    for parent, dirs, files in os.walk(folder, onerror=fail):
        check()
        root = Path(parent)
        if any((root / name).is_symlink() or (root / name).is_junction() for name in dirs):
            raise Problem("Unexpected link in the extracted folder.")
        for index, name in enumerate(files):
            if index % 256 == 0:
                check()
            path = root / name
            key = tuple(part.casefold() for part in path.relative_to(folder).parts)
            if key not in remaining or path.is_symlink() or not path.is_file():
                raise Problem("Unexpected file or link in the extracted folder.")
            if path not in sizes:
                raise Problem("Missing source file size. Restore the bundled NSTool build.")
            if path.stat().st_size != sizes[path]:
                raise Problem("Incomplete extraction. An output file size differs from its source.")
            remaining.remove(key)
    if remaining:
        raise Problem(
            f"Missing {len(remaining):,} expected file(s). Check path lengths and the dump."
        )


def destination(folder, stem):
    name = stem[:110].rstrip(". ")
    if not valid_name(name):
        name = "Game"
    for i in range(1, 10000):
        path = folder / (name if i == 1 else f"{name} ({i})")
        if not os.path.lexists(path):
            return path
    raise Problem("Choose another output folder.")


class Job:
    def __init__(self, options, log, interrupted):
        self.o = options
        self.log = log
        self.interrupted = interrupted
        self.work = None
        self.result = None
        self.raw_dlc = []
        self.dlc_ids = set()

    def execute(self):
        o = self.o
        if not BUNDLED_TOOL.is_file():
            raise Problem("Bundled NSTool is missing. Restore the app or rebuild it from source.")
        keys = file_path(o.keys, "production keyset in Settings")
        titles = file_path(o.titles, "title key file in Settings") if o.titles else None
        if not o.romfs and not o.exefs:
            raise Problem("Select RomFS, ExeFS or both.")
        if not o.base:
            raise Problem("Select a base game or individual NCA.")
        sources = [
            file_path(s, "game, update or DLC file") for s in [o.base, o.update, *o.dlc] if s
        ]
        if len(set(sources)) != len(sources):
            raise Problem("A game file was selected more than once.")
        if any(p.suffix.lower() not in FORMATS for p in sources):
            raise Problem("Use only NSP, NSZ, XCI, XCZ or NCA files.")
        if not o.output:
            raise Problem("Choose a local destination folder.")
        out = Path(o.output).resolve()
        if any(str(p).startswith("\\\\") for p in (out, keys, *sources, titles or keys)):
            raise Problem("Choose local drives for input, key files and output.")
        out.mkdir(parents=True, exist_ok=True)
        total = sum(p.stat().st_size for p in sources)
        unpack = sum(p.stat().st_size for p in sources if p.suffix.lower() != ".nca")
        space(out, total + unpack)
        self.log(
            f"Initial space estimate before decompression · {(total + unpack + 64 * 1024**2) / 1024**3:.2f} GiB."
        )
        with key_home(titles) as home:
            self.ns = NSTool(BUNDLED_TOOL, keys, home, self.log, self.interrupted)
            self.ns.probe()
            self.work = Path(tempfile.mkdtemp(prefix=".unfurlix-", dir=out))
            self.stage = self.work / "result"
            self.stage.mkdir()
            name = self.process(sources)
            self.ns.check()
        # Windows rename never replaces an existing destination. The entire
        # verified tree is published at once, on the same volume.
        dest = destination(out, name)
        self.ns.check()
        self.stage.rename(dest)
        self.result = dest
        self.log("Verified all requested outputs. Open the folder to view them.")
        if o.cleanup:
            try:
                shutil.rmtree(self.work)
                self.work = None
                self.log("Temporary extraction files removed.")
            except OSError:
                self.log("Output is complete, but some temporary files could not be removed.")
        return dest

    def unpack(self, path, index):
        xci = FORMATS[path.suffix.lower()] == "xci"
        folder = self.work / f"input{index}"
        self.log(f"Inspecting package {index + 1} · {path.suffix[1:].upper()}.")
        if path.suffix.lower() == ".xcz":
            items = unpack_xcz(path, folder, self.ns.check)
        else:
            items = self.unpack_standard(path, folder, xci)
        return self.inspect_members(path, index, folder, items)

    def unpack_standard(self, path, folder, xci):
        tree = self.ns.call(path)
        expected = [p[1:] for p in tree.files if p[0] == "secure"] if xci else tree.files
        if not expected:
            raise Problem("No game files found in the package or XCI secure partition.")
        self.log(f"Unpacking {len(expected):,} package files.")
        written = self.ns.call(path, extracts=[("/secure" if xci else "/", folder)])
        verify(folder, expected, self.ns.check, written.sizes)
        return [folder.joinpath(*p) for p in expected]

    def inspect_members(self, path, index, folder, items):
        ncas = []
        for item in items:
            self.ns.check()
            if item.suffix.lower() == ".ncz":
                ncas.append(restore(item, self.ns.check, space, self.log))
            elif item.suffix.lower() == ".nca":
                ncas.append(item)
        tickets = [p for p in items if p.suffix.lower() == ".tik"]
        files = {p.name.lower().split(".")[0]: p for p in ncas}
        if len(files) != len(ncas):
            raise Problem("Ambiguous NCA names in one package.")
        if tickets:
            self.log(f"Found {len(tickets)} local ticket(s).")
        meta = [p for p in ncas if p.name.lower().endswith(".cnmt.nca")]
        if not meta:
            self.log("Locating Meta archives by NCA header.")
            meta = [p for p in ncas if self.ns.call(p, tickets=tickets).layout().kind == "Meta"]
        found = []
        for i, nca in enumerate(meta):
            layout = self.ns.call(nca, tickets=tickets).layout()
            if layout.kind != "Meta":
                raise Problem("Unexpected NCA type for content metadata.")
            target = folder.parent / f"meta{index}-{i}"
            written = self.ns.call(nca, tickets=tickets, extracts=[("/", target)])
            verify(target, layout.files, self.ns.check, written.sizes)
            for cnmt in target.rglob("*.cnmt"):
                title = read_cnmt(cnmt, path, files, tickets)
                if title:
                    kind = {APP: "Application", PATCH: "Update", DLC: "DLC"}[title.kind]
                    self.log(f"{kind} · {title.tid:016X} · version {title.version}")
                    found.append(title)
        if not found:
            raise Problem(
                "Missing Application, Patch or DLC metadata. For a loose NCA, select it directly."
            )
        return found

    def process(self, sources):
        titles = []
        raw = []
        for i, path in enumerate(sources):
            if path.suffix.lower() == ".nca":
                raw.append(path)
            else:
                titles.extend(self.unpack(path, i))
        raw_base = sources[0] if sources[0] in raw else None
        raw_patch = sources[1] if self.o.update and sources[1] in raw else None
        self.raw_dlc = [p for p in raw if p not in (raw_base, raw_patch)]
        if raw_base:
            if any(t.kind == APP for t in titles):
                raise Problem("Choose one base game. Place loose NCAs in their correct fields.")
            name = raw_base.stem
            base_files = {0: raw_base}
            base_tickets = []
            preview = self.inspect(
                raw_base, [], merging=bool(raw_patch or any(t.kind == PATCH for t in titles))
            )
            application_id = preview.program
            if preview.kind != "Program":
                if len(sources) > 1:
                    raise Problem("Only Program NCAs can be used as a base for other files.")
                if preview.kind == "Meta":
                    self.log("Meta NCA selected. Exporting the content metadata.")
                    out = self.stage / "metadata"
                    written = self.ns.call(raw_base, extracts=[("/", out)])
                    verify(out, preview.files, self.ns.check, written.sizes)
                elif self.o.romfs:
                    self.log("Standalone data archive · extracting RomFS only.")
                    self.extract(raw_base, preview, [], self.stage, data_only=True)
                else:
                    raise Problem("This standalone archive has no ExeFS. Enable RomFS.")
                return name
            # Use a standalone Program header for compatibility checks.
            titles.append(
                Title(application_id, 0, APP, application_id + 0x800, [], raw_base, {}, [])
            )
        base, patch, dlcs = classify(titles)
        if not raw_base:
            name = base.source.stem
            base_files = base.content(1)
            base_tickets = base.tickets
        if raw_patch and patch:
            raise Problem("Choose either a patch package or a loose patch NCA.")
        patch_files = patch.content(1) if patch else ({0: raw_patch} if raw_patch else {})
        if not patch_files.keys() <= base_files.keys():
            raise Problem("Patch Program indices do not match the base Application.")
        for idx, path in sorted(base_files.items()):
            update = patch_files.get(idx)
            parent = (
                self.stage
                if idx == 0 or len(base_files) == 1
                else self.stage / "programs" / str(idx)
            )
            self.log(f"Checking base Program {idx}.")
            layout = preview if raw_base else self.inspect(path, base_tickets, merging=bool(update))
            if layout.kind != "Program" or layout.program != base.tid + idx:
                raise Problem("Base Program header does not match its Application metadata.")
            if update:
                self.log("Checking patch with matching base NCA and both sets of tickets.")
                tickets = base_tickets + (patch.tickets if patch else [])
                merged = self.inspect(update, tickets, base=path)
                if merged.kind != "Program" or merged.program != layout.program:
                    raise Problem("Base and update Program IDs do not match.")
                self.extract(update, merged, tickets, parent, base=path)
            else:
                self.extract(path, layout, base_tickets, parent)
        for title in dlcs:
            data = title.content(2)
            folder = self.dlc_folder(title.tid)
            for idx, path in data.items():
                layout = self.inspect(path, title.tickets)
                if layout.kind not in ("Data", "PublicData") or layout.program != title.tid:
                    raise Problem("DLC NCA header does not match its title metadata.")
                self.extract(
                    path,
                    layout,
                    title.tickets,
                    folder if len(data) == 1 else folder / str(idx),
                    dlc=True,
                )
        for p in self.raw_dlc:
            layout = self.inspect(p, [])
            if (
                layout.kind not in ("Data", "PublicData")
                or not 0x1000 <= layout.program - base.tid < 0x2000
            ):
                raise Problem(
                    "Loose DLC must be a compatible Data NCA. Use the package for CNMT checks."
                )
            self.extract(p, layout, [], self.dlc_folder(layout.program), dlc=True)
        return name

    def dlc_folder(self, tid):
        if tid in self.dlc_ids:
            raise Problem("Duplicate DLC title ID.")
        self.dlc_ids.add(tid)
        self.log(f"Extracting DLC · {tid:016X}.")
        return self.stage / "dlc" / f"{tid:016X}"

    def inspect(self, path, tickets, base=None, merging=False):
        return self.ns.call(path, tickets=tickets, base=base, merging=merging).layout()

    def extract(self, path, layout, tickets, parent, base=None, dlc=False, data_only=False):
        jobs = []
        checks = []
        parent.mkdir(parents=True, exist_ok=True)
        for kind, enabled in (
            ("romfs", dlc or self.o.romfs),
            ("exefs", not (data_only or dlc) and self.o.exefs),
        ):
            if not enabled:
                continue
            part, expected = layout.locate(kind)
            target = parent / kind
            jobs.append((f"/{part}", target))
            checks.append((target, expected))
            self.log(
                f"{'Merged ' if base else ''}{'RomFS' if kind == 'romfs' else 'ExeFS'} · partition {part} · {len(expected):,} files."
            )
        space(self.stage, path.stat().st_size + (base.stat().st_size if base else 0))
        written = self.ns.call(path, tickets=tickets, base=base, extracts=jobs)
        self.log("Checking output against the filesystem tree.")
        for target, expected in checks:
            verify(target, expected, self.ns.check, written.sizes)
