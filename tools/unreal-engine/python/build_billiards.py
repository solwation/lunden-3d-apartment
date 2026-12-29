"""Local billiards in the clubhouse (#2679): the web's table game (src/billiards.js) with its physics, rules and board.

BP_LundenBilliards (Generated/Billiards, an interaction listener) runs src/billiardphysics.js and src/billiardrules.js
in table metres from billiard-contract.json (billiard_physics.py, billiard_rules.py). Ordinary E on the table charges a
stroke and the next E strikes along the view with the power built up so far (billiards.js shoot/chargePower); walking
or looking away for chargeGrace cancels. E on the cue rack takes or returns a cue (the table needs one, #1661); E on the
wall board's left half switches Fri lek / 8-boll and on its right half racks a new round. The board shows the web's
lines (drawBoard); a refused press or the power being charged shows on its last line, because Unreal has no badge.
The exported static balls of build_clubhouse.py are hidden at play; this controller's own sixteen balls move.
#2682: through the launcher's room the table is the room's (billiard_shared.py, src/billiards.js onNet); without it, local. Builds after build_clubhouse.py and build_clubhouse_use.py.
#3000: the rest of the web's table: the balls' numerals and stripes (billiard_look.py) rolling with the balls, the impact
sounds (billiard_audio.py, the physics' Sound calls), the taken cue held in the view (playroomcues.js heldPose; hidden
while the table's cue shows), the HUD's power meter while charging (WBP_LundenCuePower, index.html #cue-power), the web's
badge for a refused stroke, and the table's prompt "Hämta en kö i stället först" without a cue (its door is Blocked).
The board's last line is the web's again: the seat or "Stöt genom att sikta på biljardbordet".
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse
import billiard_audio
import billiard_cues
import billiard_look
import billiard_peers
import billiard_physics as physics
import billiard_rules as rules
import billiard_shared as share
import inspect
import player_parts as pp
import river_material
import sign_font
from build_clubhouse import LEVEL, PROJECT, material, rgb_linear
from build_drawings import ensure_asset
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw
from build_network_peers import string_eq

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "billiard-contract.json"
FOLDER = "/Game/Lunden/Generated/Billiards"
ACTOR = FOLDER + "/BP_LundenBilliards"
FLAG = "Lunden.Billiards"
TAG = "billiards:2679"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
IDS = {"table": "billiard-table", "mode": "billiard-mode", "rack": "billiard-rack", "cues": "billiard-cue-rack"}
USE_INTERVAL_SECONDS = .18  # one action per press when the controller repeats a dispatch (as the Lime monitor)
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
K, S, A, UMG = "KismetSystemLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:", "/Script/UMG."
METER = FOLDER + "/WBP_LundenCuePower"  # #3000: index.html #cue-power
BADGE = "/Game/Lunden/Basketball/WBP_LundenBasketBadge"  # the web's stats.js badge line (build_basketball.py)
BADGE_SECONDS = 2.6  # (stats.js badge, as the basketball's)
DEG = 57.29577951308232


def objects(cls):
    return BP.get_object_reference_type(cls)


VARIABLES = {
    # physics (table metres)
    "Positions": pp.array(pp.VEC), "Velocities": pp.array(pp.VEC), "Active": pp.array(pp.BOOL), "Rack": pp.array(pp.VEC),
    "RespotSpots": pp.array(pp.VEC), "Pockets": pp.array(pp.VEC), "FirstHit": pp.INT, "Knocks": pp.INT, "Counted": pp.INT,
    # the table in the world
    "Centre": pp.VEC, "AxisX": pp.VEC, "AxisZ": pp.VEC, "BallActors": pp.array(objects(u.Actor)), "Cue": objects(u.Actor),
    "TablePick": objects(u.Actor),
    "BoardRows": pp.array(objects(u.TextRenderComponent)), "ModeText": objects(u.TextRenderComponent),
    # play
    "InShot": pp.BOOL, "Acc": pp.REAL, "StrokeT": pp.REAL, "StrokePull": pp.REAL, "StrokeOrigin": pp.VEC, "StrokeDir": pp.VEC,
    "AimDir": pp.VEC, "Charging": pp.BOOL, "ChargeT": pp.REAL, "ChargeOff": pp.REAL, "HasCue": pp.BOOL, "LastPower": pp.REAL,
    "Strokes": pp.INT, "BlockReason": pp.STRING, "Dirty": pp.BOOL, "NextUseAt": pp.REAL, "Steps": pp.INT,
    # #3000: sounds, the held cue, the HUD
    "Sounds": pp.array(objects(u.SoundBase)), "HitTimes": pp.array(pp.REAL), "LogSounds": pp.BOOL, "SoundKinds": pp.array(pp.INT),
    "SoundSpeeds": pp.array(pp.REAL), "SoundsPlayed": pp.INT, "HeldCue": objects(u.Actor), "CueAttached": pp.BOOL,
    "BadgeT": pp.REAL, "BadgeText": pp.STRING, "MeterShown": pp.INT,
    **rules.VARIABLES, **share.VARIABLES,
}
EDITABLE = ("Rack", "RespotSpots", "Pockets", "Centre", "AxisX", "AxisZ", "BallActors", "Cue", "TablePick", "BoardRows",
            "ModeText", "NoGroups", "AllRemaining", "NoScores", "Groups", "Remaining", "PlayerScores", "Winner", "Message")


def join(g, *parts):
    return rules.join(g, *parts)


def world_graph(bp):
    g, p = pp.function(bp, "TableToWorld", [("Spot", pp.VEC), ("Height", pp.REAL)], [("World", pp.VEC)], pure=True)
    x, z = physics.xy(g, p["Spot"])
    at = physics.add(g, g.get("Centre"), physics.add(g, physics.mul(g, g.get("AxisX"), x), physics.mul(g, g.get("AxisZ"), z)))
    g.ret(World=physics.add(g, at, g.op("MakeVector", X=0, Y=0, Z=p["Height"])))


def draw_balls_graph(bp, base, c, table):
    g, _ = pp.function(bp, "DrawBalls")
    actor, i, _ = g.loop(g.get("BallActors"))
    on = g.item(g.get("Active"), i)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=g.op("Not_PreBool", A=on))
    g.branch(on)
    at = g.pure(base + "TableToWorld", result="World", Spot=g.item(g.get("Positions"), i),
                Height=table["heightCm"] + c["ballR"] * 100)
    # #3000: roll by the distance moved (billiards.js update: about the horizontal axis across the motion, distance / ballR;
    # in Unreal's left-handed frame the axis (-dy, dx, 0) turns the top towards the motion, as the PIE test checks)
    moved = physics.sub(g, at, g.pure("Actor:K2_GetActorLocation", target=actor))
    dx, dy = physics.xy(g, moved)
    distance = g.op("VSize", A=g.op("MakeVector", X=dx, Y=dy, Z=0))
    angle = g.op("SelectFloat", A=physics.f(g, "Multiply", A=distance, B=DEG / (c["ballR"] * 100)), B=0,
                 bPickA=g.op("Greater_DoubleDouble", A=distance, B=1e-4))
    turn = g.op("RotatorFromAxisAndAngle", Axis=g.op("Normal", A=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=dy, B=-1), Y=dx, Z=0),
                                                       Tolerance=1e-12), Angle=angle)
    g.run("Actor:K2_AddActorWorldRotation", actor, DeltaRotation=turn, bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorLocation", actor, NewLocation=at, bSweep=False, bTeleport=True)


def sound_graph(bp, base, contract):
    """#3000: Sound(Kind, Spot, Speed): the web's onSound (billiards.js) through PlayroomSound.hit to sfx.billiard. Kind 0 cue,
    1 ball, 2 rail, 3 pocket (billiard_audio.KINDS). LogSounds keeps every call for the tests.
    Deviation: the web's voice budget (voices.take, voiceSeconds) is not modelled; the hit interval per kind is."""
    s, c, table = contract["sound"], contract["constants"], contract["table"]
    g, p = pp.function(bp, "Sound", [("Kind", pp.INT), ("Spot", pp.VEC), ("Speed", pp.REAL)])
    order = g.named("Utilities|FlowControl|Sequence")
    g.step(order, exec_out="then_0")
    g.branch(g.get("LogSounds"))
    g.run(A + "Array_Add", TargetArray=g.get("SoundKinds"), NewItem=p["Kind"])
    g.run(A + "Array_Add", TargetArray=g.get("SoundSpeeds"), NewItem=p["Speed"])
    g = g.fork(pp.out(order, "then_1"), g.y + 300)
    pocket = g.op("EqualEqual_IntInt", A=p["Kind"], B=3)
    # a ball falling into a pocket sounds even when it barely reached the lip; anything else below minSpeed is quiet
    g.branch(g.op("BooleanOR", A=pocket, B=g.op("GreaterEqual_DoubleDouble", A=p["Speed"], B=s["minSpeed"])))
    g.branch(g.op("Less_IntInt", A=p["Kind"], B=g.pure(A + "Array_Length", TargetArray=g.get("HitTimes"))))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=physics.f(g, "Subtract", A=now, B=g.item(g.get("HitTimes"), p["Kind"])),
                  B=s["hitInterval"]))
    physics.array_set(g, "HitTimes", p["Kind"], now)
    strength = g.op("SelectFloat", A=1, B=g.op("Sqrt", A=g.op("FMin", A=1, B=physics.f(
        g, "Divide", A=g.op("FMax", A=0, B=p["Speed"]), B=s["strokeSpeed"]))), bPickA=pocket)
    volume = physics.f(g, "Multiply", A=s["impactGain"], B=g.op("FMax", A=s["minGain"], B=g.op("FMin", A=1, B=strength)))
    at = g.pure(base + "TableToWorld", result="World", Spot=p["Spot"], Height=table["heightCm"] + c["ballR"] * 100)
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("Sounds"), p["Kind"]), Location=at, VolumeMultiplier=volume)
    g.set("SoundsPlayed", g.op("Add_IntInt", A=g.get("SoundsPlayed"), B=1))


