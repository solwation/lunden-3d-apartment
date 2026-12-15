"""#2637: take the desk sheet, tape it up on a wall, move it and take it down again in Unreal.

Built into BPC_LundenDrawings by build_drawings.py (the viewer already knows every taped drawing). TryUse() is the
player's use (E or pad X, polled by the component's tick like the web's single use key):

- hand free, aiming at the Sovrum 3 desk: the sheet goes into the view (a synthetic crayon picture in a render target;
  the desk's drawing mode is not ported yet) and a fresh sheet lies on the desk;
- holding a sheet, aiming at a valid wall: it is taped up there at once (local first) and sent to the launcher's
  drawing bridge as the web's PUT /drawings/<id> (a new sheet with its PNG, a moved one without an image);
- hand free, aiming at a taped drawing: it comes down into the view (src/posters.js take down keeps its id);
- holding a drawing taken down, aiming at the desk: it is removed from the shared world (DELETE /drawings/<id>).

#2638: the fridge's and the freezer's doors count as surfaces too (src/posters.js spot: the door first). A drawing
taped there is attached to the door's pivot, so it swings with the door, and is sent with `surface` fridge/freezer and
its `pos` and `normal` in the door's frame, as the web's tape() writes them.

The spot check follows Posters.spot()/flat(): an upright surface (|normal z| <= 0.08) in HOLD.reach whose nine
probes over the sheet all meet the same component at the same depth (no door leaf, window, edge or switch under it).
#2855: also the web's other rules. A "wall" spot must lie within DRAWING.wallGap of a wall outline of its level
(Posters.onWall; a flat cabinet side is no wall), the underside of the top bunk (posterCeiling, #199) takes a drawing
with its top towards the viewer, at most DRAWING.maxPosted are up ("Det får inte plats fler teckningar – släng en
först"), and the drawing's level is the one it is on. A change the Worker cannot take now is sent again by the
launcher's DrawingBridge (local first, src/cloud.js).
"""
import unreal as u

import player_parts as pp
from build_network import join
from build_network_peers import local_value

S = "KismetStringLibrary:"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
M = "BlueprintMapLibrary:"
R = "KismetRenderingLibrary:"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"

# src/config.js DRAWING and HOLD (metres there, centimetres here); level 1's floor is LEVELS[1].floor = 3.25 m.
DESK = (193.0, 85.5, 325.0 + 76.0 + 0.2)  # DRAWING.x, DRAWING.z, LEVELS[1].floor + 0.76 + 0.002
SHEET = (42.0, 29.7)  # DRAWING.w, DRAWING.h
PIXELS = (840, 594)  # DRAWING.px and px * h / w
REACH = 220.0  # HOLD.reach
LIFT, STEP = 0.3, 0.06  # DRAWING.lift, DRAWING.step
TILT = 0.0698  # DRAWING.tilt: 4 degrees, in radians
HELD = (42.0, 5.0, -17.0)  # DRAWING.held (x right .05, y up -.17, z -.42 forward) in the camera's X forward frame
HELD_SCALE = 0.62  # HeldDrawing's plane is 0.62 of the sheet
CRAYONS = ["#d8312e", "#f08a24", "#f2cf2b", "#43a047", "#2f6fd6", "#7b4bc4", "#f27bb3", "#8a5a3c", "#222222"]  # D.colors
CRAYON_WIDTH = 9  # DRAWING.width
PAPER = "#fbfaf5"  # Drawing.clear()
# Our picks (assumptions): how far across the view ray the desk sheet or a taped drawing still counts as aimed at.
DESK_RADIUS, AIM_RADIUS = 25.0, 18.0
# A synthetic picture (canvas pixels): a house, its roof, a door and a sun with rays.
STROKES = [((180, 520), (180, 300)), ((180, 300), (460, 300)), ((460, 300), (460, 520)), ((140, 520), (720, 520)),
           ((150, 310), (320, 170)), ((320, 170), (490, 310)), ((290, 520), (290, 420)), ((290, 420), (350, 420)),
           ((350, 420), (350, 520)), ((640, 110), (700, 110)), ((670, 80), (670, 140)), ((628, 70), (712, 150)),
           ((628, 150), (712, 70))]

FUNCTIONS = ("Paint", "Now", "Look", "AimedDesk", "AimedDrawing", "Probe", "OnDoorFront", "FindSpot", "Send", "TakeSheet",
             "TapeUp", "TakeDown", "PutBack", "HandFree", "TryUse", "OnWall", "LevelAt")
FULL_TEXT = "Det får inte plats fler teckningar – släng en först"  # main.js posterSpot.full


def linear(hex_colour):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(*(channel(int(hex_colour[i:i + 2], 16)) for i in (1, 3, 5)), 1.0)


def escaped(text):
    """The launcher's PresencePacket.Row escaping for literal parts of a request packet (inside a quoted CSV field)."""
    for plain, escape in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escape)
    return text.replace('"', '""')


