"""The figure code's graphs (BPC_LundenLook ParseLook … SetChoice) run in Python against the web's answers in avatar-looks.json (#3479).

python3 tools/unreal-engine/tests/avatar_code_test.py"""
import datetime
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
import fn_sim as sim  # noqa: E402
import graph_sim  # noqa: E402

DATA = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))
looks = sim.load("build_avatar_looks")


def figure():
    bp, digits = sim.Blueprint(looks.COMPONENT), len(DATA["digits"])
    looks.variables(bp, looks.VARS)
    bp.variables["BuildSlim"] = looks.REALS
    looks.encode_look(bp), looks.look_field(bp, digits), looks.face_step(bp), looks.parse_look(bp, digits), looks.set_field(bp, digits)
    looks.choice_value(bp), looks.set_kind(bp, DATA["height"]["first"], DATA["height"]["young"]), looks.set_choice(bp)
    steps = json.loads((TOOLS / "avatar-parts.json").read_text(encoding="utf-8"))["shape"]["build"]["slim"]
    return sim.Obj(bp, **looks.data_defaults(DATA), BuildSlim=steps)


class Code(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.me = figure()

    def test_constants(self):
        self.assertEqual(DATA["age"], looks.AGE)
        self.assertEqual(json.loads((TOOLS / "avatar-parts.json").read_text(encoding="utf-8"))["shape"]["ageCurve"], looks.AGE_CURVE)

    def test_samples(self):
        for case in DATA["samples"]:
            with self.subTest(case["what"]):
                self.assertTrue(self.me.call("ParseLook", Code=case["code"])["Valid"])
                self.assertEqual(self.me["LookCode"], case["encoded"])
                self.assertEqual({n: self.me.call("LookField", Name=n)["Value"] for n in case["fields"]}, case["fields"])

    def test_edge_cases(self):
        for case in DATA["edgeCases"] + DATA["compactCases"]:
            with self.subTest(case["code"]):
                self.me.call("ParseLook", Code=case["code"])
                self.assertEqual(self.me["LookCode"], case.get("encoded") or "")

    def test_choices(self):
        for case in DATA["choiceSamples"]:
            with self.subTest(case):
                self.assertEqual(self.me.call("SetChoice", Code=case["code"], Choice=case["choice"], Value=case["value"])["Result"], case["result"])

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_random_edits(self):
        made = subprocess.run(["node", str(TOOLS / "avatar-looks.mjs"), "--cases", "600"], capture_output=True, text=True, check=True).stdout
        for case in json.loads(made):
            with self.subTest(case):
                self.me.call("ParseLook", Code=case["code"])
                self.assertEqual(self.me.call("ChoiceValue", Choice=case["choice"])["Value"], case["now"])
                self.assertEqual(self.me.call("SetChoice", Code=case["code"], Choice=case["choice"], Value=case["value"])["Result"], case["result"])


class Numbers(unittest.TestCase):
    """#3480: the numbers beside the sliders (shown_number, TypeNumber) against the web's src/numberfield.js, every slider and number."""

    def test_numbers(self):
        bp = sim.Blueprint(looks.MENU)
        looks.variables(bp, {"Syncing": looks.BOOL, "Edits": looks.INTS, "Resets": looks.INT, "Dragging": looks.BOOL})
        fn = looks.Fn(bp, "Edit", [("Key", looks.STRING), ("Value", looks.INT)])
        fn.exec_call(looks.A + "Array_Add", TargetArray=fn.get("Edits"), NewItem=fn.params["Value"])
        fn = looks.Fn(bp, "Drag", [("Active", looks.BOOL)])
        fn.set("Dragging", fn.params["Active"])
        fn = looks.Fn(bp, "Refresh")
        fn.set("Resets", fn.f(looks.M + "Add_IntInt", A=fn.get("Resets"), B=1))
        looks.type_number(bp)
        sliders = [f for c in DATA["editor"]["categories"] for f in c["fields"] if f["kind"] == "slider"]
        self.assertGreater(len(sliders), 14)
        for spec in sliders:
            fn = looks.Fn(bp, "Shown_" + spec["key"], [("Value", looks.INT)], [("Number", looks.REAL)])
            fn.finish(Number=looks.shown_number(fn, fn.params["Value"], spec))
        code = """import { shownOf, stepOf } from './src/numberfield.js';
            const all = (lo, hi, f) => Array.from({ length: hi - lo + 1 }, (_, i) => f(lo + i));
            console.log(JSON.stringify(JSON.parse(process.argv[1]).map(([min, max, unit]) => [all(min, max, (v) => shownOf(v, min, max, unit)), all(unit ? min : 0, unit ? max : 100, (n) => stepOf(n, min, max, unit))])));"""
        whole = looks.avatar_editor.WHOLE
        asked = json.dumps([[s["min"], s["max"], "x" if s["key"] in whole else ""] for s in sliders])
        web = json.loads(subprocess.run(["node", "--input-type=module", "-e", code, asked], cwd=TOOLS.parents[1], capture_output=True, text=True, check=True).stdout)
        for spec, (shown, steps) in zip(sliders, web):
            unit, me = spec["key"] in whole, sim.Obj(bp)
            self.assertEqual([me.call("Shown_" + spec["key"], Value=v)["Number"] for v in range(spec["min"], spec["max"] + 1)], shown, spec["key"])
            for typed, step in enumerate(steps, spec["min"] if unit else 0):
                me = sim.Obj(bp, Edits=[], Dragging=True)
                me.call("TypeNumber", Key=spec["key"], Shown=float(typed), Now=-1.0, Scale=1.0 if unit else spec["max"] / 100)
                self.assertEqual((me["Edits"], me["Dragging"]), ([step], False), f"{spec['key']} {typed}")
                me.call("TypeNumber", Key=spec["key"], Shown=float(typed), Now=float(step), Scale=1.0 if unit else spec["max"] / 100)
                self.assertEqual((me["Edits"], me["Resets"]), ([step], 1), "the same step again only writes the number back")


class Olof(unittest.TestCase):
    """build_save.py KeepOlofFace: Olof's own figure with his years on the day (src/olofname.js keepOlofFace, src/olof.js)."""

    def kept(self, code, day):
        save = graph_sim.load("build_save")
        bp = graph_sim.Blueprint("/Game/Lunden/Save/BP_Test")
        _, winter, _, _, _, born = save.start_look()
        self.assertEqual(DATA["height"]["adult"], save.ADULT_CM)
        save.keep_olof_face(bp, sys.modules["player_parts"], winter, born)
        find = lambda SearchIn, Substring, **_: SearchIn.rfind(Substring)  # noqa: E731
        answers = {n: sim.EXTRA[n] for n in sim.EXTRA if "String" in n}
        world = graph_sim.World({**answers, "KismetStringLibrary:FindSubstring": find})
        clock = {"Now": lambda: day, "GetYear": lambda A: A.year, "GetMonth": lambda A: A.month, "GetDay": lambda A: A.day, "Clamp": sim.EXTRA["KismetMathLibrary:Clamp"]}
        with mock.patch.dict(graph_sim.OPS, clock):
            return world.call(graph_sim.Obj(bp), "KeepOlofFace", Code=code, Named=True)["Kept"]

    def test_years(self):
        for day, years in ((datetime.date(2027, 1, 5), 43), (datetime.date(2027, 1, 6), 44), (datetime.date(2027, 12, 31), 44)):
            self.assertEqual(self.kept("1233541", day), f"023300103s1{years}c1q30v49s9")
        day = datetime.date(2027, 1, 1)  # the web's answers that day
        self.assertEqual(self.kept("422334111160c33u18k0a0g2q13f21x23i2z33v1p21m22", day), "022300103160s143c1k0a0g2q33f21x3i2z33v49p1m22s9")
        self.assertEqual(self.kept("310231011120s108c2", day), "010200003120c1q30v49s9")


if __name__ == "__main__":
    unittest.main()
