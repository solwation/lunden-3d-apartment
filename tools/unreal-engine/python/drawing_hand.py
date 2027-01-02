"""#2637: take the desk sheet, tape it up on a wall, move it and take it down again in Unreal.

Built into BPC_LundenDrawings by build_drawings.py (the viewer already knows every taped drawing). TryUse() is the
player's use (E or pad X, polled by the component's tick like the web's single use key):

- hand free, aiming at the Sovrum 3 desk: the desk's drawing mode (#2854, src/drawing.js and main.js beginDraw): the
  view hangs over the sheet looking straight down, the mouse is free and draws crayon dabs into the desk's render
  target, 1-9 or the panel pick a crayon, "Sudda allt" clears, T or "Ta teckningen" ends with the sheet in the view
  (a fresh sheet stays on the desk), E or "Klar" ends. Leaving the mode sends the sheet as the shared desk paper (the
  web's PUT /paper, a JPEG as toDataURL('image/jpeg', 0.85)); a newer shared paper from the launcher's snapshot is put
  on the desk while the mode is off and the hand is empty (src/cloud.js pullPaper);
- holding a sheet, aiming at a valid wall: it is taped up there at once (local first) and sent to the launcher's
  drawing bridge as the web's PUT /drawings/<id> (a new sheet with its PNG, a moved one without an image);
- hand free, aiming at a taped drawing: its reading panel (#3068, main.js showPoster, poster_panel.py): S or "Släng"
  throws it away for everyone (DELETE /drawings/<id>) and it is crumpled into a paper ball and thrown (paper_ball.py),
  T or "Ta ner" brings it down into the view (src/posters.js take down keeps its id), E, Esc or × closes;
- holding a sheet, aiming at the desk: it lies on the desk again and becomes the shared paper (HeldDrawing.putBack).
  A drawing taken down is removed from the shared world first (DELETE /drawings/<id>), or, when the desk already holds
  a drawing, goes back up where it was.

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
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp


# #3336: build_network(_peers) is imported when a graph is built, not when this module loads: build_network ->
# network_events -> build_network_peers -> peer_swim -> river_frame -> build_stats -> build_drawings -> here would
# otherwise close a cycle that fails with ImportError for whichever of them a builder imports first.
# tools/unreal-engine/tests/test_builder_imports.py imports every builder to catch such cycles.


def join(*args, **kwargs):
    import build_network
    return build_network.join(*args, **kwargs)


def local_value(*args, **kwargs):
    import build_network_peers
    return build_network_peers.local_value(*args, **kwargs)


S = "KismetStringLibrary:"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
M = "BlueprintMapLibrary:"
R = "KismetRenderingLibrary:"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"

# src/config.js DRAWING and HOLD (metres there, centimetres here); level 1's floor is LEVELS[1].floor = 3.25 m.
DESK = (193.0, 85.5, 325.0 + 76.0 + 0.2)  # DRAWING.x, DRAWING.z, LEVELS[1].floor + 0.76 + 0.002
DESK_TAG = "furn_alex_l1_x193_z84"  # #3503: the desk's actor; the sheet rides on it (src/drawing.js lieOn)
SHEET_TAG = "drawing:desk-sheet"  # #3503: furniture_preview.py hides it with the desk while the desk is being moved
SHEET = (42.0, 29.7)  # DRAWING.w, DRAWING.h
PIXELS = (840, 594)  # DRAWING.px and px * h / w
EYE = 30.0  # DRAWING.eye: the drawing view hangs 0.3 m over the sheet, looking straight down with north up
PX_PER_CM = PIXELS[0] / SHEET[0]  # 20 canvas pixels per centimetre (also px * h / w over h)
EDGE = "#eeede9"  # Drawing.clear(): strokeRect rgba(0,0,0,0.05) over the paper colour
LOCAL_PAPER = "LundenDeskPaper.png"
JPEG_PAPER, JPEG_TAKEN = 85, 90  # cloud.js PUT /paper toDataURL('image/jpeg', 0.85); Drawing.take() 0.9
REACH = 220.0  # HOLD.reach
LIFT, STEP = 0.3, 0.06  # DRAWING.lift, DRAWING.step
TILT = 0.0698  # DRAWING.tilt: 4 degrees, in radians
GHOST_LIFT = LIFT + STEP * 10  # posters.js showGhost: D.lift + D.step * 10
SAY_FULL_EVERY = 2.4  # the web keeps the full-wall text while aimed; said again just inside the badge line's 2.6 s (our pick)
HELD = (42.0, 5.0, -17.0)  # DRAWING.held (x right .05, y up -.17, z -.42 forward) in the camera's X forward frame
HELD_SCALE = 0.62  # HeldDrawing's plane is 0.62 of the sheet
HELD_TURN = (-0.35, 0.06)  # HeldDrawing model.rotation.set(-0.35, 0, 0.06): the tilt about the view's x, then the roll


def held_axes():
    """#2858: HeldDrawing's plane axes in the camera's X forward, Y right, Z up frame. three.js Euler XYZ (tilt, 0, roll)
    turns the plane by Rx(tilt) Rz(roll); its width (x) and normal (z), from the web's x right, y up, z back."""
    tilt, roll = HELD_TURN
    width = (math.cos(roll), math.sin(roll) * math.cos(tilt), math.sin(roll) * math.sin(tilt))
    normal = (0.0, -math.sin(tilt), math.cos(tilt))
    ours = lambda v: (-v[2], v[0], v[1])  # noqa: E731
    return ours(width), ours(normal)


# #2858: in the hand the web shows its poster canvas, paintPoster(img, 1) (the sheet, its edge and four strips of tape
# seeded 1), stretched over the 0.62 plane of the sheet's size: the taped canvas, scaled to the sheet per axis.
HELD_CANVAS = (HELD_SCALE * 600 / 652, HELD_SCALE * 424 / 476, HELD_SCALE)  # build_drawings PAPER_PX / (PAPER_PX + 2 MARGIN_PX)
CRAYONS = ["#d8312e", "#f08a24", "#f2cf2b", "#43a047", "#2f6fd6", "#7b4bc4", "#f27bb3", "#8a5a3c", "#222222"]  # D.colors
CRAYON_WIDTH = 9  # DRAWING.width
PAPER = "#fbfaf5"  # Drawing.clear()
# Our picks (assumptions): how far across the view ray the desk sheet or a taped drawing still counts as aimed at.
DESK_RADIUS, AIM_RADIUS = 25.0, 18.0
BLANK_STEP = 12  # Drawing.isBlank() samples every 4th pixel; a 12 px grid keeps the Blueprint loop short (our pick)
BLANK_LINEAR = 0.18  # its 24 (of 765) sRGB steps off the paper colour, as a linear sum near white (our conversion)

FUNCTIONS = ("Paint", "Prepare", "Now", "Look", "DeskFrame", "AimedDesk", "AimedDrawing", "Probe", "OnDoorFront", "FindSpot", "Send",
             "TakeSheet", "TapeUp", "TakeDown", "PutBack", "HandFree", "TryUse", "OnWall", "LevelAt", "ClearDesk",
             "DeskFrom", "CopyToSheet", "IsBlank", "PixelAt", "Stroke", "PickColour", "SavePaper", "SaveLocalPaper", "CountStat", "BeginDraw", "EndDraw",
             "TakeDrawing", "DrawTick", "ApplyPaper", "LoadLocalPaper", "Rehang", "OpenPoster", "ClosePoster", "PosterTick", "ThrowPoster",
             "WhenText", "Preview", "HidePreview", "Say", "MarkHand", "OverNote")
