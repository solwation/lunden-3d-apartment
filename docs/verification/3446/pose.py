"""Read-only probe for the UE 5.8 GVAS layout used by #3446.

python pose.py <test-slot.sav> [--watch]
The columns are Windows file mtime (ms), X/Y/Z (cm), pitch/yaw/roll (degrees).
"""
import argparse
from pathlib import Path
import struct
import time


def triplet(data, name):
    """Same field layout as tools/unreal-engine/tests/packaged-gamepad/place_save.py."""
    prop = name + b"\0"
    start = data.index(struct.pack("<I", len(prop)) + prop)
    marker = b"/Script/CoreUObject\0"
    size = data.index(marker, start) + len(marker) + 4
    if struct.unpack_from("<I", data, size)[0] != 24:
        raise ValueError(f"Unexpected size of {name.decode()}")
    flags = data[size + 4]
    # The editor retains a 16-byte property GUID. Shipping strips it.
    if flags not in (0x08, 0x0A):
        raise ValueError(f"Unexpected flags for {name.decode()}")
    return struct.unpack_from("<3d", data, size + 5 + (16 if flags & 2 else 0))


def read(path):
    stamp = path.stat().st_mtime_ns
    data = path.read_bytes()
    if not data.startswith(b"GVAS") or path.stat().st_mtime_ns != stamp:
        raise ValueError("Missing or incomplete save")
    return stamp, (*triplet(data, b"PlaceLocation"), *triplet(data, b"PlaceRotation"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slot", type=Path)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    last = None
    while True:
        try:
            if args.slot.stat().st_mtime_ns != last:
                last, values = read(args.slot)
                print(last // 1_000_000, *(round(x, 4) for x in values), flush=True)
        except (FileNotFoundError, PermissionError, ValueError, struct.error):
            if not args.watch:
                raise
        if not args.watch:
            break
        time.sleep(0.025)
