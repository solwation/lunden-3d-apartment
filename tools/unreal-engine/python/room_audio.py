"""#2839: the web's wall, door, slab and facade losses (src/soundocclusion.js occlusionFor) for positioned one-shots.

BPC_LundenAudio gets SoundOcclusion(Eye, Source) and PlayRoomSound(Sound, Location); BFL_LundenAudio.PlayRoomSound is
what every other Blueprint calls in place of PlaySoundAtLocation, with the same two inputs.

Inside L1007 the web's own data decide: the plan's wall segments (sonos-contract.json `walls`, as world.js wallSegments) and
the doorways on the line (peer_audio.doorways), and two points of one room are clear whatever lies between them
(room-sound.json: the web's room raster, with its own answers for tests/test_room_sound.py). A closed door is one whose
leaf stands in the doorway where the line passes (an open leaf may still stand in the line's way inside the room). *Approximation:* the other acoustic cells (stairwell, garage, outdoors) come from the step sensor's
classes, as for the remote steps.
"""
import json
from pathlib import Path

import unreal as u

import peer_audio
import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "sonos-contract.json"
ROOMS = CONTRACT.with_name("room-sound.json")
CHAR_0 = 48  # the raster's character for "no room"
COMPONENT = "/Game/Lunden/Audio/BPC_LundenAudio"
LIBRARY = "/Game/Lunden/Audio/BFL_LundenAudio"
PLAY = pp.class_path(LIBRARY) + ":PlayRoomSound"
FUNCTIONS = ("InHome", "RoomCode", "HomeWallOnLine", "DoorOnLine", "SoundOcclusion", "PlayRoomSound")
DOOR_REACH = 5.0  # cm on each side of the doorway where a shut leaf is looked for (the leaves are about 4 cm thick)
CAMERA_TRACE = "TraceTypeQuery2"  # walls and door leaves block it; the aim boxes of cupboards and things do not
UPPER_SPLIT = 50.0  # cm under the upper floor: soundocclusion.js storey()
ROOF_CLEARANCE = 30.0  # cm under the roof: soundocclusion.js cellOf's UNIT_TOP - 0.3


def home():
    c = json.loads(CONTRACT.read_text(encoding="utf-8"))
    r = json.loads(ROOMS.read_text(encoding="utf-8"))
    return {"cell": 100.0 * r["cell"], "nx": r["nx"], "nz": r["nz"], "grids": r["grids"], "size": [100.0 * c["size"]["x"], 100.0 * c["size"]["z"]], "upper": 100.0 * c["levels"][1]["floor"],
            "top": 100.0 * c["levels"][-1]["top"],
            "walls": [[[round(100 * s[0], 2), round(100 * s[1], 2), li], [round(100 * s[2], 2), round(100 * s[3], 2), li]]
                      for li, segments in enumerate(c["walls"]) for s in segments]}


def variables(bp):
    pp.variables(bp, {"RoomGrid": pp.array(pp.STRING), "HomeWallA": pp.array(pp.VEC), "HomeWallB": pp.array(pp.VEC), "RoomSoundCount": pp.INT,
                      "LastRoomSoundParts": pp.STRING, "LastRoomSoundGain": pp.REAL, "LastRoomSoundHz": pp.REAL})


def defaults(d, h):
    d.set_editor_property("RoomGrid", h["grids"])
    d.set_editor_property("HomeWallA", [u.Vector(*a) for a, _ in h["walls"]])
    d.set_editor_property("HomeWallB", [u.Vector(*b) for _, b in h["walls"]])


def split(g, vector):
    node = g.call("KismetMathLibrary:BreakVector")
    pp.feed(node, "InVec", vector)
    return [pp.out(node, axis) for axis in "XYZ"]


