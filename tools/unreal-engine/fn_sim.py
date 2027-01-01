"""Run a builder's `Fn` graphs without Unreal (#3467, #3479): build_avatar_looks.py and the modules that take its Fn.

graph_sim stands in for player_parts' Graph. Fn talks to the graph editor itself (nodes, pins, links), so this is a small
graph editor instead: the builder's own code makes the nodes, and the finished functions then run in Python.

    import fn_sim as sim
    looks = sim.load("build_avatar_looks")
    bp = sim.Blueprint(looks.COMPONENT)
    looks.variables(bp, looks.VARS); looks.look_field(bp, 9)
    me = sim.Obj(bp, **looks.data_defaults(data))
    me.call("LookField", Name="height")["Value"]

As in a Blueprint a pure node is computed once for each executed node that needs it, an executed node keeps its outputs
until it runs again, maps and arrays are changed in place by their library functions and copied by a Set node. Errors: an
unknown variable or parameter, a function that is not in graph_sim's OPS/ENGINE or EXTRA below, a misnamed pin of those,
an input with two sources and an exec output linked twice (Unreal silently drops the first link).
"""
import importlib
import re
import sys
from pathlib import Path
from unittest import mock

import graph_sim

PYTHON, REPO = graph_sim.PYTHON, Path(__file__).resolve().parents[2]
EXEC = ("execute", "Exec")


def _int(text):
    """FCString::Atoi: the leading number, else 0."""
    found = re.match(r"\s*[+-]?\d+", text)
    return int(found[0]) if found else 0


EXTRA = {
    "KismetMathLibrary:Clamp": lambda Value, Min, Max: max(Min, min(Max, Value)), "KismetMathLibrary:Min": min, "KismetMathLibrary:Max": lambda A, B: max(A, B),
    "KismetMathLibrary:Min": lambda A, B: min(A, B), "KismetMathLibrary:MultiplyMultiply_FloatFloat": lambda Base, Exp: Base ** Exp,
    "KismetMathLibrary:Conv_IntToDouble": lambda InInt: float(InInt),
    "KismetStringLibrary:Len": lambda S: len(S), "KismetStringLibrary:Conv_StringToInt": lambda InString: _int(InString),
    "KismetStringLibrary:GetSubstring": lambda SourceString, StartIndex, Length: SourceString[max(0, StartIndex):max(0, StartIndex) + Length] if StartIndex >= 0 else "",
    "KismetStringLibrary:Replace": lambda SourceString, From, To, SearchCase="IgnoreCase": SourceString.replace(From, To) if SearchCase == "CaseSensitive" else re.sub(re.escape(From), lambda _: To, SourceString, flags=re.I),
    "KismetStringLibrary:Contains": lambda SearchIn, Substring, bUseCase=False, bSearchFromEnd=False: (Substring in SearchIn) if bUseCase else Substring.lower() in SearchIn.lower(),
    "KismetStringLibrary:ParseIntoArray": lambda SourceString, Delimiter, CullEmptyStrings=True: [w for w in SourceString.split(Delimiter) if w or not CullEmptyStrings],
    "KismetStringLibrary:IsNumeric": lambda SourceString: bool(re.fullmatch(r"[+-]?\d*\.?\d+\.?|[+-]?\d+\.", SourceString)),
    "KismetArrayLibrary:Array_Find": lambda TargetArray, ItemToFind: TargetArray.index(ItemToFind) if ItemToFind in TargetArray else -1,
    "BlueprintMapLibrary:Map_Clear": lambda TargetMap: TargetMap.clear(),
    "BlueprintMapLibrary:Map_Remove": lambda TargetMap, Key: TargetMap.pop(Key, None) is not None,
    "BlueprintMapLibrary:Map_Find": lambda TargetMap, Key: {"Value": TargetMap.get(Key, 0), "ReturnValue": Key in TargetMap},
    "BlueprintMapLibrary:Map_Length": lambda TargetMap: len(TargetMap),
}
TEXT = {"SourceString", "From", "To", "Substring", "SearchIn", "InString", "S", "Key", "ItemToFind", "Delimiter", "SearchCase"}


class Kind(str):
    """A pin type: "int", "string", "array" … with the name Unreal exports."""
    def export_text(self): return str(self)


def default(kind):
    return [] if kind == "array" else {} if kind == "map" else {"int": 0, "real": 0.0, "bool": False, "string": ""}.get(kind)


def literal(text, kind=None):
    """What a pin's text means."""
    if kind == "string":
        return text
    if text in ("true", "false"):
        return text == "true"
    for read in (int, float):
        try:
            return read(text)
        except ValueError:
            pass
    return text