def notice_graph(bp):
    """#3000: Notice(Text): the web's badge (stats.js) for a refused press, the room's refusal, or a full hand."""
    g, p = pp.function(bp, "Notice", [("Text", pp.STRING)])
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=p["Text"])))
    g.set("BadgeText", p["Text"])
    g.set("BadgeT", BADGE_SECONDS)


def hud_graphs(bp, base, contract, door):
    """#3000: per frame, also while paused: the badge, the power meter (src/main.js updateCuePower), the held cue in the
    view, a cue put back when the hand takes something else, and the table's prompt without a cue."""
    held = contract["held"]
    g, p = pp.function(bp, "HudBadge", [("Delta", pp.REAL)])
    g.set("BadgeT", g.op("FMax", A=0, B=physics.f(g, "Subtract", A=g.get("BadgeT"), B=p["Delta"])))
    g.branch(g.pure(K + "IsValid", Object=g.get("Badge")))
    hide = g.branch(g.op("Greater_DoubleDouble", A=g.get("BadgeT"), B=0))
    g.run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="HitTestInvisible")
    g.run(pp.class_path(BADGE) + ":ShowLine", g.get("Badge"), Text=g.get("BadgeText"))
    g.fork(hide, g.y + 300).run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="Collapsed")

    g, _ = pp.function(bp, "HudMeter")
    g.branch(g.pure(K + "IsValid", Object=g.get("Meter")))
    percent = g.op("SelectInt", A=g.op("Round", A=physics.f(g, "Multiply", A=g.pure(base + "ChargePower", result="Power"), B=100)),
                   B=-1, bPickA=g.get("Charging"))
    g.branch(g.op("NotEqual_IntInt", A=percent, B=g.get("MeterShown")))
    g.set("MeterShown", percent)
    off = g.branch(g.op("GreaterEqual_IntInt", A=g.get("MeterShown"), B=0))
    g.run(UMG + "Widget:SetVisibility", g.get("Meter"), InVisibility="HitTestInvisible")
    g.run(pp.class_path(METER) + ":ShowPower", g.get("Meter"), Percent=g.get("MeterShown"))
    g.fork(off, g.y + 300).run(UMG + "Widget:SetVisibility", g.get("Meter"), InVisibility="Collapsed")

    # the held cue rides on the view: playroomcues.js heldPose (camera-local; the butt, the tip's direction)
    g, _ = pp.function(bp, "HudAttach")
    g.branch(g.op("Not_PreBool", A=g.get("CueAttached")))
    g.branch(g.pure(K + "IsValid", Object=g.get("HeldCue")))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=camera))
    root = g.pure("Actor:K2_GetRootComponent", target=camera)
    g.run("Actor:K2_AttachToComponent", g.get("HeldCue"), Parent=root, SocketName="None", LocationRule="SnapToTarget",
          RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    bx, by, bz = held["butt"]
    tx, ty, tz = held["tip"]
    half = held["length"] * 50
    turn = u.MathLibrary.make_rot_from_z(u.Vector(tx, ty, tz))
    g.run("Actor:K2_SetActorRelativeLocation", g.get("HeldCue"), NewRelativeLocation=g.op(
        "MakeVector", X=bx + tx * half, Y=by + ty * half, Z=bz + tz * half), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", g.get("HeldCue"), NewRelativeRotation=g.op(
        "MakeRotator", Roll=turn.roll, Pitch=turn.pitch, Yaw=turn.yaw), bSweep=False, bTeleport=True)
    g.set("CueAttached", True)

    # the hand holds the cue (cue_hand.py): its arm round it, and nothing else taken while it is held, as the web's
    # BilliardCue (a Holdable that is not pocketable)
    g, _ = pp.function(bp, "HudHand")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(g.pure(K + "IsValid", Object=found))
    hand = pp.cast_component(g, found, HAND)
    g.set("CueHeld", g.get("HasCue"), owner=pp.class_path(HAND), target=hand)
    # #2340: a drawing taken with the cue in hand sends the cue back to the rack (holdable.js setHeld: prev.putBack)
    g.branch(g.op("BooleanAND", A=g.get("HasCue"), B=g.get("SheetHeld", pp.class_path(HAND), hand)))
    g.run(base + "ToggleCue")

    # the table's E is blocked without a cue: its door is open and its blocker (CueState) is open while HasCue is false, so
    # the HUD shows BlockedText (build_ui.py UpdateUsePrompt) and Apply refuses the press, as the web's blocked target
    g, _ = pp.function(bp, "HudPrompt")
    owner = pp.class_path(DOOR)
    g.branch(g.pure(K + "IsValid", Object=g.get("TableDoor")))
    g.set("TargetOpen", True, owner=owner, target=g.get("TableDoor"))
    g.branch(g.pure(K + "IsValid", Object=g.get("CueState")))
    g.set("TargetOpen", g.op("Not_PreBool", A=g.get("HasCue")), owner=owner, target=g.get("CueState"))

    g, p = pp.function(bp, "Hud", [("Delta", pp.REAL)])
    g.run(base + "HudBadge", Delta=p["Delta"])
    g.run(base + "HudMeter")
    g.run(base + "HudAttach")
    g.run(base + "HudHand")
    g.run(base + "HudPrompt")