MONTHS = "jan feb mar apr maj jun jul aug sep okt nov dec "  # main.js MONTHS, four characters apart
FULL_TEXT = "Det får inte plats fler teckningar – släng en först"  # main.js posterSpot.full
# #3074: the areas Posters.overNote keeps free, (actor tag, half width and height in cm, only while collision is on).
# The changelog note has no `area` on the web (0.1 x 0.13 m half). The post-its' plane is TODO_NOTES' block
# (src/todo.js buildTodoNotes); the web shrinks it to the notes shown, here it is the full 3 x 4 block (our pick: with
# 12 or more open issues, the usual case, they are the same).
_NOTES = json.loads((Path(__file__).resolve().parents[1] / "todo-contract.json").read_text(encoding="utf-8"))["notesConfig"]
RESERVED = (("changelog-note:paper", (10.0, 13.0), False),
            ("todo-notes:pick", tuple(50 * (_NOTES[n] * _NOTES["size"] + (_NOTES[n] - 1) * _NOTES["gap"] + 2 * _NOTES["margin"])
                                      for n in ("cols", "rows")), True))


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


V2 = pp.BP.get_struct_type(u.Vector2D.static_struct())


def variables(drawing_type, panel_class, poster_class=None, ball_class=None):
    rt = pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class())
    colour = pp.BP.get_struct_type(u.LinearColor.static_struct())
    prim = pp.BP.get_object_reference_type(u.PrimitiveComponent.static_class())
    actor = pp.BP.get_object_reference_type(u.Actor.static_class())
    drawn = {  # #2854: the desk's drawing mode and the shared paper
        "Desk": rt, "Dab": pp.BP.get_object_reference_type(u.Texture2D.static_class()), "Drawing": pp.BOOL,
        "DeskBlank": pp.BOOL, "DeskDirty": pp.BOOL, "Colour": colour, "ColourIndex": pp.INT, "Last": V2, "HasLast": pp.BOOL,
        "Down": pp.BOOL, "Pixel": V2, "PixelHit": pp.BOOL, "PaperT": pp.REAL, "DabSize": pp.REAL, "Inked": pp.BOOL,
        "CrayonSounds": pp.array(pp.BP.get_object_reference_type(u.SoundBase.static_class())), "ScratchWait": pp.REAL,
        "DrawCamera": pp.BP.get_object_reference_type(u.CameraActor.static_class()),
        "DrawPanel": pp.BP.get_object_reference_type(panel_class), "PanelAction": pp.INT, "Strokes": pp.INT,
        "PaperPuts": pp.INT, "PaperGets": pp.INT, "OriginPos": pp.VEC, "OriginRight": pp.VEC, "OriginNormal": pp.VEC,
        "OriginDoor": actor, "OriginSeed": pp.REAL}
    return {**drawn, "Sheet": rt, "Crayons": pp.array(colour), "Paper": colour, "DeskSheet": drawing_type,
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
            "Ghost": drawing_type, "PreviewShown": pp.BOOL, "FullSaidAt": pp.REAL,
            "GhostMaterial": pp.BP.get_object_reference_type(u.MaterialInterface.static_class()),
            "SpotLevel": pp.INT, "Full": pp.BOOL, "Refusal": pp.STRING, "Near": pp.BOOL, "Over": pp.BOOL,
            # #3068: the reading panel and the thrown drawings' paper balls
            "Viewing": pp.STRING, "PosterAction": pp.INT, "Throws": pp.INT,
            "PosterPanel": pp.BP.get_object_reference_type(poster_class or u.UserWidget.static_class()),
            "LastBall": pp.BP.get_object_reference_type(ball_class or u.Actor.static_class()),
            "PaperSound": pp.BP.get_object_reference_type(u.SoundBase.static_class()),
            "PaperAttenuation": pp.BP.get_object_reference_type(u.SoundAttenuation.static_class())}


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


def build(bp, me, drawing_path, door_tags, panel_path, poster_path=None, ball_path=None):
    original = pp.Graph.op
    pp.Graph.op = typed_literals(original)
    try:
        _build(bp, me, drawing_path, door_tags, panel_path, poster_path, ball_path)
    finally:
        pp.Graph.op = original


def local_paper_mode(g):
    return g.pure(S + "IsEmpty", InString=g.get("BridgePath"))


def local_paper_path(g):
    return join(g, [g.pure("BlueprintPathsLibrary:ProjectSavedDir"), LOCAL_PAPER])


def merge(g, *execs):
    """A pass-through Branch that g's own chain and every one of `execs` continue into."""
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for e in execs:
        pp.link(e, pp.inp(node, "execute"))
    return node


