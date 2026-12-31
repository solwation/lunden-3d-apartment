"""#3014, #3049, #3005: every screen the web draws untonemapped gets the display gain (no Unreal needed).

    python3 tools/unreal-engine/tests/screen_gain_test.py

The web's TV, New Year and cinema pictures are MeshBasicMaterials with toneMapped: false. Without 2^-EXPOSURE_BIAS the game's
locked exposure shows their white as about 101 of 255. The old Windows pictures measured 110 (cinema, docs/verification/2677 at
fd5c0c90) and the living-room TV's sun as 127, 110, 43 where the web has 255, 225, 135 (docs/verification/2687 at fc07350)."""
import unittest
from pathlib import Path

from wand_spark_test import GAIN, encode, neutral

PYTHON = Path(__file__).resolve().parents[1] / "python"


def linear(v):
    v /= 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def shown(rgb, gain):
    return [round(255 * encode(v)) for v in neutral([linear(c) * gain / GAIN for c in rgb])]


class ScreenGain(unittest.TestCase):
    def test_the_missing_gain_gives_the_old_pictures(self):
        for web, unreal in (((253, 253, 253), (110, 110, 108)), ((255, 225, 135), (127, 110, 43))):
            for a, b in zip(shown(web, 1), unreal):
                self.assertLess(abs(a - b), 25)

    def test_the_gain_gives_the_web_picture(self):
        for web in ((253, 253, 253), (255, 225, 135), (69, 196, 210), (243, 207, 106)):
            for a, b in zip(shown(web, GAIN), web):
                self.assertLess(abs(a - b), 30)

    def test_every_screen_builder_uses_it(self):
        for name, uses in (("build_lounge_tv.py", 2), ("build_new_year.py", 4), ("build_cinema.py", 3), ("build_dishwasher.py", 1),
                           ("build_microwave.py", 1), ("build_laundry.py", 1), ("build_oven.py", 1), ("oven_hood.py", 1)):
            text = (PYTHON / name).read_text(encoding="utf-8")
            self.assertGreaterEqual(text.count("river_material.display_gain()"), uses, name)


if __name__ == "__main__":
    unittest.main()