def meter_widget(contract):
    """#3000: WBP_LundenCuePower, index.html #cue-power: "Kraft", a bar, "NN %" and the keys, low in the middle while a
    stroke charges. ShowPower(Percent). Deviations: one amber fill instead of the web's green-to-orange gradient, and the
    keyboard's words also for a pad."""
    hud = contract["hud"]
    signature = hashlib.sha256((inspect.getsource(meter_widget) + json.dumps(hud, sort_keys=True)).replace("\r\n", "\n").encode()
                               + Path(pp.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    old = ASSETS.load_asset(METER) if ASSETS.does_asset_exist(METER) else None
    if old and ASSETS.get_metadata_tag(old, FLAG) == signature:
        return old.generated_class()
    bp = ensure_asset(METER, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup, add = u.EditorUtilityLibrary.find_source_widget_by_name, u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Bar"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
        slot.set_alignment(u.Vector2D(.5, 1))
        slot.set_position(u.Vector2D(0, -150))  # (index.html: bottom 150 px)
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(12, 5, 12, 5))
        frame.set_brush_color(u.LinearColor(20 / 255, 35 / 255, 45 / 255, .8))
        add(bp, u.HorizontalBox, "Row", "Panel")

        def words(name, text, size=15):
            block = add(bp, u.TextBlock, name, "Row")
            font = block.get_editor_property("font")
            font.set_editor_property("size", size)
            block.set_editor_property("font", font)
            block.set_text(u.Text(text))
            block.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
            block.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
            block.get_editor_property("slot").set_padding(u.Margin(0, 0, 8, 0))
            return block

        words("Label", hud["meter"])
        box = add(bp, u.SizeBox, "BarBox", "Row")
        box.set_width_override(120)
        box.set_height_override(8)
        box.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        box.get_editor_property("slot").set_padding(u.Margin(0, 0, 8, 0))
        bar = add(bp, u.ProgressBar, "Bar", "BarBox")
        bar.set_editor_property("fill_color_and_opacity", u.LinearColor(.89, .53, .02, 1))
        bar.set_editor_property("percent", .15)
        wrapper = add(bp, u.InvalidationBox, "PercentBox", "Row")
        wrapper.set_editor_property("can_cache", False)
        wrapper.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
        block = add(bp, u.TextBlock, "PercentText", "PercentBox")
        font = block.get_editor_property("font")
        font.set_editor_property("size", 15)
        block.set_editor_property("font", font)
        block.set_text(u.Text("15" + hud["percent"]))
        block.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
        keys = words("Keys", hud["keys"], 13)
        keys.get_editor_property("slot").set_padding(u.Margin(10, 0, 0, 0))
    editor = (pp.GRAPH.get_graph_editor_by_name(bp, "ShowPower")
              if "ShowPower" in [str(name) for name in BP.list_graph_names(bp)] else None)
    if editor:
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        g, p = pp.Graph(editor, pp.out(entry, "then"), bp), {"Percent": pp.out(entry, "Percent")}
    else:
        g, p = pp.function(bp, "ShowPower", [("Percent", pp.INT)])
    g.run(UMG + "ProgressBar:SetPercent", g.get("Bar"),
          InPercent=g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=p["Percent"]), B=100))
    block = g.pure(UMG + "ContentWidget:GetContent", g.get("PercentBox"))
    text = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.pure(
        S + "Concat_StrStr", A=g.pure(S + "Conv_IntToString", InInt=p["Percent"]), B=hud["percent"])))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, FLAG, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + METER)
    return bp.generated_class()


def charge_graph(bp, c):
    g, _ = pp.function(bp, "ChargePower", outputs=[("Power", pp.REAL)])
    x = physics.f(g, "Divide", A=g.get("ChargeT"), B=c["chargeSeconds"])
    whole = g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=physics.f(g, "Divide", A=x, B=2)))
    u_ = physics.f(g, "Subtract", A=x, B=physics.f(g, "Multiply", A=2, B=whole))  # x % 2 (x >= 0)
    k = g.op("SelectFloat", A=u_, B=physics.f(g, "Subtract", A=2, B=u_), bPickA=g.op("LessEqual_DoubleDouble", A=u_, B=1))
    power = physics.f(g, "Add", A=c["minPower"], B=physics.f(g, "Multiply", A=1 - c["minPower"], B=k))
    g.ret(Power=g.op("SelectFloat", A=power, B=0, bPickA=g.get("Charging")))


