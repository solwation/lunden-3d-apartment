"""The weekly shark in Höje å (#2965, the web's #1769: src/shark.js, src/sharkswim.js), in the derived site level.

export-river-shark.js puts the shark's meshes into the `river-fish` zone (imported with the fish by river_fish.import_model,
which gives them the materials below) and its schedule into site.riverFish.shark: every weekly window of the web's
sharkWindow for the room's default seed on Lund's civil clock (BP_LundenSky's date and hour), each with the numbers of its
path (pathOf), and the river's centre line (riverPoint's vertices, normals and half widths) and the water's fall (waterAt).

BP_LundenRiverShark evaluates the web's sharkAt itself every frame (no baked keys: ten years of windows): the window the
sky's civil seconds fall in, s = c + half sin(2 pi u / pass + ph) along the river, sideways side x the free half width,
the heading from u -/+ 0.5 s, the fin rising and sinking over the window's first and last 20 s. It draws
- the fin (Realism Foundry 3D's, 1.15 x the carried one) with its base 4 cm under the surface, swaying as Shark.place does;
- the body under the water where the web paints a flat dark shadow (#2952): the web's own carcass surface with the fish's
  under-water material (M_LundenRiverFish) and flex, its back at the fin's base where the web's intact dorsal stands;
- the V of the wake on the surface and the rings it leaves (one per SHARK.ring.every s at its place then), on the fish's
  ring mesh and material.
The launcher's rows (unreal/Launcher/SharedRiverFish.cs) say whether it was caught: `rf-landed window caughtMs body|bones
x y z yaw`. While that row names the current window the shark no longer swims; the carcass (rolled with its grey back
towards the land, as Shark.update does) lies at the landing pose for the body phase, then the skeleton for the bones phase.
#2965 (the bite and the catch): the controller itself stands where the web's Shark.near would find the shark (PlaceTarget: the
fin's place on the water line while it swims and is up more than SHARK's half, `show > 0.5`), else far away (TARGET_AWAY). The
swim station's bite (river_shark_bite.py) and the rod's appetite (river_fishing_shark.py) measure from the actor tagged
`river-shark:controller`, so neither needs this class.
Logs LUNDEN_RIVER_SHARK_OK.

Deviations: the room's own seed and its test schedule (`rf-shark` seed / test) are not baked; windows run from
RIVER_FISH.epoch for ten years; a daylight-saving change inside a window shifts the rest of that window by the hour change;
the carcass's side is judged from the nearest centre-line vertex (the web projects onto the nearest segment); the fin's small
roll (0.04 rad) is left out.
"""

import math

import unreal as u

import asset_reuse
import player_parts as pp
import river_fish_catch
import river_material

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
MEL = u.MaterialEditingLibrary
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
NAME = "BP_LundenRiverShark"
SHARK_MATERIAL = "M_LundenRiverShark"
WAKE_MATERIAL = "M_LundenRiverSharkWake"
TAG = "river-shark"
ROOM = river_fish_catch.ROOM
RC = river_fish_catch.RC
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
READ_EVERY = 0.5  # s between reads of the launcher's row (as the fish's gone list)
RING_SLOTS = 3  # src/shark.js: an InstancedMesh of three rings
SEARCH_STEPS = 6  # binary search over the river's vertices (2^6 > the path's 25)
TARGET_AWAY = (1.0e7, 1.0e7, -1.0e5)  # cm: where the controller waits while no shark can bite or be hooked (far from every float)
TARGET_SHOW = 0.5  # src/shark.js near: o.show > 0.5
BODY = BP.get_object_reference_type(u.StaticMeshComponent.static_class())
ACTOR = BP.get_object_reference_type(u.Actor.static_class())


def opaque_nodes(spec):
    n = spec["nodes"]
    return [n["fin"], n["carcassLeft"], n["carcassRight"], n["bones"]]


def nodes_of(spec):
    return list(spec["nodes"].values())


def material_for(spec, node, fish, opaque, wake):
    n = spec["nodes"]
    return fish if node == n["body"] else wake if node == n["wake"] else opaque


