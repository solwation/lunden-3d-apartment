"""#2904: L1007's other mirror glasses, read from the export (no Unreal import here, so it is testable offline).

The web puts a planar Reflector over every mirror (src/reflections.js addReflector) but hides it unless it is the one in
use, so the export carries only the glints glass under it. BP_LundenMirror (build_avatar_looks.py) had a live picture for
the hall's NISSEDAL alone. This module finds the rest by the glass' material key in l1007.glb: one row per node with its
id (the imported actor's first tag) and the middle and normal of its front face in the actor's own space (Unreal cm).
"""
import json
import re
import struct

# src/mirror.js mirrorMaterial and litMirrorMaterial (with and without the glints texture in the key)
GLASS = re.compile(r"^std_ffffff_(r5_m10_e4a4a4a|r30_m10_e262626)_tex(_t[0-9a-f]+)?$")
TINTED = re.compile(r"^std_ffffff_r15_m0_tex_t[0-9a-f]+$")  # SKOGSGRÄNSEN's tint over its glass: no live picture (#2490)
# The displayed colour (sRGB, tone-mapped) back to exposed linear light: the inverse of neutral_tonemap.py's OETF_HLSL and
# NEUTRAL_HLSL, with the same constants. White is held at .995 (12 x paper white): the curve only reaches 1 at infinity.
SCENE_HLSL = """
float3 v = saturate(Shown);
float3 color = lerp(pow((v + 0.055) / 1.055, 2.4), v / 12.92, float3(v <= 0.04045));
const float StartCompression = 0.8 - 0.04;
const float Desaturation = 0.15;
color = min(color, 0.995);
float newPeak = max(color.r, max(color.g, color.b));
if (newPeak > StartCompression)
{
    float d = 1. - StartCompression;
    float peak = d * d / (1. - newPeak) - d + StartCompression;
    float g = 1. - 1. / (Desaturation * (peak - newPeak) + 1.);
    color = max((color - newPeak * g) / (1. - g), 0.) * (peak / newPeak);
}
float low = min(color.r, min(color.g, color.b));
return color + (low < 0.04 ? sqrt(low / 6.25) - low : 0.04);
"""
OUT = 0.1  # cm the picture's plane lies in front of the glass face, as the hall's own plane


def gltf(path):
    with open(path, "rb") as stream:
        magic, _, _, size, kind = struct.unpack("<4sIII4s", stream.read(20))
        if magic != b"glTF" or kind != b"JSON":
            raise RuntimeError(f"{path} is not a GLB")
        return json.loads(stream.read(size))


def rotate(q, v):
    x, y, z, w = q
    t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
    return [v[0] + w * t[0] + y * t[2] - z * t[1], v[1] + w * t[1] + z * t[0] - x * t[2], v[2] + w * t[2] + x * t[1] - y * t[0]]


def unreal(v, scale=100.0):
    """Web/glTF axes (x east, y up, z south, m) to Unreal's (X east, Y south, Z up, cm); tools/unreal-engine/coordinates.mjs."""
    return [round(v[0] * scale, 4) + 0.0, round(v[2] * scale, 4) + 0.0, round(v[1] * scale, 4) + 0.0]


def rows(path, hall):
    """`hall`: the hall glass' centre (Unreal cm, avatar-looks.json mirror.centre), which BP_LundenMirror's own plane covers."""
    doc = gltf(path)
    nodes, parent = doc["nodes"], {}
    for i, node in enumerate(nodes):
        for child in node.get("children", []):
            parent[child] = i

    def world(i, point, direction):
        while i is not None:
            n = nodes[i]
            if "matrix" in n or any(abs(s - 1) > 1e-6 for s in n.get("scale", [1, 1, 1])):
                raise RuntimeError(f"{n.get('name')}: a mirror glass under a scaled node is not supported")
            q, t = n.get("rotation", [0, 0, 0, 1]), n.get("translation", [0, 0, 0])
            point, direction = [a + b for a, b in zip(rotate(q, point), t)], rotate(q, direction)
            i = parent.get(i)
        return point, direction

    found, own = [], 0
    for i, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        primitives = doc["meshes"][node["mesh"]]["primitives"]
        keys = [doc["materials"][p["material"]].get("name", "") if "material" in p else "" for p in primitives]
        if not any(GLASS.match(k) for k in keys):
            continue
        ident = node.get("extras", {}).get("id")
        if any(TINTED.match(k) for k in node["extras"].get("materialKeys", [])):
            continue
        if len(primitives) != 1 or not ident:
            raise RuntimeError(f"{node.get('name')}: a mirror glass must be a node of its own with an id")
        box = doc["accessors"][primitives[0]["attributes"]["POSITION"]]
        lo, hi = box["min"], box["max"]
        # every glass is built facing its own +x or +z (ovalMirror, openFront 'e'; the others' planes and shapes)
        axis = min((0, 2), key=lambda k: hi[k] - lo[k])
        if hi[axis] - lo[axis] > 0.01:
            raise RuntimeError(f"{ident}: no flat front: {lo} {hi}")
        face = [(a + b) / 2 for a, b in zip(lo, hi)]
        face[axis] = hi[axis] + OUT / 100
        normal = [float(k == axis) for k in range(3)]
        at, out = world(i, face, normal)
        at = unreal(at)
        if sum((a - b) ** 2 for a, b in zip(at, hall)) < 1:
            own += 1
            continue
        found.append({"id": ident, "front": unreal(face), "normal": unreal(normal, 1.0), "centre": at, "facing": unreal(out, 1.0),
                      "size": [round((hi[2 - axis] - lo[2 - axis]) * 100, 1), round((hi[1] - lo[1]) * 100, 1)]})
    if own != 1 or not found:
        raise RuntimeError(f"{path}: the hall glass matched {own} nodes and {len(found)} other mirror glasses were found")
    return sorted(found, key=lambda r: r["id"])