def variables(drawing_type):
    rt = pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class())
    colour = pp.BP.get_struct_type(u.LinearColor.static_struct())
    prim = pp.BP.get_object_reference_type(u.PrimitiveComponent.static_class())
    return {"Sheet": rt, "Blank": rt, "Crayons": pp.array(colour), "Paper": colour, "DeskSheet": drawing_type,
            "HeldFigure": drawing_type, "Holding": pp.BOOL, "HeldId": pp.STRING, "HeldImage": pp.STRING,
            "LocalUpdated": pp.BP.get_map_type(pp.STRING, pp.REAL), "Removed": pp.array(pp.STRING),
            "Eye": pp.VEC, "Ahead": pp.VEC, "HitDistance": pp.REAL, "HitComponent": prim, "HitActor": pp.BP.get_object_reference_type(u.Actor.static_class()), "Normal": pp.VEC, "Right": pp.VEC, "Spot": pp.VEC,
            "Aimed": pp.STRING, "AimedAlong": pp.REAL, "Tapes": pp.INT, "PutCount": pp.INT, "DeleteCount": pp.INT,
            "WriteNumber": pp.INT, "Stamp": pp.STRING, "Rot": pp.REAL, "Far": pp.VEC, "Traced": pp.BOOL, "Fresh": pp.BOOL,
            "Surface": pp.STRING, "SpotDoor": pp.BP.get_object_reference_type(u.Actor.static_class()),
            "WirePos": pp.VEC, "WireNormal": pp.VEC,
            # #2855 (build_drawings.py sets them from measurements.json interaction.drawings and plan.levels)
            "WallA": pp.array(pp.VEC), "WallB": pp.array(pp.VEC), "WallGap": pp.REAL, "MaxPosted": pp.INT,
            "CeilingKeys": pp.array(pp.STRING), "LevelFloors": pp.array(pp.REAL), "Ceiling": pp.BOOL, "Top": pp.VEC,
            "SpotLevel": pp.INT, "Full": pp.BOOL, "Refusal": pp.STRING, "Near": pp.BOOL}


def clear(g, name):
    """Set an object variable to none (a Set node with its pin left empty)."""
    g.step(g.at(g.g.add_set_member_variable_node(name)))


def literal(colour):
    return f"(R={colour.r:.6f},G={colour.g:.6f},B={colour.b:.6f},A=1.000000)"


def vec(g, v):
    return g.op("MakeVector", X=v[0], Y=v[1], Z=v[2])


def xyz(g, vector):
    node = g.call("KismetMathLibrary:BreakVector")
    pp.feed(node, "InVec", vector)
    return [pp.out(node, k) for k in "XYZ"]


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def number(g, value):
    return g.pure(S + "Conv_DoubleToString", InDouble=value)


def web_triple(g, vector, scale):
    """A web [x, y, z] JSON array from an Unreal vector: web y is Unreal Z, web z is Unreal Y (metres = cm * scale)."""
    x, y, z = xyz(g, g.op("Multiply_VectorFloat", A=vector, B=scale))
    return join(g, ["[", number(g, x), ",", number(g, z), ",", number(g, y), "]"])


def typed_literals(original):
    """Graph.op with number literals as typed pins: a promotable operator (vector * float, double + double, int % int)
    drops a literal set on a wildcard pin, so a constant goes in through Conv_StringTo* (as build_flashlight.py does)."""
    def op(self, name, **args):
        if not name.startswith(("Make", "Random", "Select")):
            for key, value in list(args.items()):
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    continue
                whole = isinstance(value, int) and ("_IntInt" in name or name == "Max")
                args[key] = (self.pure(S + "Conv_StringToInt", InString=str(value)) if whole else
                             self.pure(S + "Conv_StringToDouble", InString=repr(float(value))))
        return original(self, name, **args)
    return op


def build(bp, me, drawing_path, door_tags):
    original = pp.Graph.op
    pp.Graph.op = typed_literals(original)
    try:
        _build(bp, me, drawing_path, door_tags)
    finally:
        pp.Graph.op = original