def material_name(spec, node, fish_name):
    n = spec["nodes"]
    return fish_name if node == n["body"] else WAKE_MATERIAL if node == n["wake"] else SHARK_MATERIAL


def _expr(m, kind, x, y, **props):
    node = MEL.create_material_expression(m, kind, x, y)
    for key, value in props.items():
        node.set_editor_property(key, value)
    return node


def wake_light_matches(material, night):
    """The imported V keeps its colour at full daylight and takes the water's night share at midnight."""
    if not material:
        return False
    weight = MEL.get_material_property_input_node(material, u.MaterialProperty.MP_OPACITY)
    if not isinstance(weight, u.MaterialExpressionLinearInterpolate):
        return False
    inputs = MEL.get_inputs_for_material_expression(material, weight)
    return (abs(weight.get_editor_property("const_a") - night) < 1e-6
            and weight.get_editor_property("const_b") == 1.0 and len(inputs) == 3
            and inputs[0] is None and inputs[1] is None and isinstance(inputs[2], u.MaterialExpressionCollectionParameter)
            and str(inputs[2].get_editor_property("parameter_name")) == "Daylight"
            and inputs[2].get_editor_property("collection") == ASSETS.load_asset(river_material.WEATHER))


def materials(folder, night):
    """M_LundenRiverShark: the fin, the carcass and the skeleton, lit, their vertex colours (the web's Lambert, roughness 1).
    M_LundenRiverSharkWake: the wake's additive V, its daylight opacity follows the surface rings."""
    m = asset_reuse.fresh_material(f"{folder}/{SHARK_MATERIAL}")
    m.set_editor_property("two_sided", True)  # (the web's carcass is double-sided)
    colour = _expr(m, u.MaterialExpressionVertexColor, -500, 0)
    for source, prop in ((colour, u.MaterialProperty.MP_BASE_COLOR),
                         (_expr(m, u.MaterialExpressionConstant, -500, 200, r=0.85), u.MaterialProperty.MP_ROUGHNESS),
                         (_expr(m, u.MaterialExpressionConstant, -500, 300, r=0.3), u.MaterialProperty.MP_SPECULAR)):
        if not MEL.connect_material_property(source, "", prop):
            raise RuntimeError(f"Cannot wire {SHARK_MATERIAL}'s {prop}")
    MEL.recompile_material(m)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + SHARK_MATERIAL)
    w = asset_reuse.fresh_material(f"{folder}/{WAKE_MATERIAL}")
    w.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    w.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    w.set_editor_property("two_sided", True)
    glow = _expr(w, u.MaterialExpressionMultiply, -300, 0)
    MEL.connect_material_expressions(_expr(w, u.MaterialExpressionVertexColor, -600, 0), "", glow, "A")
    MEL.connect_material_expressions(_expr(w, u.MaterialExpressionConstant, -600, 200, r=river_material.display_gain()), "", glow, "B")
    if not MEL.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Cannot wire the shark's wake")
    weather = ASSETS.load_asset(river_material.WEATHER)
    if not weather:
        raise RuntimeError("The wake needs MPC_LundenWeather (run build_lighting.py)")
    day = _expr(w, u.MaterialExpressionCollectionParameter, -620, 420, collection=weather, parameter_name="Daylight")
    weight = _expr(w, u.MaterialExpressionLinearInterpolate, -300, 360, const_a=float(night), const_b=1.0)
    if not (MEL.connect_material_expressions(day, "", weight, "Alpha")
            and MEL.connect_material_property(weight, "", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Cannot connect the water's daylight share to the wake")
    MEL.recompile_material(w)
    if not ASSETS.save_loaded_asset(w, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + WAKE_MATERIAL)
    return m, w


VARS = {
    "Sky": ACTOR, "Room": None, "Fin": BODY, "Body": BODY, "Wake": BODY, "Rings": pp.array(BODY),
    "CarcassLeft": BODY, "CarcassRight": BODY, "Bones": BODY,
    "Starts": pp.array(pp.REAL), "Ends": pp.array(pp.REAL), "Centres": pp.array(pp.REAL), "Halves": pp.array(pp.REAL),
    "Phases": pp.array(pp.REAL), "SidePhases": pp.array(pp.REAL), "RingPhases": pp.array(pp.REAL),
    "RiverS": pp.array(pp.REAL), "RiverPoints": pp.array(pp.VEC), "RiverNormals": pp.array(pp.VEC), "RiverHalf": pp.array(pp.REAL),
    "WaterZero": pp.REAL, "FallCm": pp.REAL, "Period": pp.REAL, "Pass": pp.REAL, "Side": pp.REAL, "Edge": pp.REAL, "Ramp": pp.REAL,
    "SwayRadians": pp.REAL, "SwayRate": pp.REAL, "FinHeight": pp.REAL, "FinSink": pp.REAL, "BodyTop": pp.REAL,
    "BodyAhead": pp.REAL, "RingEvery": pp.REAL, "RingLife": pp.REAL, "RingStart": pp.REAL, "RingEnd": pp.REAL,
    "RingGlow": pp.REAL, "WakeFull": pp.REAL,
    # state (the PIE test reads these)
    "Civil": pp.REAL, "Window": pp.INT, "U": pp.REAL, "Show": pp.REAL, "Heading": pp.REAL, "Speed": pp.REAL,
    "Water": pp.REAL, "FinBase": pp.VEC, "Swimming": pp.BOOL, "LandedWindow": pp.INT, "LandedPhase": pp.STRING,
    "LandedAt": pp.VEC, "LandedYaw": pp.REAL, "LandedRow": pp.array(pp.STRING), "ReadAt": pp.REAL, "Away": pp.REAL,
    "Nearest": pp.REAL, "NearestIndex": pp.INT, "RolledFor": pp.STRING, "RollRight": pp.BOOL, "Updates": pp.INT,
    "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Slot": pp.INT,
    "BaseA": pp.VEC, "BaseB": pp.VEC, "BaseO": pp.VEC, "BaseS": pp.REAL,
}


def now(g):
    return g.pure("KismetSystemLibrary:GetGameTimeInSeconds")


def f(g, name, **args):
    return g.op(name, **args)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def div(g, a, b):
    return g.op("Divide_DoubleDouble", A=a, B=b)


def at(g, name, index=None):
    return g.item(g.get(name), g.get("Window") if index is None else index)


def read_clock(bp, sky_class):
    """ReadClock: Civil = the sky's date and hour as seconds since 2026-11-01 00:00 on Lund's civil clock; Window = the
    window it falls in (this period's or the last one's), or -1."""
    g, _ = pp.function(bp, "ReadClock")
    g.set("Window", -1)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    day = g.op("MakeDateTime", Year=g.get("Year", SKY, sky), Month=g.get("Month", SKY, sky), Day=g.get("Day", SKY, sky))
    span = g.op("Subtract_DateTimeDateTime", A=day, B=g.op("MakeDateTime", Year=2026, Month=11, Day=1))
    g.set("Civil", add(g, g.op("GetTotalSeconds", A=span), mul(g, g.get("Hour", SKY, sky), 3600.0)))
    k = g.op("FFloor", A=div(g, g.get("Civil"), g.get("Period")))
    count = g.pure(A + "Array_Length", TargetArray=g.get("Starts"))
    for back in (1, 0):  # (this period's window wins over the last one's)
        i = g.op("Subtract_IntInt", A=k, B=back)
        safe = g.op("Clamp", Value=i, Min=0, Max=g.op("Max", A=0, B=g.op("Subtract_IntInt", A=count, B=1)))
        inside = g.op("BooleanAND", A=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=i, B=0), B=g.op("Less_IntInt", A=i, B=count)),
                      B=g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=g.get("Civil"), B=g.item(g.get("Starts"), safe)),
                                           B=g.op("Less_DoubleDouble", A=g.get("Civil"), B=g.item(g.get("Ends"), safe))))
        g.set("Window", g.op("SelectInt", A=i, B=g.get("Window"), bPickA=inside))