def aim_graph(bp, reach_cm):
    g, _ = pp.function(bp, "AimFromCamera")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=camera))
    forward = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    fx, fy = physics.xy(g, forward)
    flat = g.op("MakeVector", X=fx, Y=fy, Z=0)
    tx = g.op("Dot_VectorVector", A=flat, B=physics.div(g, g.get("AxisX"), 100))
    tz = g.op("Dot_VectorVector", A=flat, B=physics.div(g, g.get("AxisZ"), 100))
    d = physics.vec(g, tx, tz)
    g.branch(g.op("Greater_DoubleDouble", A=g.op("VSize", A=d), B=1e-4))
    g.set("AimDir", g.op("Normal", A=d, Tolerance=1e-8))

    g, _ = pp.function(bp, "Aimed", outputs=[("Aimed", pp.BOOL)])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.fork(g.branch(g.pure(K + "IsValid", Object=camera)), 300).ret(Aimed=False)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    trace = g.node_of(K + "LineTraceSingle", Start=eye, End=physics.add(g, eye, physics.mul(g, ahead, reach_cm)),
                      TraceChannel="TraceTypeQuery1", bTraceComplex=False, bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    g.ret(Aimed=g.op("BooleanAND", A=pp.out(trace, "ReturnValue"),
                     B=g.op("EqualEqual_ObjectObject", A=pp.out(hit, "HitActor"), B=g.get("TablePick"))))


def cue_graph(bp, base, c, table):
    g, p = pp.function(bp, "DrawCue", [("Aimed", pp.BOOL)])
    stroking = g.op("Greater_DoubleDouble", A=g.get("StrokeT"), B=0)
    moving = g.pure(base + "IsMoving", result="Moving")
    ready = g.op("BooleanAND", A=g.op("Not_PreBool", A=moving),
                 B=g.op("BooleanAND", A=g.get("HasCue"), B=g.op("BooleanOR", A=p["Aimed"], B=g.get("Charging"))))
    show = g.op("BooleanOR", A=stroking, B=ready)
    g.run("Actor:SetActorHiddenInGame", g.get("Cue"), bNewHidden=g.op("Not_PreBool", A=show))
    # #3000: the cue in the hand, hidden while the table's cue shows (playroomcues.js BilliardCue.tick)
    held = g.op("BooleanAND", A=g.get("HasCue"), B=g.op("Not_PreBool", A=show))
    keep = g.fork(g.branch(g.pure(K + "IsValid", Object=g.get("HeldCue"))), g.y + 300)
    g.run("Actor:SetActorHiddenInGame", g.get("HeldCue"), bNewHidden=g.op("Not_PreBool", A=held))
    joined = g.named("Utilities|FlowControl|Sequence")
    g.step(joined, exec_out="then_0")
    pp.link(keep.exec, pp.inp(joined, "execute"))
    g.run(base + "SendCue", Show=show)  # #3002: our cue for the other players (billiards.js cueState)
    g.branch(show)
    origin = g.op("SelectVector", A=g.get("StrokeOrigin"), B=g.item(g.get("Positions"), 0), bPickA=stroking)
    d = g.op("SelectVector", A=g.get("StrokeDir"), B=g.get("AimDir"), bPickA=stroking)
    k = g.op("SelectFloat", A=physics.f(g, "Subtract", A=1, B=physics.f(g, "Divide", A=g.get("StrokeT"), B=c["strokeSeconds"])),
             B=0, bPickA=stroking)
    left = physics.f(g, "Subtract", A=1, B=k)
    swing = physics.f(g, "Subtract", A=physics.f(g, "Multiply", A=g.get("StrokePull"), B=physics.f(g, "Multiply", A=left, B=left)),
                      B=physics.f(g, "Multiply", A=g.op("Sin", A=physics.f(g, "Multiply", A=k, B=3.141592653589793)), B=c["cueTravel"]))
    charged = physics.f(g, "Multiply", A=g.pure(base + "ChargePower", result="Power"), B=c["chargePull"])
    back = g.op("SelectFloat", A=swing, B=charged, bPickA=stroking)
    g.run(base + "PlaceCue", Target=g.get("Cue"), Origin=origin, Dir=d, Back=back)  # (billiard_peers.py, #3002)


# Keys match the rows assembled by DrawBoard. Positions and type sizes come from the web canvas.
BOARD_ROWS = (
    ("title", .5, "titleY", "titleSize", (243, 240, 229)),
    ("mode", .5, "modeY", "textSize", (184, 216, 211)),
    ("name1", .25, "nameY", "textSize", (184, 216, 211)),
    ("name2", .75, "nameY", "textSize", (184, 216, 211)),
    ("score1", .25, "scoreY", "scoreSize", (255, 229, 161)),
    ("score2", .75, "scoreY", "scoreSize", (255, 229, 161)),
    ("total", .5, "scoreY", "scoreSize", (255, 229, 161)),
    ("message", .5, "messageY", "textSize", (184, 216, 211)),
    ("seat", .5, "seatY", "textSize", (184, 216, 211)),
)


def board_graph(bp, base, texts, board):
    g, p = pp.function(bp, "DrawLine", [("Row", objects(u.TextRenderComponent)), ("Label", pp.STRING), ("Width", pp.REAL)])
    g.run("TextRenderComponent:K2_SetText", p["Row"], Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Label"]))
    g.run("TextRenderComponent:SetXScale", p["Row"], Value=1)
    bounds = g.pure("TextRenderComponent:GetTextLocalSize", p["Row"])
    natural_width = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=bounds), "Y")
    fit = physics.f(g, "Divide", A=p["Width"], B=g.op("FMax", A=natural_width, B=1))
    g.run("TextRenderComponent:SetXScale", p["Row"], Value=g.op("FMin", A=1, B=fit))

    g, _ = pp.function(bp, "DrawBoard")
    g.set("Dirty", False)
    g.run(base + "Score")
    eight = rules.eq(g, g.get("Mode"), 1)
    over = g.get("Over")
    seat = lambda i: g.pure(base + "SeatLabel", result="Label", Index=i)  # #3002: the seat's player by name
    title = rules.pick(g, rules.pick(g, join(g, seat(g.get("Winner")), " vinner!"), join(g, "Tur: ", seat(g.get("Turn"))), over),
                       "Biljard · Fri lek", eight)
    target = g.pure(base + "Target", result="Text")
    mode_line = rules.pick(g, rules.pick(g, "Omgången är slut", join(g, "8-boll · Mål: ", target), over),
                           "Fri lek · välj 8-boll för turer och vinnare", eight)

    def score(i):
        group = g.item(g.get("Groups"), i)
        label = rules.pick(g, "hela", "halva", rules.eq(g, group, 1))
        points = join(g, "Poäng: ", rules.num(g, g.item(g.get("PlayerScores"), i)), " / 7 ", label)
        return rules.pick(g, "Grupp ej vald", points, rules.eq(g, group, 0))

    total = join(g, "Sänkta bollar: ", rules.num(g, g.get("Total")), " / 15")
    mine = share.seat_hint(g)
    idle = rules.pick(g, join(g, texts["seat"], rules.num(g, g.op("Add_IntInt", A=mine, B=1))),
                      "Stöt genom att sikta på biljardbordet", g.op("GreaterEqual_IntInt", A=mine, B=0))
    labels = {"title": title, "mode": mode_line, "message": g.get("Message"), "seat": idle, "total": rules.pick(g, "", total, eight)}
    for i in range(2):
        labels[f"name{i+1}"] = rules.pick(g, seat(i), "", eight)
        labels[f"score{i+1}"] = rules.pick(g, score(i), "", eight)
    for i, (key, x, *_) in enumerate(BOARD_ROWS):
        width = board["size"][0] * ((1 if x == .5 else .5) - 2 * board["ui"]["pad"])
        g.run(base + "DrawLine", Row=g.item(g.get("BoardRows"), i), Label=labels[key], Width=width)
    modes = rules.pick(g, texts["modes"]["eight"], texts["modes"]["free"], eight)
    g.run(base + "DrawLine", Row=g.get("ModeText"), Label=join(g, "Läge: ", modes),
          Width=board["size"][0] * (.5 - 3 * board["ui"]["pad"]))


