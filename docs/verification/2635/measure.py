"""#2635: luminance of #2606's crops (plus the L1007 control crops) in a set of 960 x 540 shots.

    python3 docs/verification/2635/measure.py <dir with <view>-<state>.png> [--crops web|unreal] [state ...]
Y is the mean relative luminance of the saved picture (sRGB decoded, Rec. 709 weights), as #2606 and #2634.
X is the same mean before the NeutralToneMapping curve (three.js; Unreal uses the same curve since #2396), inverted per
pixel; the desaturation above the compression start is ignored. X is linear in the light, so the parts of an
isolation series (window, fill, direct) can be subtracted; Y is what the eye compares.
Crops: docs/verification/2606/crops.json and crops-l1007.json here for the control view. #2606 needed its own
`unreal` rectangles; with #2635's fixed 90 degree player view the Unreal frames line up with the web's pixel for pixel,
so both engines are measured in the `web` rectangles (`--crops unreal` selects #2606's). Standard library only.
"""
import json
from pathlib import Path
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
CROPS = json.loads((HERE.parent / "2606/crops.json").read_text())
CROPS.update(json.loads((HERE / "crops-l1007.json").read_text()))
START, D = 0.76, 0.24  # NeutralToneMapping: StartCompression = 0.8 - 0.04, d = 1 - StartCompression
LIN = [(v / 255) / 12.92 if v / 255 <= 0.04045 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in range(256)]
W = (0.2126, 0.7152, 0.0722)


def png(path):
    """(width, height, rows of bytes RGB) of a non-interlaced 8-bit RGB or RGBA PNG."""
    data = Path(path).read_bytes()
    pos, idat, head = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    w, h, depth, colour, _, _, interlace = head
    if depth != 8 or colour not in (2, 6) or interlace:
        raise ValueError(f"{path}: unsupported PNG")
    bpp = 3 if colour == 2 else 4
    raw, stride, rows, prev = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp)
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], (prev[i - bpp] if i >= bpp else 0)
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line) if bpp == 3 else bytes(v for k, v in enumerate(line) if k % 4 != 3))
        prev = line
    return w, h, rows


def untonemap(c):
    """Inverse NeutralToneMapping of one linear display RGB triple (desaturation ignored)."""
    peak = max(c)
    if peak >= START:
        pre = D * D / max(1 - peak, 1e-4) - D + START
        c = [v * pre / peak for v in c]
    low = min(c)
    x = (max(low, 0) / 6.25) ** 0.5 if low < 0.04 else low + 0.04
    return [v + x - low for v in c]


def stats(image, box):
    _, _, rows = image
    y = x = n = 0
    for row in rows[box[1]:box[3]]:
        for i in range(box[0], box[2]):
            c = [LIN[row[3 * i + k]] for k in range(3)]
            y += sum(a * b for a, b in zip(c, W))
            x += sum(a * b for a, b in zip(untonemap(c), W))
            n += 1
    return {"Y": round(y / n, 6), "X": round(x / n, 6)}


def measure(folder, states, engine="web"):
    out = {}
    for view, crops in CROPS.items():
        for state in states:
            path = Path(folder) / f"{view}-{state}.png"
            if path.is_file():
                image = png(path)
                out[f"{view}-{state}"] = {name: stats(image, box[engine]) for name, box in crops.items() if engine in box}
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    engine = "web"
    if "--crops" in args:
        i = args.index("--crops")
        engine = args[i + 1]
        del args[i:i + 2]
    folder, *states = args
    print(json.dumps(measure(folder, states or ["day"], engine), indent=1))
