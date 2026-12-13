"""Mean brightness of a centred crop of an 8-bit RGB/RGBA PNG, with the standard library only (#2904)."""
import struct
import zlib
from pathlib import Path


def rows(path):
    """(width, height, channels, the unfiltered scanlines)."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"{path} is not a PNG")
    at, packed, head = 8, b"", None
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        at += size + 12
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            packed += body
        elif kind == b"IEND":
            break
    if not head or head[2] != 8 or head[3] not in (2, 6) or head[6]:
        raise RuntimeError(f"{path}: only plain 8-bit RGB or RGBA is read, not {head}")
    width, height, n = head[0], head[1], 3 if head[3] == 2 else 4
    raw, stride, above, lines = zlib.decompress(packed), width * n, bytearray(width * n), []
    for y in range(height):
        start = y * (stride + 1)
        mode, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        if mode == 1:
            for i in range(n, stride):
                line[i] = (line[i] + line[i - n]) & 255
        elif mode == 2:
            line = bytearray((a + b) & 255 for a, b in zip(line, above))
        elif mode == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - n] if i >= n else 0) + above[i]) // 2) & 255
        elif mode == 4:
            for i in range(stride):
                a, b, c = (line[i - n] if i >= n else 0), above[i], (above[i - n] if i >= n else 0)
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif mode:
            raise RuntimeError(f"{path}: PNG filter {mode}")
        lines.append(line)
        above = line
    return width, height, n, lines


def mean(path, half_width, half_height):
    """Mean displayed luma (0..1, sRGB-encoded values) within half_width x half_height pixels of the middle."""
    width, height, n, lines = rows(path)
    x0, x1 = max(0, int(width / 2 - half_width)), min(width, int(width / 2 + half_width) + 1)
    y0, y1 = max(0, int(height / 2 - half_height)), min(height, int(height / 2 + half_height) + 1)
    total = 0.0
    for line in lines[y0:y1]:
        part = line[x0 * n:x1 * n]
        total += .2126 * sum(part[0::n]) + .7152 * sum(part[1::n]) + .0722 * sum(part[2::n])
    return total / (255 * (x1 - x0) * (y1 - y0))