def play_graphs(bp, base, c, texts):
    g, p = pp.function(bp, "NewRack", [("NewMode", pp.INT)])
    # #3000: the web's rotations go back to identity in the table's frame: a ball's local X along the table's length
    # (AxisX), local Y across (AxisZ), so the numeral discs face the table's ends as in the web
    ball, _, unturned = g.loop(g.get("BallActors"))
    g.run("Actor:K2_SetActorRotation", ball, NewRotation=g.op("MakeRotFromX", X=g.get("AxisX")), bTeleportPhysics=True)
    g = g.fork(unturned, g.y + 300)
    g.run(base + "ResetRack")
    g.run(base + "RulesReset", NewMode=p["NewMode"])
    g.set("InShot", False)
    g.set("StrokeT", 0)
    g.set("Charging", False)
    g.set("BlockReason", "")
    g.set("Dirty", True)

    g, _ = pp.function(bp, "CancelCharge")
    g.set("Charging", False)
    g.set("ChargeOff", 0)

    g, p = pp.function(bp, "Strike", [("Power", pp.REAL)])
    g.run(base + "AimFromCamera")
    # #2682: a shared table: the room runs the stroke and everybody plays it when its 'S' comes (billiards.js strike)
    local = g.branch(g.get("Shared"))
    g.pure(base + "SendPool", result="Sent", Kind="s", Direction=g.get("AimDir"), Power=p["Power"])
    g.set("LastPower", p["Power"])
    g.set("BlockReason", "")
    g.set("Dirty", True)
    g.ret()
    g = g.fork(local, 300)
    shot = g.pure(base + "PhysicsShoot", result="Shot", Direction=g.get("AimDir"), Power=p["Power"])
    refused = g.branch(shot)
    g.run(A + "Array_Clear", TargetArray=g.get("Pocketed"))  # rules.beginShot
    g.set("InShot", True)
    g.set("Acc", 0)
    g.set("StrokePull", physics.f(g, "Multiply", A=p["Power"], B=c["chargePull"]))
    g.set("StrokeOrigin", g.item(g.get("Positions"), 0))
    g.set("StrokeDir", g.get("AimDir"))
    g.set("StrokeT", c["strokeSeconds"])
    g.set("LastPower", p["Power"])
    g.set("Strokes", g.op("Add_IntInt", A=g.get("Strokes"), B=1))
    g.set("BlockReason", "")
    g.set("Dirty", True)
    no = g.fork(refused, 600)
    no.set("BlockReason", texts["busy"])
    no.set("Dirty", True)

    # billiards.js shoot(camera) with main.js's held-item check
    g, _ = pp.function(bp, "Shoot")
    g.set("BlockReason", "")
    g.set("Dirty", True)

    def refuse(condition, text, cancel=True):
        stop = g.fork(g.branch(condition), g.y + 300)
        if cancel:
            stop.run(base + "CancelCharge")
        stop.set("BlockReason", text)
        stop.ret()

    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    hand = pp.cast_component(g, found, HAND)
    refuse(g.op("Less_IntInt", A=g.get("Held", pp.class_path(HAND), hand), B=0), texts["hand"], cancel=False)
    refuse(g.get("HasCue"), texts["noCue"])
    refuse(g.op("Not_PreBool", A=g.get("Over")), texts["over"])
    busy = g.op("BooleanOR", A=g.op("BooleanOR", A=g.pure(base + "IsMoving", result="Moving"), B=g.get("InShot")),
                B=g.op("Greater_DoubleDouble", A=g.get("WaitT"), B=0))  # (waitT: a request to the room is out)
    refuse(g.op("Not_PreBool", A=busy), texts["busy"])
    start = g.fork(g.branch(g.get("Charging")), g.y + 600)
    start.set("Charging", True)
    start.set("ChargeT", 0)
    start.set("ChargeOff", 0)
    power = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=physics.f(
        g, "Multiply", A=g.pure(base + "ChargePower", result="Power"), B=100))), B=100)
    g.set("LastPower", power)
    g.run(base + "CancelCharge")
    g.run(base + "Strike", Power=g.get("LastPower"))

    g, _ = pp.function(bp, "ToggleCue")
    # #3000: a cue is taken only with an empty hand (playroomcues.js takeTarget.blocked); putting it back always works
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    busy = g.fork(g.branch(g.op("BooleanOR", A=g.get("HasCue"), B=g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=found)))), g.y + 300)
    hand = pp.cast_component(busy, found, HAND)
    free = busy.branch(busy.op("BooleanOR", A=busy.op("GreaterEqual_IntInt", A=busy.get("Held", pp.class_path(HAND), hand), B=0),
                               B=busy.get("SheetHeld", pp.class_path(HAND), hand)))  # #2340: nor with a drawing
    busy.run(base + "Notice", Text=texts["hand"])
    busy.ret()
    joined = g.named("Utilities|FlowControl|Sequence")
    g.step(joined, exec_out="then_0")
    pp.link(free, pp.inp(joined, "execute"))
    billiard_cues.toggle_graph(g, base, texts["empty"])  # #2350: which of the four cues, and telling the room

    g, p = pp.function(bp, "Advance", [("Delta", pp.REAL)])
    dt = p["Delta"]
    g.set("WaitT", g.op("FMax", A=0, B=physics.f(g, "Subtract", A=g.get("WaitT"), B=dt)))
    g.set("Acc", g.op("FMin", A=physics.f(g, "Add", A=g.get("Acc"), B=dt), B=c["maxFrame"]))
    g.set("Steps", g.op("FFloor", A=physics.f(g, "Divide", A=g.get("Acc"), B=c["step"])))
    _, stepped = g.count(1, g.get("Steps"))
    # #3318: a step with every ball at rest and the cue ball on the table changes nothing (velocities under stopSpeed are
    # zeroed by the step itself), but it is 2 substeps x 2 passes x 120 pairs of Blueprint calls, 120 times a second:
    # about 100 ms a frame in PIE. So the fixed-step clock runs on as before and only the empty steps are skipped.
    g.branch(g.op("BooleanOR", A=g.pure(base + "IsMoving", result="Moving"),
                  B=g.op("Not_PreBool", A=g.item(g.get("Active"), 0))))
    g.run(base + "PhysicsStep")
    h = g.fork(stepped, 500)
    h.set("Acc", physics.f(h, "Subtract", A=h.get("Acc"), B=physics.f(h, "Multiply", A=h.op("Conv_IntToDouble", InInt=h.get("Steps")), B=c["step"])))
    h.set("StrokeT", h.op("FMax", A=0, B=physics.f(h, "Subtract", A=h.get("StrokeT"), B=dt)))
    h.run(base + "AimFromCamera")
    aimed = h.pure(base + "Aimed", result="Aimed")
    h.branch(h.get("Charging"))
    h.set("ChargeT", physics.f(h, "Add", A=h.get("ChargeT"), B=dt))
    h.set("ChargeOff", h.op("SelectFloat", A=0, B=physics.f(h, "Add", A=h.get("ChargeOff"), B=dt), bPickA=aimed))
    h.set("Dirty", True)
    lost = h.op("BooleanOR", A=h.op("Greater_DoubleDouble", A=h.get("ChargeOff"), B=c["chargeGrace"]),
                B=h.op("BooleanOR", A=h.pure(base + "IsMoving", result="Moving"), B=h.get("InShot")))
    h.branch(lost)
    h.run(base + "CancelCharge")


