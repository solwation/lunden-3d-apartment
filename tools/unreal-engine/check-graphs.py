#!/usr/bin/env python3
"""#3496: run a Blueprint builder's graph code on a computer without Unreal.

    python3 tools/unreal-engine/check-graphs.py [furniture_layout:build_graphs ...]

The graph helpers of player_parts.py are replaced by stand-ins that only note what is asked for, so the whole Python code
runs. Finds what otherwise shows first in a Windows build: a Python error, a member variable that nobody declares, a local
variable made twice or with a member's name, a call to one of the Blueprint's own functions with a missing or unknown
argument, and a function in FUNCTIONS that is never built (or the reverse). It does not know the engine's own functions
(check-without-editor.py lists unproved names) or whether pins fit together.
"""
import importlib
from pathlib import Path
import re
import sys
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))
sys.modules["unreal"] = MagicMock()

DEFAULT = ("furniture_layout:build_graphs",)


class Pin(str):
    pass


class Blueprint:
    def __init__(self):
        self.members, self.functions, self.locals, self.uses, self.calls, self.problems = set(), {}, {}, set(), [], []


class Graph:
    """player_parts.Graph with the same methods, noting names instead of making nodes."""

    def __init__(self, bp, name):
        self.bp, self.name, self.exec, self.x, self.y, self.g = bp, name, Pin("exec"), 0, 0, MagicMock()
        self.g.add_get_local_variable_node = self.g.add_set_local_variable_node = self._local
        self.g.add_local_variable = self._make_local

    def _make_local(self, name, *_):
        if name in self.bp.locals.setdefault(self.name, set()):
            self.bp.problems.append(f"{self.name}: local {name} is made twice")
        self.bp.locals[self.name].add(name)
        return True

    def _local(self, name):
        if name not in self.bp.locals.get(self.name, ()):
            self.bp.problems.append(f"{self.name}: no local {name}")
        return MagicMock()

    def get(self, name, owner=None, target=None):
        if not owner:
            self.bp.uses.add((self.name, name))
        return Pin(name)

    def set(self, name, source, owner=None, target=None):
        return self.get(name, owner)

    def run(self, path, target=None, **args):
        self.bp.calls.append((self.name, path, frozenset(args)))
        return MagicMock()

    def pure(self, path, target=None, result="ReturnValue", **args):
        self.run(path, target, **args)
        return Pin(result)

    def node_of(self, path, target=None, **args):
        return self.run(path, target, **args)

    def call(self, path):
        return MagicMock()

    def op(self, name, **args):
        return Pin(name)

    def item(self, array, index):
        return Pin("item")

    def loop(self, array):
        return Pin("element"), Pin("index"), Pin("completed")

    def count(self, first, last):
        return Pin("index"), Pin("completed")

    def branch(self, condition):
        return Pin("else")

    def fork(self, exec_pin, y):
        other = Graph(self.bp, self.name)
        other.y = y
        return other

    def named(self, name):
        return MagicMock()

    def cast(self, source, *names):
        return Pin("cast")

    def step(self, node, *_, **__):
        return node

    at = step

    def ret(self, **values):
        return MagicMock()


def check(target):
    module, builder = target.split(":")
    import player_parts as pp
    bp = Blueprint()
    bp.generated_class = MagicMock()

    def function(_, name, inputs=(), outputs=(), **__):
        bp.functions[name] = {pin for pin, _ in inputs or ()}
        return Graph(bp, name), {pin: Pin(pin) for pin in bp.functions[name]}

    pp.function, pp.events = function, lambda _: Graph(bp, "EventGraph")
    pp.variables = lambda _, names: bp.members.update(names)
    pp.out = pp.inp = lambda node, name, *_: Pin(name)
    for name in ("link", "feed", "feed_all", "event"):
        setattr(pp, name, lambda *_, **__: None)
    pp.cast_component = lambda *_: Pin("component")
    pp.Graph = Graph
    owner = importlib.import_module(module)
    getattr(owner, builder)(bp)
    problems = bp.problems
    problems += [f"{where}: no member {name}" for where, name in sorted(bp.uses) if name not in bp.members]
    problems += [f"{where}: local {name} has a member's name" for where, names in bp.locals.items() for name in sorted(names & bp.members)]
    for where, path, args in bp.calls:
        name = path.rsplit(":", 1)[-1]
        own = path == getattr(owner, "ME", "") + name
        if own and name not in bp.functions:
            problems.append(f"{where}: calls {name}, which is not built")
        elif own and args != bp.functions[name]:
            problems.append(f"{where}: {name} takes {sorted(bp.functions[name])}, not {sorted(args)}")
    listed = set(getattr(owner, "FUNCTIONS", bp.functions))
    problems += [f"{name} is built but not in FUNCTIONS" for name in sorted(set(bp.functions) - listed)]
    problems += [f"{name} is in FUNCTIONS but not built" for name in sorted(listed - set(bp.functions))]
    print(f"{target}: {len(bp.functions)} functions, {len(bp.members)} members, {len(bp.calls)} calls")
    return problems


if __name__ == "__main__":
    found = [problem for target in sys.argv[1:] or DEFAULT for problem in check(target)]
    print("\n".join(found) or "OK: nothing here has been built in Unreal")
    sys.exit(bool(found))
