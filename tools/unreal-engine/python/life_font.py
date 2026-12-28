"""#3081: the font of the life row over another player's name tag ("❤ 3", src/ghostbadge.js lifeText).

The engine's TextRender font (RobotoDistanceField) and our sign font (sign_font.py, Roboto) have no U+2764, so the row
showed only the number. UE 5.8's offline font import draws no glyph for the heart on its own code point (measured: DejaVu
Sans and the engine's DroidSansFallback both have it, both came out empty, as U+2212 did, while U+0100, U+0152 and U+2022
were drawn). So the heart is drawn on a Latin-1 code point instead: `heart_ttf` copies DejaVu Sans Bold
(tools/unreal-engine/ui-art/fonts, Bitstream Vera licence in DejaVu-LICENSE.txt) as "Lunden Heart" (the licence asks a
changed font to be renamed) with U+00A4 (¤, never in a life row) mapped to the heart's glyph, and the font is made from that.
`build_network_peers.py` writes STAND_IN for HEART in the row. The font lives in the versioned Network folder beside
BP_LundenPeer (which references it), so a clone needs no Windows font import.

The importer draws through Windows' GDI, which finds the file only while this editor has registered it. Elsewhere the
committed asset is used; without one the row keeps the engine's font."""
import ctypes
from pathlib import Path
import struct
import sys
import tempfile

import unreal as u

PACKAGE, NAME = "/Game/Lunden/Network", "F_LundenPeerLife"
PATH = f"{PACKAGE}/{NAME}"
TAG, VERSION = "Lunden.PeerLifeFont", "4"
SOURCE = Path(__file__).resolve().parents[1] / "ui-art/fonts/DejaVuSans-Bold.ttf"
FAMILY = "Lunden Heart"
HEART, STAND_IN = "\u2764", "\u00a4"
OPTIONS = {
    # the web's badge text is weight 600 (ghostbadge.js): the bold face
    "font_name": FAMILY, "enable_bold": True, "height": 32.0,
    "use_distance_field_alpha": True, "distance_field_scale_factor": 16, "enable_antialiasing": False,
    "create_printable_only": True, "include_ascii_range": True,
    "unicode_range": "0020-007E,00A0-00FF",  # ASCII and Latin-1 (sv-SE's no-break space; ¤ is the heart)
    "texture_page_width": 512, "texture_page_max_height": 512, "x_padding": 3, "y_padding": 3,
}
_font = None


def _checksum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def _bmp_map(cmap):
    """code -> glyph of the (3, 1) format 4 subtable."""
    for i in range(struct.unpack(">H", cmap[2:4])[0]):
        pid, eid, at = struct.unpack(">HHI", cmap[4 + 8 * i:12 + 8 * i])
        if (pid, eid) != (3, 1) or struct.unpack(">H", cmap[at:at + 2])[0] != 4:
            continue
        seg = struct.unpack(">H", cmap[at + 6:at + 8])[0] // 2
        ends = struct.unpack(f">{seg}H", cmap[at + 14:at + 14 + 2 * seg])
        starts = struct.unpack(f">{seg}H", cmap[at + 16 + 2 * seg:at + 16 + 4 * seg])
        deltas = struct.unpack(f">{seg}h", cmap[at + 16 + 4 * seg:at + 16 + 6 * seg])
        ranges_at = at + 16 + 6 * seg
        ranges = struct.unpack(f">{seg}H", cmap[ranges_at:ranges_at + 2 * seg])
        out = {}
        for k in range(seg):
            for code in range(starts[k], ends[k] + 1):
                if code == 0xFFFF:
                    continue
                if ranges[k] == 0:
                    glyph = (code + deltas[k]) & 0xFFFF
                else:
                    where = ranges_at + 2 * k + ranges[k] + 2 * (code - starts[k])
                    glyph = struct.unpack(">H", cmap[where:where + 2])[0]
                    glyph = (glyph + deltas[k]) & 0xFFFF if glyph else 0
                if glyph:
                    out[code] = glyph
        return out
    raise RuntimeError("No (3, 1) format 4 cmap")


def _format4(mapping):
    segments = []  # (start, end, delta)
    for code in sorted(mapping):
        delta = (mapping[code] - code) & 0xFFFF
        if segments and segments[-1][1] == code - 1 and segments[-1][2] == delta:
            segments[-1][1] = code
        else:
            segments.append([code, code, delta])
    segments.append([0xFFFF, 0xFFFF, 1])
    n = len(segments)
    search = 2 * 2 ** (n.bit_length() - 1)
    body = struct.pack(f">{n}H", *(s[1] for s in segments)) + b"\0\0" + struct.pack(f">{n}H", *(s[0] for s in segments))
    body += struct.pack(f">{n}H", *(s[2] for s in segments)) + b"\0\0" * n
    header = struct.pack(">7H", 4, 14 + len(body), 0, 2 * n, search, search.bit_length() - 2, 2 * n - search)
    return struct.pack(">HHHHI", 0, 1, 3, 1, 12) + header + body


