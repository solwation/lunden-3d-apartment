"""#3055: the task cards' ballot boxes and tick, drawn as white-on-transparent 64 px PNGs (tinted where they are used).

The web writes them as text (src/tasks.js renderUI: '☑' / '☐' before each goal, '✓ Utfört' in the card's badge), which
Windows draws from Segoe UI Symbol; the Unreal UI fonts have no such glyphs. Run with plain Python 3 (no packages):
    python3 tools/unreal-engine/ui-art/marks/task-marks.py
writes box-off.png, box-on.png and tick.png next to this file. The output is deterministic.
"""
import math
from pathlib import Path
import struct
import zlib

SIZE = 64
SAMPLES = 4  # supersampling per axis for the edges
BOX = (10, 10, 54, 54)  # the box's outer square (Segoe UI Symbol's ballot box fills about 70 % of the em)
STROKE = 4.0  # the box's line width
TICK = ((18, 33), (28, 44), (47, 19))  # the tick inside the box
FREE_TICK = ((8, 34), (24, 50), (56, 14))  # the badge's ✓ on its own
TICK_WIDTH = 6.0


def segment_distance(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def in_box_line(px, py):
    x0, y0, x1, y1 = BOX
    outer = x0 <= px <= x1 and y0 <= py <= y1
    inner = x0 + STROKE < px < x1 - STROKE and y0 + STROKE < py < y1 - STROKE
    return outer and not inner


def in_tick(px, py, points, width):
    return any(segment_distance(px, py, points[i], points[i + 1]) <= width / 2 for i in range(len(points) - 1))


def draw(inside):
    rows = []
    for y in range(SIZE):
        row = bytearray([0])
        for x in range(SIZE):
            hits = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    if inside(x + (sx + .5) / SAMPLES, y + (sy + .5) / SAMPLES):
                        hits += 1
            row += bytes((255, 255, 255, round(255 * hits / SAMPLES ** 2)))
        rows.append(bytes(row))
    return b"".join(rows)


def png(path, raw):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    head = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    here = Path(__file__).resolve().parent
    png(here / "box-off.png", draw(in_box_line))
    png(here / "box-on.png", draw(lambda x, y: in_box_line(x, y) or in_tick(x, y, TICK, TICK_WIDTH - 1)))
    png(here / "tick.png", draw(lambda x, y: in_tick(x, y, FREE_TICK, TICK_WIDTH)))


if __name__ == "__main__":
    main()
