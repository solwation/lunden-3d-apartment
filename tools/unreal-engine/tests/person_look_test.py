#!/usr/bin/env python3
"""#3530: BPC_LundenLook's rules for Foundry's shared person (python/person_look.py), without Unreal: its flat tables give what avatar_person.py
wear() gives for every look among the cases, and its graphs only use variables, fields and functions that exist.
    python3 tools/unreal-engine/tests/person_look_test.py"""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "python"))
sys.modules["unreal"] = u = MagicMock()
u.BlueprintEditorLibrary.get_object_reference_type.return_value.export_text.return_value = '(PinCategory="object")'
import avatar_person  # noqa: E402
import person_look as P  # noqa: E402

data, pieces = avatar_person.load(), avatar_person.load(avatar_person.PIECES)
parts, looks = (json.loads((HERE / n).read_text(encoding="utf-8")) for n in ("avatar-parts.json", "avatar-looks.json"))
T = P.tables(parts, data, pieces)


def walk(f):
    """As the graphs do, from the values of LookValues and MORE."""
    figure = 2 if f["child"] else 1 if f["gender"] == 1 else 0
    fields = [f[n] for n in T["fields"]]
    fails, on = [False] * len(T["boxRule"]), [False] * len(T["rules"])
    for box, field, mask in T["need"]:
        if not (0 <= fields[field] <= 30 and mask >> fields[field] & 1):
            fails[box] = True
    for box, rule in enumerate(T["boxRule"]):
        on[rule] = on[rule] or not fails[box]
    if any(on[:T["lacks"]]) or f["child"] and f["height"] > T["over"]:
        return None
    w, worn, beard, socks = {}, [], 0, False
    for p in T["pieces"]:
        if p["figure"] == figure and on[p["rule"]]:
            worn.append(p["mesh"])
            w.update({m: 1.0 for m in p["morphs"]})
            beard, socks = max(beard, p["beard"]), socks or p["socks"]
    at = [f["height"], f["bodyBuild"], f["years"]]
    for (fig, k, least, most, low, high), a, b in T["axis"]:
        v = min(most, max(least, at[k]))
        if fig == figure and low <= v <= high:
            w[a], w[b] = 1 - (v - low) / (high - low), (v - low) / (high - low)
    for fig, name, a, b in T["corner"]:
        if fig == figure:
            w[name] = w.get(a, 0) * w.get(b, 0)
    for s in T["sliders"]:
        off = (f[s["field"]] - P.MID) / P.MID
        for name, v in ((s["min"], -off), (s["max"], off)):
            if name:
                w[name] = max(0, v)
    for k, name in enumerate(T["noseForms"]):
        if name:
            w[name] = float(f["noseForm"] == k)
    rise = T["riseBase"][figure] + sum(w.get(m, 0) * by for fig, m, by in T["rise"] if fig == figure)
    if not f["child"]:
        w["mascara"] = pieces["makeup"]["mascara"][f["eyeMakeup"]]
    stubble = not f["child"] and not beard and f["beardCut"] == 1
    return {"figure": P.FIGURES[figure], "pieces": worn, "morphs": {m: v for m, v in w.items() if v > 1e-4 and m != "None"}, "rise": rise,
            "paint": T["beards"][T["stubble"] if stubble else beard], "leather": pieces["sockColours"][f["socks"] if socks else 0]}


kept = shown = 0
for case in pieces["cases"]:
    want, got = avatar_person.wear(data, pieces, case["fields"]), walk(case["fields"])
    if "lacks" in want:
        assert got is None, (case["code"], want["lacks"])
        kept += 1
        continue
    assert got and got["figure"] == want["figure"] and sorted(got["pieces"]) == sorted(want["pieces"]), (case["code"], got, want["pieces"])
    morphs = {m: v for m, v in want["morphs"].items() if v > 1e-4}
    assert set(morphs) == set(got["morphs"]) and all(abs(morphs[m] - got["morphs"][m]) < 1e-9 for m in morphs), (case["code"], morphs, got["morphs"])
    assert abs(got["rise"] - want["rise"]) < 1e-9 and got["paint"] == want["skin"]["BeardPaint"] and got["leather"] == want["cloth"]["Leather"], case["code"]
    shown += 1
