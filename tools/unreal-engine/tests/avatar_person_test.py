"""#3530: Foundry's shared person without Unreal: the morph rules in Python give the generator's answers, and the builder's materials compile.

    python3 tools/unreal-engine/tests/avatar_person_test.py
"""
import importlib.util
from pathlib import Path
import shutil
import sys
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "python"))
import avatar_person  # noqa: E402

data, pieces, cases = avatar_person.load(), avatar_person.load(avatar_person.PIECES), 0
for name, figure in data["figures"].items():
    for case in figure["cases"]:
        got, want = avatar_person.weights(figure, case["fields"], data["sliderMid"]), case["weights"]
        assert got.keys() == want.keys() and all(abs(got[k] - want[k]) < 2e-6 for k in want), (name, got, want)
        assert set(want) <= set(figure["meshes"]["body"]["morphs"]) | set(figure["meshes"]["clothes"]["morphs"]), want
        assert avatar_person.figure_of(case["fields"]["gender"], name == "child") == name
        cases += 1
    assert avatar_person.weights(figure, figure["base"], data["sliderMid"]) == {}


def same(a, b):
    """Equal, with a little room for the last figures of a number."""
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(map(same, a, b))
    return a == b if isinstance(a, str) else abs(a - b) < 1e-9


for case in pieces["cases"]:  # whole looks: figure, pieces, morphs and colours, where the generator has checked them against the web's own recipe
    got = avatar_person.wear(data, pieces, case["fields"])
    assert same(got, case["wear"]), (case["code"], got, case["wear"])
    cases += 1
for row in pieces["pieces"]:
    assert row["slots"][0] in ("M_LundenHair", "M_LundenLook") and set(row["slots"][1:]) <= {"M_LundenPersonSkin", "M_LundenLookLens"}, row


class Node:
    def __init__(self, kind):
        self.kind, self.props, self.links = kind, {}, {}

    def set_editor_property(self, name, value, *_):
        self.props[name] = value


nodes, outputs, u = [], [], MagicMock()
MATS = u.MaterialEditingLibrary
MATS.create_material_expression.side_effect = lambda _mat, kind, *_: nodes.append(Node(kind)) or nodes[-1]
MATS.connect_material_expressions.side_effect = lambda a, pin, b, name: b.links.__setitem__(name, (a, pin)) or True
MATS.connect_material_property.side_effect = lambda a, pin, prop: outputs.append(a) or True
u.MaterialExpressionCustom = "Custom"
u.CustomInput = lambda: Node("input")
u.Paths.convert_relative_path_to_full.return_value = str(HERE.parents[1] / "unreal/Lunden")
sys.modules["unreal"] = u
import build_avatar_person as build  # noqa: E402

build.material(build.SKIN, avatar_person.skin_hlsl(), {"Skin": (1, 1, 1), "Brow": (0, 0, 0), **build.SKIN_VECTORS}, 0.58, build.skin_pictures(data, pieces, "man", MagicMock()), ("Old",), avatar_person.relief_hlsl())
build.material(build.EYES, avatar_person.eyes_hlsl(), {"Iris": (1, 1, 1)}, 0.24, {"Picture": (MagicMock(), None)})
build.material(build.PLAIN, avatar_person.plain_hlsl(), {}, 0.85, two_sided=True)
assert len(set(build.packages(data, pieces))) == len(build.packages(data, pieces))
custom = [n for n in nodes if n.kind == "Custom"]
assert len(custom) == 4 and len(outputs) == 7, (len(custom), len(outputs))
types = {"UV1": "float2", "UV2": "float2", "Old": "float", "Relief": "float3", "OldRelief": "float3"}
spec = importlib.util.spec_from_file_location("check_without_editor", HERE / "check-without-editor.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
for node in custom:
    names = [i.props["input_name"] for i in node.props["inputs"]]
    assert names and sorted(names) == sorted(node.links), names
    assert all(n in node.props["code"] for n in names), names
    if tool := shutil.which("glslangValidator"):
        head = "".join(f"static {types.get(n, 'float4')} {n};\n" for n in names)
        ok, message = checker.compiles(tool, f"{head}float3 node() {{\n{node.props['code']}\n}}\nfloat4 main() : SV_Target {{ return float4(node(), 1); }}\n")
        assert ok, message
print(f"AVATAR_PERSON_OK {cases} cases, {len(custom)} materials" + ("" if shutil.which("glslangValidator") else " (no glslangValidator: the code was not compiled)"))
