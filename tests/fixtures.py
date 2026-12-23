"""Generate tiny, unsigned test containers. No console files or persistent keys."""

import os
from hashlib import sha256
from struct import pack, pack_into


def pfs(files):
    names = entries = body = b""
    for name, data in files.items():
        entries += pack("<QQII", len(body), len(data), len(names), 0)
        names += name.encode() + b"\0"
        body += data
    names += bytes(-(len(names) + len(entries)) % 16)
    return pack("<4sIII", b"PFS0", len(files), len(names), 0) + entries + names + body


def romfs(data, name=b"note.txt"):
    sentinel = 0xFFFFFFFF
    directory = pack("<6I", 0, sentinel, sentinel, 0, sentinel, 0)
    file = (
        pack("<IIQQII", 0, sentinel, 0, len(data), sentinel, len(name))
        + name
        + bytes(-len(name) % 4)
    )
    return (
        pack("<10Q", 80, 544, 4, 548, 24, 572, 4, 576, len(file), 512)
        + bytes(432)
        + data.ljust(32, b"\0")
        + bytes(4)
        + directory
        + bytes(4)
        + file
    )


def bucket(entries, count, size):
    top = pack("<4xIQ", 1, size).ljust(0x4000, b"\0")
    return top + (pack("<4xIQ", count, size) + entries).ljust(0x4000, b"\0")


def patch_body(section):
    # Read "Sample " from the original and "Test" from the encrypted patch.
    entries = [(0, 0, 0), (519, 0, 1), (523, 523, 0)]
    indirect = bucket(b"".join(pack("<QQI", *e) for e in entries), 3, 1024)
    ctr = bucket(bytes(16), 1, 512)
    for i, count in enumerate((3, 1)):
        pack_into("<QQ4sII", section, 256 + i * 32, 512 + i * 32768, 32768, b"BKTR", 1, count)
    return b"Test".ljust(512, b"\0") + indirect + ctr


