"""Collision-cache regressions without Unreal."""
from copy import deepcopy
from pathlib import Path
import json
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
from exterior_geometry import geometry_fingerprint


def glb(document, data):
    document["buffers"] = [{"byteLength": len(data)}]
    encoded = json.dumps(document).encode()
    encoded += b" " * (-len(encoded) % 4)
    data += b"\0" * (-len(data) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28 + len(encoded) + len(data), len(encoded), b"JSON")
            + encoded + struct.pack("<I4s", len(data), b"BIN\0") + data)


def fixture(image=b"PNG0", vertex=0.5, indices=(0, 1, 2), material=0):
    # Move the geometry's bufferViews when an embedded image changes length.
    image += b"\0" * (-len(image) % 4)
    positions = struct.pack("<9f", 0, 0, 0, 1, 0, 0, vertex, 1, 0)
    topology = struct.pack("<3H", *indices)
    data = image + positions + topology
    node = {"name": "hus-l_123", "mesh": 0, "extras": {"id": "hus-l_123", "materialKeys": [str(material)]}}
    primitive = {"attributes": {"POSITION": 0}, "indices": 1, "mode": 4, "material": material}
    document = {
        "asset": {"version": "2.0"},
        "nodes": [node],
        "scenes": [{"nodes": [0]}],
        "scene": 0,
        "meshes": [{"primitives": [primitive]}],
        "materials": [{"name": str(i)} for i in range(material + 1)],
        "images": [{"bufferView": 0, "mimeType": "image/png"}],
        "bufferViews": [
            {"buffer": 0, "byteLength": len(image)},
            {"buffer": 0, "byteOffset": len(image), "byteLength": len(positions)},
            {"buffer": 0, "byteOffset": len(image) + len(positions), "byteLength": len(topology)},
        ],
        "accessors": [
            {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 2, "componentType": 5123, "count": 3, "type": "SCALAR", "min": [0], "max": [2]},
        ],
    }
    return document, data


class ExteriorGeometry(unittest.TestCase):
    def test_material_only_change_keeps_key_despite_moved_buffer_offsets(self):
        original = glb(*fixture())
        changed = glb(*fixture(image=b"Longer embedded image", material=1))
        self.assertNotEqual(original, changed)
        fingerprint = geometry_fingerprint(original)
        self.assertIsNotNone(fingerprint)
        self.assertEqual(fingerprint, geometry_fingerprint(changed))

    def test_vertices_indices_transform_and_sections_invalidate(self):
        original, data = fixture()
        fingerprint = geometry_fingerprint(glb(deepcopy(original), data))
        self.assertIsNotNone(fingerprint)
        for changed in (fixture(vertex=0.50001), fixture(indices=(0, 2, 1))):
            self.assertNotEqual(fingerprint, geometry_fingerprint(glb(*changed)))
        moved = deepcopy(original)
        moved["nodes"][0]["translation"] = [0, 0.0001, 0]
        self.assertNotEqual(fingerprint, geometry_fingerprint(glb(moved, data)))
        one_section = deepcopy(original)
        primitives = one_section["meshes"][0]["primitives"]
        primitives.append(deepcopy(primitives[0]))
        two_sections = deepcopy(one_section)
        two_sections["materials"].append({"name": "other"})
        two_sections["meshes"][0]["primitives"][1]["material"] = 1
        self.assertNotEqual(geometry_fingerprint(glb(one_section, data)),
                            geometry_fingerprint(glb(two_sections, data)))

    def test_unknown_geometry_encoding_and_truncated_exports_fall_back(self):
        original, data = fixture()
        compressed = deepcopy(original)
        compressed["extensionsUsed"] = ["KHR_draco_mesh_compression"]
        sparse = deepcopy(original)
        sparse["accessors"][0]["sparse"] = {}
        for unsupported in (glb(compressed, data), glb(sparse, data), glb(original, data)[:-1]):
            self.assertIsNone(geometry_fingerprint(unsupported))


if __name__ == "__main__":
    unittest.main()
