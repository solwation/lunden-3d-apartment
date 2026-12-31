"""#3247: the wands' sparkles against a wall, the web's sum and Unreal's, calculated without the editor.

    python3 tools/unreal-engine/tests/wand_spark_test.py

The web (src/toys.js Sparkles) adds srgb(colour) x the dot's alpha to the finished picture. Unreal adds emission to the scene
and then runs neutral_tonemap.py's curve. The picture itself still has to be looked at in Windows (test_wands.py).
"""
import ast
import math
import unittest
from pathlib import Path

PYTHON = Path(__file__).resolve().parents[1] / "python"


def constant(file, name):
    for node in ast.parse((PYTHON / file).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


GLOW, BURN = constant("wand_magic.py", "SPARK_GLOW"), constant("wand_magic.py", "SPARK_BURN")
GAIN = 2 ** -constant("build_lighting.py", "EXPOSURE_BIAS")  # river_material.display_gain
COLOURS = [(1, .537, .788), (1, .208, .637), (1, .662, .845), (.25, .6, 1)]  # three from docs/verification/3063, one blue


def encode(v):
    return 12.92 * v if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055


def neutral(c):  # NEUTRAL_HLSL
    x = min(c)
    offset = x - 6.25 * x * x if x < .08 else .04
    c = [v - offset for v in c]
    peak, start = max(c), .8 - .04
    if peak < start:
        return c
    d = 1 - start
    top = 1 - d * d / (peak + d - start)
    g = 1 - 1 / (.15 * (peak - top) + 1)
    return [v * top / peak * (1 - g) + top * g for v in c]


def scene_value(shown):
    lo, hi = 0, 20
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if encode(neutral([mid] * 3)[0]) < shown else (lo, mid)
    return lo


def dot(r):
    return 1 - .4 * r / .35 if r < .35 else .6 * (1 - (r - .35) / .65)


def web(wall, c, r, fade):
    return [min(1, wall + encode(v * fade) * dot(r)) for v in c]


def unreal(wall, c, r, fade, burn):
    c = [v * fade * GLOW for v in c]
    if burn:
        lit = [dot(r) * (BURN[0] * v + BURN[1] * max(c)) for v in c]
    else:
        lit = [v * (1 - (1 - math.sqrt(1 - r * r)) ** 1.5) for v in c]
    base = scene_value(wall)
    return [encode(min(1, v)) for v in neutral([base + v / GAIN for v in lit])]


def error(wall, burn):
    rows = [abs(a - b) * 255 for c in COLOURS for fade in (1, .6, .3) for r in (0, .2, .4, .6, .8, .9)
            for a, b in zip(web(wall, c, r, fade), unreal(wall, c, r, fade, burn))]
    return sum(rows) / len(rows)


class WandSpark(unittest.TestCase):
    def test_closer_to_the_web_on_every_wall(self):
        for wall in (.8, .5, .15):
            old, new = error(wall, False), error(wall, True)
            print(f"wall {wall}: mean difference {old:.1f} -> {new:.1f} of 255")
            self.assertLess(new, old)

    def test_nearly_white_in_the_middle_on_a_light_wall(self):
        for c in COLOURS[:3]:
            self.assertGreater(min(unreal(.8, c, 0, 1, True)) * 255, 230)

    def test_model_gives_the_old_pink(self):  # pair3063-magic.jpg: pink sparks on the door
        shown = [round(v * 255) for v in unreal(.8, COLOURS[1], 0, 1, False)]
        self.assertGreater(shown[0] - shown[1], 40)


if __name__ == "__main__":
    unittest.main()