def river_at(bp):
    """RiverAt(S) -> Point, Normal, Half: riverfishswim.js riverPoint on the exported vertices (cm; the half width in m)."""
    g, params = pp.function(bp, "RiverAt", [("S", pp.REAL)], [("Point", pp.VEC), ("Normal", pp.VEC), ("Half", pp.REAL)])
    s = params["S"]
    count = g.pure(A + "Array_Length", TargetArray=g.get("RiverS"))
    g.set("Lo", 0)
    g.set("Hi", g.op("Subtract_IntInt", A=count, B=1))
    _, done = g.count(1, SEARCH_STEPS)
    g.set("Mid", g.op("Divide_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("Lo"), B=g.get("Hi")), B=1), B=2))
    g.set("Hit", g.op("LessEqual_DoubleDouble", A=g.item(g.get("RiverS"), g.get("Mid")), B=s))
    g.set("Lo", g.op("SelectInt", A=g.get("Mid"), B=g.get("Lo"), bPickA=g.get("Hit")))
    g.set("Hi", g.op("SelectInt", A=g.get("Hi"), B=g.op("Subtract_IntInt", A=g.get("Mid"), B=1), bPickA=g.get("Hit")))
    e = g.fork(done, 500)
    count = e.pure(A + "Array_Length", TargetArray=e.get("RiverS"))
    lo = e.op("Min", A=e.get("Lo"), B=e.op("Subtract_IntInt", A=count, B=2))
    hi = e.op("Add_IntInt", A=lo, B=1)
    s0 = e.item(e.get("RiverS"), lo)
    k = e.op("FClamp", Value=div(e, sub(e, s, s0), e.op("FMax", A=sub(e, e.item(e.get("RiverS"), hi), s0), B=0.001)), Min=0.0, Max=1.0)
    point = e.op("VLerp", A=e.item(e.get("RiverPoints"), lo), B=e.item(e.get("RiverPoints"), hi), Alpha=k)
    normal = e.op("Normal", A=e.op("VLerp", A=e.item(e.get("RiverNormals"), lo), B=e.item(e.get("RiverNormals"), hi), Alpha=k), Tolerance=0.0001)
    half = e.op("Lerp", A=e.item(e.get("RiverHalf"), lo), B=e.item(e.get("RiverHalf"), hi), Alpha=k)
    e.ret(Point=point, Normal=normal, Half=half)


def base(bp, me):
    """Base(U) -> Where, Along: sharkswim.js base() in window Window at u s into it: the place (cm) with Z the water line."""
    g, params = pp.function(bp, "Base", [("U", pp.REAL)], [("Where", pp.VEC), ("Along", pp.REAL)])
    uu = params["U"]
    tau = 2 * math.pi
    s = add(g, at(g, "Centres"), mul(g, at(g, "Halves"), g.op("Sin", A=add(g, div(g, mul(g, uu, tau), g.get("Pass")), at(g, "Phases")))))
    node = g.node_of(me + "RiverAt", S=s)
    free = g.op("FMax", A=sub(g, pp.out(node, "Half"), g.get("Edge")), B=0.0)
    wave = g.op("Sin", A=add(g, div(g, mul(g, uu, tau), mul(g, g.get("Pass"), 0.37)), at(g, "SidePhases")))
    lat = mul(g, mul(g, wave, mul(g, g.get("Side"), free)), 100.0)
    water = sub(g, g.get("WaterZero"), mul(g, s, g.get("FallCm")))
    where = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=pp.out(node, "Point"),
                                            B=g.op("Multiply_VectorFloat", A=pp.out(node, "Normal"), B=lat)),
                 B=g.op("MakeVector", X=0.0, Y=0.0, Z=water))
    g.ret(Where=where, Along=s)


