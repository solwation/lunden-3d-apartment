"""Build the outdoor gym at Karpvägen (#2686): the imported `utegym` zone with one BP_LundenOutdoorGym actor that runs
the web's ordinary stations (src/outdoorgym.js, src/gymeffort.js, src/gymefforthud.js; main.js sitOrLie / standUp).

    run-python.ps1 tools/unreal-engine/python/build_outdoor_gym.py [<measurements.json>] [--force] [--check]

measurements.json interaction.outdoorGym (export-outdoor-gym.js) gives each station its invisible pick box, its rest
kind, the view the web turns to (Rest.begin) and the eye at the bottom and the top of a cycle (OutdoorGym.update; the
motion is linear in the effort level, the export samples five levels); tools/unreal-engine/gym-contract.json gives the
effort constants (OUTDOOR_GYM.effort) and the HUD's Swedish lines. This builder copies the imported
Generated/utegym/Level_utegym to Generated/OutdoorGym/Level_OutdoorGym and adds the actor, which:

- shows "Träna – <station>" while the view ray meets a station's pick box within the hand's reach (as main.js aims at
  target.pickable), or the web's blocked line when you hold something, are in the air or already rest;
- E (pad X) starts the exercise as an ordinary rest: walking and collision stop, the eye glides to the station over
  REST.move s and the view turns to the station (Rest.begin), then the view is clamped like a rest of that kind;
- F (pad RT) pushes the effort (GymEffort.push: gain, at most one per pulseGap s); every frame it decays
  (GymEffort.update, frames over maxStep ignored) and a full rise to the top followed by a full release counts one
  repetition, bumping the statistics counter gymReps (main.js onRep -> bump('gymReps'), the medal Utegymmare) and the
  arm pump (growGymPump, #3011: BPC_LundenStats.GrowGymPump, gym_pump.py); the eye
  (räckhäv, step-up) or the press's log (bänkpress) follows the effort level;
- the HUD shows the station, its repetitions, the effort meter and the web's hint and exit lines;
- E, Space or C (pad X, A or B) end the session: back where you stood, walking again, the view's limits restored and
  the log down, the session's repetitions kept only in the statistics (as main.js standUp).

#3011: the four course routes (armgång, sidoklättring, balansgång, stubbar; the export's notPorted) come from
gym-contract.json `routes` and are stations too: each F push also moves the walk's goal one stride further out and back
(advanceApparatus), the eye walks towards it at the web's speed along the route's sampled eyes (moveApparatus), the
balance beam and the stumps turn the view with the walker at the web's turn rate (Rest.update followHeading), and a
repetition counts only when the round is done (OutdoorGym.update); the HUD shows the share of the round and the web's
course hints. Ends with LUNDEN_OUTDOOR_GYM_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pad_input  # noqa: E402
import player_parts as pp  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
from build_drawings import ensure_asset, save  # noqa: E402
from build_pilot_doors import blueprint  # noqa: E402

FOLDER = "/Game/Lunden/Generated/OutdoorGym"
PATH = FOLDER + "/BP_LundenOutdoorGym"
WIDGET = FOLDER + "/WBP_LundenOutdoorGym"
LEVEL = FOLDER + "/Level_OutdoorGym"
ME = pp.class_path(PATH) + ":"
UMG = "/Script/UMG."
CAMERA = "/Script/Engine.PlayerCameraManager"
CHARACTER = "/Script/Engine.Character"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
REST = "/Game/Lunden/Player/BPC_LundenRest"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"  # #3011: GymWire, GymRoot, GymYaw (build_network.py: row 20, `gx`)
PEER = "/Game/Lunden/Network/BP_LundenPeer"  # #3011: PeerId, GymKind, GymPhase (peer_gym.py), its drawn body (Figure)
RIG = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar"  # (HeightScale: the web's avatar.object.scale.y)
TAG = "lunden:outdoor-gym"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/gym-contract.json"
DISK = PROJECT / "Content" / FOLDER.removeprefix("/Game/")
STAMP = DISK / "outdoor-gym-stamp.json"
SAMPLES = 5  # eyes per station along a cycle (export-outdoor-gym.js CYCLE)
SETTLE = .25  # s between a start and an end (*guess*: longer than a key's double read, shorter than a deliberate press)
TINY = 1e-6  # (a ray parallel to a pick box face: its slab interval becomes huge instead of a division by zero)
METHODS = ("InputAllowed", "ClearSight", "AimStation", "Rustle", "Begin", "Glide", "ApplyLimits", "End", "Advance", "Push", "Decay",
           "Course", "RouteEye", "Pose", "Status", "ShowBoard", "TickGym", "SendPose", "IdBefore", "Observe", pad_input.FUNCTION)
EPS_CM = 1e-6  # (the web's 1e-8 m of a finished round, in cm)
STATE = {"Station": pp.INT, "Alpha": pp.REAL, "FromLocation": pp.VEC, "FromRotation": pp.ROT, "StandLocation": pp.VEC,
         "SavedPitchMin": pp.REAL, "SavedPitchMax": pp.REAL, "SavedYawMin": pp.REAL, "SavedYawMax": pp.REAL,
         "Level": pp.REAL, "LifterScale": pp.REAL, "Peaked": pp.BOOL, "Cooldown": pp.REAL, "Reps": pp.INT, "Counted": pp.INT, "Sessions": pp.INT,
         "LogBase": pp.VEC, "LastLine": pp.STRING, "SwitchedAt": pp.REAL, "Ordered": pp.BOOL, "BestIndex": pp.INT, "BestAlong": pp.REAL,
         "Distance": pp.REAL, "Intent": pp.REAL, "CurrentYaw": pp.REAL,  # (#3011: the walk along a route, cm; the view's yaw)
         "Watched": pp.BOOL, "WatchedId": pp.STRING, "WatchedPhase": pp.REAL, "WatchedScale": pp.REAL}  # (#3011: Observe's presser)


# the HUD -------------------------------------------------------------------------------------------------------------------

def srgb(c):
    """An sRGB byte as the linear value a LinearColor wants."""
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def make_panel():
    """The web's #gym-effort panel (title, meter, hint, exit line) and the aim line, at the top centre."""
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Title"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 0), maximum=u.Vector2D(.5, 0)))
        slot.set_alignment(u.Vector2D(.5, 0))
        slot.set_position(u.Vector2D(0, 62))
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(16, 8, 16, 10))
        frame.set_brush_color(u.LinearColor(.035, .025, .016, .9))
        add(bp, u.VerticalBox, "Body", "Panel")
        for name, size in (("Title", 21), ("Meter", 0), ("Hint", 15), ("Exit", 13)):
            wrapper = add(bp, u.InvalidationBox, name, "Body")
            wrapper.set_editor_property("can_cache", False)
            if name == "Meter":
                bar = add(bp, u.ProgressBar, "MeterBar", name)
                bar.set_fill_color_and_opacity(u.LinearColor(.93, .55, .2, 1))
                bar.set_editor_property("percent", 0.0)
                continue
            line = add(bp, u.TextBlock, name + "Text", name)
            font = line.get_editor_property("font")
            font.set_editor_property("size", size)
            line.set_editor_property("font", font)
            line.set_editor_property("justification", u.TextJustify.CENTER)
            line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(.98, .95, .9, 1)))
    # src/gymeffort.css #gym-effort: bottom centre, 90 px up, at least 350 px wide, rgba(20,35,45,.94), a #efc350 meter
    panel = lookup(bp, "Panel")
    slot = panel.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
    slot.set_alignment(u.Vector2D(.5, 1))
    slot.set_position(u.Vector2D(0, -90))
    slot.set_auto_size(True)
    panel.set_padding(u.Margin(14, 12, 14, 12))
    panel.set_brush_color(u.LinearColor(*(srgb(c) for c in (20, 35, 45)), .94))
    meter = lookup(bp, "MeterBar")
    meter.set_fill_color_and_opacity(u.LinearColor(*(srgb(c) for c in (0xef, 0xc3, 0x50)), 1))
    for name in ("TitleText", "HintText", "ExitText"):
        line = lookup(bp, name)
        line.set_editor_property("min_desired_width", 322.0)
    inputs_ = (("Title", pp.STRING), ("Percent", pp.REAL), ("Hint", pp.STRING), ("Exit", pp.STRING), ("Exercise", pp.BOOL))
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShowGym") if "ShowGym" in map(str, pp.BP.list_graph_names(bp)) else None
    if editor:
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {name: pp.out(entry, name) for name, _ in inputs_}
    else:
        g, p = pp.function(bp, "ShowGym", inputs_)
    for key in ("Title", "Hint", "Exit"):
        block = g.pure(UMG + "ContentWidget:GetContent", g.get(key))
        label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p[key]))
    bar = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Meter")), ["CastToProgressBar"], u.ProgressBar.static_class())
    g.run(UMG + "ProgressBar:SetPercent", bar, InPercent=p["Percent"])
    for key in ("Meter", "Hint", "Exit"):
        on = g.fork(g.branch(p["Exercise"]), g.y + 300)  # (an enum pin: one visibility call per case)
        g.run(UMG + "Widget:SetVisibility", g.get(key), InVisibility="SelfHitTestInvisible")
        on.run(UMG + "Widget:SetVisibility", on.get(key), InVisibility="Collapsed")
        merge = g.g.add_branch_node()
        pp.feed(merge, "Condition", True)
        g.step(merge)
        pp.link(on.exec, pp.inp(merge, "execute"))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