def advance_tail(bp, base):
    """The second half of a frame: a finished stroke goes to the rules; balls, cue and board are drawn."""
    g, p = pp.function(bp, "FinishFrame", [("Aimed", pp.BOOL)])
    rolling = g.pure(base + "IsMoving", result="Moving")
    done = g.op("BooleanAND", A=g.get("InShot"), B=g.op("BooleanAND", A=g.op("LessEqual_DoubleDouble", A=g.get("StrokeT"), B=0),
                                                         B=g.op("Not_PreBool", A=rolling)))
    skip = g.branch(done)
    g.set("InShot", False)
    local = g.branch(g.get("HasPending"))
    g.run(base + "FinishNow")  # #2682: the room's stroke ends in its own end snapshot
    ended = g.fork(local, g.y + 300)
    ended.run(base + "EndShot", FirstHit=ended.get("FirstHit"))
    ended.run(base + "Notice", Text=ended.get("Message"))  # main.js billiards.onEvent: the verdict as a badge
    ended.set("Dirty", True)
    draw = g.run(base + "DrawBalls")
    pp.link(skip, pp.inp(draw, "execute"))
    pp.link(ended.exec, pp.inp(draw, "execute"))
    g.run(base + "DrawCue", Aimed=p["Aimed"])
    g.branch(g.get("Dirty"))
    g.run(base + "DrawBoard")


def use_graph(bp, base):
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(name) for name in BP.list_graph_names(bp)]:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
        graph.remove_nodes([n for n in graph.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    ident, source = pp.out(entry, "Id"), pp.out(entry, "Source")
    g.branch(g.pure(K + "IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextUseAt")))
    g.set("NextUseAt", g.op("Add_DoubleDouble", A=now, B=USE_INTERVAL_SECONDS))
    def ask(kind, local):
        """#2682: the board's buttons ask the room on a shared table (billiards.js toggleMode / requestRack)."""
        def run(c):
            alone = c.branch(c.get("Shared"))
            c.pure(base + "SendPool", result="Sent", Kind=kind, Direction="1,0,0", Power=1)
            c.run(base + "DrawBoard")
            lc = c.fork(alone, c.y + 150)
            local(lc)
            lc.run(base + "DrawBoard")
        return run

    def plain(action):
        def run(c):
            action(c)
            c.run(base + "DrawBoard")
        return run

    chain = g
    def shoot(c):
        c.run(base + "Shoot")
        c.run(base + "Notice", Text=c.get("BlockReason"))  # #3000: main.js badge(blockReason)

    for key, action in (("table", plain(shoot)),
                        ("mode", ask("m", lambda c: c.run(base + "NewRack", NewMode=c.op("Subtract_IntInt", A=1, B=c.get("Mode"))))),
                        ("rack", ask("r", lambda c: c.run(base + "NewRack", NewMode=c.get("Mode")))),
                        ("cues", plain(lambda c: c.run(base + "ToggleCue")))):
        other = chain.branch(string_eq(chain, ident, IDS[key]))
        action(chain)
        chain = chain.fork(other, chain.y + 450)

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    found = events.node_of("GameplayStatics:GetAllActorsWithTag", Tag="clubhouse:billiardBall")
    statics = pp.out(found, "OutActors")
    events.run(base + "HideAll", Actors=statics)
    events.run(base + "NewRack", NewMode=0)
    events.run(base + "DrawBalls")
    events.run(base + "DrawCue", Aimed=False)
    events.run(base + "DrawBoard")
    # #3000: the badge and the power meter
    for var, path, order in (("Badge", BADGE, 2), ("Meter", METER, 3)):
        widget = events.named("UserInterface|CreateWidget")
        pp.feed(widget, "Class", pp.class_path(path))
        pp.feed(widget, "OwningPlayer", events.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
        events.step(widget)
        events.set(var, pp.out(widget, "ReturnValue"))
        events.run(UMG + "UserWidget:AddToViewport", events.get(var), ZOrder=order)
        events.run(UMG + "Widget:SetVisibility", events.get(var), InVisibility="Collapsed")
    events.set("MeterShown", -1)
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 900)
    # #3000: the actor ticks while the game is paused only to cancel a charge (the web's Esc) and keep the HUD right
    paused = events.branch(events.op("Not_PreBool", A=events.pure("GameplayStatics:IsGamePaused")))
    events.run(base + "ReadRoom")  # #2682
    events.run(base + "ReadCues")  # #2350
    events.run(base + "CueKeys")  # #2350: E on the floor lays the held cue, on a lying one takes it
    events.run(base + "Advance", Delta=pp.out(tick, "DeltaSeconds"))
    events.run(base + "WatchSeats")  # #3002: a seat's name that comes later redraws the board
    events.run(base + "FinishFrame", Aimed=events.pure(base + "Aimed", result="Aimed"))
    events.run(base + "DrawRemoteCues", Delta=pp.out(tick, "DeltaSeconds"))  # #3002
    events.run(base + "Hud", Delta=pp.out(tick, "DeltaSeconds"))
    still = events.fork(paused, events.y + 300)
    still.run(base + "CancelCharge")
    still.run(base + "Hud", Delta=0)


def hide_graph(bp):
    g, p = pp.function(bp, "HideAll", [("Actors", pp.array(objects(u.Actor)))])
    actor, _, _ = g.loop(p["Actors"])
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)


