"""Run a builder's Blueprint logic without Unreal (#3467, #3486).

A builder module that makes its functions with player_parts' Graph (`g, p = pp.function(bp, ...)`, g.set, g.branch, g.op,
g.run, g.loop ...) can be built against the stand-ins here instead, and the functions then run in Python:

    import graph_sim as sim
    ride_crash = sim.load("ride_crash")            # with stand-ins for unreal and player_parts
    bp = sim.Blueprint("/Game/.../BP_LundenMirror")
    ride_crash.mirror(bp)
    me = sim.Obj(bp, CrashFrom=(0, 0, 0))          # the variables' values (REAL 0, BOOL False ... when not given)
    world = sim.World({"KismetSystemLibrary:SphereTraceSingle": lambda **pins: {...}})   # what the engine answers
    world.call(me, "CrashStep", Delta=0.02)

As in a Blueprint a pure node is computed again at every use, an executed node's outputs are kept until it runs again, a
Sequence runs its outputs in turn and a return ends the function from inside a loop. A read of a variable that no
`variables` call made, a maths node that is not in OPS and an engine function without an answer are errors. World.calls
keeps every executed engine call. It shows logic and order; pin names of engine functions and the compiled asset still
need Windows. Vectors are (x, y, z) tuples and rotators Turn (cm and degrees, Unreal's axes).
"""
import importlib
import math
import sys
import types
from pathlib import Path
from unittest import mock

PYTHON = Path(__file__).resolve().parent / "python"


# values ----------------------------------------------------------------------------------------------------------------------

def _about(axis, deg):
    x, y, z = axis
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    k = 1 - c
    # rows: where the X, Y and Z axes go (Rodrigues; FQuat uses the same components)
    return ((c + x * x * k, x * y * k + z * s, x * z * k - y * s), (x * y * k - z * s, c + y * y * k, y * z * k + x * s),
            (x * z * k + y * s, y * z * k - x * s, c + z * z * k))


class Turn:
    """An FRotator as its axes; `a * b` is ComposeRotators(A=a, B=b): a first, then b."""

    def __init__(self, axes):
        self.axes = axes

    @staticmethod
    def make(roll=0.0, pitch=0.0, yaw=0.0):
        return Turn(_about((1, 0, 0), -roll)) * Turn(_about((0, 1, 0), -pitch)) * Turn(_about((0, 0, 1), yaw))

    def __mul__(self, other):
        return Turn(tuple(other.apply(row) for row in self.axes))

    def inverse(self):
        return Turn(tuple(zip(*self.axes)))

    def apply(self, v):
        return tuple(sum(v[i] * self.axes[i][k] for i in range(3)) for k in range(3))

    @property
    def yaw(self): return math.degrees(math.atan2(self.axes[0][1], self.axes[0][0]))

    @property
    def pitch(self): return math.degrees(math.asin(max(-1.0, min(1.0, self.axes[0][2]))))

    @property
    def roll(self):
        flat = Turn.make(0, self.pitch, self.yaw)
        y, z = (sum(a * b for a, b in zip(self.axes[1], flat.axes[i])) for i in (1, 2))
        return -math.degrees(math.atan2(z, y))


class Place(dict):
    """An FTransform: {"Location", "Rotation", "Scale"}."""

    def __init__(self, location, rotation, scale=(1.0, 1.0, 1.0)):
        super().__init__(Location=location, Rotation=rotation, Scale=scale)


def _xyz(v): return tuple(float(n) for n in v.split(",")) if isinstance(v, str) else v  # (a vector pin's own text, "0,0,0.2")
def _vec(f): return lambda A, B: tuple(f(a, b) for a, b in zip(_xyz(A), _xyz(B)))
def _norm(a): return (a + 180.0) % 360.0 - 180.0
def _dist(a, b): return math.dist(a, b)
def _look(Start, Target):
    d = [b - a for a, b in zip(Start, Target)]
    return Turn.make(0, math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))), math.degrees(math.atan2(d[1], d[0])))


def _zx(Z, X):
    """MakeRotFromZX: the third axis along Z, the first as near X as it can be."""
    unit = lambda v: tuple(a / math.hypot(*v) for a in v)  # noqa: E731
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])  # noqa: E731
    z = unit(Z)
    y = unit(cross(z, X))
    return Turn((cross(y, z), y, z))