# helpers -------------------------------------------------------------------------------------------------------------------

def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


def pressed(g, keys):
    pc = inputs.controller(g)
    result = None
    for key in keys:
        down = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
        result = down if result is None else g.op("BooleanOR", A=result, B=down)
    return result


def settled(g):
    """No start or end within SETTLE s of the last one: the frame after a key goes down can still read it as just
    pressed (the actor ticks before the controller has moved the key on), so one E would start and end at once."""
    return num(g, g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("SwitchedAt")), "Greater", SETTLE)


def stats_component(g):
    found = g.pure("Actor:GetComponentByClass", target=inputs.controller(g), ComponentClass=pp.class_path(STATS))
    return pp.cast_component(g, found, STATS)


# the port ------------------------------------------------------------------------------------------------------------------

def aim_station(bp):
    """AimStation() -> Index: the nearest station whose pick box the view ray enters within Reach (main.js's raycast at
    target.pickable, raycaster.far = HOLD.reach), with nothing solid in front of it; -1 = none. Slab test in the box's
    own frame."""
    g, _ = pp.function(bp, "AimStation", [], [("Index", pp.INT)])
    g.set("BestIndex", -1)
    g.set("BestAlong", g.get("Reach"))
    eye, ray = inputs.eye(g), inputs.forward(g)
    centre, index, done = g.loop(g.get("PickCentre"))
    turn = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.item(g.get("PickYaw"), index))
    o = split(g, g.op("LessLess_VectorRotator", A=g.op("Subtract_VectorVector", A=eye, B=centre), B=turn))
    d = split(g, g.op("LessLess_VectorRotator", A=ray, B=turn))
    h = split(g, g.item(g.get("PickExtent"), index))
    enter, leave = None, None
    for oi, di, hi in zip(o, d, h):
        safe = g.op("SelectFloat", A=di, B=TINY, bPickA=num(g, g.op("Abs", A=di), "Greater", TINY))
        t1 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=hi, B=-1), B=oi), B=safe)
        t2 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=hi, B=oi), B=safe)
        lo, hi_ = g.op("FMin", A=t1, B=t2), g.op("FMax", A=t1, B=t2)
        enter = lo if enter is None else g.op("FMax", A=enter, B=lo)
        leave = hi_ if leave is None else g.op("FMin", A=leave, B=hi_)
    along = g.op("FMax", A=enter, B=0)
    hit = g.op("BooleanAND", A=num(g, enter, "LessEqual", leave), B=num(g, leave, "GreaterEqual", 0))
    g.branch(g.op("BooleanAND", A=hit, B=num(g, along, "Less", g.get("BestAlong"))))
    point = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=ray, B=along))
    g.branch(pp.out(g.node_of(ME + "ClearSight", From=eye, To=point), "Clear"))
    g.set("BestIndex", index)
    g.set("BestAlong", along)
    tail = g.fork(done, 900)
    tail.ret(Index=tail.get("BestIndex"))


def rustle(bp):
    """Use the ordinary rest sound at the chosen eye position (main.js sitOrLie / standUp)."""
    g, p = pp.function(bp, "Rustle", [("At", pp.VEC)])
    target = g.pure("Actor:GetComponentByClass", target=inputs.pawn(g), ComponentClass=pp.class_path(REST))
    g.branch(inputs.valid(g, target))
    rest = pp.cast_component(g, target, REST)
    g.run(pp.class_path(REST) + ":Rustle", rest, At=p["At"])