def make_controller(contract):
    parent = u.load_class(None, pp.class_path(LISTENER))
    if not parent:
        raise RuntimeError("The stock interaction listener is required")
    digest = hashlib.sha256(json.dumps(contract, sort_keys=True).encode())
    for module in (Path(__file__), Path(physics.__file__), Path(rules.__file__), Path(share.__file__), Path(pp.__file__),
                   Path(billiard_peers.__file__), Path(billiard_cues.__file__), Path(billiard_cues.pad_input.__file__)):
        digest.update(module.read_bytes().replace(b"\r\n", b"\n"))
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest.hexdigest():
        return existing.generated_class()
    if existing:
        # Rebuild in place: deleting a Blueprint whose instances the saved Interaction level holds crashes the editor.
        names = [str(name) for name in BP.list_graph_names(existing)]
        for name in ("EventGraph", "OnInteractableChanged"):
            if name in names:
                editor = pp.GRAPH.get_graph_editor_by_name(existing, name)
                editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, parent)
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    base = pp.class_path(ACTOR) + ":"
    c, table, texts = contract["constants"], contract["table"], contract["texts"]
    door = u.load_class(None, pp.class_path(DOOR))
    pp.variables(bp, {**VARIABLES, **billiard_cues.VARIABLES, "Badge": objects(u.load_class(None, pp.class_path(BADGE))),
                      "Meter": objects(u.load_class(None, pp.class_path(METER))), "TableDoor": objects(door), "CueState": objects(door)})
    for name in (*VARIABLES, *billiard_cues.VARIABLES, "Badge", "Meter", "TableDoor", "CueState"):  # (the PIE test lays the table and reads the state)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    world_graph(bp)
    sound_graph(bp, base, contract)  # #3000 (the physics calls Sound)
    notice_graph(bp)  # (Shoot, ToggleCue and the room's refusal call Notice)
    rules.install(bp, base)  # (Boundary calls NotePocket)
    physics.install(bp, base, contract)
    share.install(bp, base, contract)  # (before Strike, which asks the room)
    billiard_cues.install(bp, base, contract)  # #2350 (before ToggleCue, which calls them)
    hide_graph(bp)
    draw_balls_graph(bp, base, c, table)
    charge_graph(bp, c)
    aim_graph(bp, c["reach"] * 100)
    billiard_peers.install(bp, base, c, table)  # #3002 (before DrawCue, which calls PlaceCue and SendCue)
    cue_graph(bp, base, c, table)
    board_graph(bp, base, texts, contract["board"])
    play_graphs(bp, base, c, texts)
    advance_tail(bp, base)
    hud_graphs(bp, base, contract, door)
    use_graph(bp, base)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    tick.set_editor_property("tick_even_when_paused", True)  # #3000
    defaults.set_editor_property("primary_actor_tick", tick)
    ASSETS.set_metadata_tag(bp, FLAG, digest.hexdigest())
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + ACTOR)
    return bp.generated_class()


def board_ink():
    """Compensate for the game's fixed exposure so the canvas letters remain white across the table."""
    path = FOLDER + "/M_BilliardText"
    ink = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    gain = river_material.display_gain()
    tag = "Lunden.BoardGain"
    if ink and ASSETS.get_metadata_tag(ink, tag) == str(gain):
        return ink
    ink = asset_reuse.unlit_text_material(path)
    edit, emissive = u.MaterialEditingLibrary, u.MaterialProperty.MP_EMISSIVE_COLOR
    colour = edit.get_material_property_input_node(ink, emissive)
    if ASSETS.get_metadata_tag(ink, tag):
        boost = colour
    else:
        boost = edit.create_material_expression(ink, u.MaterialExpressionMultiply, -240, -340)
        if not (edit.connect_material_expressions(colour, "", boost, "A")
                and edit.connect_material_property(boost, "", emissive)):
            raise RuntimeError("Cannot connect billiard text exposure")
    boost.set_editor_property("const_b", gain)
    edit.recompile_material(ink)
    ASSETS.set_metadata_tag(ink, tag, str(gain))
    if not ASSETS.save_loaded_asset(ink, only_if_is_dirty=False):
        raise RuntimeError("Cannot save " + path)
    return ink


def text(actors, ink, at, rotation, size, label, colour):
    actor = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(*at), rotation)
    actor.set_actor_label(label)
    actor.tags = [u.Name(TAG)]
    component = actor.get_component_by_class(u.TextRenderComponent)
    component.set_editor_properties({"world_size": size, "text_render_color": u.Color(b=colour[2], g=colour[1], r=colour[0], a=255),
                                     "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                     "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER})
    # The web canvas uses MeshBasicMaterial, independent of the clubhouse lights.
    component.set_text_material(ink)
    return sign_font.use(component)


