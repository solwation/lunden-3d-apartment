"""#3097: no emoji reaches a text that Unreal draws with the UI font, which has none (no Unreal needed).

    python3 tools/unreal-engine/tests/plain_words_test.py"""
import ast
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from plain_words import EMOJI, plain  # noqa: E402

FOUND = re.compile(EMOJI)
# Emoji that a builder may write: an inventory place's icon (inventory-icons/*.png, a picture) or a font that has it.
WRITTEN = {
    "hand_inventory.py": set("✋☕🥛🍤🍳🌭🍗🍕🥟🍦🍟🍿"), "fishing_hand.py": {"🐟"}, "build_waste.py": {"🗑", "\ufe0f"}, "build_hand.py": {"🥚"},  # icons
    "build_car_radio.py": {"♪"},  # the car radio's note (#3229)
    "build_tasks.py": {"☐", "☑", "✓"},  # F_LundenTaskCard's fallback face, DejaVu Sans Bold (#3158)
    "life_font.py": {"❤"},  # drawn on a stand-in code point (#3081)
    "stats_window.py": {"❔", "\ufe0f"},  # names of the pictures in ui-art/emoji (#3122)
    "todo_notes_widget.py": {"★", "✓"},  # the fridge notes' marks
}
# Contract texts with emoji, and why they never reach the UI font. A new one: use `plain`, a picture or a font that has it.
CONTRACT = {
    "balloon-contract.json beer/toast": "build_balloon.py plain",
    "nest-contract.json sounds/text": "build_nest.py plain",
    "nerf-params.json target/badge": "build_nerf.py plain",
    "combat-contract.json heart": "build_combat.py draws the hearts its own way",
    "dive-contract.json air/meter/icon": "river_dive.py writes \"Luft\"",
    "stats-contract.json medals/icon": "stats_window.py shows ui-art/emoji's pictures",
    "stats-contract.json rows/icon": "stats_window.py shows ui-art/emoji's pictures",
}


def literals(tree):
    """Every string a builder uses, without docstrings and other bare strings."""
    bare = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in bare]


def texts(value, path=()):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from texts(inner, (*path, key))
    elif isinstance(value, list):
        for inner in value:
            yield from texts(inner, path)
    elif isinstance(value, str):
        yield "/".join(path), value


class PlainWords(unittest.TestCase):
    def test_plain(self):
        for text, want in (("🎈 Skål över molnen!", "Skål över molnen!"), ("🎯 +", "+"), ("🥁 Trumvirvel …", "Trumvirvel …"),
                           ("⚔️ Svärd", "Svärd"), ("Miele igen! 💖", "Miele igen!"), ("Å · 1,5 m", "Å · 1,5 m"), ("A → B", "A → B"), ("", "")):
            self.assertEqual(plain(text), want)

    def test_builders_write_no_other_emoji(self):
        wrong = []
        for file in sorted((ROOT / "python").glob("*.py")):
            if file.name == "plain_words.py":
                continue
            for node in literals(ast.parse(file.read_text(encoding="utf-8"))):
                extra = set(FOUND.findall(node.value)) - WRITTEN.get(file.name, set())
                if extra:
                    wrong.append(f"{file.name}:{node.lineno} {''.join(sorted(extra))} {node.value[:60]!r}")
        self.assertEqual(wrong, [], "the UI font has no emoji: leave it out as the other badge lines do")

    def test_contract_emoji_are_handled(self):
        seen = set()
        for file in sorted(ROOT.glob("*.json")):
            for path, text in texts(json.loads(file.read_text(encoding="utf-8"))):
                if FOUND.search(text) and not path.endswith(("carry/icon", "fin/icon")):  # (inventory icons are pictures)
                    seen.add(f"{file.name} {path}")
        self.assertEqual(seen, set(CONTRACT))

    def test_every_inventory_icon_has_its_picture(self):
        wanted = {}
        for file in sorted(ROOT.glob("*-contract.json")):
            for path, text in texts(json.loads(file.read_text(encoding="utf-8"))):
                if path.endswith(("carry/icon", "fin/icon")):
                    wanted[text] = f"{file.name} {path}"
        for file in ("hand_inventory.py", "fishing_hand.py", "build_waste.py", "build_hand.py"):
            for node in literals(ast.parse((ROOT / "python" / file).read_text(encoding="utf-8"))):
                if FOUND.search(node.value):
                    wanted[node.value] = file
        web = (ROOT.parents[1] / "src/inventoryhud.js").read_text(encoding="utf-8")
        for kind in ("earthworm", "sandSpade", "sandRake", "sandBucket", "sandMould"):  # (#3581: their rows come with the export)
            wanted[re.search(kind + r": '([^']+)'", web).group(1)] = kind
        for text, where in wanted.items():
            name = "-".join(f"{ord(c):x}" for c in text) + ".png"
            self.assertTrue((ROOT / "inventory-icons" / name).is_file(), f"{where}: {text} needs inventory-icons/{name}")
            self.assertIn(text, web, f"{where}: src/inventoryhud.js has no {text}")


if __name__ == "__main__":
    unittest.main()
