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