def begin(bp):
    """Begin(Index): Rest.begin through BPC_LundenRest.BeginRest's steps: walking and collision stop, where you stood
    is kept, the view's limits are saved, the eye starts its glide; the effort starts empty (OutdoorGym.update)."""
    g, p = pp.function(bp, "Begin", [("Index", pp.INT)])
    g.branch(g.op("Less_IntInt", A=g.get("Station"), B=0))
    who = inputs.pawn(g)
    move = g.get("CharacterMovement", CHARACTER, who)
    g.run("MovementComponent:StopMovementImmediately", target=move)
    g.run("CharacterMovementComponent:SetMovementMode", target=move, NewMovementMode="MOVE_None", NewCustomMode=0)
    g.run("Actor:SetActorEnableCollision", target=who, bNewActorEnableCollision=False)
    here = g.pure("Actor:K2_GetActorLocation", target=who)
    g.set("StandLocation", here)
    g.set("FromLocation", g.pure("Actor:K2_GetActorLocation", target=who))
    g.set("FromRotation", g.pure("Controller:GetControlRotation", target=inputs.controller(g)))
    cam = camera(g)
    for prop, var in (("ViewPitchMin", "SavedPitchMin"), ("ViewPitchMax", "SavedPitchMax"), ("ViewYawMin", "SavedYawMin"),
                      ("ViewYawMax", "SavedYawMax")):
        g.set(var, g.get(prop, CAMERA, cam))
    for name, value in (("Alpha", 0.0), ("Level", 0.0), ("Peaked", False), ("Cooldown", 0.0), ("Reps", 0), ("Distance", 0.0),
                        ("Intent", 0.0)):
        g.set(name, value)
    g.set("CurrentYaw", g.item(g.get("Yaw"), p["Index"]))
    g.set("Sessions", g.op("Add_IntInt", A=g.get("Sessions"), B=1))
    g.set("SwitchedAt", inputs.game_time(g))
    g.set("Station", p["Index"])
    first_eye = g.op("Multiply_IntInt", A=p["Index"], B=SAMPLES)
    g.run(ME + "Rustle", At=g.item(g.get("Eyes"), first_eye))
    # RefreshProfile only updates the network's cached scale while connected to a launcher bridge.
    # Rest captures the figure's scale when settling in, also when playing alone.
    g.set("LifterScale", 1.0)
    network = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(NETWORK))
    g.branch(inputs.valid(g, network))
    wire = pp.cast_component(g, network, NETWORK)
    code = g.pure(SAVE + ":GetLookCode", result="LookCode")
    g.set("LifterScale", g.pure(pp.class_path(NETWORK) + ":LookScale", wire, result="Scale", Code=code))


def limits(bp):
    """ApplyLimits(): the view clamp of the station's rest kind round its yaw (Rest.clampLook, as BPC_LundenRest); a
    route that turns with the walker clamps round its current heading (CurrentYaw)."""
    g, _ = pp.function(bp, "ApplyLimits")
    spot = g.get("Station")
    lie = g.item(g.get("Lie"), spot)
    yaw = g.get("CurrentYaw")
    half = g.op("SelectFloat", A=g.get("LieYaw"), B=g.get("SitYaw"), bPickA=lie)
    cam = camera(g)
    for prop, source in (("ViewYawMin", g.op("Subtract_DoubleDouble", A=yaw, B=half)),
                         ("ViewYawMax", g.op("Add_DoubleDouble", A=yaw, B=half)),
                         ("ViewPitchMin", g.op("SelectFloat", A=g.get("LiePitchMin"), B=g.get("SitPitchMin"), bPickA=lie)),
                         ("ViewPitchMax", g.op("SelectFloat", A=g.get("LiePitchMax"), B=g.get("SitPitchMax"), bPickA=lie))):
        g.set(prop, source, CAMERA, cam)


def glide(bp):
    """Glide(DeltaSeconds): the entry glide over Move s (smoothstep), then the limits (Rest.update)."""
    g, p = pp.function(bp, "Glide", [("DeltaSeconds", pp.REAL)])
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Station"), B=0))
    g.branch(num(g, g.get("Alpha"), "Less", 1))
    g.set("Alpha", g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("Alpha"),
                                         B=g.op("Divide_DoubleDouble", A=p["DeltaSeconds"], B=g.get("Move"))), B=1))
    a = g.get("Alpha")
    e = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=a, B=a),
             B=g.op("Subtract_DoubleDouble", A=3, B=g.op("Multiply_DoubleDouble", A=2, B=a)))
    who = inputs.pawn(g)
    spot = g.get("Station")
    to = g.op("Subtract_VectorVector", A=g.item(g.get("EyeLow"), spot),
              B=g.op("MakeVector", X=0, Y=0, Z=g.get("BaseEyeHeight", "/Script/Engine.Pawn", who)))
    g.run("Actor:K2_SetActorLocation", target=who, NewLocation=g.op("VLerp", A=g.get("FromLocation"), B=to, Alpha=e),
          bSweep=False, bTeleport=True)
    goal = g.op("MakeRotator", Roll=0, Pitch=g.item(g.get("StartPitch"), spot), Yaw=g.item(g.get("StartYaw"), spot))
    g.run("Controller:SetControlRotation", target=inputs.controller(g),
          NewRotation=g.op("RLerp", A=g.get("FromRotation"), B=goal, Alpha=e, bShortestPath=True))
    g.branch(num(g, g.get("Alpha"), "GreaterEqual", 1))
    g.run(ME + "ApplyLimits")


def end(bp):
    """End(): main.js standUp for a gym rest: back where you stood (OutdoorGym.standAt), facing the way you look
    (level after lying), walking again, the view's limits restored, the log down and the effort cleared."""
    g, _ = pp.function(bp, "End")
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Station"), B=0))
    cam = camera(g)
    for prop, var in (("ViewPitchMin", "SavedPitchMin"), ("ViewPitchMax", "SavedPitchMax"), ("ViewYawMin", "SavedYawMin"),
                      ("ViewYawMax", "SavedYawMax")):
        g.set(prop, g.get(var), CAMERA, cam)
    pc = inputs.controller(g)
    now = g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Controller:GetControlRotation", target=pc))
    lie = g.item(g.get("Lie"), g.get("Station"))
    g.run("Controller:SetControlRotation", target=pc,
          NewRotation=g.op("MakeRotator", Roll=0, Yaw=pp.out(now, "Yaw"), Pitch=g.op("SelectFloat", A=0, B=pp.out(now, "Pitch"), bPickA=lie)))
    who = inputs.pawn(g)
    g.run("Actor:SetActorEnableCollision", target=who, bNewActorEnableCollision=True)
    g.run("Actor:K2_SetActorLocation", target=who, NewLocation=g.get("StandLocation"), bSweep=False, bTeleport=True)
    g.run("CharacterMovementComponent:SetMovementMode", target=g.get("CharacterMovement", CHARACTER, who),
          NewMovementMode="MOVE_Walking", NewCustomMode=0)
    for name, value in (("Station", -1), ("Level", 0.0), ("Peaked", False), ("Cooldown", 0.0), ("Distance", 0.0), ("Intent", 0.0)):
        g.set(name, value)
    g.set("SwitchedAt", inputs.game_time(g))
    eye_height = g.get("BaseEyeHeight", "/Script/Engine.Pawn", who)
    eye = g.op("Add_VectorVector", A=g.get("StandLocation"), B=g.op("MakeVector", X=0, Y=0, Z=eye_height))
    g.run(ME + "Rustle", At=eye)
    g.branch(inputs.valid(g, g.get("Log")))
    g.run("Actor:K2_SetActorLocation", target=g.get("Log"), NewLocation=g.get("LogBase"), bSweep=False, bTeleport=True)


