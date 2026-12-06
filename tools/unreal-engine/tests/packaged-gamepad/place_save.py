"""#2815: copy a synthetic LundenSave.sav and set its PlaceLocation (cm) and PlaceRotation (pitch, yaw in degrees).

usage: place_save.py <template.sav> <out.sav> x y z pitch yaw

The template is #2591's synthetic test profile. In UE 5.8's GVAS layout each struct property ends with
"/Script/CoreUObject\\0", 4 zero bytes, its size (int32, 24) and one flag byte, then three float64 values.
"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
x, y, z, pitch, yaw = map(float, sys.argv[3:8])
b = bytearray(open(src, "rb").read())
PATH = b"/Script/CoreUObject\x00"


def put(name, values):
    at = b.find(name.encode())
    if at < 0:
        raise SystemExit(f"{name} missing")
    core = b.find(PATH, at) + len(PATH)
    if struct.unpack_from("<I", b, core + 4)[0] != 24:
        raise SystemExit(f"{name}: unexpected header {bytes(b[core:core + 9]).hex()}")
    old = struct.unpack_from("<3d", b, core + 9)
    struct.pack_into("<3d", b, core + 9, *values)
    print(f"{name}: {old} -> {values}")


put("PlaceLocation", (x, y, z))
put("PlaceRotation", (pitch, yaw, 0.0))
open(dst, "wb").write(b)
