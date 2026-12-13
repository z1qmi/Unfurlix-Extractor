"""Compile the pinned upstream tree for Windows x64 using LLVM-MinGW."""

import argparse
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REVISION = "e89ea84bd70c11b67ebec9153fb4a446f18a9d3d"
URL = "https://github.com/jakcron/nstool.git"
LIBS = ("libtoolchain", "libpietendo", "libfmt", "libmbedtls", "liblz4")


def build(source, compiler):
    if not source.exists():
        subprocess.run(
            ["git", "clone", "--depth", "1", "--branch", "v1.9.2", URL, source], check=True
        )

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=source, text=True).strip()

    if git("rev-parse", "HEAD") != REVISION:
        raise SystemExit("Expected NSTool v1.9.2 at " + REVISION)
    git("submodule", "update", "--init", "--depth", "1", "--jobs", "4")
    if git("status", "--porcelain", "--ignore-submodules=none"):
        raise SystemExit("Use a clean upstream source tree.")
    deps = [source / "deps" / name for name in LIBS]
    includes = ["-I" + str(d / "include") for d in deps]
    files = [
        p
        for root in [source, *deps]
        for p in sorted((root / "src").rglob("*"))
        if p.suffix in (".c", ".cpp", ".cc")
    ]
    target = ROOT / "unfurlix" / "native" / "nstool.exe"
    target.parent.mkdir(exist_ok=True)
    cxx = compiler / "x86_64-w64-mingw32-clang++.exe"
    cc = compiler / "x86_64-w64-mingw32-clang.exe"
    if not cxx.is_file() or not cc.is_file():
        raise SystemExit("Pass the bin folder of LLVM-MinGW using --compiler.")
    with tempfile.TemporaryDirectory(prefix="unfurlix-build-") as tmp:

        def compile_one(pair):
            index, path = pair
            obj = Path(tmp) / f"{index}.o"
            lang = [cc, "-std=c11"] if path.suffix == ".c" else [cxx, "-std=c++17"]
            subprocess.run(
                [
                    *lang,
                    "-O2",
                    "-ffunction-sections",
                    "-fdata-sections",
                    *includes,
                    "-c",
                    path,
                    "-o",
                    obj,
                ],
                check=True,
            )
            return obj

        print(f"Building {len(files)} sources from NSTool v1.9.2 and pinned libraries.", flush=True)
        with ThreadPoolExecutor(max_workers=10) as pool:
            objects = list(pool.map(compile_one, enumerate(files)))
        exe = Path(tmp) / "nstool.exe"
        subprocess.run(
            [
                cxx,
                "-static",
                "-municode",
                "-s",
                "-Wl,--gc-sections",
                *objects,
                "-lbcrypt",
                "-lws2_32",
                "-o",
                exe,
            ],
            check=True,
        )
        result = subprocess.run([exe, "--help"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if not result.stdout.startswith(b"NSTool v1.9.2 "):
            raise SystemExit("NSTool version probe failed.")
        shutil.copyfile(exe, target)
        print(f"Built {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=ROOT / "build" / "nstool-src")
    parser.add_argument("--compiler", type=Path, required=True)
    args = parser.parse_args()
    build(args.source.resolve(), args.compiler.resolve())
