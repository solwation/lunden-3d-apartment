"""#3334: offline checks of source_parts (builder signatures that hash only the used parts of shared modules); no editor.

Run: python3 tools/unreal-engine/tests/source-parts.test.py
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
PY = HERE.parent / "python"
sys.path.insert(0, str(PY))
import source_parts  # noqa: E402


def replace_function(path, name, new_body):
    """Replace the body of top-level `def name(...)` in `path` with `new_body` (one indented line)."""
    import ast
    text = path.read_text(encoding="utf-8")
    node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
    lines = text.split("\n")
    head = lines[node.lineno - 1:node.body[0].lineno - 1]
    lines[node.lineno - 1:node.end_lineno] = head + ["    " + new_body]
    path.write_text("\n".join(lines), encoding="utf-8")


class RealBuilders(unittest.TestCase):
    """The real sausage/mess builders against copies of the real build_network*.py: an unused function of a shared module
    may change, a used one may not."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        for name in ("build_sausages.py", "build_mess.py", "mess_audio.py", "build_grill.py", "grill_food_effects.py", "pad_input.py",
                     "build_network.py", "build_network_peers.py", "say_hud.py", "player_parts.py"):
            shutil.copy(PY / name, self.dir / name)

    def tearDown(self):
        shutil.rmtree(self.dir)

    def signatures(self):
        d = self.dir
        sausages = source_parts.signature((d / "build_sausages.py", d / "build_grill.py"),
                                          (d / "grill_food_effects.py", d / "pad_input.py", d / "build_network_peers.py",
                                           d / "build_network.py", d / "say_hud.py", d / "player_parts.py"))
        mess = source_parts.signature((d / "build_mess.py", d / "mess_audio.py"),
                                      (d / "build_network_peers.py", d / "build_network.py", d / "say_hud.py", d / "player_parts.py"))
        return sausages, mess

    def test_unused_network_function_leaves_both_current(self):
        before = self.signatures()
        used = source_parts.used_names((PY / "build_sausages.py").read_text(encoding="utf-8"), "build_network")
        self.assertEqual(used, {"join"})
        self.assertNotIn("exchange", used)
        replace_function(self.dir / "build_network.py", "exchange", "return None  # changed")
        replace_function(self.dir / "build_network_peers.py", "figure_graphs", "return None  # changed")
        self.assertEqual(self.signatures(), before)

    def test_used_network_function_changes_both(self):
        before = self.signatures()
        replace_function(self.dir / "build_network.py", "join", "return None  # changed")
        after = self.signatures()
        self.assertNotEqual(after[0], before[0])
        self.assertNotEqual(after[1], before[1])

    def test_used_peer_helper_changes_sausages(self):
        before = self.signatures()
        replace_function(self.dir / "build_network_peers.py", "string_eq", "return None  # changed")
        self.assertNotEqual(self.signatures()[0], before[0])

    def test_own_builder_change_changes_signature(self):
        before = self.signatures()
        with open(self.dir / "build_sausages.py", "a", encoding="utf-8") as f:
            f.write("\n# a comment\n")
        self.assertNotEqual(self.signatures()[0], before[0])

    def test_crlf_does_not_matter(self):
        before = self.signatures()
        p = self.dir / "build_network.py"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.signatures(), before)


class Rules(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        (self.dir / "shared.py").write_text(
            "import os\nLIMIT = 3\n\ndef helper():\n    return LIMIT\n\ndef used():\n    return helper() + 1\n\n"
            "def unused():\n    return os.sep\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def sig(self, consumer):
        (self.dir / "own.py").write_text(consumer, encoding="utf-8")
        return source_parts.signature((self.dir / "own.py",), (self.dir / "shared.py",))

    def test_closure_follows_module_names(self):
        part = source_parts.parts(self.dir / "shared.py", {"used"})
        self.assertIn("def helper", part)
        self.assertIn("LIMIT = 3", part)
        self.assertNotIn("def unused", part)
        self.assertNotIn("import os", part)

    def test_module_object_passed_on_hashes_whole_module(self):
        self.assertIsNone(source_parts.used_names("import shared as s\nf(s)\n", "shared"))
        self.assertIsNone(source_parts.used_names("from shared import *\n", "shared"))
        self.assertEqual(source_parts.used_names("from shared import used\nimport shared as s\ns.LIMIT\n", "shared"),
                         {"used", "LIMIT"})
        whole = self.sig("import shared as s\nf(s)\n")
        (self.dir / "shared.py").write_text((self.dir / "shared.py").read_text() + "\ndef more():\n    pass\n")
        self.assertNotEqual(self.sig("import shared as s\nf(s)\n"), whole)

    def test_function_signature_ignores_rest_of_builder(self):
        builder = self.dir / "builder.py"
        builder.write_text("import shared\nRATE = 2\n\ndef bake():\n    return shared.used() * RATE\n\ndef graph():\n    return 1\n")
        before = source_parts.function_signature(builder, ("bake",), (self.dir / "shared.py",), b"x")
        builder.write_text(builder.read_text().replace("return 1", "return 2"))
        self.assertEqual(source_parts.function_signature(builder, ("bake",), (self.dir / "shared.py",), b"x"), before)
        builder.write_text(builder.read_text().replace("RATE = 2", "RATE = 3"))
        self.assertNotEqual(source_parts.function_signature(builder, ("bake",), (self.dir / "shared.py",), b"x"), before)
        replace_function(self.dir / "shared.py", "helper", "return 4")
        builder.write_text(builder.read_text().replace("RATE = 3", "RATE = 2"))
        self.assertNotEqual(source_parts.function_signature(builder, ("bake",), (self.dir / "shared.py",), b"x"), before)

    def test_alias_accepts_only_the_recorded_pair(self):
        aliases = self.dir / "aliases.json"
        aliases.write_text(json.dumps({"/Game/X": {"stamp": "old", "signature": "new"}}))
        with patch.object(source_parts, "ALIASES", aliases):
            self.assertTrue(source_parts.matches("/Game/X", "new", "new"))
            self.assertTrue(source_parts.matches("/Game/X", "old", "new"))
            self.assertFalse(source_parts.matches("/Game/X", "old", "newer"))
            self.assertFalse(source_parts.matches("/Game/X", "other", "new"))
            self.assertFalse(source_parts.matches("/Game/Y", "old", "new"))
            self.assertFalse(source_parts.matches("/Game/X", "", "new"))


class CommittedAliases(unittest.TestCase):
    def test_aliases_are_well_formed(self):
        for path, entry in source_parts.aliases().items():
            self.assertTrue(path.startswith("/Game/"), path)
            self.assertEqual(set(entry), {"stamp", "signature"})
            self.assertRegex(entry["stamp"], r"^[0-9a-f]{64}$")
            self.assertRegex(entry["signature"], r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main()