def _build(bp, me, drawing_path, door_tags, panel_path, poster_path=None, ball_path=None):
    image = pp.class_path(drawing_path) + ":"
    panel = pp.class_path(panel_path) + ":"
    hand_class = u.load_class(None, pp.class_path(HAND)) if pp.ASSETS.does_asset_exist(HAND) else None
    door_class = u.load_class(None, pp.class_path(DOOR))

    def camera(g):
        return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)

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

    # DeskFrame() -> At: where the desk sheet is now (#3503: on its desk, wherever that was moved); its own place at the
    # start when there is no sheet. X runs along its width, Y down the page, Z up.
    g, _ = pp.function(bp, "DeskFrame", [], [("At", pp.BP.get_struct_type(u.Transform.static_struct()))])
    none = g.branch(g.pure(K + "IsValid", Object=g.get("DeskSheet")))
    g.ret(At=g.pure("Actor:GetTransform", target=g.get("DeskSheet")))
    g.fork(none, 500).ret(At=g.op("MakeTransform", Location=vec(g, DESK), Scale="1,1,1"))

    def desk_frame(h):
        return h.pure(me + "DeskFrame", result="At")

    def desk_spot(h):
        return h.op("TransformLocation", T=desk_frame(h), Location=vec(h, (0, 0, 0)))

    # AimedDesk() -> Aims: the desk sheet is under the view, not behind the first hit.
    g, _ = pp.function(bp, "AimedDesk", [], [("Aims", pp.BOOL)])
    _, ok = across(g, desk_spot(g), DESK_RADIUS, g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=DESK_RADIUS))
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

    # OverNote() -> Over: a sheet at Spot (facing Normal) would cover the changelog note on the freezer door or the
    # fridge's issue post-its (#3074, Posters.overNote with its `reserved` area): within 8 cm in depth and overlapping
    # the area's rectangle (the web's default half size 0.1 x 0.13 m for the note, the post-it plane's size for the
    # post-its). The post-its count only while they are up: their pick box is on only while there are notes.
    g, _ = pp.function(bp, "OverNote", [], [("Over", pp.BOOL)])
    g.set("Over", False)
    actor_list = pp.array(pp.BP.get_object_reference_type(u.Actor.static_class()))
    for k, (tag, (hw, hh), shown_only) in enumerate(RESERVED):
        found = local_value(g, "Reserved" + str(k), actor_list,
                            g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
        piece, _, done = g.loop(found)
        d = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=piece), B=g.get("Spot"))
        _, _, dz = xyz(g, d)
        near = [g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=g.op("Dot_VectorVector", A=d, B=g.get("Normal"))), B=8.0),
                g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Dot_VectorVector", A=d, B=g.get("Right"))), B=SHEET[0] / 2 + hw),
                g.op("Less_DoubleDouble", A=g.op("Abs", A=dz), B=SHEET[1] / 2 + hh)]
        if shown_only:
            near.append(g.pure("Actor:GetActorEnableCollision", target=piece))
        g.branch(both(g, *near))
        g.set("Over", True)
        g = g.fork(done, 300 + 400 * k)
    g.ret(Over=g.get("Over"))

    # FindSpot() -> Valid: Look() hit an upright, flat surface that is not a door, window or switch.
    g, _ = pp.function(bp, "FindSpot", [], [("Valid", pp.BOOL)])
    g.run(me + "Look")
    g.set("Refusal", "")
    # src/posters.js full: at most DRAWING.maxPosted up at once (main.js shows the blocked text)
    g.set("Full", g.op("GreaterEqual_IntInt", A=g.pure(M + "Map_Length", TargetMap=g.get("Drawings")), B=g.get("MaxPosted")))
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
    crooked = g.branch(flat)
    g.fork(crooked, 2300).ret(Valid=False)
    # #3074: never over the changelog note or the post-its (posters.js: `ceiling || !this.overNote(...)`)
    clear_of_notes = g.branch(g.op("BooleanOR", A=g.get("Ceiling"), B=g.op("Not_PreBool", A=g.pure(me + "OverNote", result="Over"))))
    g.fork(clear_of_notes, 2400).ret(Valid=False)
    room = g.branch(g.op("Not_PreBool", A=g.get("Full")))  # posters.js: `full` is a valid spot with no room left
    r = g.fork(room, 2500)
    r.set("Refusal", FULL_TEXT)
    r.ret(Valid=False)
    g.ret(Valid=True)

    # Send(Packet, Image, Quality): one request to the launcher's drawing bridge, its picture first: Image (a render
    # target, none for a request without one) as drawing-input-<n>.jpg, written before the request (bAsync off), as
    # the web sends its canvas (toDataURL('image/jpeg', q)): within the Worker's 300 KiB however full the sheet is.
    # Fire and forget: the bridge answers in a response file that is not read (the local picture is already up).
    g, p = pp.function(bp, "Send", [("Packet", pp.STRING), ("Image", pp.BP.get_object_reference_type(u.TextureRenderTarget2D.static_class())),
                                     ("Quality", pp.INT)])
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("BridgePath"))))
    g.set("WriteNumber", g.get("Sequence"))
    g.set("Sequence", g.op("Add_IntInt", A=g.get("Sequence"), B=1))
    n = g.pure(S + "Conv_IntToString", InInt=g.get("WriteNumber"))
    plain = g.branch(g.pure(K + "IsValid", Object=p["Image"]))
    options = g.named("Utilities|Struct|MakeImageWriteOptions")
    pp.feed(options, "Format", "JPG")
    pp.feed(options, "CompressionQuality", p["Quality"])
    pp.feed(options, "bOverwriteFile", True)
    pp.feed(options, "bAsync", False)
    g.run("/Script/ImageWriteQueue.ImageWriteBlueprintLibrary:ExportToDisk", Texture=p["Image"],
          Filename=join(g, [g.get("BridgePath"), "/drawing-input-", n, ".jpg"]), Options=pp.out(options, "ImageWriteOptions"))
    merge(g, plain)
    table = g.get("RequestTableId")
    csv = join(g, ['Key,SourceString\n"Packet","', p["Packet"], '"\n'])
    g.branch(g.pure("KismetStringTableLibrary:ImportTableFromCSVString", TableId=table, CSVString=csv))
    g.branch(g.pure("KismetStringTableLibrary:ExportTableToCSVFile", TableId=table,
                    Filename=join(g, [g.get("BridgePath"), "/drawing-request-", n, ".csv"])))

    g, _ = pp.function(bp, "SaveLocalPaper")
    options = g.named("Utilities|Struct|MakeImageWriteOptions")
    pp.feed(options, "Format", "PNG")
    pp.feed(options, "bOverwriteFile", True)
    pp.feed(options, "bAsync", False)
    g.run("/Script/ImageWriteQueue.ImageWriteBlueprintLibrary:ExportToDisk", Texture=g.get("Desk"),
          Filename=local_paper_path(g), Options=pp.out(options, "ImageWriteOptions"))

    # SavePaper(): with no drawing bridge, keep the desk sheet in this game's Saved directory. Otherwise send
    # the web's PUT /paper; PaperT keeps older shared snapshots from replacing the new sheet.
    g, _ = pp.function(bp, "SavePaper")
    g.branch(g.get("DeskDirty"))
    g.set("DeskDirty", False)
    g.run(me + "CountStat", Key="drawn", Amount=1)  # Drawing.save() / onDrawn (#2876)
    shared = g.branch(local_paper_mode(g))
    g.run(me + "SaveLocalPaper")
    g = g.fork(shared, 400)
    g.run(me + "Now")
    g.set("PaperT", g.pure(S + "Conv_StringToDouble", InString=g.get("Stamp")))
    g.run(me + "Send", Packet=join(g, [escaped("put-paper\t"), g.get("Stamp")]), Image=g.get("Desk"), Quality=JPEG_PAPER)
    g.set("PaperPuts", g.op("Add_IntInt", A=g.get("PaperPuts"), B=1))

    def canvas_on(h, target):
        """Begin drawing into `target`; continues only with a canvas (none without a renderer, #2724). Returns
        (canvas, end): call end(h) once to close the draw on both ways."""
        begin = h.node_of(R + "BeginDrawCanvasToRenderTarget", TextureRenderTarget=target)
        skip = h.branch(h.pure(K + "IsValid", Object=pp.out(begin, "Canvas")))

        def end(k):
            merge(k, skip)
            k.run(R + "EndDrawCanvasToRenderTarget", Context=pp.out(begin, "Context"))
        return pp.out(begin, "Canvas"), end

    def whole(h, canvas, texture, blend="BLEND_Opaque"):
        h.run("Canvas:K2_DrawTexture", target=canvas, RenderTexture=texture, ScreenPosition=h.op("MakeVector2D", X=0, Y=0),
              ScreenSize=h.op("MakeVector2D", X=PIXELS[0], Y=PIXELS[1]), CoordinatePosition=h.op("MakeVector2D", X=0, Y=0),
              CoordinateSize=h.op("MakeVector2D", X=1, Y=1), RenderColor=literal(u.LinearColor(1, 1, 1, 1)), BlendMode=blend)

    # ClearDesk(Save): Drawing.clear(): the paper colour and its faint edge; Save sends it as the shared paper.
    g, p = pp.function(bp, "ClearDesk", [("Save", pp.BOOL)])
    g.run(R + "ClearRenderTarget2D", TextureRenderTarget=g.get("Desk"), ClearColor=g.get("Paper"))
    canvas, end = canvas_on(g, g.get("Desk"))
    g.run("Canvas:K2_DrawBox", target=canvas, ScreenPosition=g.op("MakeVector2D", X=1, Y=1),
          ScreenSize=g.op("MakeVector2D", X=PIXELS[0] - 2, Y=PIXELS[1] - 2), Thickness=2, RenderColor=literal(linear(EDGE)))
    end(g)
    g.set("DeskBlank", True)
    g.set("DeskDirty", True)
    g.branch(p["Save"])
    g.run(me + "SavePaper")

    # Prepare(): the crayons, the paper colour and the two canvases: Desk (the desk's sheet, drawn on in the drawing mode)
    # and Sheet (the one taken into the hand, copied from the desk).
    g, _ = pp.function(bp, "Prepare")
    # The colours are set in the graph: the controller's component template does not take new class defaults.
    g.set("Paper", literal(linear(PAPER)))
    filled = g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Crayons")), B=0))
    for c in CRAYONS:
        g.run(A + "Array_Add", TargetArray=g.get("Crayons"), NewItem=literal(linear(c)))
    merge(g, filled)
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Sheet"))))
    for name in ("Sheet", "Desk"):
        target = g.pure(R + "CreateRenderTarget2D", Width=PIXELS[0], Height=PIXELS[1], Format="RTF_RGBA8_SRGB")
        g.set(name, target)
    g.run(R + "ClearRenderTarget2D", TextureRenderTarget=g.get("Sheet"), ClearColor=g.get("Paper"))
    g.run(me + "ClearDesk", Save=False)
    g.set("DeskDirty", False)
    g.set("ColourIndex", 4)  # main.js pickColor(4): the blue crayon
    g.set("Colour", g.item(g.get("Crayons"), 4))

    # DeskFrom(Texture): a picture over the whole desk sheet (Drawing.restore: drawImage scaled to the canvas).
    g, p = pp.function(bp, "DeskFrom", [("Texture", pp.BP.get_object_reference_type(u.Texture.static_class()))])
    canvas, end = canvas_on(g, g.get("Desk"))
    whole(g, canvas, p["Texture"])
    end(g)

    # CopyToSheet(): the desk's drawing onto the sheet that goes into the hand (Drawing.take).
    g, _ = pp.function(bp, "CopyToSheet")
    canvas, end = canvas_on(g, g.get("Sheet"))
    whole(g, canvas, g.get("Desk"))
    end(g)

    # IsBlank() -> Blank: Drawing.isBlank(): every sampled pixel still the paper colour, give or take.
    g, _ = pp.function(bp, "IsBlank", [], [("Blank", pp.BOOL)])
    g.set("Inked", False)
    read = g.node_of(R + "ReadRenderTarget", TextureRenderTarget=g.get("Desk"), bNormalize=False)
    samples = pp.out(read, "OutSamples")
    unread = g.branch(pp.out(read, "ReturnValue"))
    g.fork(unread, 300).ret(Blank=False)
    paper = g.node_of("KismetMathLibrary:BreakColor", InColor=g.get("Paper"))
    row, rows_done = g.count(0, (PIXELS[1] - 8) // BLANK_STEP)
    column, _ = g.count(0, (PIXELS[0] - 8) // BLANK_STEP)
    y = g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=row, B=BLANK_STEP))
    x = g.op("Add_IntInt", A=4, B=g.op("Multiply_IntInt", A=column, B=BLANK_STEP))
    sample = g.op("Conv_ColorToLinearColor", InColor=g.item(samples, g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=y, B=PIXELS[0]), B=x)))
    seen = g.node_of("KismetMathLibrary:BreakColor", InColor=sample)
    off = None
    for c in "RGB":
        d = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=pp.out(seen, c), B=pp.out(paper, c)))
        off = d if off is None else g.op("Add_DoubleDouble", A=off, B=d)
    g.branch(g.op("Greater_DoubleDouble", A=off, B=BLANK_LINEAR))
    g.set("Inked", True)
    g.fork(rows_done, 900).ret(Blank=g.op("Not_PreBool", A=g.get("Inked")))

    # The desk has already been prepared. Leave its blank sheet in place if the local image is absent or unreadable.
    g, _ = pp.function(bp, "LoadLocalPaper")
    g.branch(local_paper_mode(g))
    filename = local_paper_path(g)
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=filename))
    picture = g.pure(R + "ImportFileAsTexture2D", Filename=filename)
    g.branch(g.pure(K + "IsValid", Object=picture))
    g.run(me + "DeskFrom", Texture=picture)
    g.set("DeskBlank", g.pure(me + "IsBlank", result="Blank"))

    # PixelAt() -> Hit, P: the desk canvas pixel under the mouse pointer (Drawing.pixelAt), through the drawing view.
    g, _ = pp.function(bp, "PixelAt", [], [("Hit", pp.BOOL), ("P", V2)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    mouse = g.node_of("PlayerController:GetMousePosition", target=pc)
    ray = g.node_of("PlayerController:DeprojectScreenPositionToWorld", target=pc, ScreenX=pp.out(mouse, "LocationX"),
                    ScreenY=pp.out(mouse, "LocationY"))
    frame = desk_frame(g)  # #3503: the ray in the sheet's own frame
    ox, oy, oz = xyz(g, g.op("InverseTransformLocation", T=frame, Location=pp.out(ray, "WorldLocation")))
    dx, dy, dz = xyz(g, g.op("InverseTransformDirection", T=frame, Direction=pp.out(ray, "WorldDirection")))
    down = g.op("Less_DoubleDouble", A=dz, B=-0.01)
    t = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=0.0, B=oz), B=g.op("SelectFloat", A=dz, B=-1.0, bPickA=down))
    px = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=ox, B=g.op("Multiply_DoubleDouble", A=dx, B=t)),
                                             B=-SHEET[0] / 2), B=PX_PER_CM)
    py = g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=oy, B=g.op("Multiply_DoubleDouble", A=dy, B=t)),
                                             B=-SHEET[1] / 2), B=PX_PER_CM)
    on = both(g, pp.out(mouse, "ReturnValue"), pp.out(ray, "ReturnValue"), down,
              g.op("InRange_FloatFloat", Value=px, Min=0, Max=PIXELS[0], InclusiveMin=True, InclusiveMax=True),
              g.op("InRange_FloatFloat", Value=py, Min=0, Max=PIXELS[1], InclusiveMin=True, InclusiveMax=True))
    g.ret(Hit=on, P=g.op("MakeVector2D", X=px, Y=py))

    # Stroke(A, B): Drawing.stroke(): a crayon dab line, every 1.5 px four scattered semi-transparent dabs.
    g, p = pp.function(bp, "Stroke", [("A", V2), ("B", V2)])
    a = g.node_of("KismetMathLibrary:BreakVector2D", InVec=p["A"])
    b = g.node_of("KismetMathLibrary:BreakVector2D", InVec=p["B"])
    ax, ay = pp.out(a, "X"), pp.out(a, "Y")
    sx, sy = g.op("Subtract_DoubleDouble", A=pp.out(b, "X"), B=ax), g.op("Subtract_DoubleDouble", A=pp.out(b, "Y"), B=ay)
    length = g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=sx, B=sx), B=g.op("Multiply_DoubleDouble", A=sy, B=sy)))
    steps = local_value(g, "Steps", pp.INT, g.op("Max", A=1, B=g.op("FCeil", A=g.op("Divide_DoubleDouble", A=length, B=1.5))))
    canvas, end = canvas_on(g, g.get("Desk"))
    colour = g.node_of("KismetMathLibrary:BreakColor", InColor=g.get("Colour"))
    i, steps_done = g.count(0, steps)
    f = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=i), B=g.op("Conv_IntToDouble", InInt=steps))
    x = g.op("Add_DoubleDouble", A=ax, B=g.op("Multiply_DoubleDouble", A=sx, B=f))
    y = g.op("Add_DoubleDouble", A=ay, B=g.op("Multiply_DoubleDouble", A=sy, B=f))
    g.count(0, 3)

    def spread(h):
        return h.op("Multiply_DoubleDouble", A=h.op("Subtract_DoubleDouble", A=h.op("RandomFloat"), B=0.5), B=CRAYON_WIDTH)
    # a pure random is drawn again at each use: the dab's size is kept for both its corner and its extent
    g.set("DabSize", g.op("Multiply_DoubleDouble", A=CRAYON_WIDTH, B=g.op("Add_DoubleDouble", A=0.25, B=g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=0.5))))
    half = g.op("Multiply_DoubleDouble", A=g.get("DabSize"), B=0.5)
    corner = g.op("MakeVector2D", X=g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=x, B=spread(g)), B=half),
                  Y=g.op("Subtract_DoubleDouble", A=g.op("Add_DoubleDouble", A=y, B=spread(g)), B=half))
    alpha = g.op("Add_DoubleDouble", A=0.18, B=g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=0.22))
    tint = g.op("MakeColor", R=pp.out(colour, "R"), G=pp.out(colour, "G"), B=pp.out(colour, "B"), A=alpha)
    g.run("Canvas:K2_DrawTexture", target=canvas, RenderTexture=g.get("Dab"), ScreenPosition=corner,
          ScreenSize=g.op("MakeVector2D", X=g.get("DabSize"), Y=g.get("DabSize")),
          CoordinatePosition=g.op("MakeVector2D", X=0, Y=0), CoordinateSize=g.op("MakeVector2D", X=1, Y=1),
          RenderColor=tint, BlendMode="BLEND_Translucent")
    g = g.fork(steps_done, 900)
    end(g)
    g.set("DeskBlank", False)
    g.set("DeskDirty", True)

    g.branch(both(g, g.op("Greater_DoubleDouble", A=length, B=1), g.op("LessEqual_DoubleDouble", A=g.get("ScratchWait"), B=0)))
    speed = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=length, B=30), Min=0, Max=1)
    band = g.op("Round", A=g.op("Multiply_DoubleDouble", A=speed, B=4))
    gain = g.op("Add_DoubleDouble", A=0.05, B=g.op("Multiply_DoubleDouble", A=0.08, B=speed))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("CrayonSounds"), band), Location=desk_spot(g),
          VolumeMultiplier=g.op("Multiply_DoubleDouble", A=0.6, B=gain), AttenuationSettings=g.get("PaperAttenuation"))
    g.set("ScratchWait", 0.12)

    def hold(h, figure):
        h.run(me + "MarkHand", Held=True)
        h.run("Actor:K2_AttachToActor", target=figure, ParentActor=camera(h), LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
        h.run("Actor:K2_SetActorRelativeLocation", target=figure, NewRelativeLocation=vec(h, HELD), bSweep=False, bTeleport=True)
        width, normal = held_axes()
        facing = h.op("MakeRotFromXZ", X=vec(h, width), Z=vec(h, normal))
        h.run("Actor:K2_SetActorRelativeRotation", target=figure, NewRelativeRotation=facing, bSweep=False, bTeleport=True)
        h.run("Actor:SetActorScale3D", target=figure, NewScale3D=vec(h, HELD_CANVAS))
        h.run(image + "SetTaped", target=figure, Taped=True, Seed=1.0)  # #2858: paintPoster(img, 1), as the preview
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

    # MarkHand(Held): the hand knows the drawing is in it, so nothing else is taken or selected (holdable.js handBusy)
    g, p = pp.function(bp, "MarkHand", [("Held", pp.BOOL)])
    if hand_class:
        pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
        g.branch(g.pure(K + "IsValid", Object=pawn))
        comp = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
        g.branch(g.pure(K + "IsValid", Object=comp))
        hand = pp.cast_component(g, comp, HAND)
        g.set("SheetHeld", p["Held"], pp.class_path(HAND), hand)

    # HidePreview(): the ghost is gone (posters.js showGhost(null)).
    g, _ = pp.function(bp, "HidePreview")
    g.set("PreviewShown", False)
    g.branch(g.pure(K + "IsValid", Object=g.get("Ghost")))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Ghost"), bNewHidden=True)

    # Preview(), every tick (main.js posterSpot, posters.js showGhost): with a sheet in the hand, a see-through copy of
    # it lies where E would tape it up, untilted. No banner names the use, as on the web (#3154: a single ordinary
    # action); a full wall says so on the badge line while such a spot is aimed at.
    g, _ = pp.function(bp, "Preview")
    held = g.branch(g.get("Holding"))
    h = g.fork(held, 300)
    h.run(me + "HidePreview")
    valid = g.branch(g.pure(me + "FindSpot", result="Valid"))
    miss = g.fork(valid, 600)
    miss.run(me + "HidePreview")
    miss.branch(miss.op("BooleanAND", A=miss.pure(S + "NotEqual_StrStr", A=miss.get("Refusal"), B=""),
                        B=miss.op("GreaterEqual_DoubleDouble", A=miss.op("Subtract_DoubleDouble",
                                  A=miss.pure("GameplayStatics:GetTimeSeconds"), B=miss.get("FullSaidAt")), B=SAY_FULL_EVERY)))
    miss.set("FullSaidAt", miss.pure("GameplayStatics:GetTimeSeconds"))
    miss.run(me + "Say", Text=miss.get("Refusal"))
    there = g.branch(g.pure(K + "IsValid", Object=g.get("Ghost")))
    f = g.fork(there, 900)
    f.set("Ghost", spawn(f))
    f.set("PreviewShown", False)
    merge(g, f.exec)
    shown = g.branch(g.op("Not_PreBool", A=g.get("PreviewShown")))
    g.run(image + "ShowGhost", target=g.get("Ghost"), Ghost=g.get("GhostMaterial"),
          Texture=g.pure(image + "Picture", result="Texture", target=g.get("HeldFigure")))
    g.set("PreviewShown", True)
    merge(g, shown)
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("Ghost"),
          NewLocation=g.op("Add_VectorVector", A=g.get("Spot"), B=g.op("Multiply_VectorFloat", A=g.get("Normal"), B=GHOST_LIFT)),
          NewRotation=g.op("MakeRotFromXZ", X=g.get("Right"), Z=g.get("Normal")), bSweep=False, bTeleport=True)

    # TakeSheet(): the desk's drawing into the view with a new id (Drawing.take); a fresh sheet stays on the desk, sent
    # as the shared paper at the next save, as on the web.
    g, _ = pp.function(bp, "TakeSheet")
    g.run(me + "Prepare")
    g.run(me + "CopyToSheet")
    g.run(me + "ClearDesk", Save=False)
    figure = spawn(g)
    g.run(image + "ShowTexture", target=figure, Texture=g.get("Sheet"))
    guid = g.pure(S + "ToLower", SourceString=g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=g.pure("KismetGuidLibrary:NewGuid")))
    g.set("HeldId", join(g, ["ue-", guid]))
    g.set("HeldImage", "")
    hold(g, figure)
    # Drawing.take() remembers the blank replacement locally but leaves it dirty until the next save.
    g.branch(local_paper_mode(g))
    g.run(me + "SaveLocalPaper")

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
    old = g.branch(fresh)
    g.run(me + "Send", Packet=packet, Image=g.get("Sheet"), Quality=JPEG_TAKEN)  # a new sheet goes with its picture
    h = g.fork(old, g.y + 300)
    h.run(me + "Send", Packet=packet, Quality=JPEG_TAKEN)  # a moved one without
    merge(g, h.exec)
    g.set("PutCount", g.op("Add_IntInt", A=g.get("PutCount"), B=1))
    g.set("Holding", False)
    g.set("HeldFigure", None)
    g.run(me + "MarkHand", Held=False)
    g.run(me + "HidePreview")
    g.run(me + "SavePaper")
    g.run(me + "CountStat", Key="posted", Amount=1)
    g.set("LastSnapshot", "")  # a shared paper skipped while the sheet was held is read again

    # TakeDown(): the aimed taped drawing into the view; it keeps its id and image (a move sends no new image).
    g, _ = pp.function(bp, "TakeDown")
    # kept in HeldFigure first: a pure Map_Find would be evaluated again after the Map_Remove below
    g.set("HeldFigure", pp.out(g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=g.get("Aimed")), "Value"))
    figure = g.get("HeldFigure")
    g.branch(g.pure(K + "IsValid", Object=figure))
    g.set("HeldId", g.get("Aimed"))
    g.set("HeldImage", g.get("SourceImage", pp.class_path(drawing_path), figure))
    # #2854: where it was, should it be put back at a desk that already holds a drawing (HeldDrawing.putBack rehang)
    g.set("OriginPos", g.pure("Actor:K2_GetActorLocation", target=figure))
    g.set("OriginRight", g.pure("Actor:GetActorForwardVector", target=figure))
    g.set("OriginNormal", g.pure("Actor:GetActorUpVector", target=figure))
    g.set("OriginDoor", g.pure("Actor:GetAttachParentActor", target=figure))
    g.set("OriginSeed", g.get("TapeSeed", pp.class_path(drawing_path), figure))
    g.run(M + "Map_Remove", TargetMap=g.get("Drawings"), Key=g.get("Aimed"))
    hold(g, figure)

    # Rehang(): the drawing in the hand goes back up where it was taken down (no change for the Worker).
    g, _ = pp.function(bp, "Rehang")
    figure = g.get("HeldFigure")
    g.run("Actor:K2_DetachFromActor", target=figure, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:SetActorScale3D", target=figure, NewScale3D="1,1,1")
    g.run(image + "SetDrawing", target=figure, ImagePath=g.get("HeldImage"), Location=g.get("OriginPos"),
          Right=g.get("OriginRight"), Normal=g.get("OriginNormal"), Seed=g.get("OriginSeed"))
    loose = g.branch(g.pure(K + "IsValid", Object=g.get("OriginDoor")))
    g.run("Actor:K2_AttachToActor", target=figure, ParentActor=g.get("OriginDoor"), LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    merge(g, loose)
    g.run(M + "Map_Add", TargetMap=g.get("Drawings"), Key=g.get("HeldId"), Value=figure)
    g.set("Holding", False)
    g.set("HeldFigure", None)
    g.run(me + "MarkHand", Held=False)

    # PutBack(): at the desk (HeldDrawing.putBack). A drawing taken down goes back up where it was when the desk already
    # holds a drawing; otherwise it is thrown away for everyone (DELETE) and, like a fresh sheet, lies on the desk again
    # as the shared paper (Drawing.restore, saved).
    g, _ = pp.function(bp, "PutBack")
    taken = g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("HeldImage")))
    free = g.branch(g.op("BooleanAND", A=taken, B=g.op("Not_PreBool", A=g.get("DeskBlank"))))
    g.run(me + "Rehang")
    g.set("LastSnapshot", "")
    g = g.fork(free, 400)
    fresh = g.branch(taken)
    g.run(M + "Map_Remove", TargetMap=g.get("LocalUpdated"), Key=g.get("HeldId"))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Removed"), NewItem=g.get("HeldId"))
    g.run(me + "Send", Packet=join(g, [escaped("delete\t"), g.get("HeldId")]), Quality=JPEG_TAKEN)
    g.set("DeleteCount", g.op("Add_IntInt", A=g.get("DeleteCount"), B=1))
    picture = g.pure(R + "ImportFileAsTexture2D", Filename=g.get("HeldImage"))
    unread = g.branch(g.pure(K + "IsValid", Object=picture))
    g.run(me + "DeskFrom", Texture=picture)
    h = g.fork(fresh, 800)
    h.run(me + "DeskFrom", Texture=h.get("Sheet"))
    merge(g, unread, h.exec)
    g.run("Actor:K2_DestroyActor", target=g.get("HeldFigure"))
    g.set("Holding", False)
    g.set("HeldFigure", None)
    g.run(me + "MarkHand", Held=False)
    g.set("DeskBlank", False)
    g.set("DeskDirty", True)
    g.run(me + "SavePaper")
    g.set("LastSnapshot", "")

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

    PC = "/Script/Engine.PlayerController"

    def controller(h):
        return h.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)

    def select(h):
        """The panel shows the chosen crayon and whether the sheet can be taken (main.js pickColor, takeBtn.disabled)."""
        missing = h.branch(h.pure(K + "IsValid", Object=h.get("DrawPanel")))
        h.run(panel + "Select", target=h.get("DrawPanel"), Index=h.get("ColourIndex"), Blank=h.get("DeskBlank"))
        merge(h, missing)

    # PickColour(Index): main.js pickColor.
    g, p = pp.function(bp, "PickColour", [("Index", pp.INT)])
    g.set("ColourIndex", p["Index"])
    g.set("Colour", g.item(g.get("Crayons"), p["Index"]))
    select(g)

    # BeginDraw(): main.js beginDraw: the view eases over the sheet in 0.5 s (Drawing.update's smoothstep; a cubic view
    # blend here), looking straight down with north up; the mouse is free, walking and looking stop, the panel shows.
    g, _ = pp.function(bp, "BeginDraw")
    g.run(me + "Prepare")
    g.set("Drawing", True)
    g.set("Down", False)
    g.set("HasLast", False)
    pc = controller(g)
    fov = local_value(g, "Fov", pp.REAL, g.pure("PlayerCameraManager:GetFOVAngle", target=camera(g)))
    made = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("DrawCamera"))))
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    node = g.named(action)
    pp.feed(node, "Class", "/Script/Engine.CameraActor")
    pp.feed(node, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(node, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(node)
    g.set("DrawCamera", pp.out(node, "ReturnValue"))
    merge(g, made)
    view = g.get("DrawCamera")
    # #3503: over the sheet where its desk stands now, turned with it (Drawing.aimView)
    frame = desk_frame(g)
    turn = g.node_of("KismetMathLibrary:BreakTransform", InTransform=frame)
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=pp.out(turn, "Rotation")), "Yaw")
    g.run("Actor:K2_SetActorLocationAndRotation", target=view, NewLocation=g.op("TransformLocation", T=frame, Location=vec(g, (0, 0, EYE))),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=-89.9, Yaw=g.op("Add_DoubleDouble", A=yaw, B=-90)), bSweep=False, bTeleport=True)
    # the player's own field of view (#2620: kept vertical, so the web's 72 degrees)
    g.run("CameraComponent:SetFieldOfView", target=g.get("CameraComponent", "/Script/Engine.CameraActor", view), InFieldOfView=fov)
    g.run("PlayerController:SetViewTargetWithBlend", target=pc, NewViewTarget=view, BlendTime=0.5, BlendFunc="VTBlend_Cubic")
    g.run("Controller:SetIgnoreLookInput", target=pc, bNewLookInput=True)
    g.run("Controller:SetIgnoreMoveInput", target=pc, bNewMoveInput=True)
    made = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("DrawPanel"))))
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(panel_path))
    pp.feed(widget, "OwningPlayer", pc)
    g.step(widget)
    g.set("DrawPanel", pp.out(widget, "ReturnValue"))
    merge(g, made)
    g.branch(g.pure(K + "IsValid", Object=g.get("DrawPanel")))
    g.run("/Script/UMG.UserWidget:AddToViewport", target=g.get("DrawPanel"), ZOrder=6)
    g.set("Action", 0, pp.class_path(panel_path), g.get("DrawPanel"))
    g.set("MouseDown", False, pp.class_path(panel_path), g.get("DrawPanel"))
    select(g)
    # UI-only, as the game's other panels: the panel takes the keys and the mouse button, nothing else sees them
    done = g.get("Done", pp.class_path(panel_path), g.get("DrawPanel"))
    g.run("/Script/UMG.WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=pc, InWidgetToFocus=done,
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, PC, pc)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=done)

    # EndDraw(): main.js endDraw / Drawing.end: back to the player's view, the sheet saved (sent when it changed).
    g, _ = pp.function(bp, "EndDraw")
    g.branch(g.get("Drawing"))
    g.set("Drawing", False)
    g.set("Down", False)
    g.set("HasLast", False)
    pc = controller(g)
    g.run("PlayerController:SetViewTargetWithBlend", target=pc, NewViewTarget=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0),
          BlendTime=0.0)
    g.run("Controller:SetIgnoreLookInput", target=pc, bNewLookInput=False)
    g.run("Controller:SetIgnoreMoveInput", target=pc, bNewMoveInput=False)
    shown = g.branch(g.pure(K + "IsValid", Object=g.get("DrawPanel")))
    g.run("/Script/UMG.Widget:RemoveFromParent", target=g.get("DrawPanel"))
    merge(g, shown)
    g.run("/Script/UMG.WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=pc, bFlushInput=True)
    g.set("bShowMouseCursor", False, PC, pc)
    g.run(me + "SavePaper")
    g.set("LastSnapshot", "")  # a shared paper skipped while drawing is read again

    # TakeDrawing(): main.js takeDrawing (T, "Ta teckningen"): not a blank sheet; out of the mode with it in the hand.
    g, _ = pp.function(bp, "TakeDrawing")
    g.branch(g.op("Not_PreBool", A=g.get("DeskBlank")))
    g.run(me + "EndDraw")
    g.run(me + "TakeSheet")

    # DrawTick(): the drawing mode's input each frame, all through the panel (drawing_panel.py): its buttons and keys
    # (E, Esc or pad X done, T take, 1-9 a crayon) and the left mouse button drawing (main.js pointerdown / pointermove
    # / pointerup).
    g, _ = pp.function(bp, "DrawTick")
    elapsed = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    g.set("ScratchWait", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("ScratchWait"), B=elapsed)))
    pc = controller(g)
    # the pause menu (Esc) took the mouse away: the drawing ends, as main.js endDraw('Escape')
    kept = g.branch(g.get("bShowMouseCursor", PC, pc))
    g.fork(kept, 300).run(me + "EndDraw")
    g.set("PanelAction", 0)
    shown = g.branch(g.pure(K + "IsValid", Object=g.get("DrawPanel")))
    g.set("PanelAction", g.get("Action", pp.class_path(panel_path), g.get("DrawPanel")))
    g.set("Action", 0, pp.class_path(panel_path), g.get("DrawPanel"))
    merge(g, shown)

    def asked(h, action):
        return h.op("EqualEqual_IntInt", A=h.get("PanelAction"), B=action)

    other = g.branch(g.op("Not_PreBool", A=asked(g, 12)))
    g.fork(other, 500).run(me + "EndDraw")
    other = g.branch(g.op("Not_PreBool", A=asked(g, 11)))
    g.fork(other, 650).run(me + "TakeDrawing")
    wipe = g.branch(asked(g, 10))
    g.run(me + "ClearDesk", Save=True)
    select(g)
    merge(g, wipe)
    for k in range(len(CRAYONS)):
        skip = g.branch(asked(g, k + 1))
        g.run(me + "PickColour", Index=k)
        merge(g, skip)
    g.branch(g.pure(K + "IsValid", Object=g.get("DrawPanel")))
    held = g.branch(g.get("MouseDown", pp.class_path(panel_path), g.get("DrawPanel")))
    up = g.fork(held, 900)
    up.set("Down", False)
    up.set("HasLast", False)
    at = g.node_of(me + "PixelAt")
    g.set("PixelHit", pp.out(at, "Hit"))
    g.set("Pixel", pp.out(at, "P"))
    started = g.branch(g.get("Down"))
    # still down: a line from the last point (pointermove); off the sheet the line breaks (pixelAt null)
    skip = g.branch(g.op("BooleanAND", A=g.get("PixelHit"), B=g.get("HasLast")))
    g.run(me + "Stroke", A=g.get("Last"), B=g.get("Pixel"))
    merge(g, skip)
    g.set("Last", g.get("Pixel"))
    g.set("HasLast", g.get("PixelHit"))
    first = g.fork(started, 1100)
    # just pressed: one dab where it went down (pointerdown), the panel's "Ta teckningen" enabled
    first.set("Down", True)
    first.set("Strokes", first.op("Add_IntInt", A=first.get("Strokes"), B=1))
    miss = first.branch(first.get("PixelHit"))
    first.run(me + "Stroke", A=first.get("Pixel"), B=first.get("Pixel"))
    first.set("Last", first.get("Pixel"))
    select(first)
    merge(first, miss)
    first.set("HasLast", first.get("PixelHit"))

    # ApplyPaper(Fields): the snapshot's "paper" row (the launcher's GET /paper): a newer shared desk sheet is put on
    # the desk unless the mode is on or a sheet is in the hand (src/cloud.js pullPaper, Drawing.restore quiet).
    g, p = pp.function(bp, "ApplyPaper", [("Fields", pp.array(pp.STRING))])
    fields = p["Fields"]
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=fields), B=3))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.item(fields, 0), B="paper"))
    name = g.item(fields, 1)
    g.branch(g.pure(S + "StartsWith", SourceString=name, InPrefix="drawing-paper-"))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=g.pure(S + "Contains", SearchIn=name, Substring="/"),
                                         B=g.pure(S + "Contains", SearchIn=name, Substring="\\"))))
    updated = g.pure(S + "Conv_StringToDouble", InString=g.item(fields, 2))
    g.branch(g.op("Greater_DoubleDouble", A=updated, B=g.get("PaperT")))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=g.get("Drawing"), B=g.get("Holding"))))
    g.run(me + "Prepare")
    picture = g.pure(R + "ImportFileAsTexture2D", Filename=join(g, [g.get("BridgePath"), "/", name]))
    g.branch(g.pure(K + "IsValid", Object=picture))
    g.run(me + "DeskFrom", Texture=picture)
    g.set("PaperT", updated)
    g.set("DeskBlank", g.pure(me + "IsBlank", result="Blank"))
    g.set("DeskDirty", False)
    g.set("PaperGets", g.op("Add_IntInt", A=g.get("PaperGets"), B=1))

    if poster_path:  # #3068: the reading panel and the paper balls (TryUse calls OpenPoster)
        reading(bp, me, drawing_path, poster_path, ball_path)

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
    e.run(me + ("OpenPoster" if poster_path else "TakeDown"))  # #3068: its reading panel (Släng / Ta ner / Stäng)
    e.ret(Used=True)
    f = e.fork(none, 1100)
    away = f.branch(f.pure(me + "AimedDesk", result="Aims"))
    f.run(me + "BeginDraw")  # #2854: "rita på" the desk sheet
    f.ret(Used=True)
    f.fork(away, 1300).ret(Used=False)
    e.fork(free, 1500).ret(Used=False)