def hide(g, *names):
    for name in names:
        g.run("SceneComponent:SetVisibility", g.get(name), bNewVisibility=False, bPropagateToChildren=False)


def show(g, comp):
    g.run("SceneComponent:SetVisibility", comp, bNewVisibility=True, bPropagateToChildren=False)


def place(g, comp, where, yaw):
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", comp, NewLocation=where,
          NewRotation=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)


def hide_swim(bp):
    g, _ = pp.function(bp, "HideSwim")
    hide(g, "Fin", "Body", "Wake")
    i, _ = g.count(0, RING_SLOTS - 1)
    g.run("SceneComponent:SetVisibility", g.item(g.get("Rings"), i), bNewVisibility=False, bPropagateToChildren=False)


def step_swim(bp, me):
    """StepSwim: in a window nobody caught it in, the fin, the body, the wake and the rings where sharkAt has them."""
    g, _ = pp.function(bp, "StepSwim")
    swimming = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Window"), B=0),
                    B=g.op("NotEqual_IntInt", A=g.get("LandedWindow"), B=g.get("Window")))
    g.set("Swimming", swimming)
    off = g.branch(g.get("Swimming"))
    g.fork(off, 900).run(me + "HideSwim")
    g.set("U", sub(g, g.get("Civil"), at(g, "Starts")))
    ramp = g.op("FMin", A=div(g, g.get("U"), g.get("Ramp")), B=div(g, sub(g, at(g, "Ends"), g.get("Civil")), g.get("Ramp")))
    g.set("Show", g.op("FClamp", Value=ramp, Min=0.0, Max=1.0))
    for name, du in (("BaseO", 0.0), ("BaseA", -0.5), ("BaseB", 0.5)):
        node = g.node_of(me + "Base", U=add(g, g.get("U"), du))
        g.set(name, pp.out(node, "Where"))
    d = g.op("Subtract_VectorVector", A=g.get("BaseB"), B=g.get("BaseA"))
    brk = g.node_of("KismetMathLibrary:BreakVector", InVec=d)
    dx, dy = pp.out(brk, "X"), pp.out(brk, "Y")
    g.set("Heading", g.op("RadiansToDegrees", A=g.op("Atan2", Y=dy, X=dx)))
    g.set("Speed", div(g, g.op("Sqrt", A=add(g, mul(g, dx, dx), mul(g, dy, dy))), 100.0))
    o = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("BaseO"))
    g.set("Water", pp.out(o, "Z"))
    drop = add(g, g.get("FinSink"), mul(g, g.get("FinHeight"), sub(g, 1.0, g.get("Show"))))
    g.set("FinBase", g.op("MakeVector", X=pp.out(o, "X"), Y=pp.out(o, "Y"), Z=sub(g, g.get("Water"), drop)))
    yaw = sub(g, g.get("Heading"), 90.0)  # (the web's nose, +z, is the meshes' local +Y)
    sway = g.op("RadiansToDegrees", A=mul(g, g.get("SwayRadians"), g.op("Sin", A=mul(g, g.get("U"), g.get("SwayRate")))))
    place(g, g.get("Fin"), g.get("FinBase"), add(g, yaw, sway))
    rad = g.op("DegreesToRadians", A=g.get("Heading"))
    back = g.op("MakeVector", X=mul(g, g.op("Cos", A=rad), g.get("BodyAhead")), Y=mul(g, g.op("Sin", A=rad), g.get("BodyAhead")),
                Z=g.get("BodyTop"))
    place(g, g.get("Body"), g.op("Subtract_VectorVector", A=g.get("FinBase"), B=back), yaw)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Body"), DataIndex=0, Value=g.get("Water"))
    place(g, g.get("Wake"), g.op("MakeVector", X=pp.out(o, "X"), Y=pp.out(o, "Y"), Z=add(g, g.get("Water"), 2.0)), yaw)
    stretch = add(g, 0.4, g.op("FMin", A=div(g, g.get("Speed"), g.get("WakeFull")), B=1.0))
    g.run("SceneComponent:SetWorldScale3D", g.get("Wake"), NewScale=g.op("MakeVector", X=1.0, Y=stretch, Z=1.0))
    show(g, g.get("Fin"))
    show(g, g.get("Body"))
    show(g, g.get("Wake"))
    g.set("Updates", g.op("Add_IntInt", A=g.get("Updates"), B=1))
    g.set("Slot", 0)
    j, _ = g.count(0, RING_SLOTS - 1)
    # src/shark.js update: ring j was left at (floor(t / every) - j) * every, t the fish clock (the window's start + u)
    every = g.get("RingEvery")
    phase = at(g, "RingPhases")
    slot = g.op("Conv_IntToDouble", InInt=g.op("Subtract_IntInt", A=g.op("FFloor", A=div(g, add(g, phase, g.get("U")), every)), B=j))
    born = sub(g, mul(g, slot, every), phase)
    age = sub(g, g.get("U"), born)
    ring = g.item(g.get("Rings"), j)
    alive = g.op("BooleanAND", A=g.op("GreaterEqual_DoubleDouble", A=born, B=0.0), B=g.op("Less_DoubleDouble", A=age, B=g.get("RingLife")))
    dead = g.branch(alive)
    g.fork(dead, 1200).run("SceneComponent:SetVisibility", ring, bNewVisibility=False, bPropagateToChildren=False)
    node = g.node_of(me + "Base", U=born)
    share = div(g, age, g.get("RingLife"))
    radius = add(g, g.get("RingStart"), mul(g, sub(g, g.get("RingEnd"), g.get("RingStart")), g.op("Sqrt", A=share)))
    fade = sub(g, 1.0, share)
    g.run("SceneComponent:K2_SetWorldLocation", ring, NewLocation=g.op("Add_VectorVector", A=pp.out(node, "Where"),
                                                                        B=g.op("MakeVector", X=0.0, Y=0.0, Z=2.0)),
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetWorldScale3D", ring, NewScale=g.op("MakeVector", X=radius, Y=radius, Z=1.0))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", ring, DataIndex=0, Value=mul(g, g.get("RingGlow"), mul(g, fade, fade)))
    show(g, ring)


