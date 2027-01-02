"""#3095 contact shadows under furniture: the decal darkens as the web's overlay does, on the piece's own floor; no Unreal.

Optionally checks a real export: python3 test_contact_shadows.py <measurements.json>"""
import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import contact_shadows as cs

REAL = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1].endswith(".json") else None
SPEC = {"strength": .32, "soft": 7, "radius": 6, "pieces": [{"id": "a", "rects": [{"centre": [100, 200, 325], "x": [0, 1, 0], "y": [-1, 0, 0], "half": [90, 40]}]}]}


def smoothstep(a, b, x):
    t = min(max((x - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def web(px, py, hx, hy, spec):
    """src/contactshadow.js FRAG: the factor on the displayed colour."""
    r = min(spec["radius"], hx, hy)
    qx, qy = abs(px) - hx + r, abs(py) - hy + r
    d = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r
    return 1 - spec["strength"] * (1 - smoothstep(-spec["soft"], spec["soft"], d))


class Half:
    def __init__(self, x, y): self.x, self.y = x, y


def decal(u, v, hx, hy, spec):
    """The material's own text, line by line, in Python."""
    text = cs.code(spec)
    V = lambda f: (f(0), f(1))  # noqa: E731
    env = {"pow": pow, "min": min, "max": max, "smoothstep": smoothstep}
    numbers = text.split("* (h + ")[1].split(")")[0], text.split("min(")[1].split(",")[0]
    soft, radius = map(float, numbers)
    h, uv = (hx, hy), (u, v)
    p = V(lambda i: abs(uv[i] * 2 - 1) * (h[i] + soft))
    r = min(radius, min(h))
    q = V(lambda i: p[i] - h[i] + r)
    env["d"] = math.hypot(*V(lambda i: max(q[i], 0))) + min(max(q), 0) - r
    env["a"] = eval(text.split("float a = ")[1].split(";")[0], env)
    return eval(text.split("return ")[1].split(";")[0], env)


class ContactShadows(unittest.TestCase):
    def test_darkens_the_display_as_the_web(self):
        for hx, hy in ((90, 40), (16, 16), (3, 60)):
            for px in (0, hx - 9, hx - 3, hx, hx + 3, hx + 6.9):
                for py in (0, hy - 2, hy, hy + 5):
                    if px < 0 or py < 0:
                        continue
                    alpha = decal(.5 + px / (2 * (hx + 7)), .5 + py / (2 * (hy + 7)), hx, hy, SPEC)
                    self.assertAlmostEqual((1 - alpha) ** (1 / 2.2), web(px, py, hx, hy, SPEC), places=6)

    def test_nothing_at_the_decals_edge(self):
        self.assertAlmostEqual(decal(1, .5, 90, 40, SPEC), 0)

    def test_row(self):
        [row] = cs.rows(SPEC)
        self.assertEqual(row["size"], (3.0, 47, 97))  # depth, along y, along x
        z, depth = row["centre"][2], row["size"][0]
        self.assertEqual((z - depth, z + depth), (325 - cs.BELOW, 325 + cs.ABOVE))

    def test_tags_follow_only_pieces_with_shade(self):
        m = {"furnishing": {"contactShadows": SPEC}}
        self.assertEqual(cs.tags("a", m), ["a:contact-shadow"])
        self.assertEqual(cs.tags("b", m), [])
        self.assertEqual(cs.tags("a", {}), [])  # an export from before


@unittest.skipUnless(REAL, "no export given")
class Export(unittest.TestCase):
    def test_real_export(self):
        m = json.loads(Path(REAL).read_text())
        spec = cs.data(m)
        items = {i["id"]: i for i in m["furnishing"]["items"]}
        ids = [p["id"] for p in spec["pieces"]]
        self.assertEqual(len(ids), len(set(ids)))
        for need in ("sofa", "armchair", "ottoman", "randerstable", "bed"):
            self.assertTrue(any(f"furn_{need}_" in i for i in ids), need)
        self.assertFalse(any("furn_rug_" in i or "parasol" in i or "besta" in i for i in ids))
        for piece in spec["pieces"]:
            item = items[piece["id"]]
            foot = item["footprint"]
            span = math.hypot(*(max(abs(v) for f in foot for v in f[a]) for a in "xy"))
            self.assertTrue(piece["rects"], piece["id"])
            for r in piece["rects"]:
                self.assertAlmostEqual(sum(a * b for a, b in zip(r["x"], r["y"])), 0, places=3)
                self.assertLess(math.dist(r["centre"][:2], item["unreal"]["location"][:2]), span + .01, piece["id"])
                self.assertLess(abs(r["centre"][2] - round(r["centre"][2] / 325) * 325), 6, piece["id"])
        print(f"{len(ids)} pieces, {len(cs.rows(spec))} decals, {len({r['half'] for r in cs.rows(spec)})} sizes, seasonal: {[p['id'] for p in spec['pieces'] if 'seasonal' in p]}")


if __name__ == "__main__":
    unittest.main()