def _build(bp, me, drawing_path, door_tags):
    image = pp.class_path(drawing_path) + ":"
    hand_class = u.load_class(None, pp.class_path(HAND)) if pp.ASSETS.does_asset_exist(HAND) else None
    door_class = u.load_class(None, pp.class_path(DOOR))

    def camera(g):
        return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)

    # Paint(): a fresh sheet in Sheet, the next crayon's synthetic picture; the Blank desk sheet once.
    g, _ = pp.function(bp, "Paint")
    # The colours are set in the graph: the controller's component template does not take new class defaults.
    g.set("Paper", literal(linear(PAPER)))
    filled = g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Crayons")), B=0))
    for c in CRAYONS:
        g.run(A + "Array_Add", TargetArray=g.get("Crayons"), NewItem=literal(linear(c)))
    joined = g.g.add_branch_node()
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(filled, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    made = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Sheet"))))
    for name in ("Sheet", "Blank"):
        target = g.pure(R + "CreateRenderTarget2D", Width=PIXELS[0], Height=PIXELS[1], Format="RTF_RGBA8_SRGB")
        g.set(name, target)
    g.run(R + "ClearRenderTarget2D", TextureRenderTarget=g.get("Blank"), ClearColor=g.get("Paper"))
    joined = g.g.add_branch_node()  # both ways on: the targets exist now
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(made, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    g.run(R + "ClearRenderTarget2D", TextureRenderTarget=g.get("Sheet"), ClearColor=g.get("Paper"))
    begin = g.node_of(R + "BeginDrawCanvasToRenderTarget", TextureRenderTarget=g.get("Sheet"))
    canvas = pp.out(begin, "Canvas")
    # #2724: without a renderer (-nullrhi) the sheet has no resource and Begin gives no canvas: no strokes, just the end
    blank = g.branch(g.pure(K + "IsValid", Object=canvas))
    crayons = g.get("Crayons")
    colour = g.item(crayons, g.op("Percent_IntInt", A=g.get("Tapes"), B=len(CRAYONS)))
    for (ax, ay), (bx, by) in STROKES:
        g.run("Canvas:K2_DrawLine", target=canvas, ScreenPositionA=g.op("MakeVector2D", X=ax, Y=ay),
              ScreenPositionB=g.op("MakeVector2D", X=bx, Y=by), Thickness=CRAYON_WIDTH, RenderColor=colour)
    joined = g.g.add_branch_node()  # both ways on: the draw is closed and the tape counted either way
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(blank, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    g.run(R + "EndDrawCanvasToRenderTarget", Context=pp.out(begin, "Context"))
    g.set("Tapes", g.op("Add_IntInt", A=g.get("Tapes"), B=1))

    # Now(): Stamp = milliseconds since 1970 as text (the web's Date.now()).
    g, _ = pp.function(bp, "Now")
    now = g.pure("KismetMathLibrary:UtcNow")
    seconds = g.pure(S + "Conv_Int64ToString", InInt=g.op("ToUnixTimestamp", Time=now))
    millis = g.pure(S + "RightChop", SourceString=g.pure(S + "Conv_IntToString",
                    InInt=g.op("Add_IntInt", A=g.op("GetMillisecond", A=now), B=1000)), Count=1)
    g.set("Stamp", join(g, [seconds, millis]))

    # Look(): the view ray and its first blocking hit in reach.
    g, _ = pp.function(bp, "Look")
    cam = camera(g)
    g.set("Eye", g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    g.set("Ahead", g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam)))
    g.set("Far", g.op("Add_VectorVector", A=g.get("Eye"), B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=REACH)))
    far = g.get("Far")
    # (as BPC_LundenHand's Look: a ray from inside the player's capsule does not meet the capsule)
    trace = g.node_of(K + "LineTraceSingle", Start=g.get("Eye"), End=far, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    found = pp.out(trace, "ReturnValue")
    g.set("Traced", found)
    g.set("HitDistance", g.op("SelectFloat", A=pp.out(hit, "Distance"), B=REACH, bPickA=found))
    g.set("HitComponent", pp.out(hit, "HitComponent"))
    g.set("HitActor", pp.out(hit, "HitActor"))
    g.set("Normal", g.op("SelectVector", A=pp.out(hit, "ImpactNormal"), B=g.op("MakeVector", X=0, Y=0, Z=1), bPickA=found))
    g.set("Spot", pp.out(hit, "ImpactPoint"))

    def across(h, point, radius, limit):
        rel = h.op("Subtract_VectorVector", A=point, B=h.get("Eye"))
        along = h.op("Dot_VectorVector", A=rel, B=h.get("Ahead"))
        side = h.op("VSize", A=h.op("Subtract_VectorVector", A=rel, B=h.op("Multiply_VectorFloat", A=h.get("Ahead"), B=along)))
        return along, both(h, h.op("InRange_FloatFloat", Value=along, Min=0, Max=limit, InclusiveMin=True, InclusiveMax=True),
                           h.op("Less_DoubleDouble", A=side, B=radius))

    # AimedDesk() -> Aims: the desk sheet is under the view, not behind the first hit.
    g, _ = pp.function(bp, "AimedDesk", [], [("Aims", pp.BOOL)])
    _, ok = across(g, vec(g, DESK), DESK_RADIUS, g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=DESK_RADIUS))
    g.ret(Aims=ok)

    # AimedDrawing(): Aimed = the id of the nearest taped drawing under the view ("" none).
    g, _ = pp.function(bp, "AimedDrawing")
    g.set("Aimed", "")
    g.set("AimedAlong", REACH)
    keys = pp.out(g.node_of(M + "Map_Keys", TargetMap=g.get("Drawings")), "Keys")
    key, _, _ = g.loop(keys)
    figure = pp.out(g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=key), "Value")
    g.branch(g.pure(K + "IsValid", Object=figure))
    along, ok = across(g, g.pure("Actor:K2_GetActorLocation", target=figure), AIM_RADIUS,
                       g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=5))
    g.branch(both(g, ok, g.op("Less_DoubleDouble", A=along, B=g.get("AimedAlong"))))
    g.set("AimedAlong", along)
    g.set("Aimed", key)

    # Probe(Offset) -> Flat: a short ray into the surface at Spot + Offset meets HitComponent 3 cm in (+-0.6).
    g, p = pp.function(bp, "Probe", [("Offset", pp.VEC)], [("Flat", pp.BOOL)])
    start = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=g.get("Spot"), B=p["Offset"]),
                 B=g.op("Multiply_VectorFloat", A=g.get("Normal"), B=3.0))
    end = g.op("Subtract_VectorVector", A=start, B=g.op("Multiply_VectorFloat", A=g.get("Normal"), B=6.0))
    trace = g.node_of(K + "LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=True,
                      DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    same = g.op("EqualEqual_ObjectObject", A=pp.out(hit, "HitComponent"), B=g.get("HitComponent"))
    depth = g.op("NearlyEqual_FloatFloat", A=pp.out(hit, "Distance"), B=3.0, ErrorTolerance=0.6)
    g.ret(Flat=both(g, pp.out(trace, "ReturnValue"), same, depth))

    # OnDoorFront(UseTag) -> Inside: Spot lies on the door's use box (its steel slab, #2814), 1.5 cm round it.
    g, p = pp.function(bp, "OnDoorFront", [("UseTag", pp.STRING)], [("Inside", pp.BOOL)])
    uses = local_value(g, "Uses", pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())),
                       g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.pure(S + "Conv_StringToName", InString=p["UseTag"])))
    none = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=uses), B=0))
    g.fork(none, 300).ret(Inside=False)
    comp = g.pure("Actor:GetComponentByClass", target=g.item(uses, 0), ComponentClass="/Script/Engine.BoxComponent")
    node = g.g.create_node_from_name("Utilities|Casting|CastToActorComponent", u.Vector2D(0, 0), [])
    if not node or not g.g.retarget_node_class(node, u.ActorComponent.static_class(), u.BoxComponent.static_class()):
        raise RuntimeError("Could not cast to a box")
    g.step(node)
    pp.link(comp, pp.inp(node, "Object"))
    g.fork(pp.out(node, "CastFailed"), 500).ret(Inside=False)
    box = pp.cast_out(node)
    extent = g.op("Add_VectorVector", A=g.pure("BoxComponent:GetUnscaledBoxExtent", target=box), B=g.op("MakeVector", X=1.5, Y=1.5, Z=1.5))
    g.ret(Inside=g.op("IsPointInBoxWithTransform", Point=g.get("Spot"), BoxWorldTransform=g.pure("SceneComponent:K2_GetComponentToWorld", target=box),
                      BoxExtent=extent))

    # LevelAt(Z) -> Level: the storey whose floor is the highest at or below Z (20 cm slack: a skirting, the bunk)
    g, p = pp.function(bp, "LevelAt", [("Z", pp.REAL)], [("Level", pp.INT)])
    g.set("SpotLevel", 0)
    floor, k, done = g.loop(g.get("LevelFloors"))
    g.branch(g.op("LessEqual_DoubleDouble", A=floor, B=g.op("Add_DoubleDouble", A=p["Z"], B=20.0)))
    g.set("SpotLevel", k)
    g.fork(done, 400).ret(Level=g.get("SpotLevel"))

    # OnWall() -> Yes: Spot (facing Normal) lies within WallGap of a wall outline of SpotLevel that faces that way
    g, _ = pp.function(bp, "OnWall", [], [("Yes", pp.BOOL)])
    g.set("Near", False)
    a, k, done = g.loop(g.get("WallA"))
    b = g.item(g.get("WallB"), k)
    ax_, ay_, level = xyz(g, a)
    bx, by, _ = xyz(g, b)
    px, py, _ = xyz(g, g.get("Spot"))
    nx2, ny2, _ = xyz(g, g.get("Normal"))
    dx, dy = g.op("Subtract_DoubleDouble", A=bx, B=ax_), g.op("Subtract_DoubleDouble", A=by, B=ay_)
    length = g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=dx, B=dx), B=g.op("Multiply_DoubleDouble", A=dy, B=dy)))
    facing = g.op("Abs", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=dx, B=nx2), B=g.op("Multiply_DoubleDouble", A=dy, B=ny2)))
    g.branch(both(g, g.op("EqualEqual_IntInt", A=g.op("Round", A=level), B=g.get("SpotLevel")),
                  g.op("Greater_DoubleDouble", A=length, B=0.01),
                  g.op("LessEqual_DoubleDouble", A=facing, B=g.op("Multiply_DoubleDouble", A=length, B=0.1))))
    t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=px, B=ax_), B=dx),
                                                                     B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=py, B=ay_), B=dy)),
                                     B=g.op("Multiply_DoubleDouble", A=length, B=length)), Min=0.0, Max=1.0)
    ex = g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=ax_, B=g.op("Multiply_DoubleDouble", A=dx, B=t)), B=px)
    ey = g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=ay_, B=g.op("Multiply_DoubleDouble", A=dy, B=t)), B=py)
    g.branch(g.op("Less_DoubleDouble", A=g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=ex, B=ex),
                                                                B=g.op("Multiply_DoubleDouble", A=ey, B=ey))), B=g.get("WallGap")))
    g.set("Near", True)
    g.fork(done, 1400).ret(Yes=g.get("Near"))

    # FindSpot() -> Valid: Look() hit an upright, flat surface that is not a door, window or switch.
    g, _ = pp.function(bp, "FindSpot", [], [("Valid", pp.BOOL)])
    g.run(me + "Look")
    g.set("Refusal", "")
    # src/posters.js full: at most DRAWING.maxPosted up at once (main.js shows the blocked text)
    g.set("Full", g.op("GreaterEqual_IntInt", A=g.pure(M + "Map_Length", TargetMap=g.get("Drawings")), B=g.get("MaxPosted")))
    room = g.branch(g.op("Not_PreBool", A=g.get("Full")))
    r = g.fork(room, 300)
    r.set("Refusal", FULL_TEXT)
    r.ret(Valid=False)
    missed = g.branch(g.pure(K + "IsValid", Object=g.get("HitComponent")))
    g.fork(missed, 350).ret(Valid=False)
    nx, ny, nz = xyz(g, g.get("Normal"))
    # #2855: the top bunk's underside (#199): facing straight down, its material the export's posterCeiling key
    material = g.pure("KismetSystemLibrary:GetObjectName", Object=g.pure("PrimitiveComponent:GetMaterial", target=g.get("HitComponent"),
                                                                         ElementIndex=0))
    g.set("Ceiling", both(g, g.op("Less_DoubleDouble", A=nz, B=-0.9),
                          g.pure(A + "Array_Contains", TargetArray=g.get("CeilingKeys"), ItemToFind=material)))
    hit_ok = both(g, g.pure(K + "IsValid", Object=g.get("HitComponent")), g.op("Less_DoubleDouble", A=g.get("HitDistance"), B=REACH),
                  g.op("BooleanOR", A=g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=nz), B=0.08), B=g.get("Ceiling")))
    no = g.branch(hit_ok)
    g.fork(no, 400).ret(Valid=False)
    g.run(me + "LevelAt", Z=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("Spot")), "Z"))  # sets SpotLevel
    actor = g.get("HitActor")
    parent = g.pure("Actor:GetAttachParentActor", target=actor)
    itself = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=actor), ParentClass=door_class)
    doorish = g.op("BooleanOR", A=itself,
                   B=both(g, g.pure(K + "IsValid", Object=parent),
                          g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=parent), ParentClass=door_class)))
    g.set("Surface", "wall")
    clear(g, "SpotDoor")
    interactable = g.branch(g.op("Not_PreBool", A=doorish))
    # #2638: a door leaf is no place for a drawing, except the fridge's and the freezer's
    d = g.fork(interactable, 500)
    d.set("SpotDoor", parent)
    pick = d.branch(itself)
    d.set("SpotDoor", actor)
    picked = g.g.add_branch_node()
    pp.feed(picked, "Condition", True)
    pp.link(d.exec, pp.inp(picked, "execute"))
    pp.link(pick, pp.inp(picked, "execute"))
    d.exec = pp.out(picked, "then")
    resume = None
    for k, (surface, front) in enumerate(door_tags.items()):
        other = d.branch(d.pure("Actor:ActorHasTag", target=d.get("SpotDoor"), Tag="interact:" + front))
        d.set("Surface", surface)
        if resume is None:
            resume = g.g.add_branch_node()
            pp.feed(resume, "Condition", True)
        pp.link(d.exec, pp.inp(resume, "execute"))
        d = d.fork(other, 700 + 200 * k)
    clear(d, "SpotDoor")
    d.ret(Valid=False)
    # the look may meet another shape in the door's plane first (the kitchen's collision): a hit on the shut door's
    # front is still the door, as the web's spot() asks the doors first
    w = g
    for k, (surface, front) in enumerate(door_tags.items()):
        outside = w.branch(w.pure(me + "OnDoorFront", result="Inside", UseTag="storage-use:" + front))
        w.set("SpotDoor", w.pure(me + "DoorActor", result="Door", Surface=surface))
        w.set("Surface", surface)
        pp.link(w.exec, pp.inp(resume, "execute"))
        w = w.fork(outside, 1100 + 200 * k)
    pp.link(w.exec, pp.inp(resume, "execute"))
    g.exec = pp.out(resume, "then")
    # a double-sided face hit from behind can report the far side's normal: it always faces the viewer
    facing = g.op("SelectFloat", A=-1.0, B=1.0, bPickA=g.op("Greater_DoubleDouble", A=g.op("Dot_VectorVector", A=g.get("Normal"), B=g.get("Ahead")), B=0))
    ax, ay, _ = xyz(g, g.get("Ahead"))
    # on the bunk's underside the picture's top points along the screen's up, flattened: towards the viewer (posterQuat)
    g.set("Top", g.op("SelectVector", A=g.op("Normal", A=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=ax, B=-1.0),
                                                                Y=g.op("Multiply_DoubleDouble", A=ay, B=-1.0), Z=0), Tolerance=0.0001),
                      B=g.op("MakeVector", X=0, Y=0, Z=1), bPickA=g.get("Ceiling")))
    g.set("Normal", g.op("SelectVector", A=g.op("MakeVector", X=0, Y=0, Z=-1),
                         B=g.op("Multiply_VectorFloat", A=g.op("Normal", A=g.op("MakeVector", X=nx, Y=ny, Z=0), Tolerance=0.0001), B=facing),
                         bPickA=g.get("Ceiling")))
    g.set("Right", g.op("Cross_VectorVector", A=g.get("Normal"), B=g.get("Top")))
    # a wall must be one of the level's wall outlines (Posters.onWall); a door, the ceiling and the fridge are their own
    walled = g.branch(g.op("BooleanOR", A=g.op("BooleanOR", A=g.get("Ceiling"), B=g.op("Not_PreBool", A=g.pure(S + "EqualEqual_StrStr", A=g.get("Surface"), B="wall"))),
                                                B=g.pure(me + "OnWall", result="Yes")))
    g.fork(walled, 1700).ret(Valid=False)
    up = g.op("Cross_VectorVector", A=g.get("Right"), B=g.get("Normal"))
    flat = None
    for su in (-1, 0, 1):
        for sv in (-1, 0, 1):
            offset = g.op("Add_VectorVector", A=g.op("Multiply_VectorFloat", A=g.get("Right"), B=su * SHEET[0] * 0.52),
                          B=g.op("Multiply_VectorFloat", A=up, B=sv * SHEET[1] * 0.52))
            probe = pp.out(g.run(me + "Probe", Offset=offset), "Flat")
            flat = probe if flat is None else g.op("BooleanAND", A=flat, B=probe)
    g.ret(Valid=flat)

    # Send(Packet, WithImage): one request to the launcher's drawing bridge, its PNG (Sheet) first. Fire and forget:
    # the bridge answers in a response file that is not read (the local picture is already up).
    g, p = pp.function(bp, "Send", [("Packet", pp.STRING), ("WithImage", pp.BOOL)])
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("BridgePath"))))
    g.set("WriteNumber", g.get("Sequence"))
    g.set("Sequence", g.op("Add_IntInt", A=g.get("Sequence"), B=1))
    n = g.pure(S + "Conv_IntToString", InInt=g.get("WriteNumber"))
    plain = g.branch(p["WithImage"])
    g.run(R + "ExportRenderTarget", TextureRenderTarget=g.get("Sheet"), FilePath=g.get("BridgePath"),
          FileName=join(g, ["drawing-input-", n, ".png"]))
    joined = g.g.add_branch_node()
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(plain, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    table = g.get("RequestTableId")
    csv = join(g, ['Key,SourceString\n"Packet","', p["Packet"], '"\n'])
    g.branch(g.pure("KismetStringTableLibrary:ImportTableFromCSVString", TableId=table, CSVString=csv))
    g.branch(g.pure("KismetStringTableLibrary:ExportTableToCSVFile", TableId=table,
                    Filename=join(g, [g.get("BridgePath"), "/drawing-request-", n, ".csv"])))

    def hold(h, figure):
        h.run("Actor:K2_AttachToActor", target=figure, ParentActor=camera(h), LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
        h.run("Actor:K2_SetActorRelativeLocation", target=figure, NewRelativeLocation=vec(h, HELD), bSweep=False, bTeleport=True)
        facing = h.op("MakeRotFromXZ", X=h.op("MakeVector", X=0, Y=1, Z=0), Z=h.op("MakeVector", X=-1, Y=0, Z=0.35))
        h.run("Actor:K2_SetActorRelativeRotation", target=figure, NewRelativeRotation=facing, bSweep=False, bTeleport=True)
        h.run("Actor:SetActorScale3D", target=figure, NewScale3D=vec(h, (HELD_SCALE,) * 3))
        h.run(image + "SetTaped", target=figure, Taped=False, Seed=0.0)  # #2638: the tape stays behind
        h.run("Actor:SetActorHiddenInGame", target=figure, bNewHidden=False)
        h.set("HeldFigure", figure)
        h.set("Holding", True)

    def spawn(h):
        action = next(str(node) for node in h.g.list_available_nodes([])
                      if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
        node = h.named(action)
        pp.feed(node, "Class", pp.class_path(drawing_path))
        pp.feed(node, "SpawnTransform", h.op("MakeTransform", Scale="1,1,1"))
        pp.feed(node, "CollisionHandlingOverride", "AlwaysSpawn")
        h.step(node)
        return pp.out(node, "ReturnValue")

    # TakeSheet(): the desk's sheet into the view with a new id; a fresh blank sheet stays on the desk.
    g, _ = pp.function(bp, "TakeSheet")
    g.run(me + "Paint")
    figure = spawn(g)
    g.run(image + "ShowTexture", target=figure, Texture=g.get("Sheet"))
    guid = g.pure(S + "ToLower", SourceString=g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    g.set("HeldId", join(g, ["ue-", guid]))
    g.set("HeldImage", "")
    hold(g, figure)

    # TapeUp(): the held sheet onto the found spot (FindSpot), up at once and sent as the web's PUT.
    g, _ = pp.function(bp, "TapeUp")
    g.run(me + "Now")
    count = g.pure(M + "Map_Length", TargetMap=g.get("Drawings"))
    lift = g.op("Add_DoubleDouble", A=LIFT, B=g.op("Multiply_DoubleDouble", A=STEP, B=g.op("Conv_IntToDouble", InInt=g.op("Percent_IntInt", A=count, B=8))))
    g.set("Spot", g.op("Add_VectorVector", A=g.get("Spot"), B=g.op("Multiply_VectorFloat", A=g.get("Normal"), B=lift)))
    g.set("Rot", g.op("RandomFloatInRange", Min=-TILT, Max=TILT))
    up = g.op("Cross_VectorVector", A=g.get("Right"), B=g.get("Normal"))
    turned = g.op("Add_VectorVector", A=g.op("Multiply_VectorFloat", A=g.get("Right"), B=g.op("Cos", A=g.get("Rot"))),
                  B=g.op("Multiply_VectorFloat", A=up, B=g.op("Sin", A=g.get("Rot"))))
    figure = g.get("HeldFigure")
    g.run("Actor:K2_DetachFromActor", target=figure, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:SetActorScale3D", target=figure, NewScale3D="1,1,1")
    # kept: HeldImage changes below, and a pure IsEmpty would be evaluated again at the Send
    g.set("Fresh", g.pure(S + "IsEmpty", InString=g.get("HeldImage")))
    fresh = g.get("Fresh")
    moved = g.branch(fresh)
    local = join(g, [g.get("BridgePath"), "/drawing-local-", g.get("HeldId"), ".png"])
    g.run(R + "ExportRenderTarget", TextureRenderTarget=g.get("Sheet"), FilePath=g.get("BridgePath"),
          FileName=join(g, ["drawing-local-", g.get("HeldId"), ".png"]))
    g.set("HeldImage", local)
    joined = g.g.add_branch_node()
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(moved, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    seed = g.pure(S + "Conv_StringToDouble", InString=g.get("Stamp"))
    g.run(image + "SetDrawing", target=figure, ImagePath=g.get("HeldImage"), Location=g.get("Spot"), Right=turned, Normal=g.get("Normal"),
          Seed=seed)
    g.set("WirePos", g.get("Spot"))
    g.set("WireNormal", g.get("Normal"))
    # #2638: on the fridge or freezer door it rides on the door, and the web keeps it in the door's frame
    walled = g.branch(g.pure(K + "IsValid", Object=g.get("SpotDoor")))
    frame = g.pure("Actor:GetTransform", target=g.get("SpotDoor"))
    g.run("Actor:K2_AttachToActor", target=figure, ParentActor=g.get("SpotDoor"), LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.set("WirePos", g.op("InverseTransformLocation", T=frame, Location=g.get("Spot")))
    g.set("WireNormal", g.op("InverseTransformDirection", T=frame, Direction=g.get("Normal")))
    joined = g.g.add_branch_node()
    pp.feed(joined, "Condition", True)
    pp.link(g.exec, pp.inp(joined, "execute"))
    pp.link(walled, pp.inp(joined, "execute"))
    g.exec = pp.out(joined, "then")
    g.run(M + "Map_Add", TargetMap=g.get("Drawings"), Key=g.get("HeldId"), Value=figure)
    g.run(M + "Map_Add", TargetMap=g.get("LocalUpdated"), Key=g.get("HeldId"),
          Value=g.pure(S + "Conv_StringToDouble", InString=g.get("Stamp")))
    stamp = g.get("Stamp")
    packet = join(g, [escaped("put\t{" + '"id":"'), g.get("HeldId"), escaped('","surface":"'), g.get("Surface"),
                      escaped('","level":'), g.pure(S + "Conv_IntToString", InInt=g.get("SpotLevel")), escaped(',"pos":'),
                      web_triple(g, g.get("WirePos"), 0.01), escaped(',"normal":'), web_triple(g, g.get("WireNormal"), 1.0),
                      escaped(',"rot":'), number(g, g.get("Rot")), escaped(',"time":'), stamp, escaped(',"updated":'), stamp,
                      g.op("SelectString", A=join(g, [escaped(',"up":'), web_triple(g, g.get("Top"), 1.0)]), B="", bPickA=g.get("Ceiling")), "}"])
    g.run(me + "Send", Packet=packet, WithImage=fresh)
    g.set("PutCount", g.op("Add_IntInt", A=g.get("PutCount"), B=1))
    g.set("Holding", False)
    g.set("HeldFigure", None)

    # TakeDown(): the aimed taped drawing into the view; it keeps its id and image (a move sends no new image).
    g, _ = pp.function(bp, "TakeDown")
    # kept in HeldFigure first: a pure Map_Find would be evaluated again after the Map_Remove below
    g.set("HeldFigure", pp.out(g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=g.get("Aimed")), "Value"))
    figure = g.get("HeldFigure")
    g.branch(g.pure(K + "IsValid", Object=figure))
    g.set("HeldId", g.get("Aimed"))
    g.set("HeldImage", g.get("SourceImage", pp.class_path(drawing_path), figure))
    g.run(M + "Map_Remove", TargetMap=g.get("Drawings"), Key=g.get("Aimed"))
    hold(g, figure)

    # PutBack(): at the desk. A drawing taken down from a wall is thrown away for everyone (DELETE); a fresh sheet
    # just lies down again.
    g, _ = pp.function(bp, "PutBack")
    g.run("Actor:K2_DestroyActor", target=g.get("HeldFigure"))
    g.set("Holding", False)
    g.set("HeldFigure", None)
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("HeldImage"))))
    g.run(M + "Map_Remove", TargetMap=g.get("LocalUpdated"), Key=g.get("HeldId"))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Removed"), NewItem=g.get("HeldId"))
    g.run(me + "Send", Packet=join(g, [escaped("delete\t"), g.get("HeldId")]), WithImage=False)
    g.set("DeleteCount", g.op("Add_IntInt", A=g.get("DeleteCount"), B=1))

    # HandFree() -> Free: the hand (#2613) holds nothing.
    g, _ = pp.function(bp, "HandFree", [], [("Free", pp.BOOL)])
    if hand_class:
        pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
        valid = g.branch(g.pure(K + "IsValid", Object=pawn))
        g.fork(valid, 300).ret(Free=True)
        comp = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
        node = g.g.create_node_from_name("Utilities|Casting|CastToActorComponent", u.Vector2D(0, 0), [])
        if not node or not g.g.retarget_node_class(node, u.ActorComponent.static_class(), hand_class):
            raise RuntimeError("Could not cast to the hand")
        g.step(node)
        pp.link(comp, pp.inp(node, "Object"))
        g.fork(pp.out(node, "CastFailed"), 500).ret(Free=True)
        g.ret(Free=g.op("Less_IntInt", A=g.get("Held", pp.class_path(HAND), pp.cast_out(node)), B=0))
    else:
        g.ret(Free=True)

    # TryUse() -> Used
    g, _ = pp.function(bp, "TryUse", [], [("Used", pp.BOOL)])
    g.run(me + "Look")
    holding = g.branch(g.get("Holding"))
    desk = g.branch(g.pure(me + "AimedDesk", result="Aims"))
    g.run(me + "PutBack")
    g.ret(Used=True)
    h = g.fork(desk, 400)
    wall = h.branch(h.pure(me + "FindSpot", result="Valid"))
    h.run(me + "TapeUp")
    h.ret(Used=True)
    h.fork(wall, 600).ret(Used=False)
    e = g.fork(holding, 900)
    free = e.branch(e.pure(me + "HandFree", result="Free"))
    e.run(me + "AimedDrawing")
    none = e.branch(e.op("Not_PreBool", A=e.pure(S + "IsEmpty", InString=e.get("Aimed"))))
    e.run(me + "TakeDown")
    e.ret(Used=True)
    f = e.fork(none, 1100)
    away = f.branch(f.pure(me + "AimedDesk", result="Aims"))
    f.run(me + "TakeSheet")
    f.ret(Used=True)
    f.fork(away, 1300).ret(Used=False)
    e.fork(free, 1500).ret(Used=False)


def desk_sheet(g, drawing_path):
    """On begin play: the blank sheet on the desk (lying face up)."""
    image = pp.class_path(drawing_path) + ":"
    g.run(pp.class_path("/Game/Lunden/Drawings/BPC_LundenDrawings") + ":Paint")
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    node = g.named(action)
    pp.feed(node, "Class", pp.class_path(drawing_path))
    pp.feed(node, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(node, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(node)
    figure = pp.out(node, "ReturnValue")
    g.set("DeskSheet", figure)
    g.run(image + "ShowTexture", target=figure, Texture=g.get("Blank"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=figure, NewLocation=vec(g, DESK),
          NewRotation=g.op("MakeRotFromXZ", X=g.op("MakeVector", X=1, Y=0, Z=0), Z=g.op("MakeVector", X=0, Y=0, Z=1)),
          bSweep=False, bTeleport=True)
