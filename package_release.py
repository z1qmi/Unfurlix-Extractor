"""Check and archive the Windows executable with a small, explicit file list."""

import subprocess
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PyInstaller.archive.readers import CArchiveReader

from unfurlix import __version__


def package():
    root = Path(__file__).resolve().parent
    binary = root / "dist" / "Unfurlix Extractor.exe"
    subprocess.run([binary, "--self-test"], timeout=60, check=True)
    reader = CArchiveReader(str(binary))
    names = {name.replace("\\", "/"): name for name in reader.toc}
    forbidden = (
        ".keys",
        ".nsp",
        ".nsz",
        ".xci",
        ".xcz",
        ".nca",
        ".ncz",
        ".tik",
        ".cert",
        "settings.json",
    )
    if any(n.lower().endswith(forbidden) for n in names):
        raise RuntimeError("Unexpected private file in executable")
    for item in [
        "unfurlix/native/nstool.exe",
        "LICENSE",
        "notices/NSTool.txt",
        "notices/PyCryptodome.txt",
        "notices/Zstandard.txt",
        "notices/python-zstandard.txt",
    ]:
        if reader.extract(names[item]) != (root / item).read_bytes():
            raise RuntimeError("Bundled content differs from " + item)
    output = root / "release"
    output.mkdir(exist_ok=True)
    archive = output / f"Unfurlix-Extractor-v{__version__}-windows-x64.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as z:
        z.write(binary, binary.name)
        for name in [
            "LICENSE",
            "README.md",
            "CHANGELOG.md",
            "TESTING.md",
            "SECURITY.md",
            "CONTRIBUTING.md",
            "docs/extractor.png",
            "docs/light.png",
            "notices/README.md",
        ]:
            z.write(root / name, name)
        for notice in sorted((root / "notices").glob("*.txt")):
            z.write(notice, notice.relative_to(root))
    with ZipFile(archive) as z:
        if z.testzip() or z.read(binary.name) != binary.read_bytes():
            raise RuntimeError("Archive verification failed")
    checksum = sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(
        f"{checksum}  {archive.name}\n", encoding="ascii", newline="\n"
    )
    print(archive, checksum)


if __name__ == "__main__":
    package()