def field(g, index):
    return g.item(g.get("LandedRow"), index)


def read_landed(bp, me):
    """ReadLanded (every READ_EVERY s): the launcher's `rf-landed window caughtMs body|bones x y z yaw` row, or none."""
    g, _ = pp.function(bp, "ReadLanded")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now(g), B=g.get("ReadAt")))
    g.set("ReadAt", add(g, now(g), READ_EVERY))
    g.set("LandedWindow", -1)
    g.set("LandedPhase", "")
    g.run(me + "FindRoom")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Room")))
    g.branch(g.get("Joined", RC, g.get("Room")))
    packet = g.get("Previous", RC, g.get("Room"))
    start = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\nrf-landed\t", bUseCase=True, bSearchFromEnd=False, StartPosition=0)
    g.branch(g.op("GreaterEqual_IntInt", A=start, B=0))
    first = g.op("Add_IntInt", A=start, B=1)
    end = g.pure(S + "FindSubstring", SearchIn=packet, Substring="\n", bUseCase=True, bSearchFromEnd=False, StartPosition=first)
    total = g.pure(S + "Len", S=packet)
    length = g.op("Subtract_IntInt", A=g.op("SelectInt", A=total, B=end, bPickA=g.op("Less_IntInt", A=end, B=0)), B=first)
    line = g.pure(S + "GetSubstring", SourceString=packet, StartIndex=first, Length=length)
    g.set("LandedRow", g.pure(S + "ParseIntoArray", SourceString=line, Delimiter="\t", CullEmptyStrings=False))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("LandedRow")), B=8))
    number = lambda i: g.pure(S + "Conv_StringToDouble", InString=field(g, i))  # noqa: E731
    g.set("LandedAt", g.op("MakeVector", X=number(4), Y=number(5), Z=number(6)))
    g.set("LandedYaw", number(7))
    g.set("LandedPhase", field(g, 3))
    g.set("LandedWindow", g.pure(S + "Conv_StringToInt", InString=field(g, 1)))