class Node:
    def __init__(self, graph, kind, name=""):
        self.graph, self.kind, self.name, self.inputs, self.next, self.runs = graph, kind, name, {}, {}, False
        graph.nodes.append(self)

    def get_name(self): return f"{self.graph.name}.{self.kind} {self.name}"
    __repr__ = get_name


class Pin:
    def __init__(self, node, name, output): self.node, self.name, self.output = node, name, output
    def is_valid(self): return True
    def get_pin_name(self): return self.name

    def set_pin_value(self, text):
        if self.name in self.node.inputs:
            raise RuntimeError(f"{self.node}.{self.name} already has a source")
        self.node.inputs[self.name] = text
        return True

    def try_create_connection(self, other):
        if not self.output or other.output:
            raise RuntimeError(f"{self.node}.{self.name} → {other.node}.{other.name}: not an output to an input")
        if other.name in EXEC:
            if self.name in self.node.next:
                raise RuntimeError(f"{self.node}.{self.name} already runs {self.node.next[self.name]}")
            self.node.next[self.name], other.node.runs = other.node, True
            return True
        had = other.node.inputs.get(other.name)
        # (a shared return node takes the same variable again on each path)
        if had is not None and not (isinstance(had, Pin) and had.node.kind == self.node.kind in ("get", "lget") and had.node.name == self.node.name):
            raise RuntimeError(f"{other.node}.{other.name} already has a source")
        other.node.inputs[other.name] = self
        return True


class Graph:
    """u.BlueprintGraphEditor's function graph."""

    def __init__(self, bp, name):
        self.bp, self.name, self.nodes, self.ins, self.outs, self.locals, self.pure = bp, name, [], {}, {}, {}, False
        self.entry, self.result = Node(self, "entry"), None
        bp.functions[name] = self

    def add_graph_input_parameter(self, name, kind): self.ins[name] = kind; return Pin(self.entry, name, True)

    def add_graph_output_parameter(self, name, kind):
        self.outs[name] = kind
        self.result = self.result or Node(self, "return")
        return self.result

    def set_is_pure_function(self, pure): self.pure = pure
    def find_graph_entry_pin(self): return Pin(self.entry, "then", True)
    def add_local_variable(self, name, kind, value=""): self.locals[name] = (kind, value); return True
    def add_call_function_node(self, path): return Node(self, "call", path.removeprefix("/Script/Engine."))
    def add_branch_node(self): return Node(self, "branch")
    def add_macro_node(self, path): return Node(self, "macro", path.rsplit(":", 1)[1])
    def add_return_node(self): return Node(self, "return")

    def _variable(self, kind, name, known):
        if name not in known:
            raise RuntimeError(f"{self.name}: no variable {name}")
        return Node(self, kind, name)

    def add_get_member_variable_node(self, name, _): return self._variable("get", name, self.bp.variables)
    def add_set_member_variable_node(self, name, _): return self._variable("set", name, self.bp.variables)
    def add_get_local_variable_node(self, name): return self._variable("lget", name, self.locals)
    def add_set_local_variable_node(self, name): return self._variable("lset", name, self.locals)


class Blueprint:
    def __init__(self, path): self.path, self.variables, self.functions = path, {}, {}
    def get_name(self): return self.path.rsplit("/", 1)[1]


class _Library:
    """u.BlueprintEditorLibrary."""
    get_basic_type_by_name = staticmethod(Kind)
    get_array_type = staticmethod(lambda kind: Kind("array"))
    get_map_type = staticmethod(lambda a, b: Kind("map"))
    get_struct_type = staticmethod(lambda s: Kind("struct"))
    get_object_reference_type = staticmethod(lambda c: Kind("object"))
    get_class_reference_type = staticmethod(lambda c: Kind("class"))
    set_node_pos = staticmethod(lambda *_: None)
    compile_blueprint = staticmethod(lambda *_: None)
    find_output_pin = staticmethod(lambda node, name: Pin(node, name, True))
    find_input_pin = staticmethod(lambda node, name: Pin(node, name, False))
    find_execute_pin = staticmethod(lambda node: Pin(node, "execute", False))
    find_then_pin = staticmethod(lambda node: Pin(node, "then", True))
    list_input_pins = staticmethod(lambda node: [Pin(node, "Exec", False)])
    list_member_variable_names = staticmethod(lambda bp: list(bp.variables))
    get_member_variable_type = staticmethod(lambda bp, name: bp.variables[name])
    add_member_variable = staticmethod(lambda bp, name, kind: not bp.variables.update({name: kind}))