def effort(bp, cfg):
    """Push() -> Pushed and Decay(DeltaSeconds) -> Completed: src/gymeffort.js GymEffort, line for line."""
    g, _ = pp.function(bp, "Advance")
    # #3011: src/gymapparatus.js advanceApparatus (OutdoorGym.exert after a push): the walk's goal one stride further,
    # at most out and back (a station without a route has RouteLength 0)
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Station"), B=0))
    length = g.item(g.get("RouteLength"), g.get("Station"))
    g.branch(num(g, length, "Greater", 0))
    g.set("Intent", g.op("FMin", A=g.op("Multiply_DoubleDouble", A=length, B=2),
                         B=g.op("Add_DoubleDouble", A=g.get("Distance"), B=g.get("Stride"))))

    g, _ = pp.function(bp, "Push", [], [("Pushed", pp.BOOL)])
    g.fork(g.branch(num(g, g.get("Cooldown"), "LessEqual", 1e-9)), 300).ret(Pushed=False)
    g.run(ME + "Advance")
    g.set("Cooldown", cfg["pulseGap"])
    g.set("Level", g.op("FMin", A=1, B=g.op("Add_DoubleDouble", A=g.get("Level"), B=cfg["gain"])))
    g.fork(g.branch(num(g, g.get("Level"), "EqualEqual", 1)), 300).ret(Pushed=True)
    g.set("Peaked", True)
    g.ret(Pushed=True)

    g, p = pp.function(bp, "Decay", [("DeltaSeconds", pp.REAL)], [("Completed", pp.INT)])
    dt = p["DeltaSeconds"]
    ok = g.op("BooleanAND", A=num(g, dt, "Greater", 0), B=num(g, dt, "LessEqual", cfg["maxStep"]))
    g.fork(g.branch(ok), 300).ret(Completed=0)
    g.set("Cooldown", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("Cooldown"), B=dt)))
    g.set("Level", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("Level"),
                                             B=g.op("Multiply_DoubleDouble", A=cfg["decay"], B=dt))))
    done = g.op("BooleanAND", A=num(g, g.get("Level"), "EqualEqual", 0), B=g.get("Peaked"))
    g.fork(g.branch(done), 300).ret(Completed=0)
    g.set("Peaked", False)
    g.ret(Completed=1)


def course(bp):
    """Course(DeltaSeconds): src/gymapparatus.js moveApparatus for a route (after the effort frame, frames over maxStep
    ignored): the walk moves Speed cm/s towards its goal; a followHeading route turns its heading towards the leg under
    the walker (turned round on the way back) at TurnRate deg/s, and the view turns with it (Rest.update)."""
    g, p = pp.function(bp, "Course", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("Station"), B=0))
    length = g.item(g.get("RouteLength"), g.get("Station"))
    g.branch(num(g, length, "Greater", 0))
    g.branch(num(g, dt, "Greater", 0))
    g.branch(num(g, dt, "LessEqual", g.get("MaxStep")))
    g.set("Distance", g.op("FMin", A=g.get("Intent"),
                           B=g.op("Add_DoubleDouble", A=g.get("Distance"), B=g.op("Multiply_DoubleDouble", A=g.get("Speed"), B=dt))))
    g.branch(g.item(g.get("RouteFollow"), g.get("Station")))
    length = g.item(g.get("RouteLength"), g.get("Station"))
    back = num(g, g.get("Distance"), "Greater", length)
    left = g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=length, B=2), B=g.get("Distance")),
                B=g.get("Distance"), bPickA=back)
    count = g.item(g.get("RouteCount"), g.get("Station"))
    # the sample behind the walker, on the way back the one further out: a turn starts when its leg is reached, not before.
    # RouteBack is the web's own heading on the way back (#3215: not always the other way out, after a vertical step)
    at = g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=left, B=length), B=g.op("Conv_IntToDouble", InInt=count))
    k = g.op("Clamp", Value=g.op("SelectInt", A=g.op("FCeil", A=num(g, at, "Subtract", .001)), B=g.op("FFloor", A=num(g, at, "Add", .001)), bPickA=back), Min=0, Max=count)
    k = g.op("Add_IntInt", A=g.item(g.get("RouteFirst"), g.get("Station")), B=k)
    heading = g.op("SelectFloat", A=g.item(g.get("RouteBack"), k), B=g.item(g.get("RouteHeadings"), k), bPickA=back)
    diff = g.op("NormalizeAxis", Angle=g.op("Subtract_DoubleDouble", A=heading, B=g.get("CurrentYaw")))
    most = g.op("Multiply_DoubleDouble", A=g.get("TurnRate"), B=dt)
    turn = g.op("FClamp", Value=diff, Min=g.op("Multiply_DoubleDouble", A=most, B=-1), Max=most)
    # (the view first: `turn` is a pure chain on CurrentYaw, so a Set before it would make the view's step read the new
    # heading, and the last step onto a leg, smaller than the most, would turn the walker but not the view)
    pc = inputs.controller(g)
    now = g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Controller:GetControlRotation", target=pc))
    g.run("Controller:SetControlRotation", target=pc,
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=pp.out(now, "Pitch"), Yaw=g.op("Add_DoubleDouble", A=pp.out(now, "Yaw"), B=turn)))
    g.set("CurrentYaw", g.op("NormalizeAxis", Angle=g.op("Add_DoubleDouble", A=g.get("CurrentYaw"), B=turn)))
    g.run(ME + "ApplyLimits")

    g, _ = pp.function(bp, "RouteEye", [], [("Eye", pp.VEC)], pure=True)
    # the eye at the walk's distance: the same place out and back, between the route's samples every length/count
    length = g.item(g.get("RouteLength"), g.get("Station"))
    distance = g.get("Distance")
    left = g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=length, B=2), B=distance),
                B=distance, bPickA=num(g, distance, "Greater", length))
    count = g.item(g.get("RouteCount"), g.get("Station"))
    x = g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=left, B=g.op("FMax", A=length, B=1)),
             B=g.op("Conv_IntToDouble", InInt=count))
    k = g.op("Clamp", Value=g.op("FFloor", A=x), Min=0, Max=g.op("Subtract_IntInt", A=count, B=1))
    first = g.op("Add_IntInt", A=g.item(g.get("RouteFirst"), g.get("Station")), B=k)
    g.ret(Eye=g.op("VLerp", A=g.item(g.get("RouteEyes"), first), B=g.item(g.get("RouteEyes"), g.op("Add_IntInt", A=first, B=1)),
                   Alpha=g.op("FClamp", Value=g.op("Subtract_DoubleDouble", A=x, B=g.op("Conv_IntToDouble", InInt=k)), Min=0, Max=1)))