def _rlerp(A, B, Alpha, bShortestPath=False):
    way = lambda a, b: a + (_norm(b - a) if bShortestPath else b - a) * Alpha  # noqa: E731
    return Turn.make(way(A.roll, B.roll), way(A.pitch, B.pitch), way(A.yaw, B.yaw))


OPS = {
    "Add_DoubleDouble": lambda A, B: A + B, "Subtract_DoubleDouble": lambda A, B: A - B, "Multiply_DoubleDouble": lambda A, B: A * B,
    "Divide_DoubleDouble": lambda A, B: A / B if B else 0.0, "Greater_DoubleDouble": lambda A, B: A > B, "GreaterEqual_DoubleDouble": lambda A, B: A >= B,
    "Less_DoubleDouble": lambda A, B: A < B, "LessEqual_DoubleDouble": lambda A, B: A <= B, "FClamp": lambda Value, Min, Max: max(Min, min(Max, Value)),
    "FMin": min, "FMax": max, "Abs": abs, "Sin": math.sin, "Cos": math.cos, "Exp": math.exp, "DegreesToRadians": math.radians,
    "RadiansToDegrees": math.degrees, "NormalizeAxis": _norm, "Lerp": lambda A, B, Alpha: A + (B - A) * Alpha,
    "Percent_FloatFloat": lambda A, B: math.fmod(A, B) if B else 0.0, "DegAtan2": lambda Y, X: math.degrees(math.atan2(Y, X)), "VSizeXY": lambda A: math.hypot(A[0], A[1]),
    "Fraction": lambda A: A - math.trunc(A), "EqualEqual_DoubleDouble": lambda A, B: A == B, "RandomFloatInRange": lambda Min, Max: (Min + Max) / 2,
    "InverseTransformLocation": lambda T, Location: tuple(sum((b - a) * axis[i] for i, (a, b) in enumerate(zip(T["Location"], Location))) for axis in T["Rotation"].axes),
    "TransformLocation": lambda T, Location: tuple(a + b for a, b in zip(T["Location"], T["Rotation"].apply(tuple(v * k for v, k in zip(_xyz(Location), T["Scale"]))))),
    "TransformRotation": lambda T, Rotation: (Turn.make(*(_xyz(Rotation)[i] for i in (2, 0, 1))) if isinstance(Rotation, str) else Rotation) * T["Rotation"],
    "MakeRelativeTransform": lambda A, RelativeTo: Place(OPS["InverseTransformLocation"](RelativeTo, A["Location"]), A["Rotation"] * RelativeTo["Rotation"].inverse()),
    "BreakTransform": lambda InTransform: dict(InTransform), "RotateAngleAxis": lambda InVect, AngleDeg, Axis: Turn(_about(_xyz(Axis), AngleDeg)).apply(InVect),
    "FFloor": lambda A: math.floor(A), "NegateVector": lambda A: tuple(-a for a in A), "Divide_VectorFloat": lambda A, B: tuple(a / B for a in A),
    "Normal": lambda A, Tolerance=1e-4: tuple(a / math.hypot(*A) for a in A) if math.hypot(*A) ** 2 > Tolerance else (0.0, 0.0, 0.0),
    "FixedTurn": lambda InCurrent, InDesired, InDeltaRate: InCurrent + max(-InDeltaRate, min(InDeltaRate, _norm(InDesired - InCurrent))),
    "VSize": lambda A: math.hypot(*A), "DegCos": lambda A: math.cos(math.radians(A)), "DegSin": lambda A: math.sin(math.radians(A)), "Atan": lambda A: math.atan(A), "EqualEqual_NameName": lambda A, B: A == B,
    "SelectFloat": lambda A, B, bPickA: A if bPickA else B, "SelectInt": lambda A, B, bPickA: A if bPickA else B,
    "SelectString": lambda A, B, bPickA: A if bPickA else B, "SelectVector": lambda A, B, bPickA: A if bPickA else B,
    "SelectRotator": lambda A, B, bPickA: A if bPickA else B,
    "BooleanAND": lambda A, B: A and B, "BooleanOR": lambda A, B: A or B, "Not_PreBool": lambda A: not A, "NotEqual_BoolBool": lambda A, B: A != B,
    "Add_IntInt": lambda A, B: A + B, "Subtract_IntInt": lambda A, B: A - B, "Greater_IntInt": lambda A, B: A > B, "Less_IntInt": lambda A, B: A < B,
    "LessEqual_IntInt": lambda A, B: A <= B, "GreaterEqual_IntInt": lambda A, B: A >= B, "EqualEqual_BoolBool": lambda A, B: A == B, "EqualEqual_IntInt": lambda A, B: A == B, "Max": max, "Min": min,
    "NotEqual_IntInt": lambda A, B: A != B, "Percent_IntInt": lambda A, B: int(math.fmod(A, B)) if B else 0, "NotEqual_DoubleDouble": lambda A, B: A != B,
    "EqualEqual_ObjectObject": lambda A, B: A is B, "NotEqual_ObjectObject": lambda A, B: A is not B,
    "Greater_Int64Int64": lambda A, B: A > B,
    "MakeVector": lambda X=0.0, Y=0.0, Z=0.0: (X, Y, Z), "MakeRotator": lambda Roll=0.0, Pitch=0.0, Yaw=0.0: Turn.make(Roll, Pitch, Yaw),
    "MakeTransform": lambda Location=(0.0, 0.0, 0.0), Rotation=None, Scale=(1.0, 1.0, 1.0): Place(Location, Rotation or Turn.make(), Scale),
    "ComposeTransforms": lambda A, B: Place(tuple(b + t for b, t in zip(B["Location"], B["Rotation"].apply(tuple(a * s for a, s in zip(A["Location"], B["Scale"]))))),
                                            A["Rotation"] * B["Rotation"], tuple(a * b for a, b in zip(A["Scale"], B["Scale"]))),
    "InRange_FloatFloat": lambda Value, Min, Max, InclusiveMin=True, InclusiveMax=True: (Min <= Value if InclusiveMin else Min < Value) and (Value <= Max if InclusiveMax else Value < Max),
    "GreaterGreater_VectorRotator": lambda A, B: B.apply(A), "Conv_IntToDouble": lambda InInt: float(InInt),
    "Round": lambda A: math.floor(A + 0.5), "FFloor": lambda A: math.floor(A), "Divide_IntInt": lambda A, B: int(A / B) if B else 0, "Multiply_IntInt": lambda A, B: A * B, "Add_VectorVector": _vec(lambda a, b: a + b), "Subtract_VectorVector": _vec(lambda a, b: a - b),
    "Multiply_VectorVector": _vec(lambda a, b: a * b), "Multiply_VectorFloat": lambda A, B: tuple(a * B for a in _xyz(A)), "Dot_VectorVector": lambda A, B: sum(a * b for a, b in zip(A, B)),
    "Vector_Distance": lambda V1, V2: _dist(V1, V2), "GetForwardVector": lambda InRot: InRot.axes[0], "GetRightVector": lambda InRot: InRot.axes[1],
    "VLerp": lambda A, B, Alpha: tuple(a + (b - a) * Alpha for a, b in zip(A, B)), "RLerp": _rlerp, "FindLookAtRotation": _look, "Sqrt": lambda A: math.sqrt(max(0.0, A)),
    "MakeRotFromZX": _zx, "MakeRotFromX": lambda X: _look((0.0, 0.0, 0.0), X),
    "ComposeRotators": lambda A, B: A * B, "RotatorFromAxisAndAngle": lambda Axis, Angle: Turn(_about(Axis, Angle)),
    "BreakVector": lambda InVec: {"X": InVec[0], "Y": InVec[1], "Z": InVec[2]},
    "BreakRotator": lambda InRot: {"Roll": InRot.roll, "Pitch": InRot.pitch, "Yaw": InRot.yaw},
}
# the engine's own answers that need no world
ENGINE = {
    "KismetStringLibrary:Conv_NameToString": lambda InName: InName, "KismetStringLibrary:Conv_StringToName": lambda InString: InString,
    "KismetStringLibrary:Concat_StrStr": lambda A, B: A + B, "KismetStringLibrary:Conv_DoubleToString": lambda InDouble: repr(float(InDouble)),
    "KismetStringLibrary:Conv_IntToString": lambda InInt: str(InInt), "KismetStringLibrary:Conv_StringToInt": lambda InString: int(InString),
    "KismetStringLibrary:EqualEqual_StrStr": lambda A, B: A == B, "KismetStringLibrary:Contains": lambda SearchIn, Substring, **_: Substring in SearchIn,
    "KismetArrayLibrary:Array_Length": lambda TargetArray: len(TargetArray), "KismetSystemLibrary:IsValid": lambda Object: Object is not None,
    "KismetArrayLibrary:Array_Clear": lambda TargetArray: TargetArray.clear(), "KismetArrayLibrary:Array_Add": lambda TargetArray, NewItem: TargetArray.append(NewItem),
    "KismetArrayLibrary:Array_Find": lambda TargetArray, ItemToFind: TargetArray.index(ItemToFind) if ItemToFind in TargetArray else -1,
    "KismetArrayLibrary:Array_AddUnique": lambda TargetArray, NewItem: TargetArray.append(NewItem) if NewItem not in TargetArray else None,
    "KismetArrayLibrary:Array_Contains": lambda TargetArray, ItemToFind: ItemToFind in TargetArray,
    "KismetArrayLibrary:Array_RemoveItem": lambda TargetArray, Item: TargetArray.remove(Item) if Item in TargetArray else None,
    "KismetArrayLibrary:Array_Set": lambda TargetArray, Index, Item, bSizeToFit=False: TargetArray.__setitem__(Index, Item) if Index < len(TargetArray) else None,
    "KismetStringLibrary:Conv_StringToDouble": lambda InString: float(InString), "KismetStringLibrary:IsEmpty": lambda InString: not InString,
    "KismetStringLibrary:NotEqual_StrStr": lambda A, B: A != B, "KismetStringLibrary:Left": lambda SourceString, Count: SourceString[:Count],
    "KismetStringLibrary:RightChop": lambda SourceString, Count: SourceString[Count:], "KismetStringLibrary:ToUpper": lambda SourceString: SourceString.upper(),
    "KismetSystemLibrary:MakeLiteralDouble": lambda Value: Value,
    "KismetStringLibrary:StartsWith": lambda SourceString, InPrefix, **_: SourceString.startswith(InPrefix), "KismetStringLibrary:IsNumeric": lambda SourceString: SourceString.lstrip("-").isdigit(),
    "KismetStringLibrary:Conv_Int64ToString": lambda InInt: str(InInt), "KismetStringLibrary:JoinStringArray": lambda SourceArray, Separator: Separator.join(SourceArray),
    "KismetStringLibrary:ParseIntoArray": lambda SourceString, Delimiter, CullEmptyStrings: [w for w in SourceString.split(Delimiter) if w or not CullEmptyStrings] if SourceString else [],
    "BlueprintMapLibrary:Map_Add": lambda TargetMap, Key, Value: TargetMap.__setitem__(Key, Value),
    "BlueprintMapLibrary:Map_Find": lambda TargetMap, Key: {"Value": TargetMap.get(Key, ""), "ReturnValue": Key in TargetMap},
    "KismetArrayLibrary:Array_Append": lambda TargetArray, SourceArray: TargetArray.extend(SourceArray),
    "KismetArrayLibrary:Array_Get": lambda TargetArray, Index: TargetArray[Index] if 0 <= Index < len(TargetArray) else None,
}