def load(name):
    """A builder module imported against these stand-ins (the other modules it imports get a mock `unreal`)."""
    u = mock.MagicMock()
    u.BlueprintEditorLibrary = _Library
    u.BlueprintGraphEditor.create_and_edit_function_graph = Graph
    u.Paths.convert_relative_path_to_full.return_value = str(REPO / "unreal/Lunden")
    before = set(sys.modules)
    with mock.patch.dict(sys.modules, {"unreal": u}), mock.patch.object(sys, "path", [str(PYTHON), *sys.path]):
        try:
            return importlib.import_module(name)
        finally:
            for other in set(sys.modules) - before - {name}:
                if str(PYTHON) in str(getattr(sys.modules[other], "__file__", "")):
                    del sys.modules[other]


class _Return(Exception):
    pass


class Obj:
    """An object of the Blueprint: its variables' values, and its functions."""

    def __init__(self, bp, **values):
        unknown = set(values) - set(bp.variables)
        if unknown:
            raise KeyError(f"no variables {sorted(unknown)}")
        self.bp, self.values = bp, {**{n: default(k) for n, k in bp.variables.items()}, **values}

    def __getitem__(self, name): return self.values[name]

    def call(self, name, **args):
        graph = self.bp.functions[name]
        if set(args) - set(graph.ins):
            raise KeyError(f"{name} has no inputs {sorted(set(args) - set(graph.ins))}")
        frame = {"in": {n: args.get(n, default(k)) for n, k in graph.ins.items()}, "out": {n: default(k) for n, k in graph.outs.items()}, "kept": {},
                 "local": {n: (literal(v, k) if v else default(k)) for n, (k, v) in graph.locals.items()}}
        try:
            self._chain(graph.entry.next.get("then"), graph, frame)
        except _Return:
            pass
        return frame["out"]

    def _value(self, source, kind, frame, seen):
        return self._outputs(source.node, frame, seen)[source.name] if isinstance(source, Pin) else literal(source, kind)

    def _args(self, node, frame, seen, kinds=None):
        string = lambda n: "string" if n in TEXT or node.name.endswith(("SelectString", "_StrStr")) and n in "AB" else None  # noqa: E731
        return {n: self._value(v, (kinds or {}).get(n) or string(n), frame, seen) for n, v in node.inputs.items()}

    def _outputs(self, node, frame, seen):
        if node.kind == "entry":
            return frame["in"]
        if node.runs:
            if node not in frame["kept"]:
                raise RuntimeError(f"{node} is read before it has run")
            return frame["kept"][node]
        if node.kind in ("get", "lget"):
            return {node.name: (self.values if node.kind == "get" else frame["local"])[node.name]}
        if node not in seen:
            seen[node] = self._do(node, frame, seen)
        return seen[node]

    def _do(self, node, frame, seen):
        owner, _, name = node.name.rpartition(":")
        if owner.startswith(self.bp.path + "."):
            return self.call(name, **self._args(node, frame, seen, self.bp.functions[name].ins))
        args = self._args(node, frame, seen)
        do = EXTRA.get(node.name) or graph_sim.ENGINE.get(node.name) or (graph_sim.OPS.get(name) if owner == "KismetMathLibrary" else None)
        if not do:
            raise RuntimeError(f"{node}: no answer for {node.name}")
        if name == "Array_Get":
            array = args["TargetArray"]
            return {"Item": array[args["Index"]] if 0 <= args["Index"] < len(array) else type(array[0])() if array else 0}
        made = do(**args)
        return made if isinstance(made, dict) else {"ReturnValue": made}

    def _chain(self, node, graph, frame):
        while node:
            seen, go = {}, "then"
            if node.kind == "branch":
                go = "then" if self._args(node, frame, seen)["Condition"] else "else"
            elif node.kind == "return":
                frame["out"].update(self._args(node, frame, seen, graph.outs))
                raise _Return
            elif node.kind in ("set", "lset"):
                store, kind = (self.values, self.bp.variables[node.name]) if node.kind == "set" else (frame["local"], graph.locals[node.name][0])
                value = self._args(node, frame, seen, {node.name: kind})[node.name]
                store[node.name] = frame["kept"][node] = value.copy() if isinstance(value, (dict, list)) else value
                frame["kept"][node] = {node.name: store[node.name]}
            elif node.kind == "macro":
                args = self._args(node, frame, seen)
                items = enumerate(args["Array"]) if node.name == "ForEachLoop" else ((i, i) for i in range(args["FirstIndex"], args["LastIndex"] + 1))
                for i, item in list(items):
                    frame["kept"][node] = {"Array Element": item, "Array Index": i, "Index": i}
                    self._chain(node.next.get("LoopBody"), graph, frame)
                go = "Completed"
            else:
                frame["kept"][node] = self._do(node, frame, seen)
            node = node.next.get(go)