def pose(bp):
    """Pose(): the eye follows the effort level along the export's SAMPLES eyes per station (OutdoorGym.update: straight
    for räckhäv and step-up, an arc for the sit-ups, moveApparatus), and the press's log rises with it."""
    g, _ = pp.function(bp, "Pose")
    spot = g.get("Station")
    g.branch(g.op("GreaterEqual_IntInt", A=spot, B=0))
    g.branch(num(g, g.get("Alpha"), "GreaterEqual", 1))  # (the glide moves the eye until then)
    x = g.op("Multiply_DoubleDouble", A=g.get("Level"), B=SAMPLES - 1)
    k = g.op("Min", A=g.op("FFloor", A=x), B=SAMPLES - 2)
    first = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.get("Station"), B=SAMPLES), B=k)
    eye = g.op("VLerp", A=g.item(g.get("Eyes"), first), B=g.item(g.get("Eyes"), g.op("Add_IntInt", A=first, B=1)),
               Alpha=g.op("Subtract_DoubleDouble", A=x, B=g.op("Conv_IntToDouble", InInt=k)))
    # #3011: a route's eye follows the walk instead of the effort
    eye = g.op("SelectVector", A=g.pure(ME + "RouteEye", result="Eye"), B=eye,
               bPickA=num(g, g.item(g.get("RouteLength"), g.get("Station")), "Greater", 0))
    who = inputs.pawn(g)
    g.run("Actor:K2_SetActorLocation", target=who, bSweep=False, bTeleport=True,
          NewLocation=g.op("Subtract_VectorVector", A=eye, B=g.op("MakeVector", X=0, Y=0, Z=g.get("BaseEyeHeight", "/Script/Engine.Pawn", who))))
    g.branch(g.op("EqualEqual_IntInt", A=g.get("Station"), B=g.get("LogStation")))
    g.branch(inputs.valid(g, g.get("Log")))
    move_log(g, g.get("Level"), g.get("LifterScale"))


def move_log(g, phase, scale):
    """The local lifter and observers move the same log by the same height-scaled distance."""
    distance = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=phase, B=g.get("LogLift")), B=scale)
    lift = g.op("MakeVector", X=0, Y=0, Z=distance)
    g.run("Actor:K2_SetActorLocation", target=g.get("Log"), NewLocation=g.op("Add_VectorVector", A=g.get("LogBase"), B=lift),
          bSweep=False, bTeleport=True)


def status(bp, texts):
    """Status() -> Line: OutdoorGym.status, `<label> · <n> repetition(er)`."""
    g, _ = pp.function(bp, "Status", [], [("Line", pp.STRING)], pure=True)
    reps = g.get("Reps")
    word = g.op("SelectString", A=texts["one"], B=texts["many"], bPickA=g.op("EqualEqual_IntInt", A=reps, B=1))
    # #3011: a route adds ` · <n> % av rundan` (Math.round(distance / (2 length) * 100))
    length = g.item(g.get("RouteLength"), g.get("Station"))
    share = g.op("Round", A=g.op("Multiply_DoubleDouble", A=100, B=g.op("Divide_DoubleDouble", A=g.get("Distance"),
                                                                       B=g.op("FMax", A=g.op("Multiply_DoubleDouble", A=length, B=2), B=1))))
    round_ = g.pure("KismetStringLibrary:Concat_StrStr", A=texts["separator"], B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=share))
    round_ = g.pure("KismetStringLibrary:Concat_StrStr", A=round_, B=texts["round"])
    label = g.pure("KismetStringLibrary:Concat_StrStr", A=g.item(g.get("Labels"), g.get("Station")),
                   B=g.op("SelectString", A=round_, B="", bPickA=num(g, length, "Greater", 0)))
    line = g.pure("KismetStringLibrary:Concat_StrStr", A=label, B=texts["separator"])
    line = g.pure("KismetStringLibrary:Concat_StrStr", A=line, B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=reps))
    line = g.pure("KismetStringLibrary:Concat_StrStr", A=line, B=" ")
    g.ret(Line=g.pure("KismetStringLibrary:Concat_StrStr", A=line, B=word))


def show_board(bp):
    """ShowBoard(Title, Percent, Hint, Exit, Exercise, Show): the widget made once, shown or collapsed, and updated
    only when its words change."""
    g, p = pp.function(bp, "ShowBoard", [("Title", pp.STRING), ("Percent", pp.REAL), ("Hint", pp.STRING),
                                         ("Exit", pp.STRING), ("Exercise", pp.BOOL), ("Show", pp.BOOL)])
    board = g.get("Board")
    hidden = g.fork(g.branch(p["Show"]), 420)
    hidden.branch(inputs.valid(hidden, hidden.get("Board")))
    hidden.run(UMG + "Widget:SetVisibility", hidden.get("Board"), InVisibility="Collapsed")
    hidden.set("LastLine", "")
    once = g.fork(g.branch(inputs.valid(g, board)), 700)  # (no board yet: make it once)
    widget = once.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", inputs.controller(once))
    once.step(widget)
    once.set("Board", pp.out(widget, "ReturnValue"))
    once.run(UMG + "UserWidget:AddToViewport", once.get("Board"), ZOrder=1)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(once.exec, pp.inp(merge, "execute"))
    g.branch(inputs.valid(g, g.get("Board")))
    g.run(UMG + "Widget:SetVisibility", g.get("Board"), InVisibility="HitTestInvisible")
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=p["Title"], B=p["Hint"])
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=key, B=g.pure("KismetStringLibrary:Conv_DoubleToString", InDouble=p["Percent"]))
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=key, B=p["Exit"])
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=key, B=g.get("LastLine")))
    g.set("LastLine", key)
    g.run(pp.class_path(WIDGET) + ":ShowGym", g.get("Board"), Title=p["Title"], Percent=p["Percent"], Hint=p["Hint"],
          Exit=p["Exit"], Exercise=p["Exercise"])