# graphs ----------------------------------------------------------------------------------------------------------------------

class Pin:
    def __init__(self, node, name):
        self.node, self.name = node, name


class Node:
    def __init__(self, kind, name="", args=None, target=None, pure=False, owner=None):
        self.kind, self.name, self.args, self.target, self.pure, self.owner = kind, name, args or {}, target, pure, owner
        self.next, self.made = {}, {}

    def __repr__(self): return f"{self.kind} {self.name}"


class Blueprint:
    def __init__(self, path):
        self.path, self.functions, self.kinds, self.locals, self.starts = path, {}, {}, {}, {}

    def generated_class(self): return types.SimpleNamespace(get_path_name=lambda: class_path(self.path), path=self.path)
    def get_name(self): return self.path.rsplit("/", 1)[1]


class Obj:
    """An instance of a Blueprint (or, with a name, of an engine class) with its variables."""

    def __init__(self, bp, **values):
        self.bp, self.values = bp if isinstance(bp, Blueprint) else None, dict(values)
        self.name = bp.get_name() if self.bp else bp

    def __getitem__(self, name):
        if name not in self.values and self.bp:
            self.values[name] = default(self.bp.kinds.get(name))  # (kept: an array is changed in place)
        return self.values.get(name)

    def __setitem__(self, name, value): self.values[name] = value
    def __repr__(self): return self.name