def graphs(bp, me, O, surface):
    h = home()
    surface_cls = pp.class_path(surface)

    g, p = pp.function(bp, "InHome", [("At", pp.VEC)], [("Inside", pp.BOOL), ("Upper", pp.BOOL)])
    x, y, z = split(g, p["At"])
    within = lambda v, top: g.op("InRange_FloatFloat", Value=v, Min=0.0, Max=top, InclusiveMin=False, InclusiveMax=False)
    inside = g.op("BooleanAND", A=g.op("BooleanAND", A=within(x, h["size"][0]), B=within(y, h["size"][1])),
                  B=g.op("InRange_FloatFloat", Value=z, Min=-UPPER_SPLIT, Max=h["top"] - ROOF_CLEARANCE, InclusiveMin=True, InclusiveMax=False))
    g.ret(Inside=inside, Upper=g.op("Greater_DoubleDouble", A=z, B=h["upper"] - UPPER_SPLIT))

    # world.roomAt: the raster's room code at a point of one storey (0 outside it)
    g, p = pp.function(bp, "RoomCode", [("At", pp.VEC), ("Upper", pp.BOOL)], [("Code", pp.INT)])
    x, y, _ = split(g, p["At"])
    i, k = (g.op("FFloor", A=g.op("Divide_DoubleDouble", A=v, B=h["cell"])) for v in (x, y))
    inside = None
    for v, n in ((i, h["nx"]), (k, h["nz"])):
        ok = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=v, B=0), B=g.op("Less_IntInt", A=v, B=n))
        inside = ok if inside is None else g.op("BooleanAND", A=inside, B=ok)
    off = g.branch(inside)
    grid = g.item(g.get("RoomGrid"), g.op("SelectInt", A=1, B=0, bPickA=p["Upper"]))
    g.ret(Code=g.op("Subtract_IntInt", A=g.pure("KismetStringLibrary:GetCharacterAsNumber", SourceString=grid,
                                                Index=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=k, B=h["nx"]), B=i)), B=CHAR_0))
    g.fork(off, 500).ret(Code=0)

    # soundocclusion.js crosses() against every wall segment of the storey
    g, p = pp.function(bp, "HomeWallOnLine", [("Eye", pp.VEC), ("Source", pp.VEC), ("Upper", pp.BOOL)], [("Crosses", pp.BOOL)])
    ax, ay, _ = split(g, p["Eye"])
    bx, by, _ = split(g, p["Source"])
    a, index, done = g.loop(g.get("HomeWallA"))
    cx, cy, level = split(g, a)
    dx, dy, _ = split(g, g.item(g.get("HomeWallB"), index))
    g.branch(g.op("EqualEqual_BoolBool", A=g.op("Greater_DoubleDouble", A=level, B=0.5), B=p["Upper"]))
    sub = lambda m, n: g.op("Subtract_DoubleDouble", A=m, B=n)
    mul = lambda m, n: g.op("Multiply_DoubleDouble", A=m, B=n)
    d = sub(mul(sub(bx, ax), sub(dy, cy)), mul(sub(by, ay), sub(dx, cx)))
    g.branch(g.op("Greater_DoubleDouble", A=g.op("Abs", A=d), B=0.00001))
    t = g.op("Divide_DoubleDouble", A=sub(mul(sub(cx, ax), sub(dy, cy)), mul(sub(cy, ay), sub(dx, cx))), B=d)
    s = g.op("Divide_DoubleDouble", A=sub(mul(sub(cx, ax), sub(by, ay)), mul(sub(cy, ay), sub(bx, ax))), B=d)
    unit = lambda v: g.op("InRange_FloatFloat", Value=v, Min=0.0, Max=1.0, InclusiveMin=False, InclusiveMax=False)
    g.branch(g.op("BooleanAND", A=unit(t), B=unit(s)))
    g.ret(Crosses=True)
    g.fork(done, 900).ret(Crosses=False)

    # the doorway on the line, and whether its leaf stands shut there
    g, p = pp.function(bp, "DoorOnLine", [("Eye", pp.VEC), ("Source", pp.VEC)], [("Crosses", pp.BOOL), ("Shut", pp.BOOL)])
    ax, ay, _ = split(g, p["Eye"])
    bx, by, _ = split(g, p["Source"])
    a, index, done = g.loop(g.get("DoorwayA"))
    b = g.item(g.get("DoorwayB"), index)
    g.branch(g.pure(me + ":CrossesDoorway", result="Crosses", Eye=p["Eye"], Source=p["Source"], A=a, B=b))
    cx, cy, _ = split(g, a)
    dx, dy, _ = split(g, b)
    d = sub(mul(sub(bx, ax), sub(dy, cy)), mul(sub(by, ay), sub(dx, cx)))  # (not 0: CrossesDoorway)
    t = g.op("SafeDivide", A=sub(mul(sub(cx, ax), sub(dy, cy)), mul(sub(cy, ay), sub(dx, cx))), B=d)
    middle = g.op("VLerp", A=p["Eye"], B=p["Source"], Alpha=t)
    ahead = g.op("Normal", A=g.op("Subtract_VectorVector", A=p["Source"], B=p["Eye"]))
    reach = g.op("Multiply_VectorVector", A=ahead, B=g.op("MakeVector", X=DOOR_REACH, Y=DOOR_REACH, Z=DOOR_REACH))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=g.op("Subtract_VectorVector", A=middle, B=reach),
                      End=g.op("Add_VectorVector", A=middle, B=reach), TraceChannel=CAMERA_TRACE, bTraceComplex=False,
                      DrawDebugType="None", bIgnoreSelf=True)
    struck = g.pure("GameplayStatics:BreakHitResult", result="HitActor", Hit=pp.out(trace, "OutHit"))
    leaf = pp.out(g.node_of(me + ":IsDoorActor", Thing=struck), "Door")
    g.ret(Crosses=True, Shut=g.op("BooleanAND", A=pp.out(trace, "ReturnValue"), B=leaf))
    g.fork(done, 1100).ret(Crosses=False, Shut=False)

    g, p = pp.function(bp, "SoundOcclusion", [("Eye", pp.VEC), ("Source", pp.VEC)],
                       [("Occluded", pp.BOOL), ("Gain", pp.REAL), ("Hz", pp.REAL), ("Parts", pp.STRING)])
    eye, source = (g.node_of(me + ":InHome", At=p[k]) for k in ("Eye", "Source"))
    upper = pp.out(eye, "Upper")
    rooms = [pp.out(g.node_of(me + ":RoomCode", At=p[k], Upper=upper), "Code") for k in ("Eye", "Source")]
    wall_line = pp.out(g.node_of(me + ":HomeWallOnLine", Eye=p["Eye"], Source=p["Source"], Upper=upper), "Crosses")
    door = g.node_of(me + ":DoorOnLine", Eye=p["Eye"], Source=p["Source"])
    doorway, shut = pp.out(door, "Crosses"), pp.out(door, "Shut")
    sensor = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                         ComponentClass=surface_cls), surface)
    here = g.node_of(surface_cls + ":StepInfo", target=sensor, Location=p["Eye"])
    there = g.node_of(surface_cls + ":StepInfo", target=sensor, Location=p["Source"])
    AND = lambda a, b: g.op("BooleanAND", A=a, B=b)
    OR = lambda a, b: g.op("BooleanOR", A=a, B=b)
    NOT = lambda a: g.op("Not_PreBool", A=a)
    eye_home, source_home = pp.out(eye, "Inside"), pp.out(source, "Inside")
    both_home = AND(eye_home, source_home)
    eye_in, source_in = (OR(at_home, NOT(pp.out(info, "Outdoor"))) for at_home, info in ((eye_home, here), (source_home, there)))
    same_storey = g.op("EqualEqual_BoolBool", A=upper, B=pp.out(source, "Upper"))
    rise = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=split(g, p["Eye"])[2], B=split(g, p["Source"])[2]))
    floor = AND(AND(eye_in, source_in), g.op("Greater_DoubleDouble", A=rise, B=100.0 * O["floorGap"]))
    one_room = AND(AND(both_home, same_storey), g.op("EqualEqual_IntInt", A=rooms[0], B=rooms[1]))
    storey_home = AND(AND(both_home, same_storey), NOT(one_room))
    wall_home = AND(storey_home, wall_line)
    # inside one storey a wall goes first; between cells a doorway on the line does; home's two storeys have only the slab
    may_door = OR(AND(storey_home, NOT(wall_line)), AND(NOT(both_home), OR(eye_home, source_home)))
    on_way = AND(may_door, doorway)
    # two points outside the home (stairwell, garage, outdoors) are one cell unless one of them is outdoors
    between = AND(AND(NOT(both_home), NOT(on_way)), NOT(floor))
    mixed = g.op("NotEqual_BoolBool", A=eye_in, B=source_in)
    home_edge = OR(eye_home, source_home)
    flags = {"floor": floor, "wall": OR(wall_home, AND(between, AND(NOT(mixed), AND(eye_in, home_edge)))),
             "door": AND(on_way, shut), "openDoor": AND(on_way, NOT(shut)), "facade": AND(between, mixed)}
    occluded, gain, hz, names = peer_audio.losses(g, O, flags)
    g.ret(Occluded=occluded, Gain=gain, Hz=hz, Parts=names)

    g, p = pp.function(bp, "PlayRoomSound", [("Sound", pp.BP.get_object_reference_type(u.SoundBase.static_class())), ("Location", pp.VEC)])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
    occ = g.node_of(me + ":SoundOcclusion", Eye=g.pure("PlayerCameraManager:GetCameraLocation", target=camera), Source=p["Location"])
    for field, pin in (("Parts", "Parts"), ("Gain", "Gain"), ("Hz", "Hz")):
        g.set("LastRoomSound" + field, pp.out(occ, pin))
    g.set("RoomSoundCount", g.op("Add_IntInt", A=g.get("RoomSoundCount"), B=1))
    voice = pp.out(g.node_of("GameplayStatics:SpawnSoundAtLocation", Sound=p["Sound"], Location=p["Location"],
                             VolumeMultiplier=g.get("LastRoomSoundGain"), bAutoDestroy=True), "ReturnValue")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=voice))  # (none without an audio device, -nosound)
    g.branch(pp.out(occ, "Occluded"))
    g.run("AudioComponent:SetLowPassFilterEnabled", target=voice, InLowPassFilterEnabled=True)
    g.run("AudioComponent:SetLowPassFilterFrequency", target=voice, InLowPassFilterFrequency=g.get("LastRoomSoundHz"))


def build_library():
    """BFL_LundenAudio.PlayRoomSound(Sound, Location): the local player's component plays it, or the plain sound without one."""
    assets = u.EditorAssetLibrary
    bp = assets.load_asset(LIBRARY) if assets.does_asset_exist(LIBRARY) else None
    if not bp:
        folder, name = LIBRARY.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, u.BlueprintFunctionLibraryFactory())
    if not bp:
        raise RuntimeError("Could not create " + LIBRARY)
    if pp.BP.find_graph(bp, "PlayRoomSound"):
        pp.BP.remove_function_graph(bp, "PlayRoomSound")
    g, p = pp.function(bp, "PlayRoomSound", [("Sound", pp.BP.get_object_reference_type(u.SoundBase.static_class())), ("Location", pp.VEC)])
    cls = pp.class_path(COMPONENT)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=cls)
    none = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    g.run(cls + ":PlayRoomSound", target=pp.cast_component(g, found, COMPONENT), Sound=p["Sound"], Location=p["Location"])
    for n, pin in enumerate((no_pawn, none)):
        g.fork(pin, 500 + 300 * n).run("GameplayStatics:PlaySoundAtLocation", Sound=p["Sound"], Location=p["Location"])
    pp.compiled(bp)
    return bp