assert shown >= 40 and kept >= 3, (shown, kept)
slots = {p["mesh"]: p["slots"] for p in pieces["pieces"]}
assert all((p["first"] == P.HAT) == ("_hat_" in p["mesh"]) for p in T["pieces"])
assert all(len(slots[p["mesh"]]) == 2 or p["second"] == P.NOTHING for p in T["pieces"])


# --- the graphs, with stand-ins that note names ----------------------------------------------------------------------
class Dry:
    """build_avatar_looks.Fn without nodes."""
    made, used, called, problems = {}, set(), [], []

    def __init__(self, bp, name, inputs=(), outputs=(), pure=False):
        self.name, self.locals, self.params, self.cur = name, set(), {n: MagicMock() for n, _ in inputs}, object()
        Dry.made[name] = self
        self.outputs = [n for n, _ in outputs]

    def get(self, name):
        Dry.used.add(name)
        return MagicMock()

    def set(self, name, src, local=False):
        if local and name not in self.locals:
            Dry.problems.append(f"{self.name}: no local {name}")
        if not local:
            Dry.used.add(name)

    def local(self, name, *_):
        self.locals.add(name)

    def lget(self, name):
        if name not in self.locals:
            Dry.problems.append(f"{self.name}: no local {name}")
        return MagicMock()

    def _call(self, path, ins):
        Dry.called.append((self.name, path, tuple(ins)))
        if any(v is None for v in ins.values()):
            Dry.problems.append(f"{self.name}: {path} has no value for {[k for k, v in ins.items() if v is None]}")
        return MagicMock()

    def f(self, path, pin="ReturnValue", **ins):
        if path.endswith("LookField") and ins["Name"] not in {f["name"] for f in looks["fields"]}:
            Dry.problems.append(f"{self.name}: no field {ins['Name']}")
        return self._call(path, ins)

    def call(self, path, **ins):
        return self._call(path, ins)

    exec_call = call

    def macro(self, name, **ins):
        return MagicMock()

    def branch(self, condition):
        return object(), object()

    def all(self, *conds):
        return MagicMock()

    any = all

    def finish(self, fresh=False, **outs):
        pass


def make_join(fn, ends, path, **ins):
    return fn._call(path, ins)


L = MagicMock()
L.Fn, L.mine, L.join, L.MATERIAL, L.LENS_MATERIAL, L.HAIR_GREY_POWER = Dry, lambda n: "own:" + n, make_join, "/x/M", "/x/L", 1.4
P.install(MagicMock(), L, parts, looks)
source = (HERE / "python/build_avatar_looks.py").read_text(encoding="utf-8")
known = set(P.member_types(SimpleNamespace(**{k: MagicMock() for k in ("INT", "BOOL", "REAL", "INTS", "BOOLS", "REALS", "COLOURS")})))
missing = [n for n in Dry.used - known if f'"{n}"' not in source and f'"{n}"' not in (HERE / "python/avatar_life.py").read_text(encoding="utf-8") and f'"{n}"' not in (HERE / "python/avatar_social.py").read_text(encoding="utf-8")]
assert not missing and not Dry.problems, (missing, Dry.problems)
assert set(Dry.made) == set(P.FUNCTIONS), set(Dry.made) ^ set(P.FUNCTIONS)
own = {path[4:] for _, path, _ in Dry.called if path.startswith("own:")}
assert own <= set(P.FUNCTIONS) | {"LookField", "FaceStep", "LookValues", "NextPiece", "SparePieces"}, own
given = set(P.defaults(parts))
assert given <= known, given - known
print(f"OK: {shown} looks as the person, {kept} on the earlier figure, {len(T['need'])} conditions, {len(T['pieces'])} pieces, {len(Dry.called)} calls")
