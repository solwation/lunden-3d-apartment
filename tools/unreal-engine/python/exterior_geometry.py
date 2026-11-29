"""Material-independent geometry of Lunden's current, uncompressed GLB export."""
import hashlib
import json
import struct


MATERIAL_EXTENSIONS = {"KHR_materials_unlit", "KHR_texture_transform"}
GLB_FIELDS = {
    "accessors", "asset", "bufferViews", "buffers", "extensionsUsed", "images",
    "materials", "meshes", "nodes", "samplers", "scene", "scenes", "textures",
}


def geometry_fingerprint(glb):
    """Hash structure and every geometry accessor, or return None for an unsupported export."""
    try:
        return _geometry_fingerprint(glb)
    except (IndexError, KeyError, TypeError, ValueError, struct.error):
        return None


def _geometry_fingerprint(glb):
    magic, version, total, json_length, kind = struct.unpack_from("<4sIII4s", glb)
    if (magic, version, total, kind) != (b"glTF", 2, len(glb), b"JSON"):
        return None
    json_end = 20 + json_length
    document = json.loads(glb[20:json_end])
    data_length, kind = struct.unpack_from("<I4s", glb, json_end)
    data_start = json_end + 8
    if kind != b"BIN\0" or data_start + data_length != total:
        return None
    if (document.keys() - GLB_FIELDS or set(document.get("extensionsUsed", [])) - MATERIAL_EXTENSIONS
            or document["asset"]["version"] != "2.0"):
        return None
    buffer, = document["buffers"]
    if buffer.keys() != {"byteLength"} or not 0 <= data_length - buffer["byteLength"] <= 3:
        return None

    views = document["bufferViews"]
    binary = memoryview(glb)[data_start:data_start + buffer["byteLength"]]
    accessors = []
    for accessor in document["accessors"]:
        if accessor.keys() - {"bufferView", "byteOffset", "componentType", "count", "max", "min", "normalized", "type"}:
            return None
        view_index = accessor["bufferView"]
        if not 0 <= view_index < len(views):
            return None
        view = views[view_index]
        if view.keys() - {"buffer", "byteLength", "byteOffset", "byteStride", "target"} or view["buffer"] != 0:
            return None
        start = view.get("byteOffset", 0)
        length = view["byteLength"]
        if start < 0 or length < 1 or start + length > len(binary):
            return None
        accessors.append({
            **{key: value for key, value in accessor.items() if key != "bufferView"},
            "viewLayout": {key: value for key, value in view.items() if key not in ("buffer", "byteOffset")},
            "viewData": hashlib.sha256(binary[start:start + length]).hexdigest(),
        })

    nodes = document["nodes"]
    for node in nodes:
        if node.keys() - {"children", "extras", "matrix", "mesh", "name", "rotation", "scale", "translation"}:
            return None
        if "extras" in node:
            node["extras"].pop("materialKeys", None)
    meshes = document["meshes"]
    for mesh in meshes:
        if mesh.keys() - {"name", "primitives"}:
            return None
        # Retain per-mesh assignments to distinct sections, while allowing a section's material to change.
        material_groups = {}
        for primitive in mesh["primitives"]:
            if (primitive.keys() - {"attributes", "indices", "material", "mode"}
                    or primitive.get("mode", 4) != 4 or "POSITION" not in primitive["attributes"]):
                return None
            material = primitive.pop("material", None)
            primitive["section"] = (material_groups.setdefault(material, len(material_groups))
                                    if material is not None else None)

    structure = {"asset": document["asset"], "scene": document["scene"], "scenes": document["scenes"],
                 "nodes": nodes, "meshes": meshes, "accessors": accessors}
    return hashlib.sha256(json.dumps(structure, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
