# Third-party components

- The built-in NSZ/XCZ reader follows the [NSZ format](https://github.com/nicoboss/nsz). It uses [python-zstandard 0.26.0](python-zstandard.txt), [Zstandard 1.6.0](Zstandard.txt) and [PyCryptodome 4.8.0](PyCryptodome.txt).

- CPython 3.12.10 is distributed under the [Python license](Python.txt).
- PySide6 Essentials, Shiboken6 and the included Qt libraries are from Qt for Python 6.12.1, provided by The Qt Company and contributors. The library license is [GNU LGPL version 3](LGPL-3.0.txt), incorporating the [GNU GPL version 3](GPL-3.0.txt). Upstream source repositories include [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/), [Qt Base](https://code.qt.io/cgit/qt/qtbase.git/), [Qt SVG](https://code.qt.io/cgit/qt/qtsvg.git/) and [Qt Image Formats](https://code.qt.io/cgit/qt/qtimageformats.git/). Use the matching v6.12.1 source version. The application source and build script allow rebuilding with modified compatible libraries.
- PyInstaller 6.22.3 builds the portable executable. See its [license and bootloader exception](PyInstaller.txt).
- The built-in [NSTool v1.9.2](https://github.com/jakcron/nstool/tree/v1.9.2) uses jakcron’s pinned source with a local reporting change in `FsProcess.cpp`. The build adds the source length to each directory extraction record. See [NSTool.txt](NSTool.txt) for Jack’s MIT license.
- The build includes [libtoolchain](libtoolchain.txt), [libpietendo](libpietendo.txt), [fmt](libfmt.txt), [LZ4](liblz4.txt), [Mbed TLS](libmbedtls.txt) under [Apache 2.0](apache-2.0.txt), and runtime code from [LLVM](LLVM.txt) and [MinGW-w64](MinGW-w64.txt).
