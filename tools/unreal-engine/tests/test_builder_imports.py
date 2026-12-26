"""#3336: every tools/unreal-engine/python/build_*.py can import its modules; no editor.

A builder runs in the editor as a script, so an import cycle between the shared modules (#3335's river_frame ->
build_stats -> build_drawings -> `from build_network import join` while build_network was still loading) only showed when
someone ran that builder. Here each builder's own top-level import statements run, in their order, in a fresh
interpreter with a permissive stand-in for the editor's `unreal` module, so the modules they pull in load as in the
editor. Builders themselves often call main() at top level, so only their imports run, not their bodies.

Fails on ImportError and on "partially initialized module" errors (an import cycle); other errors come from the
stand-in (a module that reads something real from the engine at import) and are only reported.

Run: python3 -m unittest discover -s tools/unreal-engine/tests -p test_builder_imports.py
"""
import ast
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
PY = HERE.parent / "python"
PROJECT = HERE.parents[2] / "unreal" / "Lunden"

# The stand-in: any attribute, call, item or arithmetic gives another stand-in; as a path it is the Unreal project
# directory (u.Paths.project_dir() and friends), so modules that locate repository files from it find them.
STUB = '''
import os
_PATH = os.environ["UNREAL_STUB_PATH"]


class _Any:
    def __init__(self, *a, **k): pass
    def __call__(self, *a, **k): return _Any()
    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _Any()
    def __getitem__(self, key): return _Any()
    def __iter__(self): return iter(())
    def __bool__(self): return False
    def __fspath__(self): return _PATH
    def __str__(self): return _PATH
    def __int__(self): return 0
    def __float__(self): return 0.0
    def __index__(self): return 0
    def __len__(self): return 0
    def __hash__(self): return 0
    def __eq__(self, other): return self is other
    def __lt__(self, other): return False
    def __gt__(self, other): return False
    def __add__(self, other): return self
    __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = __neg__ = __or__ = __ror__ = __add__
    def __mro_entries__(self, bases): return (object,)


def __getattr__(name):
    if name.startswith("__") and name.endswith("__"):
        raise AttributeError(name)
    return _Any()
'''


def import_code(path):
    """The builder's top-level import statements, in order, as one script."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return "\n".join(ast.unparse(n) for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)))


def run(path, stub_dir):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join((stub_dir, str(PY))), "UNREAL_STUB_PATH": str(PROJECT) + os.sep,
           "PYTHONDONTWRITEBYTECODE": "1"}
    result = subprocess.run([sys.executable, "-c", import_code(path)], cwd=PY, env=env, capture_output=True, text=True,
                            timeout=120)
    last = result.stderr.strip().splitlines()[-1] if result.returncode else ""
    return path.name, result.returncode, last, result.stderr


def cycle(last):
    return last.startswith(("ImportError", "ModuleNotFoundError")) or "partially initialized module" in last


class BuilderImports(unittest.TestCase):
    def test_every_builder_imports(self):
        builders = sorted(PY.glob("build_*.py"))
        self.assertGreater(len(builders), 50)
        with tempfile.TemporaryDirectory() as stub_dir:
            Path(stub_dir, "unreal.py").write_text(STUB, encoding="utf-8")
            with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
                results = list(pool.map(lambda p: run(p, stub_dir), builders))
        failed = [(name, last, err) for name, code, last, err in results if code and cycle(last)]
        for name, code, last, _ in results:
            if code and not cycle(last):
                print(f"note: {name} stopped on the unreal stand-in, not an import: {last}", file=sys.stderr)
        self.assertEqual([], [f"{name}: {last}" for name, last, _ in failed],
                         "\n\n".join(f"{name}:\n{err}" for name, _, err in failed[:3]))


if __name__ == "__main__":
    unittest.main()