def tick(bp, texts):
    """TickGym(DeltaSeconds): away from the gym nothing; standing: aim, the prompt and E to start; exercising: the end
    keys, the glide, then (Sequence) F, the effort frame and the repetitions, and the pose and the HUD."""
    g, p = pp.function(bp, "TickGym", [("DeltaSeconds", pp.REAL)])
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.pure("Pawn:IsLocallyControlled", target=who))
    near = num(g, g.op("Vector_Distance", V1=inputs.location(g, who), V2=g.get("Centre")), "LessEqual", g.get("NearCm"))
    active = g.op("GreaterEqual_IntInt", A=g.get("Station"), B=0)
    far = g.fork(g.branch(g.op("BooleanOR", A=near, B=active)), 300)
    far.run(ME + "ShowBoard", Title="", Percent=0, Hint="", Exit="", Exercise=False, Show=False)
    standing = g.fork(g.branch(active), 900)

    # exercising: the end keys, the glide, F, the effort frame, the pose and the HUD
    end_keys = pressed(g, ("E", "SpaceBar", "C", "Gamepad_FaceButton_Left", "Gamepad_FaceButton_Bottom", "Gamepad_FaceButton_Right"))
    ending = g.fork(g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=end_keys, B=settled(g)))), 1250)
    ending.run(ME + "End")
    ending.run(ME + "ShowBoard", Title="", Percent=0, Hint="", Exit="", Exercise=False, Show=False)
    g.run(ME + "Glide", DeltaSeconds=p["DeltaSeconds"])
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    rest_of = g.fork(pp.out(seq, "then_1"), 1500)
    # then_0: when ready, F pushes, the effort decays, repetitions count and the pose follows
    g.branch(num(g, g.get("Alpha"), "GreaterEqual", 1))
    pushing = g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController",
                                                                 inputs.controller(g))),
                   B=pressed(g, ("F", "Gamepad_RightTrigger")))
    no_push = g.branch(pushing)
    g.node_of(ME + "Push")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(no_push, pp.inp(merge, "execute"))
    completed = pp.out(g.node_of(ME + "Decay", DeltaSeconds=p["DeltaSeconds"]), "Completed")
    g.run(ME + "Course", DeltaSeconds=p["DeltaSeconds"])
    g.branch(g.op("Greater_IntInt", A=completed, B=0))  # (main.js onRep: completed cycles only)
    # #3011: on a route a completed cycle counts only once the round is walked (OutdoorGym.update), then a new round starts
    length = g.item(g.get("RouteLength"), g.get("Station"))
    unfinished = g.op("BooleanAND", A=num(g, length, "Greater", 0),
                      B=num(g, g.get("Distance"), "Less", g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=length, B=2), B=EPS_CM)))
    g.branch(g.op("Not_PreBool", A=unfinished))
    g.set("Distance", 0.0)
    g.set("Intent", 0.0)
    g.set("Reps", g.op("Add_IntInt", A=g.get("Reps"), B=completed))
    g.set("Counted", g.op("Add_IntInt", A=g.get("Counted"), B=completed))
    stats = stats_component(g)
    g.run(pp.class_path(STATS) + ":Bump", stats, Key="gymReps", Amount=completed)
    g.run(pp.class_path(STATS) + ":GrowGymPump", stats, Reps=completed)  # #3011: main.js onRep growGymPump(n) (gym_pump.py)

    # then_1: the pose and the HUD
    r = rest_of
    r.run(ME + "Pose")
    ready = num(r, r.get("Alpha"), "GreaterEqual", 1)
    hint = r.op("SelectString", A=texts["top"], B=pad_input.words(r, ME, texts["press"], texts["pressPad"]), bPickA=r.get("Peaked"))
    hint = r.op("SelectString", A=hint, B=texts["ready"], bPickA=ready)
    # #3011: a route's hints (src/gymefforthud.js course), whether or not the glide is done
    length = r.item(r.get("RouteLength"), r.get("Station"))
    done = num(r, r.get("Distance"), "GreaterEqual", r.op("Subtract_DoubleDouble", A=r.op("Multiply_DoubleDouble", A=length, B=2), B=EPS_CM))
    walk = r.op("SelectString", A=texts["routeDone"], B=pad_input.words(r, ME, texts["routePress"], texts["routePressPad"]), bPickA=done)
    hint = r.op("SelectString", A=walk, B=hint, bPickA=num(r, length, "Greater", 0))
    r.run(ME + "ShowBoard", Title=pp.out(r.node_of(ME + "Status"), "Line"), Percent=r.get("Level"), Hint=hint,
          Exit=pad_input.words(r, ME, texts["exit"], texts["exitPad"]), Exercise=True, Show=True)

    # standing: aim, prompt and start
    s = standing
    aimed = pp.out(s.node_of(ME + "AimStation"), "Index")
    hide = s.fork(s.branch(s.op("GreaterEqual_IntInt", A=aimed, B=0)), 600)
    hide.run(ME + "ShowBoard", Title="", Percent=0, Hint="", Exit="", Exercise=False, Show=False)
    allowed = pp.out(s.node_of(ME + "InputAllowed", CheckHandUse=False), "Allowed")
    hand = inputs.typed_component(s, inputs.pawn(s), inputs.HAND)  # #2340: nor with a drawing (main.js !heldItem())
    allowed = s.op("BooleanAND", A=allowed, B=s.op("Not_PreBool", A=s.get("SheetHeld", inputs.HAND, hand)))
    blocked = s.fork(s.branch(allowed), 750)
    blocked.run(ME + "ShowBoard", Title=texts["blocked"], Percent=0, Hint="", Exit="", Exercise=False, Show=True)
    title = s.pure("KismetStringLibrary:Concat_StrStr", A=texts["aim"], B=s.item(s.get("Labels"), aimed))
    s.run(ME + "ShowBoard", Title=s.pure("KismetStringLibrary:Concat_StrStr", A=title, B=pad_input.words(s, ME, " · E", " · X")),
          Percent=0, Hint="", Exit="", Exercise=False, Show=True)
    s.branch(s.op("BooleanAND", A=pressed(s, ("E", "Gamepad_FaceButton_Left")), B=settled(s)))
    s.run(ME + "Begin", Index=aimed)


def send_pose(bp):
    """SendPose(): #3011 src/remote-pose.js restState while exercising: BPC_LundenNetwork sends the figure's root
    (spot.gymRoot) as its position, the apparatus heading (CurrentYaw) as its yaw and row 20 "kind,phase" (src/gymposewire.js:
    the exercise 1-8 and the effort level); empty again once the session ends. A station's root is bilinear in the level
    and the figure's height scale (BodyScale, gym-contract.json poses); on a route it is the eye less its height."""
    g, _ = pp.function(bp, "SendPose")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.pure("Pawn:IsLocallyControlled", target=who))
    found = g.pure("Actor:GetComponentByClass", target=who, ComponentClass=pp.class_path(NETWORK))
    g.branch(inputs.valid(g, found))
    wire = pp.cast_component(g, found, NETWORK)
    net = pp.class_path(NETWORK)
    idle = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Station"), B=0)), 500)
    idle.branch(idle.pure("KismetStringLibrary:NotEqual_StrStr", A=idle.get("GymWire", net, wire), B=""))
    idle.set("GymWire", "", net, wire)
    st = g.get("Station")
    level = g.op("FClamp", Value=g.get("Level"), Min=0, Max=1)
    scale = g.get("LifterScale")
    vec = lambda name, k: g.op("Multiply_VectorFloat", A=g.item(g.get(name), st), B=k)  # noqa: E731
    fixed = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=g.item(g.get("RootBase"), st), B=vec("RootCycle", level)),
                 B=g.op("Add_VectorVector", A=vec("RootScale", scale), B=vec("RootBoth", g.op("Multiply_DoubleDouble", A=level, B=scale))))
    walked = g.op("Subtract_VectorVector", A=g.pure(ME + "RouteEye", result="Eye"),
                  B=g.op("MakeVector", X=0, Y=0, Z=g.item(g.get("RootDrop"), st)))
    route = num(g, g.item(g.get("RouteLength"), st), "Greater", 0)
    g.set("GymRoot", g.op("SelectVector", A=walked, B=fixed, bPickA=route), net, wire)
    g.set("GymYaw", g.get("CurrentYaw"), net, wire)
    text = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.item(g.get("PoseKind"), st)), B=",")
    g.set("GymWire", g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=g.pure("KismetStringLibrary:Conv_DoubleToString", InDouble=level)), net, wire)