def default(kind):
    if isinstance(kind, tuple):
        return None if kind[0] == "object" else []
    return {"real": 0.0, "int": 0, "bool": False, "string": "", "vector": (0.0, 0.0, 0.0), "rotator": Turn.make(), "name": "None"}.get(kind)


def class_path(path): return f"{path}.{path.rsplit('/', 1)[1]}_C"


class Graph:
    """player_parts.Graph's calls, recorded."""

    def __init__(self, bp, exec_pin):
        self.bp, self.exec, self.x, self.y = bp, exec_pin, 0, 0
        self.g = types.SimpleNamespace(list_available_nodes=lambda _: ["SpawnActorFromClass"], add_branch_node=lambda: Node("branch"), add_local_variable=self._local,
                                       add_set_local_variable_node=lambda name: Node("local", name),
                                       add_set_member_variable_node=lambda name: Node("set", name, {name: None}),  # (its value pin left empty)
                                       add_get_local_variable_node=self._local_value)

    def _local(self, name, kind=None, text=None, *_):
        self.bp.locals[name] = kind
        if text or text == "" and kind == "string":  # (the default value a local variable was given, as text)
            self.bp.starts[name] = {"int": int, "real": float}.get(kind, str)(text) if kind in ("int", "real", "string") else default(kind)
        else:
            self.bp.starts.pop(name, None)
        return True

    def _local_value(self, name):
        node = Node("local value", name, pure=True, owner=self.bp.locals.get(name))
        if name in self.bp.starts:
            node.start = self.bp.starts[name]
        return node

    def step(self, node, exec_in="execute", exec_out="then"):
        if self.exec is not None:
            link(self.exec, Pin(node, exec_in))
        self.exec = Pin(node, exec_out) if exec_out else None
        return node

    def at(self, node, *_): return node
    def fork(self, pin, y): return Graph(self.bp, pin)

    def get(self, name, owner=None, target=None):
        if owner is None and name not in self.bp.kinds and name not in EDITOR_VARIABLES:
            raise KeyError(f"{self.bp.path} has no variable {name}")
        return Pin(Node("get", name, target=target, pure=True, owner=owner), name)

    def set(self, name, source, owner=None, target=None):
        if owner is None and name not in self.bp.kinds:
            raise KeyError(f"{self.bp.path} has no variable {name}")
        return self.step(Node("set", name, {name: source}, target, owner=owner))

    def call(self, path):
        """The node alone; the caller links its pins."""
        keep, self.exec = self.exec, None
        node = self.node_of(path)
        self.exec = keep
        return node

    def node_of(self, path, target=None, **args):
        if path.startswith("KismetMathLibrary:"):
            return Node("op", path.split(":")[1], args, pure=True)
        pure = path in ENGINE and not path.endswith(("_Add", "_Clear", "_Append", "_RemoveItem", "_Set")) or path.split(":")[-1].startswith(("Get", "Is", "K2_Get")) and "/Game/" not in path
        node = Node("call", path, args, target, pure)
        return node if pure else self.step(node)

    def run(self, path, target=None, **args):
        node = Node("call", path, args, target)
        return self.step(node)

    def pure(self, path, target=None, result="ReturnValue", **args): return Pin(self.node_of(path, target, **args), result)
    def op(self, name, **args): return self.pure("KismetMathLibrary:" + name, **args)
    def item(self, array, index): return Pin(Node("call", "KismetArrayLibrary:Array_Get", {"TargetArray": array, "Index": index}, pure=True), "Item")
    def cast(self, source, names, native, cls=None): return Pin(self.step(Node("cast", args={"Object": source})), "As")

    def named(self, *names):
        return Node("sequence") if names[0] == "Utilities|FlowControl|Sequence" else Node("call", names[0])  # (World answers it by its name)

    def branch(self, condition): return Pin(self.step(Node("branch", args={"Condition": condition})), "else")

    def loop(self, array):
        node = self.step(Node("each", args={"Array": array}), exec_out="LoopBody")
        return Pin(node, "Array Element"), Pin(node, "Array Index"), Pin(node, "Completed")

    def count(self, first, last):
        node = self.step(Node("count", args={"FirstIndex": first, "LastIndex": last}), exec_out="LoopBody")
        return Pin(node, "Index"), Pin(node, "Completed")

    def ret(self, **values): return self.step(Node("return", args=values), exec_out=None)


