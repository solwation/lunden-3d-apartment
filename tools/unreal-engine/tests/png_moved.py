"""#2348: which pixels of two 8-bit PNG viewport captures differ (test_peer_wind.py, test_peer_sway.py)."""
import struct
import zlib


def pixels(path):
    """(width, height, rows of RGB(A) bytes) of an 8-bit PNG."""
    data, at, parts = path.read_bytes(), 8, []
    width = height = step = 0
    while at < len(data):
        size, kind = struct.unpack(">I4s", data[at:at + 8])
        body = data[at + 8:at + 8 + size]
        if kind == b"IHDR":
            width, height, _, colour = struct.unpack(">IIBB", body[:10])
            step = 4 if colour == 6 else 3
        elif kind == b"IDAT":
            parts.append(body)
        at += 12 + size
    raw, line, rows, prior = zlib.decompress(b"".join(parts)), width * step, [], bytearray(width * step)
    for y in range(height):
        kind, row = raw[y * (line + 1)], bytearray(raw[y * (line + 1) + 1:(y + 1) * (line + 1)])
        for i in range(line):
            a, b, c = row[i - step] if i >= step else 0, prior[i], prior[i - step] if i >= step else 0
            p = a + b - c
            paeth = a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else b if abs(p - b) <= abs(p - c) else c
            row[i] = (row[i] + (0, a, b, (a + b) // 2, paeth)[kind]) & 255
        rows.append(row)
        prior = row
    return width, height, step, rows


def moved(a, b, box):
    """Pixels inside `box` (x0, y0, x1, y1) that differ clearly between the two pictures."""
    _, _, step, ra = pixels(a)
    _, _, _, rb = pixels(b)
    x0, y0, x1, y1 = box
    return sum(1 for y in range(y0, y1) for x in range(x0, x1)
               if sum(abs(ra[y][x * step + i] - rb[y][x * step + i]) for i in range(3)) > 40)
