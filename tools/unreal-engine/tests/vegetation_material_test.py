"""#3585: the two leaf masters of build_vegetation.py without Unreal (the method of avatar_material_test.py): every input of a Custom
node is linked and used, the code compiles, and a tree's colour table gives the export's colours back.

    python3 tools/unreal-engine/tests/vegetation_material_test.py [<export folder with measurements.json>]
"""
import importlib.util
import json
from pathlib import Path
import re
import shutil
import sys
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parents[1]
found = importlib.util.spec_from_file_location("check_without_editor", HERE / "check-without-editor.py")
checker = importlib.util.module_from_spec(found)
found.loader.exec_module(checker)


class Node:
    def __init__(self, kind):
        self.kind, self.props, self.links = kind, {}, {}

    def set_editor_property(self, name, value, *_):
        self.props[name] = value

    def get_editor_property(self, name):
        return self.props.get(name)


class CustomInput(Node):
    def __init__(self, *_):
        super().__init__("input")


nodes, outputs = [], {}
u = MagicMock()
mel = u.MaterialEditingLibrary
mel.create_material_expression.side_effect = lambda _m, kind, *_: nodes.append(Node(kind)) or nodes[-1]
mel.connect_material_expressions.side_effect = lambda a, out, b, name: b.links.__setitem__(name, (a, out)) or True
mel.connect_material_property.side_effect = lambda a, out, prop: outputs.__setitem__(prop, a) or True
mel.recompile_material.return_value = []
u.MaterialExpressionCustom, u.CustomInput, u.ObjectIterator.return_value = "Custom", CustomInput, []
u.Paths.project_content_dir.return_value = "/nowhere"
sys.modules["unreal"] = u
sys.path.insert(0, str(HERE / "python"))
source = (HERE / "python/build_vegetation.py").read_text(encoding="utf-8")
veg = {"__file__": str(HERE / "python/build_vegetation.py"), "__name__": "build_vegetation"}
exec(compile(source[:source.rindex("\nmain(")], "build_vegetation.py", "exec"), veg)  # everything but the run itself
veg["collection_ids"] = lambda: {}

if len(sys.argv) > 1:
    look = json.loads((Path(sys.argv[1]) / "measurements.json").read_text(encoding="utf-8"))["vegetation"]["look"]
else:
    month = lambda s, m: {"low": [0.1 * s, 0.01 * m, 0.02], "high": [0.2 * s, 0.02 * m, 0.04], "cover": 0 if m < 3 else 1}  # noqa: E731
    look = {"month": 6, "source": "test", "leafDark": "#43553f", "leafLight": "#57875e", "blossomMonths": [4, 5], "leaves": 1,
            "months": {str(m): [0.3, 0.3, 0.3, 1] for m in range(1, 13)}, "atlasMask": {"size": 8, "alphaTest": 0.5, "hash": "x"},
            "wind": dict.fromkeys(("amp", "freq", "flutter", "flutterFreq", "gustFreq", "gustDepth", "maxDisplacement"), 0.1),
            "trees": {"alphaTest": 0.36, "light": 0.12, "height": 9, "source": "test",
                      "species": {n: {"suffix": "crown_" + n, "twigs": {"hash": n}, "months": {str(m): month(s, m) for m in range(1, 13)}} for s, n in ((1, "birch"), (2, "oak"))}}}
specs, tool = veg["material_specs"](look), shutil.which("glslangValidator")
kinds = {"Seed": "float4", "WP": "float3", "Local": "float3", "Wind": "float2", "UV": "float2", "CardTint": "float4", "CoreTint": "float4", "Evergreen": "float4"}
for path in (veg["MASTER"], veg["TREE_MASTER"]):
    nodes.clear()
    outputs.clear()
    veg["build_master"](path, specs[path], None, "picture")
    assert {u.MaterialProperty.MP_BASE_COLOR, u.MaterialProperty.MP_SUBSURFACE_COLOR, u.MaterialProperty.MP_OPACITY_MASK, u.MaterialProperty.MP_NORMAL,
            u.MaterialProperty.MP_WORLD_POSITION_OFFSET} <= set(outputs), path
    reached, queue = set(), list(outputs.values())
    while queue:
        n = queue.pop()
        if id(n) not in reached:
            reached.add(id(n))
            queue += [a for a, _ in n.links.values()]
    custom = [n for n in nodes if n.kind == "Custom"]
    for n in custom:
        name, code, declared = n.props["description"], n.props["code"], [str(i.props["input_name"]) for i in n.props["inputs"]]
        assert id(n) in reached, f"{path} {name}: built but used nowhere"
        assert set(declared) == set(n.links), f"{path} {name}: declared {declared}, linked {list(n.links)}"
        unused = [i for i in declared if not re.search(rf"\b{i}\b", code)]
        assert not unused, f"{path} {name}: unused inputs {unused}"
        if tool:
            kind = {"LundenMonthlyCrown": "float4", "LundenLeafMask": "float"}.get(name, "float3")
            head = "".join(f"static {kinds.get(i, 'float')} {i};\n" for i in declared)
            ok, message = checker.compiles(tool, f"{head}{kind} node() {{\n{code}\n}}\nfloat4 main() : SV_Target {{ return float4(node(){'' if kind == 'float4' else '.xxxx' if kind == 'float' else ', 1'}); }}\n".replace("float4(node().xxxx)", "node().xxxx").replace("float4(node())", "node()"))
            assert ok, f"{path} {name}:\n{message}"
    print(f"  {path}: {len(custom)} Custom nodes{'' if tool else ' (no glslangValidator: links only)'}")

# the table a tree reads its colour from, row by row
code = specs[veg["TREE_MASTER"]]["crown"]
rows = {end: [list(map(float, v.split(","))) for v in re.findall(r"float3\(([^)]*)\)", re.search(rf"float3 {end}\[\d+\] = {{(.*)}};", code)[1])] for end in ("low", "high")}
cover = list(map(float, re.search(r"cover\[\d+\] = {(.*)};", code)[1].split(",")))
for i, name in enumerate(veg["tree_species"](look)):
    assert specs[veg["TREE_LEAF"] + name]["scalars"]["Species"] == i
    assert specs[veg["TREE_LEAF"] + name]["textures"] == {"Twigs": veg["TWIGS"] + name}
    for m in range(1, 13):
        want = look["trees"]["species"][name]["months"][str(m)]
        assert (rows["low"][i * 12 + m - 1], rows["high"][i * 12 + m - 1], cover[i * 12 + m - 1]) == (want["low"], want["high"], want["cover"]), (name, m)
print("VEGETATION_MATERIAL_OK")
