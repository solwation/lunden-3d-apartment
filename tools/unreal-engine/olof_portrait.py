"""Write Olof's portrait on the game's existing skeleton for the Unreal importer.

python3 tools/unreal-engine/olof_portrait.py WINDOWS_CHECKOUT/unreal/Lunden/Saved/avatar-parts
Uses the web GLBs only. The derived gain map goes next to the mesh for the native material.
"""
from array import array
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
MORPHS = ["speech", "smile", "blink", "gaze_right", "gaze_up"]
FORMATS = {5126: "f", 5123: "H", 5125: "I", 5121: "B"}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def read_glb(path):
    data = path.read_bytes()
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:end]), data[end + 8:]


def attribute(source, index):
    doc, data = source
    a = doc["accessors"][index]
    v = doc["bufferViews"][a["bufferView"]]
    code = FORMATS[a["componentType"]]
    fmt = "<" + code * WIDTH[a["type"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", struct.calcsize(fmt))
    return [struct.unpack_from(fmt, data, start + i * stride) for i in range(a["count"])]


def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    source = read_glb(ROOT / "models/olof-portrait-desktop.glb")
    rig = read_glb(ROOT / "models/avatar-rigged.glb")
    model, binary = source
    texture = model["bufferViews"][model["images"][0]["bufferView"]]
    start = texture["byteOffset"]
    (folder / "T_OlofPortrait.png").write_bytes(binary[start:start + texture["byteLength"]])
    rigdoc = rig[0]
    skin = rigdoc["skins"][0].copy()
    nodes = rigdoc["nodes"]
    head_node = next(i for i, n in enumerate(nodes) if n.get("name") == "head")
    joint = skin["joints"].index(head_node)
    head_bind = attribute(rig, skin["inverseBindMatrices"])[joint]
    # The web rest rig has translations only.
    eye_y = -head_bind[13] + .107
    nodes[next(i for i, n in enumerate(nodes) if "mesh" in n)]["name"] = "SKM_LundenOlofPortrait"
    views, accessors, payload = [], [], bytearray()

    def put(values, kind, component=5126, bounds=False):
        data = array(FORMATS[component], (x for row in values for x in row))
        if sys.byteorder != "little":
            data.byteswap()
        payload.extend(b"\0" * (-len(payload) % 4))
        raw = data.tobytes()
        views.append(dict(buffer=0, byteOffset=len(payload), byteLength=len(raw)))
        payload.extend(raw)
        a = dict(bufferView=len(views)-1, componentType=component, type=kind, count=len(values))
        if bounds:
            a.update(min=list(map(min, zip(*values))), max=list(map(max, zip(*values))))
        accessors.append(a)
        return len(accessors)-1

    skin["inverseBindMatrices"] = put(attribute(rig, skin["inverseBindMatrices"]), "MAT4")
    scale = model["nodes"][0]["matrix"][0:11:5]
    primitives = []
    for node in model["nodes"]:
        if "mesh" not in node:
            continue
        name = node["name"]
        original = model["meshes"][node["mesh"]]
        prim = original["primitives"][0]
        attrs = prim["attributes"]
        rest = attribute(source, attrs["POSITION"])
        base = list(rest)
        normal = attribute(source, attrs["NORMAL"])
        n = len(rest)
        zero = [(0., 0., 0.)] * n
        moves = dict.fromkeys(MORPHS, zero)
        for label, target in zip(original.get("extras", {}).get("targetNames", []), prim.get("targets", [])):
            moves[label] = attribute(source, target["POSITION"])
        if name == "OlofLids":
            hinge = node["extras"]["hinge"]
            base = [(x, hinge, z-.002) for x,y,z in rest]
            moves["blink"] = [(0., y-hinge, .002) for x,y,z in rest]
        if name.startswith("OlofEye"):
            # Small rotation about each source socket, matching the web's 4.2 / 2.6 mm gaze.
            for axis, delta in [("gaze_right", .0042), ("gaze_up", .0026)]:
                sin = delta / .0144
                cos = math.sqrt(1 - sin*sin)
                moves[axis] = [((cos-1)*x+sin*z, 0., -sin*x+(cos-1)*z) if axis == "gaze_right"
                               else (0., (cos-1)*y+sin*z, -sin*y+(cos-1)*z) for x,y,z in rest]
        trans = node.get("matrix", [0.]*16)[12:15]
        positions = [((x+trans[0])*scale[0], eye_y+(y+trans[1])*scale[1], (z+trans[2])*scale[2]) for x,y,z in base]
        def norm(v):
            d = [x/s for x,s in zip(v,scale)]
            return [x/(math.hypot(*d) or 1) for x in d]
        out = {"POSITION": put(positions,"VEC3",bounds=True), "NORMAL":put([norm(v) for v in normal],"VEC3"),
               "COLOR_0": put(attribute(source,attrs["COLOR_0"]),"VEC3"),
               "TEXCOORD_0": put(attribute(source,attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else [(0.,0.)]*n,"VEC2"),
               "JOINTS_0":put([(joint,0,0,0)]*n,"VEC4",5123), "WEIGHTS_0":put([(1.,0.,0.,0.)]*n,"VEC4")}
        targets = [{"POSITION":put([(x*scale[0],y*scale[1],z*scale[2]) for x,y,z in moves[label]],"VEC3",bounds=True)} for label in MORPHS]
        primitives.append(dict(attributes=out, indices=put(attribute(source,prim["indices"]),"SCALAR",5125),
                               material=0 if name=="OlofFace" else 1,targets=targets))
    doc = dict(asset={"version":"2.0"},buffers=[{"byteLength":len(payload)}],bufferViews=views,accessors=accessors,
               scene=0,scenes=rigdoc["scenes"],nodes=nodes,skins=[skin],
               materials=[{"name":"OlofFace"},{"name":"OlofPlain"}],
               meshes=[dict(name="SKM_LundenOlofPortrait",primitives=primitives,weights=[0]*len(MORPHS),extras={"targetNames":MORPHS})])
    body = json.dumps(doc,separators=(",",":")).encode()
    body += b" " * (-len(body)%4)
    payload.extend(b"\0"*(-len(payload)%4))
    header = struct.pack("<4sIIII",b"glTF",2,28+len(body)+len(payload),len(body),0x4e4f534a)
    (folder/"SKM_LundenOlofPortrait.glb").write_bytes(header + body + struct.pack("<II",len(payload),0x004e4942) + payload)


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