EDITOR_VARIABLES = {"CapsuleComponent", "CharacterMovement"}


def link(a, b):
    if isinstance(b, Pin) and b.name in ("execute", "Exec"):
        a.node.next[a.name] = b.node
    else:
        b.node.args[b.name] = a


def function(bp, name, inputs=(), outputs=(), pure=False):
    entry = Node("entry", name)
    bp.functions[name] = types.SimpleNamespace(entry=entry, inputs=dict(inputs), outputs=dict(outputs))
    return Graph(bp, Pin(entry, "then")), {n: Pin(entry, n) for n, _ in inputs}


def parts():
    """The stand-in player_parts module."""
    m = types.ModuleType("player_parts")
    m.__file__ = str(PYTHON / "player_parts.py")  # (some builders hash it)
    m.REAL, m.INT, m.BOOL, m.STRING, m.VEC, m.ROT, m.NAME = "real", "int", "bool", "string", "vector", "rotator", "name"
    m.HAND = "/Game/Lunden/Player/BPC_LundenHand"
    m.array = lambda kind: ("array", kind)
    m.ASSETS = mock.MagicMock()
    m.BP = mock.MagicMock()
    m.GRAPH = mock.MagicMock()
    m.BP.get_object_reference_type = lambda cls: ("object", cls)
    m.BP.get_basic_type_by_name = lambda name: "int" if name.startswith("int") else name
    m.BP.find_graph = lambda bp, name: bp.functions.get(name)
    m.variables = lambda bp, wanted: bp.kinds.update(wanted)
    m.events = lambda bp: function(bp, "EventGraph")[0]
    m.event = lambda g, bp, action, name, y=0: None
    m.Graph, m.function, m.link, m.class_path = Graph, function, link, class_path
    m.out, m.inp = Pin, Pin
    m.feed = lambda node, name, source: node.args.__setitem__(name, source)
    m.compiled = lambda bp: None
    m.cast_component = lambda g, source, path: g.cast(source, (), None)
    m.component_of = lambda g, path: g.cast(g.pure("Actor:GetComponentByClass", ComponentClass=class_path(path)), (), None)
    m.owner_character = lambda g: g.cast(g.pure("ActorComponent:GetOwner"), (), None)
    return m