def id_before(bp):
    """IdBefore(A, B) -> Before: JavaScript's `String(a) < String(b)` (code unit by code unit, a prefix first), which
    src/outdoorgym.js observe uses to pick the lowest remote id."""
    g, p = pp.function(bp, "IdBefore", [("A", pp.STRING), ("B", pp.STRING)], [("Before", pp.BOOL)])
    S = "KismetStringLibrary:"
    la, lb = g.pure(S + "Len", S=p["A"]), g.pure(S + "Len", S=p["B"])
    k, done = g.count(0, g.op("Subtract_IntInt", A=g.op("Min", A=la, B=lb), B=1))
    ca = g.pure(S + "GetCharacterAsNumber", SourceString=p["A"], Index=k)
    cb = g.pure(S + "GetCharacterAsNumber", SourceString=p["B"], Index=k)
    g.branch(g.op("NotEqual_IntInt", A=ca, B=cb))
    g.ret(Before=g.op("Less_IntInt", A=ca, B=cb))
    g.fork(done, 500).ret(Before=g.op("Less_IntInt", A=la, B=lb))


def observe(bp):
    """Observe(): #3011 src/outdoorgym.js observe, the shared log. While this player is not on the bench press, the log
    follows the lowest-id remote player (BP_LundenPeer.PeerId, compared as the web's strings) whose gx exercise is the
    press (PoseKind of the log's station, 7) within the web's observerReach of the log (horizontally, gym-contract.json
    observer): at LogBase + phase × LogLift × that figure's height scale (the web's winner.avatar.object.scale.y);
    with nobody it rests at LogBase. The own press wins (Pose moves the log then)."""
    g, _ = pp.function(bp, "Observe")
    g.branch(g.op("NotEqual_IntInt", A=g.get("Station"), B=g.get("LogStation")))
    g.branch(inputs.valid(g, g.get("Log")))
    g.set("Watched", False)
    g.set("WatchedId", "")
    g.set("WatchedPhase", 0.0)
    g.set("WatchedScale", 1.0)
    peer_class = u.load_class(None, pp.class_path(PEER))
    rig_class = u.load_class(None, pp.class_path(RIG))
    if not peer_class or not rig_class:
        raise RuntimeError("Observe needs BP_LundenPeer and BP_LundenAvatar")
    peer_path = peer_class.get_path_name()
    found = g.run("GameplayStatics:GetAllActorsOfClass", ActorClass=peer_path)
    actor, _, done = g.loop(pp.out(found, "OutActors"))
    peer = g.cast(actor, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), peer_class)
    g.branch(g.op("EqualEqual_IntInt", A=g.get("GymKind", peer_path, peer), B=g.item(g.get("PoseKind"), g.get("LogStation"))))
    away = g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=inputs.location(g, peer), B=g.get("LogBase")))
    g.branch(num(g, away, "Less", g.get("ObserverReach")))
    pid = g.get("PeerId", peer_path, peer)
    first = g.op("Not_PreBool", A=g.get("Watched"))
    before = pp.out(g.node_of(ME + "IdBefore", A=pid, B=g.get("WatchedId")), "Before")
    g.branch(g.op("BooleanOR", A=first, B=before))
    g.set("Watched", True)
    g.set("WatchedId", pid)
    g.set("WatchedPhase", g.get("GymPhase", peer_path, peer))
    g.set("WatchedScale", 1.0)
    body = g.get("ChildActor", "/Script/Engine.ChildActorComponent", g.get("Figure", peer_path, peer))
    drawn = g.cast(body, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), rig_class)
    g.set("WatchedScale", g.get("HeightScale", rig_class.get_path_name(), drawn))
    g = g.fork(done, 900)
    move_log(g, g.get("WatchedPhase"), g.get("WatchedScale"))