def reading(bp, me, drawing_path, poster_path, ball_path):
    """#3068: E on a taped drawing opens its reading panel (main.js showPoster); "Släng" throws it away (throwPoster:
    posters.remove for everyone, then PaperBalls.throwAway), "Ta ner" takes it down (takeDownPoster), × closes."""
    image = pp.class_path(drawing_path) + ":"
    poster = pp.class_path(poster_path)
    PC = "/Script/Engine.PlayerController"
    figure_type = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(drawing_path)))

    def controller(h):
        return h.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)

    def picture(h, figure):
        """The drawing's own file as a texture (the figure's SourceImage: every taped drawing has one)."""
        return local_value(h, "Picture", pp.BP.get_object_reference_type(u.Texture2D.static_class()),
                           h.pure(R + "ImportFileAsTexture2D", Filename=h.get("SourceImage", pp.class_path(drawing_path), figure)))

    # WhenText(Time) -> When: main.js drawnAt: "Ritad 17 dec 14:03" in the local time of the record's time (ms).
    g, p = pp.function(bp, "WhenText", [("Time", pp.REAL)], [("When", pp.STRING)])
    seconds = g.op("FFloor64", A=g.op("Divide_DoubleDouble", A=p["Time"], B=1000.0))
    utc = g.op("FromUnixTimestamp", UnixTime=seconds)
    local = local_value(g, "Local", pp.BP.get_struct_type(u.DateTime.static_struct()),
                        g.op("Add_DateTimeTimespan", A=utc, B=g.op("Subtract_DateTimeDateTime", A=g.pure("KismetMathLibrary:Now"),
                                                                     B=g.pure("KismetMathLibrary:UtcNow"))))

    def two(h, value):  # padStart(2, '0'): 107 -> "07"
        return h.pure(S + "RightChop", SourceString=h.pure(S + "Conv_IntToString", InInt=h.op("Add_IntInt", A=value, B=100)), Count=1)
    month = g.op("Subtract_IntInt", A=g.op("GetMonth", A=local), B=1)
    name = g.pure(S + "GetSubstring", SourceString=MONTHS, StartIndex=g.op("Multiply_IntInt", A=month, B=4), Length=3)
    g.ret(When=join(g, ["Ritad ", g.pure(S + "Conv_IntToString", InInt=g.op("GetDay", A=local)), " ", name, " ",
                        two(g, g.op("GetHour", A=local)), ":", two(g, g.op("GetMinute", A=local))]))

    # OpenPoster(): showPoster(p): the panel with the aimed drawing, UI-only input, sfx.paper at the drawing.
    g, _ = pp.function(bp, "OpenPoster")
    figure = local_value(g, "Figure", figure_type,
                         pp.out(g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=g.get("Aimed")), "Value"))
    g.branch(g.pure(K + "IsValid", Object=figure))
    g.set("Viewing", g.get("Aimed"))
    shown = picture(g, figure)
    pc = controller(g)
    made = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("PosterPanel"))))
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", poster)
    pp.feed(widget, "OwningPlayer", pc)
    g.step(widget)
    g.set("PosterPanel", pp.out(widget, "ReturnValue"))
    merge(g, made)
    panel = g.get("PosterPanel")
    g.branch(g.pure(K + "IsValid", Object=panel))
    g.run("/Script/UMG.UserWidget:AddToViewport", target=panel, ZOrder=6)
    g.set("Action", 0, poster, panel)
    g.run(poster + ":Show", target=panel, Picture=shown,
          When=g.pure(me + "WhenText", result="When", Time=g.get("TapeSeed", pp.class_path(drawing_path), figure)))
    close = g.get("Close", poster, panel)
    g.run("/Script/UMG.WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=pc, InWidgetToFocus=close,
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, PC, pc)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=close)
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("PaperSound"),
          Location=g.pure("Actor:K2_GetActorLocation", target=figure), AttenuationSettings=g.get("PaperAttenuation"))

    # ClosePoster(): showPoster(null).
    g, _ = pp.function(bp, "ClosePoster")
    g.set("Viewing", "")
    pc = controller(g)
    shown = g.branch(g.pure(K + "IsValid", Object=g.get("PosterPanel")))
    g.run("/Script/UMG.Widget:RemoveFromParent", target=g.get("PosterPanel"))
    merge(g, shown)
    g.run("/Script/UMG.WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=pc, bFlushInput=True)
    g.set("bShowMouseCursor", False, PC, pc)

    # ThrowPoster(): throwPoster: off the wall and out of the shared world (DELETE), crumpled and thrown.
    g, _ = pp.function(bp, "ThrowPoster")
    gone = local_value(g, "Gone", pp.STRING, g.get("Viewing"))
    figure = local_value(g, "Figure", figure_type,
                         pp.out(g.node_of(M + "Map_Find", TargetMap=g.get("Drawings"), Key=gone), "Value"))
    g.run(me + "ClosePoster")
    g.branch(g.pure(K + "IsValid", Object=figure))
    thrown = picture(g, figure)
    g.run(M + "Map_Remove", TargetMap=g.get("Drawings"), Key=gone)
    g.run(M + "Map_Remove", TargetMap=g.get("LocalUpdated"), Key=gone)
    g.run(A + "Array_AddUnique", TargetArray=g.get("Removed"), NewItem=gone)
    g.run(me + "Send", Packet=join(g, [escaped("delete\t"), gone]), Quality=JPEG_TAKEN)
    g.set("DeleteCount", g.op("Add_IntInt", A=g.get("DeleteCount"), B=1))
    g.run("Actor:K2_DestroyActor", target=figure)
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    node = g.named(action)
    pp.feed(node, "Class", pp.class_path(ball_path))
    pp.feed(node, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(node, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(node)
    g.set("LastBall", pp.out(node, "ReturnValue"))
    g.run(pp.class_path(ball_path) + ":Throw", target=g.get("LastBall"), Picture=thrown)
    g.set("Throws", g.op("Add_IntInt", A=g.get("Throws"), B=1))
    g.run(me + "CountStat", Key="thrown", Amount=1)

    # PosterTick(): the panel's buttons and keys (S throw, T take down, E / Esc / pad X or B / × close).
    g, _ = pp.function(bp, "PosterTick")
    pc = controller(g)
    kept = g.branch(g.get("bShowMouseCursor", PC, pc))  # the pause menu took the mouse away: closed, as showPoster(null)
    g.fork(kept, 300).run(me + "ClosePoster")
    g.set("PosterAction", 0)
    shown = g.branch(g.pure(K + "IsValid", Object=g.get("PosterPanel")))
    g.set("PosterAction", g.get("Action", poster, g.get("PosterPanel")))
    g.set("Action", 0, poster, g.get("PosterPanel"))
    merge(g, shown)

    def asked(h, action):
        return h.op("EqualEqual_IntInt", A=h.get("PosterAction"), B=action)
    other = g.branch(g.op("Not_PreBool", A=asked(g, 3)))
    g.fork(other, 500).run(me + "ClosePoster")
    other = g.branch(g.op("Not_PreBool", A=asked(g, 1)))
    g.fork(other, 650).run(me + "ThrowPoster")
    g.branch(asked(g, 2))
    g.set("Aimed", g.get("Viewing"))
    g.run(me + "ClosePoster")
    free = g.branch(g.pure(me + "HandFree", result="Free"))  # takeDownPoster: into the (empty) hand
    g.run(me + "TakeDown")
    merge(g, free)


def desk_sheet(g, drawing_path):
    """On begin play: the sheet on the desk, with the local picture when running without the launcher."""
    image = pp.class_path(drawing_path) + ":"
    viewer = pp.class_path("/Game/Lunden/Drawings/BPC_LundenDrawings") + ":"
    g.run(viewer + "Prepare")
    g.run(viewer + "LoadLocalPaper")
    action = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    node = g.named(action)
    pp.feed(node, "Class", pp.class_path(drawing_path))
    pp.feed(node, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(node, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(node)
    figure = pp.out(node, "ReturnValue")
    g.set("DeskSheet", figure)
    # #3340: SpawnActor gives None inside a construction script (a component that begins play during its owner's rerun);
    # the bridge timer after this still starts
    spawned = g.branch(g.pure(K + "IsValid", Object=figure))
    g.run(image + "ShowTexture", target=figure, Texture=g.get("Desk"))  # #2854: the desk's own canvas
    g.run("Actor:K2_SetActorLocationAndRotation", target=figure, NewLocation=vec(g, DESK),
          NewRotation=g.op("MakeRotFromXZ", X=g.op("MakeVector", X=1, Y=0, Z=0), Z=g.op("MakeVector", X=0, Y=0, Z=1)),
          bSweep=False, bTeleport=True)
    # #3503: from here on it is part of its desk, which still stands in the exported place (furniture_layout.py applies the
    # first layout seconds later), so a move, a turn and Förrådet take it along
    g.run(A + "Array_AddUnique", TargetArray=g.get("Tags", "/Script/Engine.Actor", figure), NewItem=SHEET_TAG)
    desks = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=DESK_TAG)
    alone = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=desks), B=0))
    g.run("Actor:K2_AttachToActor", target=figure, ParentActor=g.item(desks, 0), LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    merge(g, spawned, alone)