def nca(key, content, title, parts, rights=None, body_key=None, patch=False):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    header = bytearray(3072)
    if rights:
        header[560:576] = rights
    body = b""
    for i, (kind, data) in parts.items():
        start = 6 + len(body) // 512
        section = bytearray(512)
        enc = (4 if patch and not kind else 3) if body_key else 1
        pack_into("<HBBB", section, 0, 2, kind, 1, enc)
        if enc == 4:
            data = patch_body(section)
        if body_key:
            counter = (start * 32).to_bytes(16, "big")
            stream = Cipher(algorithms.AES(body_key), modes.CTR(counter)).encryptor()
            data = stream.update(data) + stream.finalize()
        body += data + bytes(-len(data) % 512)
        pack_into("<IIB", header, 0x240 + 16 * i, start, 6 + len(body) // 512, 1)
        header[1024 + i * 512 : 1536 + i * 512] = section
        header[640 + i * 32 : 672 + i * 32] = sha256(section).digest()
    pack_into("<4sBBBBQQ", header, 512, b"NCA3", 0, content, 0, 0, len(header) + len(body), title)
    out = b""
    for i in range(6):
        cipher = Cipher(algorithms.AES(key), modes.XTS(i.to_bytes(16, "big"))).encryptor()
        out += cipher.update(header[i * 512 : (i + 1) * 512]) + cipher.finalize()
    return out + body


APP = 0x0100000000AB0000


def ticket(rights, wrapped):
    buf = bytearray(0x2C0)
    pack_into(">I", buf, 0, 0x10004)
    buf[0x140:0x144] = b"Test"
    buf[0x180:0x190] = wrapped
    buf[0x280] = 2
    buf[0x2A0:0x2B0] = rights
    return buf


def hfs(files):
    entries = names = data = b""
    for name, blob in files.items():
        entries += (
            pack("<QQIIQ", len(data), len(blob), len(names), 512, 0) + sha256(blob[:512]).digest()
        )
        names += name.encode() + b"\0"
        data += blob + bytes(-len(blob) % 512)
    return (pack("<4sIII", b"HFS0", len(files), 496 - len(entries), 0) + entries + names).ljust(
        512, b"\0"
    ) + data


def xci(files):
    root = hfs({"secure": hfs(files)})
    data = bytearray(0xF000)
    data[256:260] = b"HEAD"
    pack_into("<I", data, 0x118, (len(data) + len(root)) // 512 - 1)
    pack_into("<QQ", data, 0x130, len(data), 512)
    data[0x140:0x160] = sha256(root[:512]).digest()
    return data + root


def generate(folder, compressed=False, markers=()):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    key = os.urandom(32)
    kek = os.urandom(16)
    (folder / "test.keys").write_text(
        "header_key = " + key.hex() + "\ntitlekek_00 = " + kek.hex() + "\n"
    )
    title_keys = ""
    for num, name in enumerate(("Sample Game", "Patch", "Extra One", "Extra Two")):
        kind = [128, 129, 130, 130][num]
        title = APP + [0, 0x800, 0x1001, 0x1002][num]
        parts = {0: (0, romfs(name.encode()))}
        if num >= 2 and markers:
            parts[0] = (0, romfs(b"", markers[num - 2]))
        if num < 2:
            parts[1] = (1, pfs({"logo.png": b"logo"}))
            parts[2] = (1, pfs({"main": name.encode(), "main.npdm": b"test"}))
        if compressed:
            parts[0] = (0, parts[0][1] + bytes(65536))
        rights = title.to_bytes(8, "big") + bytes(8)
        body_key = os.urandom(16)
        wrapped = Cipher(algorithms.AES(kek), modes.ECB()).encryptor().update(body_key)
        title_keys += rights.hex() + " = " + wrapped.hex() + "\n"
        archive = nca(
            key, 0 if num < 2 else 5, APP if num < 2 else title, parts, rights, body_key, num == 1
        )
        if num == 0:
            (folder / "Sample.nca").write_bytes(archive)
        digest = sha256(archive).digest()
        record = (
            digest
            + digest[:16]
            + len(archive).to_bytes(6, "little")
            + bytes([1 if num < 2 else 2, 0])
        )
        ext = pack("<Q", APP if num else APP + 0x800) + bytes(16 if num == 1 else 8)
        cnmt = pack("<QIBxHH14x", title, int(num == 1) * 65536, kind, len(ext), 1) + ext + record
        meta = nca(key, 1, title, {0: (1, pfs({"sample.cnmt": cnmt + sha256(cnmt).digest()}))})
        files = {
            digest[:16].hex() + ".nca": archive,
            sha256(meta).hexdigest()[:32] + ".cnmt.nca": meta,
            rights.hex() + ".tik": ticket(rights, wrapped),
        }
        (folder / (name + ".nsp")).write_bytes(pfs(files))
        if num == 0:
            (folder / "Cartridge.xci").write_bytes(xci(files))
        if compressed:
            compressed_files(folder, name, files, archive, digest[:16].hex(), body_key, num)
    (folder / "local titles.keys").write_text(title_keys)


def compressed_files(folder, name, files, archive, cid, key, num):
    import zstandard
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    files = files.copy()
    data = archive[0x4000:]
    mode = 1 if num == 1 else 3
    if mode == 3:
        ctr = modes.CTR((0x4000 // 16).to_bytes(16, "big"))
        data = Cipher(algorithms.AES(key), ctr).encryptor().update(data)
    section = pack("<8sQQQQ8x16s16x", b"NCZSECTN", 1, 0x4000, len(data), mode, key)
    prefix = archive[:0x4000] + section
    encode = zstandard.ZstdCompressor().compress
    del files[cid + ".nca"]
    member = cid + ".ncz"
    files[member] = prefix + encode(data)
    (folder / (name + ".nsz")).write_bytes(pfs(files))
    if num == 0:
        blocks = [data[i : i + 16384] for i in range(0, len(data), 16384)]
        blocks = [min((encode(b), b), key=len) for b in blocks]
        table = pack("<8sBBBBIQ", b"NCZBLOCK", 2, 1, 0, 14, len(blocks), len(data))
        files[member] = (
            prefix + table + b"".join(pack("<I", len(b)) for b in blocks) + b"".join(blocks)
        )
        (folder / "Standard.xcz").write_bytes(xci(files))
        # XCZ writers may reserve space before data, omit HFS hashes
        # and retain the original cartridge header.
        header = (folder / "Cartridge.xci").read_bytes()[:0xF000]
        (folder / "Cartridge.xcz").write_bytes(header + sparse_hfs({"secure": sparse_hfs(files)}))


def sparse_hfs(files):
    names = b"".join(name.encode() + bytes(1) for name in files)
    offset = 0x8000 - 16 - 64 * len(files) - len(names)
    records = pack("<4sIII", b"HFS0", len(files), len(names), 0)
    name_offset = 0
    for name, data in files.items():
        records += pack("<QQI44x", offset, len(data), name_offset)
        offset += len(data)
        name_offset += len(name) + 1
    return (records + names).ljust(0x8000, bytes(1)) + b"".join(files.values())
