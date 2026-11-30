"""#2551: publish only a validated PNG stream from an owned Unreal raw export.

Epic 5.8.4 can serialize compressed-array capacity beyond IEND. This module
changes no pixel/chunk bytes and keeps the final-file IEND-at-EOF contract strict.
No Unreal or third-party dependency is needed for the file-boundary operation.
"""
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import zlib

SIGNATURE = b'\x89PNG\r\n\x1a\n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def png_stream(raw, width, height):
    """Return the exact validated RGB/RGBA8 stream, excluding raw capacity suffix.

    This is the noninterlaced 8-bit format produced by our RGBA8 render targets.
    All parsed chunk CRCs/order and the complete IDAT scanline stream must pass.
    The caller must not present the original capacity-bearing file as strict PNG.
    """
    require(type(width) is int and type(height) is int and 0 < width <= 16384 and 0 < height <= 16384,
            'Invalid expected dimensions')
    require(raw[:8] == SIGNATURE, 'PNG signature missing')
    offset, kinds, compressed = 8, [], []
    channels, idat_ended = None, False
    while True:
        require(offset + 12 <= len(raw), 'Truncated PNG chunk header/IEND missing')
        length, kind = struct.unpack('>I4s', raw[offset:offset+8])
        require(length <= 0x7fffffff and offset + 12 + length <= len(raw), 'Truncated/invalid PNG chunk length')
        require(all(65 <= c <= 90 or 97 <= c <= 122 for c in kind) and 65 <= kind[2] <= 90,
                'Invalid PNG chunk type')
        data = raw[offset+8:offset+8+length]
        crc = struct.unpack('>I', raw[offset+8+length:offset+12+length])[0]
        require(zlib.crc32(kind+data) & 0xffffffff == crc, 'PNG CRC mismatch')
        require(kind in (b'IHDR', b'PLTE', b'IDAT', b'IEND') or kind[0] & 32,
                'Unsupported critical PNG chunk')
        if not kinds:
            require(kind == b'IHDR' and length == 13, 'First PNG chunk must be IHDR')
            w, h, depth, colour, compression, filtering, interlace = struct.unpack('>IIBBBBB', data)
            require((w, h) == (width, height), 'PNG dimensions differ')
            require(depth == 8 and colour in (2, 6) and (compression, filtering, interlace) == (0, 0, 0),
                    'Expected noninterlaced RGB/RGBA8 PNG')
            channels = 3 if colour == 2 else 4
        else:
            require(kind != b'IHDR', 'Duplicate PNG IHDR')
        if kind == b'PLTE':
            require(b'PLTE' not in kinds and b'IDAT' not in kinds and 0 < length <= 768 and length % 3 == 0,
                    'Invalid PNG palette/order')
        if kind == b'IDAT':
            require(not idat_ended, 'Noncontiguous PNG IDAT')
            compressed.append(data)
        elif b'IDAT' in kinds:
            idat_ended = True
        kinds.append(kind)
        offset += length + 12
        if kind == b'IEND':
            require(length == 0 and compressed, 'Invalid PNG IEND/missing IDAT')
            break
    expected = height * (1 + width * channels)
    decoder = zlib.decompressobj()
    scanlines = decoder.decompress(b''.join(compressed), expected+1)
    require(len(scanlines) == expected and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
            'Invalid/truncated PNG IDAT data')
    stride = 1 + width * channels
    require(all(scanlines[i] <= 4 for i in range(0, expected, stride)), 'Invalid PNG scanline filter')
    return raw[:offset]


def write_png(raw, target, width, height):
    """Atomically create a NEW final file; refuse existing files, including symlinks."""
    target = Path(target)
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    stream = png_stream(raw, width, height)
    fd, temporary = tempfile.mkstemp(prefix='.lunden-png-', suffix='.tmp', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(stream)
            output.flush()
            os.fsync(output.fileno())
        # Same-filesystem exclusive link publishes a complete file without replacing
        # a target created during validation. Removing our temporary leaves nlink=1.
        os.link(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
    suffix = raw[len(stream):]
    return {'rawBytes': len(raw), 'rawSHA256': hashlib.sha256(raw).hexdigest(),
            'pngBytes': len(stream), 'pngSHA256': hashlib.sha256(stream).hexdigest(),
            'suffixBytes': len(suffix), 'suffixSHA256': hashlib.sha256(suffix).hexdigest(),
            'size': [width, height], 'chunkBytesUnchanged': True}


def export_png(exporter, world, render_target, out_dir, name, width, height):
    """Use the SAME Unreal export API in a private owned directory, then publish."""
    require(bool(name) and name not in ('.', '..') and '/' not in name and '\\' not in name,
            'Expected one output name')
    out = Path(out_dir).resolve()
    target = out / (name + '.png')
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(prefix='.lunden-raw-png-', dir=out) as private:
        raw_path = Path(private) / 'capture.png'
        exporter(world, render_target, private, raw_path.name)
        require(raw_path.is_file() and not raw_path.is_symlink(), 'Owned raw PNG export missing/invalid')
        return write_png(raw_path.read_bytes(), target, width, height)