def _names(name):
    """The (3, 1) name records with the family renamed (ids 1, 3, 4, 6, 16, 17 dropped or replaced)."""
    count, strings = struct.unpack(">HH", name[2:6])[0], struct.unpack(">HHH", name[0:6])[2]
    records = []
    for i in range(count):
        pid, eid, lang, nid, length, at = struct.unpack(">6H", name[6 + 12 * i:18 + 12 * i])
        if pid == 3 and eid == 1 and lang == 0x409 and nid not in (1, 3, 4, 6, 16, 17):
            records.append((nid, name[strings + at:strings + at + length]))
    for nid, text in ((1, FAMILY), (2, "Bold"), (3, FAMILY + " Bold (DejaVu Sans Bold copy, #3081)"),
                      (4, FAMILY + " Bold"), (6, FAMILY.replace(" ", "") + "-Bold")):
        records = [r for r in records if r[0] != nid] + [(nid, text.encode("utf-16-be"))]
    records.sort()
    table, blob = b"", b""
    for nid, data in records:
        table += struct.pack(">6H", 3, 1, 0x409, nid, len(data), len(blob))
        blob += data
    return struct.pack(">HHH", 0, len(records), 6 + 12 * len(records)) + table + blob


def heart_ttf(source, target):
    """DejaVu Sans Bold renamed FAMILY, its ¤ drawn as its heart (only the cmap and name tables change)."""
    data = Path(source).read_bytes()
    tables = {}
    for i in range(struct.unpack(">H", data[4:6])[0]):
        tag, _, at, length = struct.unpack(">4sIII", data[12 + 16 * i:28 + 16 * i])
        tables[tag] = data[at:at + length]
    mapping = _bmp_map(tables[b"cmap"])
    if ord(HEART) not in mapping:
        raise RuntimeError(f"{source} has no heart")
    mapping[ord(STAND_IN)] = mapping[ord(HEART)]
    tables[b"cmap"] = _format4(mapping)
    tables[b"name"] = _names(tables[b"name"])
    head = bytearray(tables[b"head"])
    head[8:12] = b"\0\0\0\0"
    tables[b"head"] = bytes(head)
    tags = sorted(tables)
    n = len(tags)
    search = 16 * 2 ** (n.bit_length() - 1)
    out = bytearray(struct.pack(">IHHHH", 0x00010000, n, search, (search // 16).bit_length() - 1, 16 * n - search))
    at = 12 + 16 * n
    body = b""
    for tag in tags:
        table = tables[tag]
        out += struct.pack(">4sIII", tag, _checksum(table), at + len(body), len(table))
        body += table + b"\0" * (-len(table) % 4)
    out += body
    where = 12 + 16 * n + sum(len(tables[t]) + (-len(tables[t]) % 4) for t in tags[:tags.index(b"head")])
    struct.pack_into(">I", out, where + 8, (0xB1B0AFBA - _checksum(bytes(out))) & 0xFFFFFFFF)
    Path(target).write_bytes(bytes(out))
    return target


def font():
    """The asset, made when it is missing or of an older version; None when it cannot be made here."""
    global _font
    assets = u.EditorAssetLibrary
    if _font:
        return _font
    if assets.does_asset_exist(PATH):
        _font = assets.load_asset(PATH)
        if _font and assets.get_metadata_tag(_font, TAG) == VERSION:
            return _font
    if sys.platform != "win32":
        if not _font:
            u.log_warning("LUNDEN_PEER_LIFE_FONT is made on Windows only: the life row keeps the engine font (no heart)")
        return _font
    with tempfile.TemporaryDirectory() as folder:
        ttf = heart_ttf(SOURCE, Path(folder) / "LundenHeart-Bold.ttf")
        gdi, private = ctypes.windll.gdi32, 0x10  # FR_PRIVATE: for this process only
        if not gdi.AddFontResourceExW(str(ttf), private, None):
            raise RuntimeError(f"{ttf} cannot be registered")
        try:
            factory = u.TrueTypeFontFactory()
            options = factory.get_editor_property("import_options")
            data = options.get_editor_property("data")
            data.set_editor_properties(OPTIONS)
            options.set_editor_property("data", data)
            if assets.does_asset_exist(PATH) and not assets.delete_asset(PATH):
                raise RuntimeError(f"Could not replace {PATH}")
            _font = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PACKAGE, u.Font, factory)
        finally:
            gdi.RemoveFontResourceExW(str(ttf), private, None)
    if not _font or _font.get_editor_property("font_cache_type") != u.FontCacheType.OFFLINE:
        raise RuntimeError("The peer life font was not made")
    chars = _font.get_editor_property("characters")  # (not remapped: indexed by code)
    sizes = [(chars[ord(c)].get_editor_property("u_size"), chars[ord(c)].get_editor_property("v_size")) for c in (STAND_IN, "1")]
    if len(chars) != 256 or not all(sizes[0]):
        raise RuntimeError(f"The peer life font has no heart glyph: {len(chars)} characters, ¤ {sizes[0]}")
    assets.set_metadata_tag(_font, TAG, VERSION)
    if not assets.save_loaded_asset(_font):
        raise RuntimeError(f"Could not save {PATH}")
    u.log(f"LUNDEN_PEER_LIFE_FONT made {PATH}: heart {sizes[0]}, digit {sizes[1]}")
    return _font
