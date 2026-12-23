"""Restore encrypted NCA files from staged NSZ/XCZ members, offline."""

import re
from hashlib import sha256
from struct import Struct

import zstandard as zstd
from Crypto.Cipher import AES

from .metadata import Problem, valid_name

HEADER = 0x4000
CHUNK = 1024 * 1024
SECTION = Struct("<QQQ8x16s16s")
BLOCK = Struct("<BBBBIQ")
INVALID = "Invalid or incomplete NSZ/XCZ data. Check the original package."


def exact(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise Problem(INVALID)
    return data


def sections(src):
    if exact(src, 8) != b"NCZSECTN":
        raise Problem(INVALID)
    count = int.from_bytes(exact(src, 8), "little")
    if not 1 <= count <= 65536:
        raise Problem(INVALID)
    spans = []
    pos = HEADER
    for index in range(count):
        start, length, mode, key, counter = SECTION.unpack(exact(src, SECTION.size))
        end = start + length
        # A leading gap is stored verbatim. The first section can also
        # start inside the uncompressed prefix.
        if index == 0 and start > HEADER:
            spans.append((start, 1, None, None))
            pos = start
        if not spans and end <= HEADER:
            continue
        if (spans and start != pos) or end <= pos or mode not in (0, 1, 3, 4):
            raise Problem(INVALID)
        spans.append((end, mode, key, counter))
        pos = end
    if not spans:
        raise Problem(INVALID)
    return spans


def chunks(src, size, check):
    decoder = zstd.ZstdDecompressor(max_window_size=256 * CHUNK)
    if exact(src, 8) != b"NCZBLOCK":
        src.seek(-8, 1)
        with decoder.stream_reader(src, closefd=False) as reader:
            while size:
                check()
                data = reader.read(min(size, CHUNK))
                if not data:
                    raise Problem(INVALID)
                size -= len(data)
                yield data
            if reader.read(1):
                raise Problem(INVALID)
        return

    version, kind, _, exponent, count, total = BLOCK.unpack(exact(src, BLOCK.size))
    if version != 2 or kind != 1 or not 14 <= exponent <= 26:
        raise Problem("Unsupported NCZ block format. Use version 2 with blocks up to 64 MiB.")
    block = 1 << exponent
    if total != size or count != (size + block - 1) // block or count > 2**24:
        raise Problem(INVALID)
    lengths = exact(src, 4 * count)
    for offset in range(0, len(lengths), 4):
        check()
        stored = int.from_bytes(lengths[offset : offset + 4], "little")
        expected = min(size, block)
        if not 0 < stored <= expected:
            raise Problem(INVALID)
        data = exact(src, stored)
        # Incompressible blocks are stored raw, including the final partial block.
        if stored < expected:
            declared = zstd.frame_content_size(data)
            if declared not in (-1, expected):
                raise Problem(INVALID)
            data = decoder.decompress(data, max_output_size=expected, allow_extra_data=False)
            if len(data) != expected:
                raise Problem(INVALID)
        yield data
        size -= expected


def restore(path, check, space, log):
    target = path.with_suffix(".nca")
    if target.exists() or not re.fullmatch(r"[0-9a-fA-F]{32}", path.stem):
        raise Problem("Duplicate or nonstandard compressed content ID.")
    try:
        with path.open("rb") as src:
            header = exact(src, HEADER)
            spans = sections(src)
            total = spans[-1][0]
            space(path.parent, total * 2)
            log(f"Restoring compressed content · {total:,} bytes.")
            digest = sha256(header)
            pos = HEADER
            span = 0
            cipher = None
            report_at = 256 * CHUNK
            with target.open("xb") as out:
                out.write(header)
                for chunk in chunks(src, total - HEADER, check):
                    view = memoryview(chunk)
                    while view:
                        check()
                        end, mode, key, counter = spans[span]
                        length = min(len(view), end - pos, CHUNK)
                        data, view = view[:length], view[length:]
                        # Reapply the original encryption before writing. Never
                        # persist decompressed plaintext or log section fields.
                        if mode in (3, 4):
                            if cipher is None:
                                cipher = AES.new(
                                    key, AES.MODE_CTR, nonce=counter[:8], initial_value=pos // 16
                                )
                                cipher.encrypt(bytes(pos % 16))
                            data = cipher.encrypt(data)
                        out.write(data)
                        digest.update(data)
                        pos += length
                        if pos == end:
                            span += 1
                            cipher = None
                        if pos >= report_at:
                            log(f"Restored {pos:,} of {total:,} bytes.")
                            report_at += 256 * CHUNK
            if pos != total or digest.hexdigest()[:32] != path.stem.lower():
                raise Problem("Restored NCA content ID mismatch. Check the NSZ or XCZ file.")
    except (zstd.ZstdError, ValueError, OverflowError):
        raise Problem(INVALID) from None
    log("Restored NCA content ID verified.")
    return target


def hfs_entries(src, start, size, root=False):
    """Read bounded HFS0 extents. XCZ can omit the final sector's padding."""
    src.seek(start)
    magic, count, strings = Struct("<4sII4x").unpack(exact(src, 16))
    base = 16 + count * 64 + strings
    if magic != b"HFS0" or not 0 < count <= 65536 or base > min(size, 16 * CHUNK):
        raise Problem(INVALID)
    records = exact(src, count * 64)
    names = exact(src, strings)
    entries = {}
    for offset, length, index in Struct("<QQI44x").iter_unpack(records):
        end = names.find(b"\0", index, index + 256)
        if end < 0:
            raise Problem(INVALID)
        try:
            name = names[index:end].decode("utf8").lower()
        except UnicodeError:
            raise Problem(INVALID) from None
        if not valid_name(name) or name in entries:
            raise Problem(INVALID)
        offset += base
        if offset > size or offset + length > size + (511 if root else 0):
            raise Problem(INVALID)
        entries[name] = (start + offset, min(length, size - offset))
    previous = start
    for offset, length in sorted(entries.values()):
        if length and offset < previous:
            raise Problem(INVALID)
        previous = offset + length
    return entries


def unpack_xcz(path, folder, check):
    # NSZ writers retain the cartridge header even when the partition
    # sizes and hashes have changed. Read the actual secure partition table.
    with path.open("rb") as src:
        src.seek(0x100)
        if exact(src, 4) != b"HEAD":
            raise Problem(INVALID)
        root = hfs_entries(src, 0xF000, path.stat().st_size - 0xF000, root=True)
        if "secure" not in root:
            raise Problem("Missing XCZ secure partition.")
        entries = hfs_entries(src, *root["secure"])
        folder.mkdir()
        items = []
        for name, (offset, size) in entries.items():
            check()
            if not name.endswith((".nca", ".ncz", ".tik")):
                continue
            target = folder / name
            src.seek(offset)
            with target.open("xb") as out:
                while size:
                    check()
                    chunk = exact(src, min(size, CHUNK))
                    out.write(chunk)
                    size -= len(chunk)
            items.append(target)
        return items