def roll_side(bp):
    """RollSide: src/shark.js update turns the carcass's grey back away from the river: the side of the river the landing
    pose lies on (from the nearest centre-line vertex) against the shark's own +x (cos yaw, sin yaw in Unreal)."""
    g, _ = pp.function(bp, "RollSide")
    key = g.pure(S + "Concat_StrStr", A=g.pure(S + "Conv_VectorToString", InVec=g.get("LandedAt")),
                 B=g.pure(S + "Conv_DoubleToString", InDouble=g.get("LandedYaw")))
    g.branch(g.pure(S + "NotEqual_StrStr", A=key, B=g.get("RolledFor")))
    g.set("RolledFor", key)
    g.set("Nearest", 1.0e12)
    g.set("NearestIndex", 0)
    point, i, done = g.loop(g.get("RiverPoints"))
    d = g.op("Vector_Distance2D", V1=point, V2=g.get("LandedAt"))
    closer = g.op("Less_DoubleDouble", A=d, B=g.get("Nearest"))
    g.set("NearestIndex", g.op("SelectInt", A=i, B=g.get("NearestIndex"), bPickA=closer))
    g.set("Nearest", g.op("FMin", A=d, B=g.get("Nearest")))
    e = g.fork(done, 500)
    v = e.item(e.get("RiverPoints"), e.get("NearestIndex"))
    n = e.item(e.get("RiverNormals"), e.get("NearestIndex"))
    off = e.op("Subtract_VectorVector", A=e.get("LandedAt"), B=v)
    side = e.op("Dot_VectorVector", A=e.op("MakeVector", X=e.op("BreakVector", InVec=off, result="X"), Y=e.op("BreakVector", InVec=off, result="Y"), Z=0.0), B=n)
    e.set("Away", e.op("SelectFloat", A=1.0, B=-1.0, bPickA=e.op("GreaterEqual_DoubleDouble", A=side, B=0.0)))
    rad = e.op("DegreesToRadians", A=e.get("LandedYaw"))
    across = e.op("Dot_VectorVector", A=e.op("MakeVector", X=e.op("Cos", A=rad), Y=e.op("Sin", A=rad), Z=0.0), B=n)
    e.set("RollRight", e.op("Greater_DoubleDouble", A=mul(e, across, e.get("Away")), B=0.0))  # (> 0: the web rolls -1.05)


