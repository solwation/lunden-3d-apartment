#!/usr/bin/env python3
"""Extract the managed Lunden.dll entry read-only from an installed signed single-file Lunden.exe (#2673)."""
import hashlib
import json
import struct
import sys
from pathlib import Path

SIG_PREFIX = bytes.fromhex("8b1202b96a612038727b930214d7a032")


def read_7bit(buf: bytes, offset: int):
    value = 0
    shift = 0
    while True:
        b = buf[offset]
        offset += 1
        value |= (b & 0x7F) << shift
        if not (b & 0x80):
            return value, offset
        shift += 7


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: extract-lunden-dll.py <Lunden.exe> <out Lunden.dll>")
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    data = src.read_bytes()
    pos = data.find(SIG_PREFIX)
    if pos < 8:
        raise SystemExit(f"Single-file bundle signature not found in {src}")
    header_off = struct.unpack_from("<q", data, pos - 8)[0]
    major, minor, count = struct.unpack_from("<iii", data, header_off)
    off = header_off + 12
    blen, off = read_7bit(data, off)
    off += blen
    if major >= 2:
        off += 40  # depsJsonOffset/Size, runtimeConfigOffset/Size, flags
    found = None
    for _ in range(count):
        foff, fsize = struct.unpack_from("<qq", data, off)
        off += 16
        csize = 0
        if major >= 6:
            (csize,) = struct.unpack_from("<q", data, off)
            off += 8
        off += 1  # file type
        nlen, off = read_7bit(data, off)
        name = data[off : off + nlen].decode("utf-8")
        off += nlen
        if name == "Lunden.dll":
            if csize != 0:
                raise SystemExit(f"Compressed bundle entry not supported (csize={csize})")
            found = data[foff : foff + fsize]
            break
    if found is None or found[:2] != b"MZ":
        raise SystemExit(f"Lunden.dll entry not found or invalid PE in {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(found)
    print(
        json.dumps(
            {
                "launcherPath": str(src),
                "launcherSize": len(data),
                "launcherSha256": hashlib.sha256(data).hexdigest(),
                "bundleVersion": f"{major}.{minor}",
                "bundleFiles": count,
                "dllPath": str(dst),
                "dllSize": len(found),
                "dllSha256": hashlib.sha256(found).hexdigest(),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
