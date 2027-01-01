"""#3499: M_LundenLook's Custom nodes without Unreal: avatar_life.build_look_material runs with a stand-in for `unreal` that
records the nodes and links. Every input a node declares is linked, every link goes to a declared input, and the code compiles
with just those inputs (glslangValidator; without it only the links are checked).

    python3 tools/unreal-engine/tests/avatar_material_test.py
"""
import importlib.util
import inspect
import json
from pathlib import Path
import re
import shutil
import sys
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_without_editor", HERE / "check-without-editor.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class Node:
    def __init__(self, kind):
        self.kind, self.props, self.links = kind, {}, {}

    def set_editor_property(self, name, value, *_):
        self.props[name] = value

    def get_editor_property(self, name):
        return self.props.get(name)


nodes = []
made = lambda _mat, kind, *_: nodes.append(Node(kind)) or nodes[-1]  # noqa: E731
u = MagicMock()
MATS = u.MaterialEditingLibrary
MATS.create_material_expression.side_effect = made
MATS.connect_material_expressions.side_effect = lambda a, out, b, name: b.links.__setitem__(name, (a, out)) or True
u.MaterialExpressionCustom = "Custom"


class CustomInput(Node):
    def __init__(self, *_):
        super().__init__("input")


u.CustomInput = CustomInput
sys.modules["unreal"] = u
sys.path.insert(0, str(HERE / "python"))
import avatar_life  # noqa: E402

life = json.loads((HERE / "avatar-life.json").read_text(encoding="utf-8"))
social = json.loads((HERE / "social-contract.json").read_text(encoding="utf-8")) if (HERE / "social-contract.json").exists() else {}
kiss = social.get("kiss") or {"narrow": 0.3, "pucker": 0.01}
regions = {name: (0.5, 0.5, 0.5, 1.0) for name in re.findall(r"\b([A-Z]\w+)\.rgb", inspect.getsource(avatar_life.build_look_material))}
avatar_life.build_look_material("/Game/M", regions, life, kiss)

# the engine's own names, as the code uses them
ENGINE = "struct P { float3x3 TangentToWorld; }; static P Parameters;\n"
tool, custom = shutil.which("glslangValidator"), [n for n in nodes if n.kind == "Custom"]
assert len(custom) > 5, len(custom)
for n in custom:
    name, code = n.props["description"], n.props["code"]
    declared = [str(i.props["input_name"]) for i in n.props["inputs"]]
    assert set(declared) == set(n.links), f"{name}: declared but not linked {set(declared) - set(n.links)}, linked but not declared {set(n.links) - set(declared)}"
    unused = [i for i in declared if not re.search(rf"\b{i}\b", code)]
    assert not unused, f"{name}: unused inputs {unused}"
print(f"LINKS_OK {len(custom)} Custom nodes")
if not tool:
    sys.exit("no glslangValidator: the code was not compiled")
for n in custom:
    name, code = n.props["description"], n.props["code"]
    message = checker.check_hlsl(tool, code, {}) if "Parameters." not in code else None
    if message is None:
        types = {i: "float4" if re.search(rf"\b{i}\.\w*[wa]", code) else "float3" if re.search(rf"\b{i}\.\w*[zb]", code) else
                 "float2" if re.search(rf"\b{i}\.[xy]+\b", code) else "float" for i in n.links}
        head = ENGINE + "".join(f"static {t} {i};\n" for i, t in types.items())
        ok, message = checker.compiles(tool, f"{head}float3 node() {{\n{code}\n}}\nfloat4 main() : SV_Target {{ return float4(node(), 1); }}\n")
        message = "ok" if ok else message
    assert message in ("ok", "skipped"), f"{name}:\n{message}"
    print(f"  {name}: {message}")
print("AVATAR_MATERIAL_OK")
