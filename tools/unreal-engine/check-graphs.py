#!/usr/bin/env python3
"""#3496: run a Blueprint builder's graph code on a computer without Unreal.

    python3 tools/unreal-engine/check-graphs.py [furniture_layout:build_graphs ...]

The graph helpers of player_parts.py are replaced by stand-ins that only note what is asked for, so the whole Python code
runs. Finds what otherwise shows first in a Windows build: a Python error, a member variable that nobody declares, a local
variable made twice or with a member's name, a call to one of the Blueprint's own functions with a missing or unknown
argument or before it is built, and a function in FUNCTIONS that is never built (or the reverse). The full-screen views
(storage_view.py `widget`) are run too: only some kinds of widget are variables of their Blueprint (VARIABLE_WIDGETS), and
what furniture_layout calls and reads in the views is checked against them. It does not know the engine's own functions
(check-without-editor.py lists unproved names) or whether pins fit together.
"""
import importlib
from pathlib import Path
import re
import sys
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))
sys.modules["unreal"] = MagicMock()

DEFAULT = ("storage_view:build", "configure_view:build", "furniture_layout:build_graphs")
# UMG makes no variable of a panel or a text (build_report.py, build_nest.py): those sit in an InvalidationBox
VARIABLE_WIDGETS = {"Button", "Image", "InvalidationBox", "Slider", "CheckBox", "EditableTextBox", "ProgressBar"}
VIEWS = {}  # class path -> Blueprint, of the views run so far


class Pin(str):
    pass


class Blueprint:
    def __init__(self):
        self.members, self.functions, self.locals, self.uses, self.calls, self.problems = set(), {}, {}, set(), [], []
        self.foreign = set()  # (function, class path, member) read in another Blueprint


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
        if owner:
            self.bp.foreign.add((self.name, str(owner), name))
        else:
            self.bp.uses.add((self.name, name))
        return Pin(name)

    def set(self, name, source, owner=None, target=None):
        return self.get(name, owner)

    def run(self, path, target=None, **args):
        name = path.rsplit(":", 1)[-1]  # (player_parts.function compiles before it makes a function, so none can call itself, #3521)
        self.bp.calls.append((self.name, path, frozenset(args), name in self.bp.functions and name != self.name))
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

    def function(bp, name, inputs=(), outputs=(), **__):
        bp.functions[name] = {pin for pin, _ in inputs or ()}
        return Graph(bp, name), {pin: Pin(pin) for pin in bp.functions[name]}

    pp.function, pp.events = function, lambda bp: Graph(bp, "EventGraph")
    pp.variables = lambda bp, names: bp.members.update(names)
    pp.out = pp.inp = lambda node, name, *_: Pin(name)
    for name in ("link", "feed", "feed_all", "event"):
        setattr(pp, name, lambda *_, **__: None)
    pp.cast_component = lambda *_: Pin("component")
    pp.Graph = lambda _, __, bp: Graph(bp, "override")
    entry = MagicMock()
    entry.get_class().get_name = lambda: "K2Node_FunctionEntry"
    pp.GRAPH.get_graph_editor.return_value.list_all_nodes = lambda: [entry]
    owner = importlib.import_module(module)
    if hasattr(owner, "widget"):
        return views(owner, target)
    bp = Blueprint()
    bp.generated_class = MagicMock()
    getattr(owner, builder)(bp)
    return judge(bp, target, getattr(owner, "ME", ""), getattr(owner, "FUNCTIONS", bp.functions))


def views(owner, target):
    """The widget Blueprints a view module makes, each judged when it is finished."""
    import unreal as u
    problems, open_ = [], {}

    def widget(path, tree, methods, fields):
        bp = open_["bp"] = Blueprint()
        open_["path"], open_["methods"] = path, [name for name in methods if not name.startswith("On")]
        bp.members.update(fields)

        def add(_, cls, key, parent=""):
            kind = next((name for name in VARIABLE_WIDGETS if cls is getattr(u, name)), None)
            if kind:
                bp.members.add(key)
            return MagicMock()
        u.EditorUtilityLibrary.add_source_widget = add
        tree(bp)
        return bp

    def finish(bp):
        me = f"{open_['path']}.{open_['path'].rsplit('/', 1)[1]}_C"
        VIEWS[me] = bp
        problems.extend(judge(bp, open_["path"], me + ":", open_["methods"]))
    owner.widget, owner.finish, owner.picture_material = widget, finish, lambda: None
    owner.bind = lambda g, key, y, act: (g.get(key), act(g))
    owner.build()
    return problems


def judge(bp, target, me, listed):
    problems = bp.problems
    problems += [f"{where}: no member {name}" for where, name in sorted(bp.uses) if name not in bp.members]
    problems += [f"{where}: local {name} has a member's name" for where, names in bp.locals.items() for name in sorted(names & bp.members)]
    for where, path, args, there in bp.calls:
        name = path.rsplit(":", 1)[-1]
        own = path == me + name
        view = VIEWS.get(path.rsplit(":", 1)[0])
        if view and not own and (name not in view.functions or args != view.functions[name]):
            problems.append(f"{where}: {path} is not what the view has")
        if own and name not in bp.functions:
            problems.append(f"{where}: calls {name}, which is not built")
        elif own and not there:
            problems.append(f"{where}: calls {name}, which is built later")
        elif own and args != bp.functions[name]:
            problems.append(f"{where}: {name} takes {sorted(bp.functions[name])}, not {sorted(args)}")
    problems += [f"{where}: {path} has no {name}" for where, path, name in sorted(bp.foreign) if path in VIEWS and name not in VIEWS[path].members]
    listed = set(listed)
    problems += [f"{name} is built but not in FUNCTIONS" for name in sorted(set(bp.functions) - listed)]
    problems += [f"{name} is in FUNCTIONS but not built" for name in sorted(listed - set(bp.functions))]
    print(f"{target}: {len(bp.functions)} functions, {len(bp.members)} members, {len(bp.calls)} calls")
    return problems


if __name__ == "__main__":
    found = [problem for target in sys.argv[1:] or DEFAULT for problem in check(target)]
    print("\n".join(found) or "OK: nothing here has been built in Unreal")
    sys.exit(bool(found))
