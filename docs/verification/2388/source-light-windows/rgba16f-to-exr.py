"""Pack frozen RGBA16F into EXR without changing any channel bits.

See the OpenEXR single-part scan line layout:
https://openexr.com/en/latest/OpenEXRFileLayout.html
Logical scan line 0 is the GL readback's bottom row by design.
"""
from pathlib import Path
import struct
import sys

source, destination = map(Path, sys.argv[1:3])
width, height = map(int, sys.argv[3:])
raw = source.read_bytes()
assert width > 0 and height > 0 and len(raw) == width * height * 8
channel_indices = [('A', 3), ('B', 2), ('G', 1), ('R', 0)]

def attribute(name, value_type, value):
    return (name.encode('ascii') + b'\0' + value_type.encode('ascii') + b'\0'
            + struct.pack('<I', len(value)) + value)

channels = b''.join(name.encode('ascii') + b'\0' + struct.pack('<iB3xii', 1, 0, 1, 1)
                    for name, _ in channel_indices) + b'\0'
window = struct.pack('<4i', 0, 0, width - 1, height - 1)
header = b''.join((
    struct.pack('<2I', 20000630, 2),
    attribute('channels', 'chlist', channels),
    attribute('compression', 'compression', b'\0'),
    attribute('dataWindow', 'box2i', window),
    attribute('displayWindow', 'box2i', window),
    attribute('lineOrder', 'lineOrder', b'\0'),
    attribute('pixelAspectRatio', 'float', struct.pack('<f', 1)),
    attribute('screenWindowCenter', 'v2f', struct.pack('<2f', 0, 0)),
    attribute('screenWindowWidth', 'float', struct.pack('<f', 1)),
    b'\0'
))
stride = width * 8
offset = len(header) + height * 8
with destination.open('xb') as output:
    output.write(header)
    output.write(b''.join(struct.pack('<Q', offset + y * (8 + stride)) for y in range(height)))
    for y in range(height):
        row = raw[y * stride:(y + 1) * stride]
        output.write(struct.pack('<2i', y, stride))
        for _, index in channel_indices:
            start = index * 2
            planes = zip(row[start::8], row[start + 1::8])
            output.write(bytes(b for pair in planes for b in pair))
assert destination.stat().st_size == offset + height * (8 + stride)