def step_landed(bp, me):
    """StepLanded: the carcass for the body phase, the skeleton for the bones phase, at the launcher's landing pose."""
    g, _ = pp.function(bp, "StepLanded")
    hide(g, "CarcassLeft", "CarcassRight", "Bones")
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("LandedWindow"), B=0))
    is_body = g.pure(S + "EqualEqual_StrStr", A=g.get("LandedPhase"), B="body")
    is_bones = g.pure(S + "EqualEqual_StrStr", A=g.get("LandedPhase"), B="bones")
    bones = g.branch(is_body)
    g.run(me + "RollSide")
    left = g.branch(g.get("RollRight"))
    place(g, g.get("CarcassRight"), g.get("LandedAt"), g.get("LandedYaw"))
    show(g, g.get("CarcassRight"))
    lg = g.fork(left, 700)
    place(lg, lg.get("CarcassLeft"), lg.get("LandedAt"), lg.get("LandedYaw"))
    show(lg, lg.get("CarcassLeft"))
    b = g.fork(bones, 900)
    b.branch(is_bones)
    place(b, b.get("Bones"), b.get("LandedAt"), b.get("LandedYaw"))
    show(b, b.get("Bones"))


def place_target(bp):
    """PlaceTarget: the controller at the shark on the water line while Shark.near would find it, else far away."""
    g, _ = pp.function(bp, "PlaceTarget")
    o = g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("FinBase"))
    up = g.op("BooleanAND", A=g.get("Swimming"), B=g.op("Greater_DoubleDouble", A=g.get("Show"), B=TARGET_SHOW))
    where = g.op("SelectVector", A=g.op("MakeVector", X=pp.out(o, "X"), Y=pp.out(o, "Y"), Z=g.get("Water")),
                 B=g.op("MakeVector", X=TARGET_AWAY[0], Y=TARGET_AWAY[1], Z=TARGET_AWAY[2]), bPickA=up)
    g.run("Actor:K2_SetActorLocation", NewLocation=where, bSweep=False, bTeleport=True)


