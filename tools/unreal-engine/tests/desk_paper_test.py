"""#3503: the drawing paper goes where its desk goes, python/drawing_hand.py run without Unreal (graph_sim.py).

    python3 tools/unreal-engine/tests/desk_paper_test.py
"""
import math
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402


def back(t, v, point=True):
    v = tuple(a - b for a, b in zip(v, t["Location"])) if point else v
    return tuple(sum(a * b for a, b in zip(v, axis)) for axis in t["Rotation"].axes)


sim.OPS.update({
    "TransformLocation": lambda T, Location: tuple(a + b for a, b in zip(T["Location"], T["Rotation"].apply(Location))),
    "InverseTransformLocation": lambda T, Location: back(T, Location),
    "InverseTransformDirection": lambda T, Direction: back(T, Direction, False),
    "BreakTransform": lambda InTransform: dict(InTransform), "MakeVector2D": lambda X, Y: (X, Y), "VSize": lambda A: math.hypot(*A),
    "Multiply_VectorFloat": lambda A, B: tuple(a * B for a in A),
    "InRange_FloatFloat": lambda Value, Min, Max, InclusiveMin, InclusiveMax: Min <= Value <= Max,
})
plain = sim.Graph.__init__


def graph(self, *args):  # the editor's own node calls in drawing_hand.py
    plain(self, *args)
    self.g.create_node_from_name = lambda name, *_: sim.Node("cast" if "Casting" in name else "call", name)
    self.g.add_set_member_variable_node = lambda name, *_: sim.Node("set", name, {name: None})
    self.g.retarget_node_class = lambda *_: True
    self.g.list_available_nodes = lambda _: ["Game|Spawn Actor from Class"]


sim.Graph.__init__ = graph
hand = sim.load("drawing_hand")
hand.literal = lambda colour: "colour"
hand.pp.cast_out = lambda node: sim.Pin(node, "As")
bp = sim.Blueprint("/Game/Lunden/Drawings/BPC_LundenDrawings")
hand.pp.variables(bp, hand.variables("drawing", None))
hand.pp.variables(bp, {"Drawings": ("map",), "BridgePath": "string", "LastSnapshot": "string", "Seen": ("array", "string"), "Sequence": "int", "PendingResponse": "string", "RequestTableId": "name", "ResponseTableId": "name"})
VIEW, PANEL = hand.pp.class_path(bp.path) + ":", "/Game/Lunden/Drawings/WBP_Panel"
hand.build(bp, VIEW, "/Game/Lunden/Drawings/BP_LundenDrawing", {"fridge": "a", "freezer": "b"}, PANEL)


def near(a, b, off=1e-3):
    assert all(abs(x - y) <= off for x, y in zip(a, b)), (a, b)


def at(place, v): return sim.OPS["TransformLocation"](place, v)


def scene(place):
    """The viewer with the sheet at `place` (None: no sheet) and the mouse's ray straight down over the sheet's point `over`."""
    state = {"over": (0, 0, 0), "view": None}
    sheet = None if place is None else sim.Obj("sheet")
    where = place or sim.Place(hand.DESK, sim.Turn.make())
    me = sim.Obj(bp, DeskSheet=sheet, DrawCamera=sim.Obj("camera", CameraComponent=sim.Obj("lens")), Ahead=(0.0, 0.0, -1.0), HitDistance=100.0)
    me["Eye"] = tuple(a + b for a, b in zip(where["Location"], (0, 0, 100)))
    above = lambda: tuple(a + b for a, b in zip(at(where, state["over"]), (0, 0, 30)))  # noqa: E731
    world = sim.World({"GetTransform": lambda: where, "GetPlayerController": lambda PlayerIndex: sim.Obj("controller"),
                       "GetMousePosition": lambda: {"ReturnValue": True, "LocationX": 0, "LocationY": 0},
                       "DeprojectScreenPositionToWorld": lambda **_: {"ReturnValue": True, "WorldLocation": above(), "WorldDirection": (0.0, 0.0, -1.0)}})
    return me, world, state


PLACES = [None, sim.Place(hand.DESK, sim.Turn.make()), sim.Place((230.0, 120.0, 401.2), sim.Turn.make(yaw=90.0)), sim.Place((150.0, 300.0, 403.2), sim.Turn.make(yaw=-143.0))]
for place in PLACES:
    me, world, state = scene(place)
    assert world.call(me, "AimedDesk")["Aims"]
    w, h = hand.SHEET
    for over, pixel in (((0, 0, 0), (420, 297)), ((-w / 2 + 1, -h / 2 + 1, 0), (20, 20)), ((w / 4, h / 4, 0), (630, 445.5))):
        state["over"] = over
        hit = world.call(me, "PixelAt")
        assert hit["Hit"]
        near(hit["P"], pixel)
    state["over"] = (w, 0, 0)
    assert not world.call(me, "PixelAt")["Hit"]
me, world, _ = scene(PLACES[2])
me["Eye"] = (hand.DESK[0], hand.DESK[1], hand.DESK[2] + 100)
assert not world.call(me, "AimedDesk")["Aims"], "nothing to draw on where the desk stood"

# the drawing view: 30 cm over the sheet, with the sheet's top up in the picture
for place in PLACES[1:]:
    me, world, _ = scene(place)
    views = []
    world.answers["K2_SetActorLocationAndRotation"] = lambda NewLocation, NewRotation, **_: views.append((NewLocation, NewRotation))
    for name in ("Prepare", "GetPlayerCameraManager", "GetFOVAngle"):
        world.answers[name] = lambda **_: sim.Obj("manager")
    bp.functions["Prepare"] = type(bp.functions["Prepare"])(entry=sim.Node("entry", "Prepare"), inputs={}, outputs={})
    try:
        world.call(me, "BeginDraw")
    except KeyError:  # (the view is set; the panel after it needs the engine)
        pass
    (spot, turn), = views
    near(spot, at(place, (0, 0, hand.EYE)))
    near(turn.axes[2], place["Rotation"].apply((0, -1, 0)), 0.01)
print("OK the desk paper: aimed at, drawn on and seen from above where its desk stands")
