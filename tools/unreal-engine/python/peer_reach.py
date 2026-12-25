"""#2348: another player's figure reaches for a door handle or a loose thing (src/avatarreach.js, ghosts.js startReach).

The launcher's "rc" row (PlayerRoom.cs, SharedRoom.Reaching): id, sequence, kind, key, x, y, z. kind 'door' (key the
door's wire id), 'at' (x y z, Unreal cm: where the thing is or was) or 'thing' (key its wire id: taken from its home,
so it is looked up here by its carry tag). A new sequence starts one reach: BPC_LundenNetworkPeers.ReadReach gives
BP_LundenPeer.StartReach the world point; ReachStep, every tick, keeps the figure's BPC_LundenLook told whether it may
(not seated, lying, riding, swimming or training) and lets Motion crouch for a low thing (avatar_social.py StepReach...).

The mirror shows no reach of our own, as on the web (only other players' figures get startReach).
"""

import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import peer_ride
from shared_door_ids import door_ids
from shared_thing_ids import thing_ids

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
MEASUREMENTS = PROJECT / "Import/measurements.json"
DATA = Path(__file__).resolve().parents[1] / "avatar-reach.json"
FUNCTIONS = ("StartReach", "ReachStep")
RECEIVER_FUNCTIONS = ("ReadReach",)
S = "KismetStringLibrary:"
M = "KismetMathLibrary:"
MAP = "BlueprintMapLibrary:"


def spec():
    return json.loads(DATA.read_text(encoding="utf-8"))


def door_centres():
    """{wire id: the closed opening's centre, Unreal x y cm} (src/doorsync.js where: door.opening().center)."""
    data = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))
    ids, found = door_ids(data), {}
    for row in data["doors"]:
        wire = ids.get(row.get("id"))
        if not wire:
            continue
        if "closedCentre" in row or "centre" in row:
            x, y = (row.get("closedCentre") or row["centre"])["unreal"][:2]
        elif "checkClosed" in row:
            x, y = row["checkClosed"]["unreal"][:2]
        elif "hinge" in row and "width" in row:
            a = math.radians(row["closed"]["unrealYaw"])
            x, y = row["hinge"]["unreal"][:2]
            x, y = x + math.cos(a) * row["width"] * 50.0, y + math.sin(a) * row["width"] * 50.0
        else:
            continue
        found[wire] = u.Vector(float(x), float(y), 0.0)
    return found


def thing_tags():
    """{wire id: the carry tag of the thing's pick box} (build_shared_things.py)."""
    ids = thing_ids(json.loads(MEASUREMENTS.read_text(encoding="utf-8")))
    return {wire: u.Name("carry:" + item) for item, wire in ids.items()}


def stamp_bytes():
    rows = sorted((k, round(v.x, 1), round(v.y, 1)) for k, v in door_centres().items())
    return (Path(__file__).read_bytes().replace(b"\r\n", b"\n") + DATA.read_bytes().replace(b"\r\n", b"\n")
            + repr((rows, sorted((k, str(v)) for k, v in thing_tags().items()))).encode())


def variables(bp):
    pp.variables(bp, {"ReachSeq": pp.STRING})


def install(bp, rig, rig_path, look_path, child_actor):
    """StartReach(Target) and ReachStep on BP_LundenPeer."""
    variables(bp)
    g, p = pp.function(bp, "StartReach", [("Target", pp.VEC)])
    if rig and look_path:
        look = g.get("Look", pp.class_path(rig_path), child_actor(g, rig))
        g.run(pp.class_path(look_path) + ":StartReach", look, Target=p["Target"])

    g, _ = pp.function(bp, "ReachStep")
    if not (rig and look_path):
        return
    look = g.get("Look", pp.class_path(rig_path), child_actor(g, rig))
    no = lambda pin: g.op("Not_PreBool", A=pin)  # noqa: E731
    both = lambda a, b: g.op("BooleanAND", A=a, B=b)  # noqa: E731
    # src/ghosts.js: skipped while seated or posed (any pose), riding, swimming or at the gym
    free = both(g.op("EqualEqual_IntInt", A=g.get("Pose"), B=0), no(peer_ride.riding(g)))
    free = both(free, both(no(g.get("Wet")), g.op("LessEqual_IntInt", A=g.get("GymKind"), B=0)))
    g.set("ReachOk", free, pp.class_path(look_path), look)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("ReachT", pp.class_path(look_path), look), B=0.0))
    g.run(pp.class_path("/Game/Lunden/Network/BP_LundenPeer") + ":Motion")  # the crouch for a low thing, every frame


def receiver_graph(bp, peer_path):
    """ReadReach(Fields), a BPC_LundenNetworkPeers row reader."""
    pp.variables(bp, {"DoorCentres": pp.BP.get_map_type(pp.STRING, pp.VEC), "ThingTags": pp.BP.get_map_type(pp.STRING, pp.NAME)})
    g, p = pp.function(bp, "ReadReach", [("Fields", pp.array(pp.STRING))])
    fields = p["Fields"]
    array = "KismetArrayLibrary:"
    g.branch(g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.pure(array + "Array_Length", TargetArray=fields), B=8),
                  B=g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 0), B="rc")))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("Peers"), Key=g.item(fields, 1))
    figure = pp.out(found, "Value")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=figure))
    peer = pp.class_path(peer_path)
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(fields, 2), B=g.get("ReachSeq", peer, figure)))
    g.set("ReachSeq", g.item(fields, 2), peer, figure)
    kind = lambda name: g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 3), B=name)  # noqa: E731
    feet = lambda: g.pure("Actor:K2_GetActorLocation", figure)  # noqa: E731

    other = g.branch(kind("door"))
    door = g.node_of(MAP + "Map_Find", TargetMap=g.get("DoorCentres"), Key=g.item(fields, 4))
    g.branch(pp.out(door, "ReturnValue"))
    parts = g.node_of(M + "BreakVector", InVec=pp.out(door, "Value"))
    handle = g.op("Add_DoubleDouble", A=pp.out(g.node_of(M + "BreakVector", InVec=feet()), "Z"),
                  B=float(spec()["reach"]["handle"]) * 100.0)
    g.run(peer + ":StartReach", figure, Target=g.op("MakeVector", X=pp.out(parts, "X"), Y=pp.out(parts, "Y"), Z=handle))

    t = g.fork(other, 700)
    rest = t.branch(kind_on(t, fields, "at"))
    n = lambda i: t.pure(S + "Conv_StringToDouble", InString=t.item(fields, i))  # noqa: E731
    t.run(peer + ":StartReach", figure, Target=t.op("MakeVector", X=n(5), Y=n(6), Z=n(7)))

    w = t.fork(rest, 1100)
    w.branch(kind_on(w, fields, "thing"))
    tag = w.node_of(MAP + "Map_Find", TargetMap=w.get("ThingTags"), Key=w.item(fields, 4))
    w.branch(pp.out(tag, "ReturnValue"))
    boxes = w.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=pp.out(tag, "Value"))
    w.branch(w.op("Greater_IntInt", A=w.pure(array + "Array_Length", TargetArray=boxes), B=0))
    w.run(peer + ":StartReach", figure, Target=w.pure("Actor:K2_GetActorLocation", w.item(boxes, 0)))


def kind_on(g, fields, name):
    return g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 3), B=name)


def defaults(cdo):
    cdo.set_editor_property("DoorCentres", door_centres())
    cdo.set_editor_property("ThingTags", thing_tags())