def controller(folder, sky_class):
    path = folder + "/" + NAME
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + path)
    me = pp.class_path(path) + ":"
    room = BP.get_object_reference_type(u.load_class(None, RC))
    pp.variables(bp, {k: (room if v is None else v) for k, v in VARS.items()})
    for prop in VARS:
        BP.set_blueprint_variable_instance_editable(bp, prop, True)
    river_fish_catch.find_room(bp)
    read_clock(bp, sky_class)
    river_at(bp)
    base(bp, me)
    hide_swim(bp)
    step_swim(bp, me)
    read_landed(bp, me)
    roll_side(bp)
    step_landed(bp, me)
    place_target(bp)
    g, _ = pp.function(bp, "Advance")
    g.run(me + "ReadClock")
    g.run(me + "ReadLanded")
    g.run(me + "StepSwim")
    g.run(me + "StepLanded")
    g.run(me + "PlaceTarget")
    events = pp.events(bp)
    pp.event(events, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    events.set("Sky", events.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    events.set("LandedWindow", -1)
    events.run(me + "HideSwim")
    pp.event(events, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    events.run(me + "Advance")
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def part(spawner, mesh, label, tag, draw):
    actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -100000), u.Rotator())
    actor.set_actor_label(label)
    actor.tags = [u.Name(TAG), u.Name(tag)]
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name("NoCollision")
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", False)
    comp.set_cull_distance(draw)
    comp.set_visibility(False)
    return comp


def build(spec, folder, spawner, meshes, ring_mesh):
    """The controller and its parts in the site level. `meshes`: node -> static mesh (river_fish.meshes_in)."""
    if not spec:
        return
    if spec.get("version") != 1:
        raise RuntimeError("Export site.riverFish.shark again (#2965)")
    sky_class = u.load_class(None, SKY)
    cls = controller(folder, sky_class)
    n, draw = spec["nodes"], float(spec["drawDistanceCm"])
    comps = {key: part(spawner, meshes[n[key]], f"River shark {key}", f"river-shark:{key}", draw)
             for key in ("fin", "body", "wake", "carcassLeft", "carcassRight", "bones")}
    rings = [part(spawner, ring_mesh, f"River shark ring {i}", "river-shark:ring", draw) for i in range(RING_SLOTS)]
    w, r = spec["windows"], spec["river"]
    shark = spawner.spawn_actor_from_class(cls, u.Vector(0, 0, 0), u.Rotator())
    shark.set_actor_label("River shark")
    shark.tags = [u.Name(TAG), u.Name("river-shark:controller")]
    shark.root_component.set_mobility(u.ComponentMobility.MOVABLE)  # (PlaceTarget moves it)
    shark.set_editor_properties({
        "Fin": comps["fin"], "Body": comps["body"], "Wake": comps["wake"], "Rings": rings,
        "CarcassLeft": comps["carcassLeft"], "CarcassRight": comps["carcassRight"], "Bones": comps["bones"],
        "Starts": [float(v) for v in w["start"]], "Ends": [float(v) for v in w["end"]], "Centres": [float(v) for v in w["c"]],
        "Halves": [float(v) for v in w["half"]], "Phases": [float(v) for v in w["ph"]], "SidePhases": [float(v) for v in w["ph2"]],
        "RingPhases": [float(v) for v in w["ringPhase"]],
        "RiverS": [float(v) for v in r["s"]], "RiverPoints": [u.Vector(x, y, 0) for x, y in r["cm"]],
        "RiverNormals": [u.Vector(x, y, 0) for x, y in r["normal"]], "RiverHalf": [float(v) for v in r["halfWidthM"]],
        "WaterZero": float(r["waterAtZeroCm"]), "FallCm": float(r["fallPerM"]) * 100.0, "Period": float(spec["periodS"]),
        "Pass": float(spec["passS"]), "Side": float(spec["side"]), "Edge": float(spec["edgeM"]), "Ramp": float(spec["rampS"]),
        "SwayRadians": float(spec["sway"][0]), "SwayRate": float(spec["sway"][1]), "FinHeight": float(spec["finHeightCm"]),
        "FinSink": float(spec["finSinkCm"]), "BodyTop": float(spec["bodyTopCm"]), "BodyAhead": float(spec["bodyAheadCm"]),
        "RingEvery": float(spec["ring"]["every"]), "RingLife": float(spec["ring"]["life"]), "RingStart": float(spec["ring"]["r"][0]),
        "RingEnd": float(spec["ring"]["r"][1]), "RingGlow": float(spec["ring"]["glow"]), "WakeFull": float(spec["wake"]["speedFull"]),
        "Window": -1, "LandedWindow": -1})
    u.log(f"LUNDEN_RIVER_SHARK_OK {len(w['start'])} windows, {len(r['s'])} river vertices, {len(comps) + len(rings)} parts")
