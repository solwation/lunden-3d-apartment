"""#2990: every builder that makes a 3D text gives it sign_font.py's font, and that font has å, ä and ö (no Unreal needed).

    python3 tools/unreal-engine/tests/sign_font_test.py"""
import ast
from pathlib import Path
import re
import unittest

PYTHON = Path(__file__).resolve().parents[1] / "python"
MAKES_TEXT = re.compile(r"spawn_actor_from_class\(\s*u\.TextRenderActor|component\([^)\n]*u\.TextRenderComponent")
ENGINE_FONT = {
    "build_microwave.py",  # digits, colon and "End" only
    "build_nerf.py",  # its score board waits for #3104, which is being changed elsewhere
    "build_network_peers.py",  # versioned Blueprints: rebuilt in 5.8.4 only
    "oven_airfryer.py",  # digits, °C and "End" only, as the microwave (#3310)
}


def options():
    for node in ast.parse((PYTHON / "sign_font.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "OPTIONS":
            return ast.literal_eval(node.value)
    raise AssertionError("sign_font.py has no OPTIONS")


class SignFont(unittest.TestCase):
    def test_builders(self):
        sources = {p.name: p.read_text(encoding="utf-8") for p in PYTHON.glob("*.py")}
        makers = {name for name, text in sources.items() if MAKES_TEXT.search(text)}
        self.assertIn("build_clubhouse.py", makers)
        self.assertEqual(set(), ENGINE_FONT - makers, "an exception no longer makes texts")
        self.assertEqual(set(), {n for n in makers - ENGINE_FONT if "sign_font.use(" not in sources[n]})

    def test_letters(self):
        ranges = [[int(x, 16) for x in part.split("-")] for part in options()["unicode_range"].split(",")]
        missing = [c for c in "ÅÄÖåäöé·–…" if not any(lo <= ord(c) <= hi for lo, hi in ranges)]
        self.assertEqual([], missing)


if __name__ == "__main__":
    unittest.main()