def load(name):
    """Import a builder module from tools/unreal-engine/python with the stand-ins."""
    for stale in [n for n, m in sys.modules.items() if str(getattr(m, "__file__", None) or "").startswith(str(PYTHON))]:
        del sys.modules[stale]
    sys.modules["unreal"], sys.modules["player_parts"] = mock.MagicMock(name="unreal"), parts()
    sys.modules["player_parts"].u = sys.modules["unreal"]
    if str(PYTHON) not in sys.path:
        sys.path.insert(0, str(PYTHON))
    return importlib.import_module(name)


# running ---------------------------------------------------------------------------------------------------------------------

class _Return(Exception):
    pass


class World:
    """`answers`: "Class:Function" -> f(**pins) (or f(target, **pins) when it takes a first positional), giving a value for
    ReturnValue or a dict of outputs. A function of another Blueprint is found on the target Obj, else among the answers."""

    def __init__(self, answers=None):
        self.answers, self.calls = {**ENGINE, **(answers or {})}, []

    def call(self, me, name, **inputs):
        f = me.bp.functions[name]
        if set(inputs) != set(f.inputs):
            raise TypeError(f"{me}.{name} takes {sorted(f.inputs)}, not {sorted(inputs)}")
        frame = types.SimpleNamespace(me=me, made={}, locals={}, result={n: default(k) for n, k in f.outputs.items()})
        frame.made[f.entry] = inputs
        try:
            self._chain(f.entry.next.get("then"), frame)
        except _Return:
            pass
        return frame.result

    def value(self, source, frame):
        if not isinstance(source, Pin):
            return source
        node = source.node
        if not node.pure:
            if node not in frame.made:
                raise RuntimeError(f"{frame.me}: {node}.{source.name} is read before it has run")
            made = frame.made[node]
        else:
            made = self._outputs(node, frame)
        if source.name in made:
            return made[source.name]
        if len(made) == 1 and (node.pure or node.kind == "cast"):
            return next(iter(made.values()))
        raise KeyError(f"{node} has no output {source.name}: {sorted(made)}")

    def _args(self, node, frame): return {n: self.value(v, frame) for n, v in node.args.items()}

    def _outputs(self, node, frame):
        if node.kind == "get":
            who = frame.me if node.target is None else self.value(node.target, frame)
            if who is None:
                raise RuntimeError(f"{frame.me}: {node} on nothing")
            return {node.name: who[node.name]}
        if node.kind == "local value":
            if isinstance(node.owner, tuple) and node.owner[0] == "array":
                frame.locals.setdefault(node.name, [])  # (a list starts empty; anything else is set before it is read)
            if node.name not in frame.locals and hasattr(node, "start"):
                return {node.name: node.start}
            return {node.name: frame.locals[node.name]}
        args = self._args(node, frame)
        if node.kind == "op":
            f = self.answers.get(node.name) or OPS.get(node.name)  # (the world's own first: a clock, a die)
            if not f:
                raise KeyError(f"graph_sim.OPS lacks {node.name}")
            made = f(*args.values()) if f in (min, max, abs, math.sin, math.cos, math.exp, math.radians, math.degrees, _norm) else f(**args)
        else:
            made = self._engine(node, args, frame)
        return made if isinstance(made, dict) and not isinstance(made, Place) else {"ReturnValue": made}

    def _engine(self, node, args, frame):
        target = frame.me if node.target is None else self.value(node.target, frame)
        name = node.name.split(":")[-1]
        if target is None:
            raise RuntimeError(f"{frame.me}: {node} on nothing")
        if "/Game/" in node.name and isinstance(target, Obj) and target.bp and name in target.bp.functions:
            return self.call(target, name, **args)
        known = node.name.removeprefix("/Script/Engine.")
        if known not in self.answers and name not in self.answers:
            raise KeyError(f"no answer for {node.name}")
        f = self.answers.get(known) or self.answers[name]
        if not node.pure:
            self.calls.append((name, target, args))
        code = getattr(f, "__code__", None)
        return f(target, **args) if code and code.co_posonlyargcount else f(**args)

    def _chain(self, node, frame):
        while node is not None:
            node = self._run(node, frame)

    def _run(self, node, frame):
        args = self._args(node, frame) if node.kind != "count" else node.args
        if node.kind == "set":
            who = frame.me if node.target is None else self.value(node.target, frame)
            if who is None:
                raise RuntimeError(f"{frame.me}: {node} on nothing")
            value = args[node.name]
            who[node.name] = list(value) if isinstance(value, list) else value
        elif node.kind == "local":  # an array set to another is a copy
            value = args[node.name]
            frame.locals[node.name] = list(value) if isinstance(value, list) else value
        elif node.kind == "call":
            made = self._engine(node, args, frame)
            frame.made[node] = made if isinstance(made, dict) else {"ReturnValue": made}
        elif node.kind == "cast":
            if args["Object"] is None:
                return None
            frame.made[node] = {"As": args["Object"]}
        elif node.kind == "branch":
            return node.next.get("then" if args["Condition"] else "else")
        elif node.kind == "sequence":
            for i in range(8):
                self._chain(node.next.get(f"then_{i}"), frame)
            return None
        elif node.kind in ("each", "count"):
            if node.kind == "each":
                rows = [{"Array Element": x, "Array Index": i} for i, x in enumerate(args["Array"])]
            else:
                rows = [{"Index": i} for i in range(self.value(args["FirstIndex"], frame), self.value(args["LastIndex"], frame) + 1)]
            for row in rows:
                frame.made[node] = row
                self._chain(node.next.get("LoopBody"), frame)
            return node.next.get("Completed")
        elif node.kind == "return":
            frame.result.update(args)
            raise _Return
        return node.next.get("then")
