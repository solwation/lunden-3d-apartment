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

data, cases = avatar_person.load(), 0
for name, figure in data["figures"].items():
    for case in figure["cases"]:
        got, want = avatar_person.weights(figure, case["fields"], data["sliderMid"]), case["weights"]
        assert got.keys() == want.keys() and all(abs(got[k] - want[k]) < 2e-6 for k in want), (name, got, want)
        assert set(want) <= set(figure["meshes"]["body"]["morphs"]) | set(figure["meshes"]["clothes"]["morphs"]), want
        assert avatar_person.figure_of(case["fields"]["gender"], name == "child") == name
        cases += 1
    assert avatar_person.weights(figure, figure["base"], data["sliderMid"]) == {}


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

build.material(build.SKIN, avatar_person.skin_hlsl(), {"Skin": (1, 1, 1), "Brow": (0, 0, 0)}, 0.58, MagicMock(), MagicMock())
build.material(build.EYES, avatar_person.eyes_hlsl(), {"Iris": (1, 1, 1)}, 0.24, MagicMock())
build.material(build.PLAIN, avatar_person.plain_hlsl(), {}, 0.85, two_sided=True)
custom = [n for n in nodes if n.kind == "Custom"]
assert len(custom) == 3 and len(outputs) == 7, (len(custom), len(outputs))
types = {"UV1": "float2", "UV2": "float2", "Picture": "float4", "Skin": "float4", "Brow": "float4", "Iris": "float4"}
spec = importlib.util.spec_from_file_location("check_without_editor", HERE / "check-without-editor.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
for node in custom:
    names = [i.props["input_name"] for i in node.props["inputs"]]
    assert sorted(names) == sorted(node.links), names
    assert all(n in node.props["code"] for n in names), names
    if tool := shutil.which("glslangValidator"):
        head = "".join(f"static {types[n]} {n};\n" for n in names)
        ok, message = checker.compiles(tool, f"{head}float3 node() {{\n{node.props['code']}\n}}\nfloat4 main() : SV_Target {{ return float4(node(), 1); }}\n")
        assert ok, message
print(f"AVATAR_PERSON_OK {cases} cases, {len(custom)} materials" + ("" if shutil.which("glslangValidator") else " (no glslangValidator: the code was not compiled)"))
