"""#2876: the rooms and roofs a player has been to (src/main.js visitRoom and bump('roofs')), on BPC_LundenStats (build_stats.py).

The web counts each room once in `stats.visited` (src/stats.js visitRoom, key "<level>:<room>" in the flat, "g:<room>" in
the stairwell, the lift, the garage and the förråd under the courtyard) and every new roof stood on in `roofs` with the roof's
id in `seen.roofs` (src/main.js: outdoors, up on a roof and not falling; `lastRoof` is kept through a fall). Unreal keeps
both as BumpThing counters: `visited` / `things.visited` (one per room, so the score is SCORE.first.visited per room, as
rawScore's `visited`) and `roofs` / `things.roofs` (SCORE.first.roofs per roof). The rows "Tak besökta" and "Rum besökta
N av 33" show the `things.` counters.

  PlaceAt() -> Key   main.js `under` before `lvl`: in a core (the step sensor's core bit, the web's player.inCore) the lift
                     car (stats-contract.json visits.lifts) is "g:Hiss" and the rest "g:Trapphus"; below visits.garageTop
                     in a garage rect (GARAGE.rects, the first that holds the feet) "g:<its room>"; in the flat (Home's
                     Level) the web's room raster (room-sound.json, src/rooms.js RoomMap.at) "<level>:<room>"; else "".
  RoofAt() -> Id     the first exported roof (measurements.json spawn.roofs: id, plan box and the surface's height range
                     widened by its band; a disk also its radius) that holds the feet, or "".
  Visit()            every tick after Track (BeginPlay's Tick), for the local controller with a pawn:
  VisitRoom()        after Home: a new place is looked up in the slot once and counted if never seen.
  VisitRoof()        outdoors, on the ground and outside the flat: a roof counts when it differs from LastRoof, which a
                     fall keeps (src/main.js lastRoof).
*Approximations:* a roof is its box and height range, not the web's exact surface 3 cm under the feet; the stairwell is the
step sensor's sampled core volume. The OSM backdrop roofs are not in the Unreal world and count nothing. The web's badge
line ("Nytt rum: …") is left out, as for the showers.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

REPO = Path(__file__).resolve().parents[3]
ROOMS = REPO / "tools/unreal-engine/room-sound.json"
CHAR_0 = 48  # the raster's character for "no room" (room_audio.py)
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"
CORE_CODE = 32  # export-player.js encode: the inCore bit
METHODS = ("PlaceAt", "RoofAt", "VisitRoom", "VisitRoof", "Visit")
VECS = pp.array(pp.VEC)
STRINGS = pp.array(pp.STRING)


def data(m, contract):
    r = json.loads(ROOMS.read_text(encoding="utf-8"))
    v = contract["visits"]
    roofs = m.get("spawn", {}).get("roofs")
    if not roofs or not roofs.get("rows"):
        raise RuntimeError("measurements.json has no spawn.roofs (export-player.js roofVisitData): export again")
    rows = roofs["rows"]
    return {"cell": 100.0 * r["cell"], "nx": r["nx"], "nz": r["nz"], "grids": r["grids"], "names": r["rooms"],
            "garageTop": float(v["garageTop"]), "garage": v["garage"], "lifts": v["lifts"],
            "roofs": [(row["id"], row["min"], row["max"], float(row.get("radius", 0))) for row in rows]}


def variables(bp):
    pp.variables(bp, {"VisitGrid": STRINGS, "VisitNames": STRINGS, "VisitCell": pp.REAL, "VisitNX": pp.INT, "VisitNZ": pp.INT,
                      "GarageMin": VECS, "GarageMax": VECS, "GarageRooms": STRINGS, "GarageTop": pp.REAL,
                      "LiftMin": VECS, "LiftMax": VECS, "RoofMin": VECS, "RoofMax": VECS, "RoofRadius": pp.array(pp.REAL),
                      "RoofIds": STRINGS, "LastPlace": pp.STRING, "LastRoof": pp.STRING, "Place": pp.STRING, "Roof": pp.STRING})


def defaults(d, h):
    d.set_editor_property("VisitGrid", h["grids"])
    d.set_editor_property("VisitNames", h["names"])
    d.set_editor_property("VisitCell", h["cell"])
    d.set_editor_property("VisitNX", h["nx"])
    d.set_editor_property("VisitNZ", h["nz"])
    d.set_editor_property("GarageMin", [u.Vector(g["min"][0], g["min"][1], 0) for g in h["garage"]])
    d.set_editor_property("GarageMax", [u.Vector(g["max"][0], g["max"][1], 0) for g in h["garage"]])
    d.set_editor_property("GarageRooms", [g["room"] for g in h["garage"]])
    d.set_editor_property("GarageTop", h["garageTop"])
    d.set_editor_property("LiftMin", [u.Vector(b["min"][0], b["min"][1], 0) for b in h["lifts"]])
    d.set_editor_property("LiftMax", [u.Vector(b["max"][0], b["max"][1], 0) for b in h["lifts"]])
    d.set_editor_property("RoofIds", [r[0] for r in h["roofs"]])
    d.set_editor_property("RoofMin", [u.Vector(*r[1]) for r in h["roofs"]])
    d.set_editor_property("RoofMax", [u.Vector(*r[2]) for r in h["roofs"]])
    d.set_editor_property("RoofRadius", [r[3] for r in h["roofs"]])


def functions(bp, bs, save_class):
    """After component_functions and score_total.functions (BumpThing). `bs` is build_stats."""
    sg = save_class.get_path_name()
    me = bs.ME
    step_cls = pp.class_path(STEP)

    def xyz(g, vector):
        node = g.call("KismetMathLibrary:BreakVector")
        pp.feed(node, "InVec", vector)
        return [pp.out(node, axis) for axis in "XYZ"]

    def within(g, value, low, high):
        return g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=value, B=low), B=g.op("Less_DoubleDouble", A=value, B=high))

    def in_plan(g, x, y, low, high):
        lx, ly, _ = xyz(g, low)
        hx, hy, _ = xyz(g, high)
        return g.op("BooleanAND", A=within(g, x, lx, hx), B=within(g, y, ly, hy))

    def pawn(g):
        pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
        return g.pure("Controller:K2_GetPawn", pc)

    # PlaceAt() -> Key
    g, _ = pp.function(bp, "PlaceAt", outputs=[("Key", pp.STRING)])
    bs.local(g, "Code", pp.INT, "0")
    who = pawn(g)
    sensor = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=who, ComponentClass=step_cls), STEP)
    bs.lset(g, "Code", pp.out(g.node_of(step_cls + ":StepInfo", sensor, Location=g.get("Feet")), "Code"))
    x, y, z = xyz(g, g.get("Feet"))
    not_core = g.branch(g.op("GreaterEqual_IntInt", A=bs.lget(g, "Code"), B=CORE_CODE))
    lift, at, no_lift = g.loop(g.get("LiftMin"))
    g.branch(in_plan(g, x, y, lift, g.item(g.get("LiftMax"), at)))
    g.ret(Key="g:Hiss")
    g.fork(no_lift, 700).ret(Key="g:Trapphus")

    h = g.fork(not_core, 1000)
    x, y, z = xyz(h, h.get("Feet"))
    flat = h.branch(h.op("Less_DoubleDouble", A=z, B=h.get("GarageTop")))
    low, index, none = h.loop(h.get("GarageMin"))
    h.branch(in_plan(h, x, y, low, h.item(h.get("GarageMax"), index)))
    h.ret(Key=bs.cat(h, "g:", h.item(h.get("GarageRooms"), index)))

    # the flat: Home's Level and the raster cell under the feet
    for n, exec_pin in enumerate((none, flat)):
        f = h.fork(exec_pin, 1500 + 600 * n)
        f.branch(f.op("GreaterEqual_IntInt", A=f.get("Level"), B=0))
        fx, fy, _ = xyz(f, f.get("Feet"))
        i, k = (f.op("FFloor", A=f.op("Divide_DoubleDouble", A=v, B=f.get("VisitCell"))) for v in (fx, fy))
        ok = f.op("BooleanAND", A=f.op("BooleanAND", A=f.op("GreaterEqual_IntInt", A=i, B=0), B=f.op("Less_IntInt", A=i, B=f.get("VisitNX"))),
                  B=f.op("BooleanAND", A=f.op("GreaterEqual_IntInt", A=k, B=0), B=f.op("Less_IntInt", A=k, B=f.get("VisitNZ"))))
        f.branch(ok)
        grid = f.item(f.get("VisitGrid"), f.op("Min", A=f.get("Level"), B=1))
        code = f.op("Subtract_IntInt", A=f.pure("KismetStringLibrary:GetCharacterAsNumber", SourceString=grid,
                                                Index=f.op("Add_IntInt", A=f.op("Multiply_IntInt", A=k, B=f.get("VisitNX")), B=i)), B=CHAR_0)
        bs.lset(f, "Code", code)
        f.branch(f.op("Greater_IntInt", A=bs.lget(f, "Code"), B=0))
        name = f.item(f.get("VisitNames"), f.op("Subtract_IntInt", A=bs.lget(f, "Code"), B=1))
        f.ret(Key=bs.cat(f, bs.num(f, f.get("Level")), ":", name))
    # (every other path ends without a return: Key stays "")

    # RoofAt() -> Id
    g, _ = pp.function(bp, "RoofAt", outputs=[("Id", pp.STRING)])
    x, y, z = xyz(g, g.get("Feet"))
    low, index, done = g.loop(g.get("RoofMin"))
    high = g.item(g.get("RoofMax"), index)
    _, _, lz = xyz(g, low)
    _, _, hz = xyz(g, high)
    g.branch(g.op("BooleanAND", A=in_plan(g, x, y, low, high), B=within(g, z, lz, hz)))
    radius = g.item(g.get("RoofRadius"), index)
    lx, ly, _ = xyz(g, low)
    hx, hy, _ = xyz(g, high)
    cx, cy = (g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=a, B=b), B=0.5) for a, b in ((lx, hx), (ly, hy)))
    apart = g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Square", A=g.op("Subtract_DoubleDouble", A=x, B=cx)),
                                B=g.op("Square", A=g.op("Subtract_DoubleDouble", A=y, B=cy))))
    g.branch(g.op("BooleanOR", A=g.op("LessEqual_DoubleDouble", A=radius, B=0), B=g.op("Less_DoubleDouble", A=apart, B=radius)))
    g.ret(Id=g.item(g.get("RoofIds"), index))
    g.fork(done, 700).ret(Id="")

    # VisitRoom(): after Home (Level) in Track: a new place is looked up once and counted when never seen (visitRoom)
    g, _ = pp.function(bp, "VisitRoom")
    g.set("Place", pp.out(g.node_of(me + "PlaceAt"), "Key"))
    g.branch(g.op("Not_PreBool", A=g.pure(bs.S + "EqualEqual_StrStr", A=g.get("Place"), B=g.get("LastPlace"))))
    g.set("LastPlace", g.get("Place"))
    g.branch(g.op("Not_PreBool", A=g.pure(bs.S + "IsEmpty", InString=g.get("Place"))))
    bs.local(g, "Seen", pp.INT, "0")
    stats = pp.out(g.node_of(me + "LoadStats"), "Stats")
    bs.lset(g, "Seen", bs.found(g, g.get("Counters", sg, stats), bs.cat(g, "seen.visited.", g.get("Place"))))
    g.branch(g.op("LessEqual_IntInt", A=bs.lget(g, "Seen"), B=0))
    g.run(me + "BumpThing", Key="visited", Id=g.get("Place"))

    # VisitRoof(): src/main.js: outdoors, up on a roof and not falling, a roof other than the last counts; a fall keeps
    # the last (`if (roof || !player.fall) lastRoof = roof?.id ?? null`)
    g, _ = pp.function(bp, "VisitRoof")
    who = g.cast(pawn(g), ["CastToCharacter"], u.Character.static_class())
    grounded = g.pure("NavMovementComponent:IsMovingOnGround", target=g.get("CharacterMovement", "/Script/Engine.Character", target=who))
    bs.local(g, "Grounded", pp.BOOL, "false")
    bs.lset(g, "Grounded", grounded)
    g.set("Roof", "")
    sensor = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=who, ComponentClass=step_cls), STEP)
    outdoor = pp.out(g.node_of(step_cls + ":StepInfo", sensor, Location=g.get("Feet")), "Outdoor")
    on = g.op("BooleanAND", A=g.op("BooleanAND", A=outdoor, B=bs.lget(g, "Grounded")), B=g.op("Less_IntInt", A=g.get("Level"), B=0))
    skip = g.branch(on)
    g.set("Roof", pp.out(g.node_of(me + "RoofAt"), "Id"))
    fresh = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.pure(bs.S + "IsEmpty", InString=g.get("Roof"))),
                 B=g.op("Not_PreBool", A=g.pure(bs.S + "EqualEqual_StrStr", A=g.get("Roof"), B=g.get("LastRoof"))))
    later = g.branch(fresh)
    g.run(me + "BumpThing", Key="roofs", Id=g.get("Roof"))
    for n, exec_pin in enumerate((None, later, skip)):
        k = g if exec_pin is None else g.fork(exec_pin, 900 + 400 * n)
        k.branch(k.op("BooleanOR", A=k.op("Not_PreBool", A=k.pure(bs.S + "IsEmpty", InString=k.get("Roof"))), B=bs.lget(k, "Grounded")))
        k.set("LastRoof", k.get("Roof"))

    # Visit(): every tick after Track, for the local controller whose pawn Locate found (Feet, Level)
    g, _ = pp.function(bp, "Visit")
    g.branch(g.pure("Controller:IsLocalController", g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"],
                                                           u.PlayerController.static_class())))
    g.branch(g.get("HadFeet"))
    g.run(me + "VisitRoom")
    g.run(me + "VisitRoof")