def build_blueprint(spec, contract, rest_limits, board):
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in METHODS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    if any(len(s["eyes"]) != SAMPLES for s in spec["stations"]):
        raise RuntimeError(f"Every outdoor gym station needs {SAMPLES} eyes along its cycle")
    # #3011: the course routes follow the export's stations (their effort eyes all at the route's start, the glide's goal)
    routes = contract["routes"]
    stations = spec["stations"] + [{**r, "startYaw": r["yaw"], "eyes": [r["eyes"][0]] * SAMPLES, "log": None} for r in routes]
    plain = [0] * len(spec["stations"])
    route_eyes = [e for r in routes for e in r["eyes"]]
    course_ = contract["course"]
    poses = contract["poses"]
    defaults = {
        "RouteLength": [0.0] * len(plain) + [float(r["lengthCm"]) for r in routes],
        "RouteCount": plain + [len(r["eyes"]) - 1 for r in routes],
        "RouteFirst": plain + [sum(len(q["eyes"]) for q in routes[:i]) for i in range(len(routes))],
        "RouteFollow": [False] * len(plain) + [bool(r["follow"]) for r in routes],
        "RouteEyes": [u.Vector(*e) for e in route_eyes], "RouteHeadings": [float(h) for r in routes for h in r["headings"]],
        "RouteBack": [float(h) for r in routes for h in r["back"]],
        "Stride": float(course_["strideCm"]), "Speed": float(course_["speedCm"]), "TurnRate": float(course_["turnDeg"]),
        "MaxStep": float(contract["effort"]["maxStep"]),
        "PickCentre": [u.Vector(*s["pick"]["centre"]) for s in stations],
        "PickExtent": [u.Vector(*(v / 2 for v in s["pick"]["size"])) for s in stations],
        "PickYaw": [float(s["pick"]["yaw"]) for s in stations],
        "EyeLow": [u.Vector(*s["eyes"][0]) for s in stations], "Eyes": [u.Vector(*e) for s in stations for e in s["eyes"]],
        "Yaw": [float(s["yaw"]) for s in stations], "StartYaw": [float(s["startYaw"]) for s in stations],
        "StartPitch": [float(s["startPitch"]) for s in stations], "Lie": [s["kind"] == "lie" for s in stations],
        "Labels": [s["label"] for s in stations], "Ids": [s["id"] for s in stations],
        "LogStation": next(i for i, s in enumerate(stations) if s["log"]),
        "LogLift": float(next(s["log"]["lift"] for s in stations if s["log"])),
        "Centre": u.Vector(*spec["centre"]), "NearCm": 2500.0, "Reach": float(spec["reachCm"]), "Move": float(spec["move"]),
        "SitYaw": float(rest_limits["sit"]["yaw"]), "SitPitchMin": float(rest_limits["sit"]["pitch"][0]),
        "SitPitchMax": float(rest_limits["sit"]["pitch"][1]), "LieYaw": float(rest_limits["lie"]["yaw"]),
        "LiePitchMin": float(rest_limits["lie"]["pitch"][0]), "LiePitchMax": float(rest_limits["lie"]["pitch"][1]),
        "Station": -1, "SwitchedAt": -1e9,
        # #3011: the pose the others see (gym-contract.json poses, SendPose)
        "PoseKind": [int(poses[s["id"]]["kind"]) for s in stations],
        **{f"Root{k.title()}": [u.Vector(*poses[s["id"]].get(k, [0, 0, 0])) for s in stations] for k in ("base", "cycle", "scale", "both")},
        "RootDrop": [float(poses[s["id"]].get("dropCm", 0)) for s in stations],
        "ObserverReach": float(contract["observer"]["reachCm"]), "WatchedScale": 1.0,  # #3011: Observe
    }
    kinds = {"PickCentre": pp.array(pp.VEC), "PickExtent": pp.array(pp.VEC), "PickYaw": pp.array(pp.REAL),
             "EyeLow": pp.array(pp.VEC), "Eyes": pp.array(pp.VEC), "Yaw": pp.array(pp.REAL), "StartYaw": pp.array(pp.REAL),
             "StartPitch": pp.array(pp.REAL), "Lie": pp.array(pp.BOOL), "Labels": pp.array(pp.STRING), "Ids": pp.array(pp.STRING),
             "LogStation": pp.INT, "LogLift": pp.REAL, "Centre": pp.VEC, "NearCm": pp.REAL, "Reach": pp.REAL, "Move": pp.REAL,
             "SitYaw": pp.REAL, "SitPitchMin": pp.REAL, "SitPitchMax": pp.REAL, "LieYaw": pp.REAL, "LiePitchMin": pp.REAL,
             "LiePitchMax": pp.REAL, "RouteLength": pp.array(pp.REAL), "RouteCount": pp.array(pp.INT), "RouteFirst": pp.array(pp.INT),
             "RouteFollow": pp.array(pp.BOOL), "RouteEyes": pp.array(pp.VEC), "RouteHeadings": pp.array(pp.REAL), "RouteBack": pp.array(pp.REAL), "Stride": pp.REAL,
             "Speed": pp.REAL, "TurnRate": pp.REAL, "MaxStep": pp.REAL, "PoseKind": pp.array(pp.INT), "RootDrop": pp.array(pp.REAL),
             "ObserverReach": pp.REAL,
             **{f"Root{k}": pp.array(pp.VEC) for k in ("Base", "Cycle", "Scale", "Both")}}
    pp.variables(bp, {**kinds, **STATE, "Log": inputs.ACTOR, "Board": pp.BP.get_object_reference_type(board)})
    for name in ("Log", "Station", "Level", "LifterScale", "Peaked", "Cooldown", "Reps", "Counted", "Sessions", "Alpha", "Distance", "Intent", "CurrentYaw",
                 "LogBase", "LogLift", "Watched", "WatchedId", "WatchedPhase", "WatchedScale"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (the PIE test reads and plays the state)
    pad_input.add_pad_active(bp)
    inputs.input_allowed(bp)
    inputs.clear_sight(bp)
    texts = dict(contract["texts"])
    texts["pressPad"] = texts["press"].replace("Tryck F", "Tryck RT")
    texts["exitPad"] = "X / A / B: avsluta träningen"
    texts["routePressPad"] = texts["routePress"].replace("Tryck F", "Tryck RT").replace("E avslutar", "X avslutar")
    aim_station(bp)
    rustle(bp)
    begin(bp)
    limits(bp)
    glide(bp)
    end(bp)
    effort(bp, contract["effort"])  # (Advance, Push, Decay)
    course(bp)
    pose(bp)
    send_pose(bp)
    id_before(bp)
    observe(bp)  # #3011
    status(bp, texts)
    show_board(bp)
    tick(bp, texts)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.branch(inputs.valid(g, g.get("Log")))
    g.set("LogBase", g.pure("Actor:K2_GetActorLocation", target=g.get("Log")))
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    # once there is a player controller: it reads its keys before this actor's frame, so a key that goes down is
    # "just pressed" in exactly one of the gym's frames (without it one E could start and end a session)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))
    g.branch(inputs.valid(g, inputs.controller(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.set("Ordered", True)
    play.run(ME + "TickGym", DeltaSeconds=pp.out(tick_event, "DeltaSeconds"))
    play.run(ME + "SendPose")  # #3011
    play.run(ME + "Observe")  # #3011: main.js outdoorGym.observe(ghosts.others), every frame after the own gym
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1100)
    g.branch(inputs.valid(g, g.get("Board")))
    g.run(UMG + "Widget:RemoveFromParent", g.get("Board"))
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    for name, value in defaults.items():
        default.set_editor_property(name, value)
    save(bp)
    return bp.generated_class()


def build_level(cls, spec):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    zone = spec["zone"]
    source = f"/Game/Lunden/Generated/{zone}/Level_{zone}"
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    imported = maps.load_map(source)
    if not imported or not maps.save_map(imported, LEVEL):
        raise RuntimeError(f"Could not copy {source} to {LEVEL}")
    world = maps.load_map(LEVEL)
    node = next(s["log"]["node"] for s in spec["stations"] if s["log"])
    log, = [a for a in actors.get_all_level_actors() if isinstance(a, u.StaticMeshActor) and a.get_actor_label() == node]
    log.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    log.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    # the hidden walking blockers (the web's 2D obstacle outlines, 2.7 m tall here) stop the body, not the view: the web
    # aims at a station's pick box, which they would otherwise hide from every sight trace
    blockers = [a for a in actors.get_all_level_actors() if a.get_actor_label().startswith("utegym-block-")]
    if not blockers:
        raise RuntimeError("The utegym zone has no walking blockers")
    for blocker in blockers:
        for channel in (u.CollisionChannel.ECC_VISIBILITY, u.CollisionChannel.ECC_CAMERA):
            blocker.static_mesh_component.set_collision_response_to_channel(channel, u.CollisionResponseType.ECR_IGNORE)
    gym = actors.spawn_actor_from_class(cls, u.Vector(*spec["centre"]))
    gym.set_actor_label("Outdoor gym")
    gym.tags = [u.Name(TAG)]
    gym.set_editor_property("Log", log)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError(f"Could not save {LEVEL}")


def packages():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(DISK.iterdir()) if path.suffix in (".uasset", ".umap")} if DISK.is_dir() else {}


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    data = json.loads(measurements.read_text(encoding="utf-8"))
    spec, rest_limits = data["interaction"]["outdoorGym"], data["spawn"]["rest"]["limits"]
    spec = {**spec, "move": data["spawn"]["rest"]["move"]}
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    digest = hashlib.sha256(json.dumps([spec, rest_limits, contract["effort"], contract["texts"], contract["course"], contract["routes"], contract["poses"],
                                        contract["observer"]],
                                       sort_keys=True).encode())
    digest.update(imported["contentFingerprint"].encode())
    for module in (__file__, inputs.__file__, pp.__file__, pad_input.__file__):
        digest.update(Path(module).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    signature = digest.hexdigest()
    state = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.is_file() else {}
    exact = state.get("signature") == signature and state.get("files") == packages()
    if "--check" in argv:
        if not exact:
            raise RuntimeError("The outdoor gym is missing or stale: run build_outdoor_gym.py")
    elif "--force" in argv or not exact:
        board = make_panel()
        cls = build_blueprint(spec, contract, rest_limits, board)
        build_level(cls, spec)
        STAMP.write_text(json.dumps({"signature": signature, "files": packages()}, indent=1) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_OUTDOOR_GYM_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