def install(world, actors, contract, cls, door, sounds):
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace " + actor.get_actor_label())
    c, table, board = contract["constants"], contract["table"], contract["board"]
    centre, ax, az = (u.Vector(*table[k]) for k in ("centre", "axisX", "axisZ"))
    sphere, cylinder, cube = (ASSETS.load_asset(f"/Engine/BasicShapes/{n}") for n in ("Sphere", "Cylinder", "Cube"))
    balls = []
    height = table["heightCm"] + c["ballR"] * 100
    billiard_look.material(contract["look"])  # #3000: numerals and stripes
    for i, (tx, tz) in enumerate(contract["rack"]):
        colour = contract["colours"][i if i < 9 else i - 8]
        ball = actors.spawn_actor_from_class(u.StaticMeshActor, centre + ax * tx + az * tz + u.Vector(0, 0, height))
        ball.set_actor_label(f"Billiard ball {i}")
        ball.tags = [u.Name(TAG), u.Name(f"billiards:ball:{i}")]
        mesh = ball.static_mesh_component
        mesh.set_mobility(u.ComponentMobility.MOVABLE)
        mesh.set_static_mesh(sphere)
        billiard_look.dress(mesh, i, rgb_linear(colour))
        mesh.set_collision_profile_name("NoCollision")
        ball.set_actor_scale3d(u.Vector(1, 1, 1) * (c["ballR"] * 2))
        balls.append(ball)
    cue = actors.spawn_actor_from_class(u.StaticMeshActor, centre + u.Vector(0, 0, height))
    cue.set_actor_label("Billiard cue")
    cue.tags = [u.Name(TAG), u.Name("billiards:cue")]
    cue.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    # #3000: the web's tapered cue with its light tip (playroomcues.js buildCueGeometry), +Z towards the tip
    shape = contract["held"]["mesh"]
    cue_mesh = billiard_look.cue_mesh(shape, c["cueLength"], material(shape["shaftColour"]), material(shape["tipColour"]))
    cue.static_mesh_component.set_static_mesh(cue_mesh)
    cue.static_mesh_component.set_collision_profile_name("NoCollision")
    # #3000: the cue in the hand (BP_LundenBilliards attaches it to the view at play; hidden until a cue is taken)
    held = actors.spawn_actor_from_class(u.StaticMeshActor, centre + u.Vector(0, 0, height))
    held.set_actor_label("Billiard held cue")
    held.tags = [u.Name(TAG), u.Name("billiards:heldCue")]
    held.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    held.static_mesh_component.set_static_mesh(cue_mesh)
    held.static_mesh_component.set_collision_profile_name("NoCollision")
    held.static_mesh_component.set_editor_property("cast_shadow", False)
    held.set_actor_hidden_in_game(True)
    # #3002: the other players' cues while they aim (billiards.js remoteCues; BP_LundenBilliards places them)
    remote = []
    for i in range(billiard_peers.REMOTE):
        other = actors.spawn_actor_from_class(u.StaticMeshActor, centre + u.Vector(0, 0, height))
        other.set_actor_label(f"Billiard remote cue {i}")
        other.tags = [u.Name(TAG), u.Name("billiards:remoteCue")]
        other.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        other.static_mesh_component.set_static_mesh(cue_mesh)
        other.static_mesh_component.set_collision_profile_name("NoCollision")
        other.set_actor_hidden_in_game(True)
        remote.append(other)
    # the board (facing east into BILJARD) and its two buttons
    face = u.Vector(*board["face"])
    east = yaw(0)
    width, height = board["size"]
    ui = board["ui"]
    ink = board_ink()
    rows = []
    for key, x, y_key, size_key, colour in BOARD_ROWS:
        at = (face.x, face.y + (.5 - x) * width, face.z + (.5 - ui[y_key]) * height)
        rows.append(text(actors, ink, at, east, height * ui[size_key], "Billiard board " + key, colour))
    # Web canvas fillRect / strokeRect, followed by its two buttons. Keep the physical E targets below.
    def plate(label, at, w, h, colour, depth):
        actor = actors.spawn_actor_from_class(u.StaticMeshActor, at - u.Vector(depth, 0, 0))
        actor.set_actor_label("Billiard board " + label)
        actor.tags = [u.Name(TAG)]
        component = actor.static_mesh_component
        component.set_static_mesh(cube)
        component.set_material(0, material(colour, lit=False))
        component.set_collision_profile_name("NoCollision")
        actor.set_actor_scale3d(u.Vector(.0004, w / 100, h / 100))

    pad = width * ui["pad"]
    stroke = pad / 4
    plate("border", face, width - pad + stroke, height - pad + stroke, 0x78eee2, .28)
    plate("face", face, width - pad - stroke, height - pad - stroke, 0x142b29, .20)
    button_y = ui["buttonTop"] + ui["buttonH"] / 2
    buttons = []
    for key, x in (("mode", .25), ("rack", .75)):
        at = face + u.Vector(0, (.5 - x) * width, (.5 - button_y) * height)
        plate(key + " button", at, width / 2 - 2 * pad, height * ui["buttonH"], 0x375b51, .10)
        buttons.append(text(actors, ink, (at.x, at.y, at.z), east, height * ui["textSize"], "Billiard " + key + " button", (255, 255, 255)))
    mode_text, rack_text = buttons
    rack_text.set_text(u.Text("Starta / Ny omgång"))
    # the ordinary E targets: the table top, the board's two halves and the cue rack
    rail = table["railCm"]
    picks = {
        "table": (table["centre"][:2] + [table["heightCm"] + 5],
                  [(c["width"] * 100) / 2 + rail, (c["length"] * 100) / 2 + rail, 7]),
        "mode": (board["buttons"]["mode"], [4, board["buttonSize"][0] / 2, board["buttonSize"][1] / 2]),
        "rack": (board["buttons"]["rack"], [4, board["buttonSize"][0] / 2, board["buttonSize"][1] / 2]),
        "cues": (contract["cueRack"]["center"], [c / 2 for c in contract["cueRack"]["size"]]),
    }
    proxies, doors = {}, {}
    for key, (centre_xyz, extent) in picks.items():
        at = u.Vector(*centre_xyz)
        button = interactable(actors, door, IDS[key], KIND_BUTTON, centre_xyz, yaw(0), TargetOpen=False,
                              OpenLocation=at, ClosedLocation=at, OpenRotation=yaw(0), ClosedRotation=yaw(0))
        button.tags = [*button.tags, u.Name(TAG)]
        proxy = visibility_pick(actors, button, f"Billiards {key} use", f"billiards:pick:{key}", centre_xyz, extent, yaw(0))
        proxy.tags = [*proxy.tags, u.Name(TAG)]
        proxies[key] = proxy
        doors[key] = button
    # #3000: the table is blocked without a cue: its door stays open and this door, open while there is no cue, blocks it
    state = interactable(actors, door, "billiard-cue-state", KIND_BUTTON, picks["table"][0], yaw(0), TargetOpen=True)
    state.tags = [*state.tags, u.Name(TAG)]
    doors["table"].set_editor_properties({"TargetOpen": True, "Blockers": [state], "BlockedText": contract["texts"]["noCue"]})
    # #2350: the rack's cues in slot order (src/playroomcues.js slotPose: web z grows with the slot, Unreal y)
    rack_cues = sorted((a for a in actors.get_all_level_actors() if a.actor_has_tag("clubhouse:billiardCue")),
                       key=lambda a: a.get_actor_location().y)
    if len(rack_cues) != billiard_cues.COUNT:
        raise RuntimeError(f"Expected {billiard_cues.COUNT} rack cues, found {len(rack_cues)} (build_clubhouse.py)")
    for actor in rack_cues:
        actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    controller = actors.spawn_actor_from_class(cls, centre)
    controller.set_actor_label("Billiards controller")
    controller.tags = [u.Name(TAG), u.Name("billiards:controller")]
    controller.set_editor_properties({
        "Rack": [u.Vector(x, z, 0) for x, z in contract["rack"]], "RespotSpots": [u.Vector(x, z, 0) for x, z in contract["respot"]],
        "Pockets": [u.Vector(x, z, 0) for x, z in contract["pockets"]], "Centre": centre, "AxisX": ax, "AxisZ": az,
        "BallActors": balls, "Cue": cue, "TablePick": proxies["table"], "BoardRows": rows, "ModeText": mode_text,
        "Sounds": sounds, "HitTimes": [-1e9] * len(sounds), "HeldCue": held, "TableDoor": doors["table"], "CueState": state,
        "RemoteCues": remote, "RemotePulls": [0.0] * billiard_peers.REMOTE,
        "NoGroups": [0, 0], "AllRemaining": [False] + [True] * 15, "NoScores": [0, 0], "Groups": [0, 0],
        "Remaining": [False] + [True] * 15, "PlayerScores": [0, 0], "Winner": -1, "Message": "Skjut fritt",
        **share.DEFAULTS, **billiard_cues.defaults(rack_cues),
    })
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the billiards in the Interaction level")


def validate(actors, contract, cls):
    live = actors.get_all_level_actors()
    controllers = [a for a in live if a.actor_has_tag("billiards:controller")]
    balls = [a for a in live if any(str(t).startswith("billiards:ball:") for t in a.tags)]
    picks = [a for a in live if any(str(t).startswith("billiards:pick:") for t in a.tags)]
    if len(controllers) != 1 or controllers[0].get_class() != cls or len(balls) != 16 or len(picks) != 4:
        raise RuntimeError(f"Expected one billiards controller, 16 balls and 4 picks, found {len(controllers)}, {len(balls)}, {len(picks)}")
    if len(controllers[0].get_editor_property("Rack")) != 16 or len(controllers[0].get_editor_property("Pockets")) != 6:
        raise RuntimeError("The billiards controller differs from the contract")
    if len(controllers[0].get_editor_property("BoardRows")) != len(BOARD_ROWS):
        raise RuntimeError("The billiards scoreboard is missing text rows")
    u.log(f"LUNDEN_BILLIARDS_OK balls=16 picks=4 respot={len(contract['respot'])} fixtures={len(contract['physics'])}")


def build(check):
    contract = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    if not check:
        meter_widget(contract)  # #3000 (the controller's Meter is of its class)
    cls = u.load_class(None, pp.class_path(ACTOR)) if check else make_controller(contract)
    door = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world or not cls or not door:
        raise RuntimeError("The clubhouse's Interaction level and the billiards controller are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        install(world, actors, contract, cls, door, billiard_audio.build(Path(PROJECT), contract))
    validate(actors, contract, cls)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
