"""Tilly's basketball hoop on the car park and the ball's shot (#2685): src/basket.js's Hoop and Basketball out of the hand.

    run-python.ps1 tools/unreal-engine/python/build_basketball.py [--check]

basket-contract.json (basket-contract.mjs, from the web's own Hoop and Basketball) gives the hoop's parts, its collision
pieces in its own frame, the shot's constants, the court's return and the texts. This builder puts the hoop (boxes and
cylinders in the web's colours, the rim as a ring of tubes, the net as strands that jump after a basket) into the
kvarteret Interaction level next to the exported court lines, with one BP_LundenBasketball:
  ShootHeld(Held) -> Used, From  called by BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, basket_hand.py) while the
                           ball is in the hand: Basketball.onUse's arc through the point looked at (the rim when the look
                           passes within B.hoop.assist of it), from the web's hand spot, where the hand releases it.
  Step(Dt) every frame for a ball out of the hand: flight, bounces off the world (Visibility traces) and the hoop
                           (Hoop.collide), the basket ("Tvåpoängare · 2 poäng" / "Trepoängare · 3 poäng" on the badge, the
                           net's jump), rolling, rest, and the return to the court from out of bounds (basket_flight.py).
The ball stays one of the hand's things: E takes it where it lies; its resting place goes into the save as the hand's.
Build after build_clubhouse.py and before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basket_audio
import basket_flight as flight
import inspect
import player_parts as pp
import tracked_assets
from build_clubhouse import LEVEL, PROJECT, material
from build_drawings import ensure_asset, save
from build_network_peers import local_value
from build_nerf import import_file
from build_stats import count_function
from hand_inventory import LIBRARY, SAVE, MAP, placement_key

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "basket-contract.json"
FOLDER = "/Game/Lunden/Basketball"
ACTOR = FOLDER + "/BP_LundenBasketball"
WIDGET = FOLDER + "/WBP_LundenBasketBadge"
FLAG = "Lunden.Basketball"
TAG = "basket:2685"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
K, S, A, UMG = "KismetSystemLibrary:", "KismetStringLibrary:", "KismetArrayLibrary:", "/Script/UMG."
OBJECT = BP.get_object_reference_type(u.Actor.static_class())


BADGE_FLAG = "Lunden.BasketBadge"
BADGE_SIZE = 16  # #3055: the badge's text (the web's 14px at 600, drawn as the score line's size; *assumption*)
SOUNDS = FOLDER + "/Audio"
SOUND_FLAG = "Lunden.BasketSound"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (as the Nerf's: the web panner's inverse model, ref 1.2 m)
AUDIO_PARAMS = Path(__file__).resolve().parents[1] / "audio-params.json"


def sounds(contract):
    """#3007: sfx.bounce, sfx.swish and the shot's sfx.nerf, baked (basket_audio.py) into the Effects class."""
    for key, sha in basket_audio.TRANSCRIBED.items():
        if contract["sounds"][key] != sha:
            raise RuntimeError(f"src/audio.js sfx.{key} changed: re-transcribe it in basket_audio.py, then update TRANSCRIBED")
    stamp = hashlib.sha256(Path(basket_audio.__file__).read_bytes().replace(b"\r\n", b"\n")
                           + Path(basket_audio.nerf_audio.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    effects = ASSETS.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = PROJECT / "Saved" / "LundenBasketball"
    staging.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, samples in basket_audio.BAKED:
        name = "SW_LundenBasket" + key
        path = f"{SOUNDS}/{name}"
        sound = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not sound or ASSETS.get_metadata_tag(sound, SOUND_FLAG) != stamp:
            wav = staging / (name + ".wav")
            basket_audio.write(wav, samples())
            sound = import_file(wav, SOUNDS, name)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            ASSETS.set_metadata_tag(sound, SOUND_FLAG, stamp)
            save(sound)
        made[key] = sound
    return made


def badge_widget():
    """The web's badge (stats.js badge): one line near the top while a basket's text is up. #3059: stamped with the
    signature of this function and player_parts.py, rebuilt and saved only when that changed (and, without the LFS lock,
    kept as committed: tracked_assets.keep_committed), so an ordinary sync-import leaves the committed asset alone."""
    signature = hashlib.sha256(inspect.getsource(badge_widget).replace("\r\n", "\n").encode()
                               + Path(pp.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    old = ASSETS.load_asset(WIDGET) if ASSETS.does_asset_exist(WIDGET) else None
    if old and ASSETS.get_metadata_tag(old, BADGE_FLAG) == signature:
        return old.generated_class()
    if old and tracked_assets.keep_committed(WIDGET, ASSETS.get_metadata_tag(old, BADGE_FLAG), signature, "basketball badge"):
        return old.generated_class()
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup, add = u.EditorUtilityLibrary.find_source_widget_by_name, u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Line"):
        add(bp, u.CanvasPanel, "Root", "")
        frame = add(bp, u.Border, "Panel", "Root")
        slot = frame.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 0), maximum=u.Vector2D(.5, 0)))
        slot.set_alignment(u.Vector2D(.5, 0))
        slot.set_position(u.Vector2D(0, 16))
        slot.set_auto_size(True)
        frame.set_padding(u.Margin(18, 8, 18, 8))
        frame.set_brush_color(u.LinearColor(.05, .03, .015, .88))
        wrapper = add(bp, u.InvalidationBox, "Line", "Panel")
        wrapper.set_editor_property("can_cache", False)
        line = add(bp, u.TextBlock, "LineText", "Line")
        font = line.get_editor_property("font")
        font.set_editor_property("size", 24)
        line.set_editor_property("font", font)
        line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, .82, .55, 1)))
    # #3055: index.html #badges div: background rgba(20, 35, 45, .7), border-radius 16px, padding 5px 12px, white 600 text
    from menu_look import box_brush, css
    frame = lookup(bp, "Panel")
    frame.set_editor_property("background", box_brush(u.LinearColor(1, 1, 1, 1), 16))
    frame.set_brush_color(css("#14232d", .7))
    frame.set_padding(u.Margin(16, 6, 16, 6))
    line = lookup(bp, "LineText")
    font = line.get_editor_property("font")
    font.set_editor_property("size", BADGE_SIZE)
    font.set_editor_property("typeface_font_name", "Bold")
    line.set_editor_property("font", font)
    line.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    line.set_editor_property("justification", u.TextJustify.CENTER)  # (several lines stack centred, as the web's column)
    # Look the graph up only when it exists: on a fresh widget get_graph_editor_by_name logs
    # "Failed to find graph named ShowLine" as a LogBlueprint error, which fails the run (#3021).
    editor = (pp.GRAPH.get_graph_editor_by_name(bp, "ShowLine")
              if "ShowLine" in [str(name) for name in BP.list_graph_names(bp)] else None)
    if editor:
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        g, p = pp.Graph(editor, pp.out(entry, "then"), bp), {"Text": pp.out(entry, "Text")}
    else:
        g, p = pp.function(bp, "ShowLine", [("Text", pp.STRING)])
    # index.html #badges: the top inset stays 16 screen pixels when the viewport's UMG scale changes.
    panel = g.pure(UMG + "Widget:GetParent", g.get("Line"))
    slot = g.pure(UMG + "WidgetLayoutLibrary:SlotAsCanvasSlot", Widget=panel)
    scale = g.op("FMax", A=g.pure(UMG + "WidgetLayoutLibrary:GetViewportScale"), B=.1)
    top = g.op("Divide_DoubleDouble", A=16, B=scale)
    g.run(UMG + "CanvasPanelSlot:SetPosition", slot, InPosition=g.op("MakeVector2D", X=0, Y=top))
    block = g.pure(UMG + "ContentWidget:GetContent", g.get("Line"))
    text = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", text, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Text"]))
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, BADGE_FLAG, signature)
    save(bp)
    return bp.generated_class()


def helpers(bp, base, c):
    v = flight
    g, p = pp.function(bp, "Spin", [("Axis", pp.VEC), ("Distance", pp.REAL)])
    g.branch(g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=p["Distance"], B=1e-3), B=g.op("Greater_DoubleDouble", A=g.op("VSize", A=p["Axis"]), B=1e-6)))
    turn = g.op("RotatorFromAxisAndAngle", Axis=g.op("Normal", A=p["Axis"], Tolerance=1e-12),
                Angle=v.f(g, "Multiply", A=p["Distance"], B=57.29577951308232 / c["ballR"]))
    g.run("Actor:K2_AddActorWorldRotation", target=g.get("Ball"), DeltaRotation=turn, bSweep=False, bTeleport=True)

    g, _ = pp.function(bp, "PlaceBall")
    g.branch(g.pure(K + "IsValid", Object=g.get("Ball")))
    g.run("Actor:K2_SetActorLocation", target=g.get("Ball"), NewLocation=g.get("C"), bSweep=False, bTeleport=True)

    # the ball's resting place in the active player's save, as BPC_LundenHand.RememberHome writes a put-down thing (this
    # Blueprint does not call the hand: the hand is built after it and calls ShootHeld)
    g, _ = pp.function(bp, "Rested")
    saved = local_value(g, "Saved", pp.BP.get_object_reference_type(u.load_class(None, SAVE)), g.pure(LIBRARY + ":LoadSave", result="Save"))
    g.branch(g.pure(K + "IsValid", Object=saved))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("PlayerId", SAVE, saved))))
    g.run(MAP + "Map_Add", TargetMap=g.get("HomeTransforms", SAVE, saved), Key=placement_key(g, g.get("BallTag")),
          Value=g.pure("Actor:GetTransform", target=g.get("Ball")))
    g.run(LIBRARY + ":WriteSave", Save=saved)


def aim_graph(bp, c):
    """Basketball.onUse / aimPoint: the arc through the point looked at, from the web's hand spot (Unreal cm)."""
    v = flight
    g, p = pp.function(bp, "AimShot", [("Eye", pp.VEC), ("View", pp.ROT)], [("From", pp.VEC), ("Velocity", pp.VEC)])
    eye = p["Eye"]
    ahead = local_value(g, "Ahead", pp.VEC, g.op("GetForwardVector", InRot=p["View"]))
    rim = g.get("RimCentre")
    t = local_value(g, "T", pp.REAL, v.dot(g, v.sub(g, rim, eye), ahead))
    nearest = local_value(g, "Nearest", pp.VEC, v.add(g, eye, v.mul(g, ahead, g.op("FMax", A=0, B=t))))
    on_rim = local_value(g, "OnRim", pp.BOOL, g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=t, B=0),
                                                     B=g.op("Less_DoubleDouble", A=g.op("VSize", A=v.sub(g, nearest, rim)), B=c["assist"])))
    hit, point, _ = v.trace(g, eye, v.add(g, eye, v.mul(g, ahead, c["castFar"])))
    wall = g.op("SelectVector", A=v.sub(g, point, v.mul(g, ahead, c["ballR"])), B=v.add(g, eye, v.mul(g, ahead, c["aimFar"])), bPickA=hit)
    aim = local_value(g, "AimAt", pp.VEC, g.op("SelectVector", A=nearest, B=wall, bPickA=on_rim))
    # #3007: a free throw aims at the rim's centre (aimPoint's isFreeThrow)
    free = g.get("FreeThrow")
    aim = local_value(g, "AimFinal", pp.VEC, g.op("SelectVector", A=rim, B=aim, bPickA=free))
    on_rim = local_value(g, "RimFinal", pp.BOOL, g.op("BooleanOR", A=on_rim, B=free))
    g.set("Aim", aim)
    g.set("AimRim", on_rim)
    start = local_value(g, "Start", pp.VEC, v.hand_spot(g, eye, p["View"], c))
    ax, ay, az = v.brk(g, aim)
    sx, sy, sz = v.brk(g, start)
    fx, fy = v.f(g, "Subtract", A=ax, B=sx), v.f(g, "Subtract", A=ay, B=sy)
    flat_len = g.op("Sqrt", A=v.f(g, "Add", A=v.f(g, "Multiply", A=fx, B=fx), B=v.f(g, "Multiply", A=fy, B=fy)))
    d = local_value(g, "D", pp.REAL, g.op("FMax", A=c["minFlat"], B=flat_len))
    h = local_value(g, "Rise", pp.REAL, v.f(g, "Subtract", A=az, B=sz))
    entry = g.op("SelectFloat", A=c["entryTan"], B=c["flatTan"], bPickA=on_rim)
    th = local_value(g, "Th", pp.REAL, g.op("FMin", A=c["maxAngle"], B=g.op("Atan", A=v.f(g, "Add", A=v.f(g, "Divide", A=v.f(g, "Multiply", A=2, B=h), B=d), B=entry))))
    cos = g.op("Cos", A=th)
    under = g.op("FMax", A=1, B=v.f(g, "Subtract", A=v.f(g, "Multiply", A=d, B=g.op("Tan", A=th)), B=h))
    speed = g.op("Sqrt", A=v.f(g, "Divide", A=v.f(g, "Multiply", A=c["gravity"], B=v.f(g, "Multiply", A=d, B=d)),
                                B=v.f(g, "Multiply", A=v.f(g, "Multiply", A=2, B=v.f(g, "Multiply", A=cos, B=cos)), B=under)))
    random = local_value(g, "Random", pp.REAL, g.op("RandomFloat"))
    raw = local_value(g, "RawSpeed", pp.REAL, speed)
    aimed = v.f(g, "Multiply", A=g.op("FMin", A=c["maxSpeed"], B=raw),
                B=v.f(g, "Add", A=1, B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=random, B=0.5), B=v.f(g, "Multiply", A=2, B=g.get("Jitter")))))
    speed = local_value(g, "Speed", pp.REAL, g.op("SelectFloat", A=raw, B=aimed, bPickA=free))  # (a free throw: no cap, no jitter)
    ex, ey, _ = v.brk(g, ahead)
    flat = g.op("SelectVector", A=v.vec(g, ex, ey, 0), B=v.vec(g, fx, fy, 0), bPickA=g.op("Less_DoubleDouble", A=flat_len, B=1e-2))
    unit = g.op("Normal", A=flat, Tolerance=1e-12)
    vel = v.add(g, v.mul(g, unit, v.f(g, "Multiply", A=g.op("Cos", A=th), B=speed)), v.vec(g, 0, 0, v.f(g, "Multiply", A=g.op("Sin", A=th), B=speed)))
    g.ret(From=start, Velocity=vel)


def shoot_graph(bp, base):
    v = flight
    g, p = pp.function(bp, "ShootHeld", [("Held", OBJECT)], [("Used", pp.BOOL), ("From", pp.VEC)])
    other = g.branch(g.op("BooleanAND", A=g.pure(K + "IsValid", Object=g.get("Ball")),
                          B=g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Ball"))))
    g.fork(other, g.y + 300).ret(Used=False, From=g.get("C"))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", target=camera))
    shot = g.node_of(pp.class_path(ACTOR) + ":AimShot", Eye=eye, View=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    start = local_value(g, "Start", pp.VEC, pp.out(shot, "From"))
    vel = local_value(g, "Vel", pp.VEC, pp.out(shot, "Velocity"))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Ignore"), NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    for name, value in (("C", start), ("V", vel), ("Flying", True), ("Loose", True), ("Returning", False), ("OutTimer", 0),
                        ("Air", 0), ("Armed", True), ("ShotOrigin", eye), ("LastShot", now), ("Dribbling", False),
                        ("ShotFree", g.get("FreeThrow")), ("FreeThrow", False)):
        g.set(name, value)
    g.set("Shots", g.op("Add_IntInt", A=g.get("Shots"), B=1))
    flight.play(g, "ShotSound", 1)  # #3007: onUse's sfx.nerf(from)
    g.ret(Used=True, From=start)  # (the hand releases the ball there: basket_hand.py)


def dribble_graph(bp, c):
    """#3007: DribbleHeld(Held) -> Used, From: Basketball.useAlt, a right click / the pad's LT with the ball in the hand bounces
    it on the ground in front (B.ball.dribble down, 0.25 m/s ahead plus the walk); at most one per 0.3 s. The hand releases it
    at From (basket_hand.py); it comes back into the hand on its way up (Fly's CatchNow).
    Airborne(Thing) -> Busy: the ball in the air or rolling back is still its thrower's (main.js thingShare 'o0' mode).
    Laid(Thing): the room moved it (BPC_LundenSharedThings.Place): it stops where it is put (the 'o0' lie)."""
    v = flight
    g, p = pp.function(bp, "DribbleHeld", [("Held", OBJECT)], [("Used", pp.BOOL), ("From", pp.VEC)])
    now = local_value(g, "Now", pp.REAL, g.pure("GameplayStatics:GetTimeSeconds"))
    ok = g.op("BooleanAND", A=g.op("BooleanAND", A=g.pure(K + "IsValid", Object=g.get("Ball")), B=g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Ball"))),
              B=g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("LastDribble")), B=c["dribbleCool"]))
    g.fork(g.branch(ok), g.y + 300).ret(Used=False, From=g.get("C"))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    fx, fy, _ = v.brk(g, g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera)))
    fwd = g.op("Normal", A=v.vec(g, fx, fy, 0), Tolerance=1e-12)
    wx, wy, _ = v.brk(g, g.get("CamV"))
    ax, ay, _ = v.brk(g, v.add(g, v.vec(g, wx, wy, 0), v.mul(g, fwd, c["dribbleAhead"])))
    start = local_value(g, "Start", pp.VEC, g.pure(pp.class_path(ACTOR) + ":HandSpot", result="Spot"))
    g.run(A + "Array_AddUnique", TargetArray=g.get("Ignore"), NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    for name, value in (("C", start), ("V", v.vec(g, ax, ay, -c["dribble"])), ("Flying", True), ("Loose", True), ("Returning", False),
                        ("OutTimer", 0), ("Air", 0), ("Armed", True), ("Dribbling", True), ("LastDribble", now), ("FreeThrow", False)):
        g.set(name, value)
    g.ret(Used=True, From=start)

    g, p = pp.function(bp, "Airborne", [("Thing", OBJECT)], [("Busy", pp.BOOL)], pure=True)
    g.ret(Busy=g.op("BooleanAND", A=g.op("BooleanAND", A=g.pure(K + "IsValid", Object=g.get("Ball")), B=g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("Ball"))),
                    B=g.op("BooleanAND", A=g.get("Loose"), B=g.op("BooleanOR", A=g.get("Flying"), B=g.get("Returning")))))

    g, p = pp.function(bp, "Laid", [("Thing", OBJECT)])
    g.branch(g.op("BooleanAND", A=g.pure(K + "IsValid", Object=g.get("Ball")), B=g.op("EqualEqual_ObjectObject", A=p["Thing"], B=g.get("Ball"))))
    for name, value in (("Flying", False), ("Returning", False), ("V", v.vec(g, 0, 0, 0)), ("CatchNow", False), ("Dribbling", False),
                        ("OutTimer", 0), ("Loose", True), ("C", g.pure("Actor:K2_GetActorLocation", target=g.get("Ball")))):
        g.set(name, value)

    # IsFreeLine(Hit) -> Is: E on the free throw line's box (Hoop.freeThrowTarget)
    g, p = pp.function(bp, "IsFreeLine", [("Hit", OBJECT)], [("Is", pp.BOOL)], pure=True)
    g.ret(Is=g.op("BooleanAND", A=g.pure(K + "IsValid", Object=p["Hit"]), B=g.op("EqualEqual_ObjectObject", A=p["Hit"], B=g.get("FreeLine"))))


def tick_graph(bp, base, badge_class, c):
    v = flight
    g, _ = pp.function(bp, "FindBall")
    events = g
    found = events.node_of("GameplayStatics:GetAllActorsWithTag", Tag=events.get("BallTag"))
    events.set("Ball", events.item(pp.out(found, "OutActors"), 0))
    events.branch(events.pure(K + "IsValid", Object=events.get("Ball")))
    kids = events.node_of("Actor:GetAttachedActors", target=events.get("Ball"), bResetArray=True, bRecursivelyIncludeAttachedActors=False)
    events.set("Box", events.item(pp.out(kids, "OutActors"), 0))
    parts = events.node_of("GameplayStatics:GetAllActorsWithTag", Tag=TAG)
    events.set("Ignore", pp.out(parts, "OutActors"))
    events.run(A + "Array_Add", TargetArray=events.get("Ignore"), NewItem=events.get("Ball"))
    events.run(A + "Array_Add", TargetArray=events.get("Ignore"), NewItem=events.get("Box"))
    widget = events.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", badge_class.get_path_name())
    pp.feed(widget, "OwningPlayer", events.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    events.step(widget)
    events.set("Badge", pp.out(widget, "ReturnValue"))
    events.run(UMG + "UserWidget:AddToViewport", events.get("Badge"), ZOrder=2)
    events.run(UMG + "Widget:SetVisibility", events.get("Badge"), InVisibility="Collapsed")
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    dt = p["Dt"]
    missing = g.branch(g.pure(K + "IsValid", Object=g.get("Ball")))
    g.fork(missing, g.y + 200).run(base + "FindBall")
    held = g.op("BooleanAND", A=g.get("Loose"), B=g.pure(K + "IsValid", Object=g.pure("Actor:GetAttachParentActor", target=g.get("Ball"))))
    free = g.branch(g.op("Not_PreBool", A=held))
    taken = g.fork(free, g.y + 300)
    taken.set("Loose", False)
    taken.set("Flying", False)
    taken.set("Returning", False)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(taken.exec, pp.inp(join, "execute"))
    # #3007: in the hand (attached to the camera, as BPC_LundenHand.Take does): onTake's sfx.bounce(0.3) as it comes in, a
    # dribble caught on its way up counts (main.js onDribble); held, the walk's speed (tick's camV) for the next dribble
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    cam = local_value(g, "Cam", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", target=camera))
    inhand = local_value(g, "Holding", pp.BOOL, g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Ball")), B=camera))
    came = g.branch(g.op("BooleanAND", A=inhand, B=g.op("Not_PreBool", A=g.get("InHand"))))
    g.set("C", g.pure("Actor:K2_GetActorLocation", target=g.get("Ball")))
    flight.knock(g, c["takeLoud"])
    caught = g.branch(g.op("BooleanAND", A=g.get("Dribbling"), B=g.get("CatchNow")))
    g.set("Dribbles", g.op("Add_IntInt", A=g.get("Dribbles"), B=1))
    g.run(base + "CountStat", Key="dribbles", Amount=1)
    join = g.named("Utilities|FlowControl|Sequence")
    g.step(join, exec_out="then_0")
    pp.link(came, pp.inp(join, "execute"))
    pp.link(caught, pp.inp(join, "execute"))
    g.set("InHand", inhand)
    walk = v.mul(g, v.sub(g, cam, g.get("LastCam")), v.f(g, "Divide", A=1, B=g.op("FMax", A=dt, B=1e-4)))
    g.set("CamV", g.op("SelectVector", A=g.op("ClampVectorSize", A=walk, Min=0, Max=c["walkMax"]), B=v.vec(g, 0, 0, 0), bPickA=inhand))
    g.set("LastCam", cam)
    g.set("Dribbling", g.op("BooleanAND", A=g.get("Dribbling"), B=g.op("Not_PreBool", A=inhand)))
    g.run(base + "Step", Dt=dt)
    # the net's jump after a basket (Hoop.update's swish)
    g.set("Swish", g.op("FMax", A=0, B=v.f(g, "Subtract", A=g.get("Swish"), B=dt)))
    s = local_value(g, "Jump", pp.REAL, v.f(g, "Multiply", A=v.f(g, "Multiply", A=g.op("Sin", A=v.f(g, "Multiply", A=g.get("Swish"), B=30)), B=g.get("Swish")), B=0.25))
    g.run("Actor:SetActorScale3D", target=g.get("Net"), NewScale3D=v.vec(g, v.f(g, "Subtract", A=1, B=s), v.f(g, "Subtract", A=1, B=s), v.f(g, "Add", A=1, B=v.f(g, "Multiply", A=s, B=0.6))))
    # the badge
    g.set("BadgeT", g.op("FMax", A=0, B=v.f(g, "Subtract", A=g.get("BadgeT"), B=dt)))
    g.branch(g.pure(K + "IsValid", Object=g.get("Badge")))
    up = g.op("Greater_DoubleDouble", A=g.get("BadgeT"), B=0)
    g.run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="HitTestInvisible")
    hide = g.branch(up)
    g.run(pp.class_path(WIDGET) + ":ShowLine", g.get("Badge"), Text=g.get("BadgeText"))
    g.fork(hide, g.y + 300).run(UMG + "Widget:SetVisibility", g.get("Badge"), InVisibility="Collapsed")

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.run(base + "FindBall")
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 900)
    events.run(base + "Frame", Dt=pp.out(tick, "DeltaSeconds"))


def make_controller(contract, badge_class):
    digest = hashlib.sha256(json.dumps(contract, sort_keys=True).encode())
    for module in (Path(__file__), Path(flight.__file__), Path(basket_audio.__file__)):
        digest.update(module.read_bytes().replace(b"\r\n", b"\n"))
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest.hexdigest():
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(ACTOR, ASSETS.get_metadata_tag(existing, FLAG), digest.hexdigest(), "basketball"):
        return existing.generated_class()  # #3059
    if existing:  # rebuild in place: the saved level holds an instance
        names = [str(n) for n in BP.list_graph_names(existing)]
        if "EventGraph" in names:
            editor = pp.GRAPH.get_graph_editor_by_name(existing, "EventGraph")
            editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, u.Actor.static_class())
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    base = pp.class_path(ACTOR) + ":"
    k = contract["constants"]
    c = {**k, "poleR": contract["hoop"]["local"]["pole"]["r"], "entryTan": __import__("math").tan(k["entry"]),
         "flatTan": __import__("math").tan(k["flat"])}
    variables = flight.setup(OBJECT)
    variables["Badge"] = BP.get_object_reference_type(badge_class)  # (ShowLine needs the badge's own class)
    pp.variables(bp, variables)
    for name in variables:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    count_function(bp)  # #3007: CountStat(Key, Amount), main.js's bump for the baskets and dribbles
    flight.sound_graph(bp, c)
    flight.spot_graph(bp, c)
    helpers(bp, base, c)
    flight.bounce_graph(bp, c)
    flight.collide_graph(bp, c)
    flight.three_graph(bp, contract["hoop"]["three"])
    flight.score_graph(bp, base, c, contract["texts"])
    flight.return_graph(bp, base, c, contract["court"])
    flight.bounds_graph(bp, base, contract["court"])
    flight.fly_graph(bp, base, c)
    flight.step_graph(bp, base)
    aim_graph(bp, c)
    shoot_graph(bp, base)
    dribble_graph(bp, c)
    tick_graph(bp, base, badge_class, c)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    ASSETS.set_metadata_tag(bp, FLAG, digest.hexdigest())
    save(bp)
    return bp.generated_class()


def mesh_actor(actors, shape, centre, x, z, size, colour, label, collision="NoCollision"):
    mesh = ASSETS.load_asset("/Engine/BasicShapes/" + ("Cube" if shape == "box" else "Cylinder"))
    rotation = u.MathLibrary.make_rot_from_xz(u.Vector(*x), u.Vector(*z))
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre), rotation)
    actor.set_actor_label(label)
    actor.tags = [u.Name(TAG)]
    comp = actor.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_material(0, material(colour))
    comp.set_collision_profile_name(collision)
    actor.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    return actor


WALK_BUCKET = 800.0  # cm: the plan cell of WebOut's bucket index (as BPC_LundenStepSurface's)


def walk_index(measured):
    """#3217: measurements.interaction.basketWalk (export-basket-walk.js, the web's isWalkable sampled) as WebOut's arrays:
    the boxes' centres, extents and codes and, per WALK_BUCKET cell of the plan, the boxes that overlap it."""
    w = measured["interaction"].get("basketWalk")
    if not w or not w.get("boxes"):
        raise RuntimeError("The export has no basketWalk (re-export with export-basket-walk.js, #3217)")
    boxes = w["boxes"]
    o = w["bounds"]  # (web m: x -> Unreal X, z -> Unreal Y)
    x0, y0 = o["x0"] * 100.0, o["z0"] * 100.0
    nx = int((o["x1"] * 100.0 - x0) // WALK_BUCKET) + 1
    ny = int((o["z1"] * 100.0 - y0) // WALK_BUCKET) + 1
    cells = [[] for _ in range(nx * ny)]
    for n, b in enumerate(boxes):
        for j in range(int((b[1] - y0) // WALK_BUCKET), min(ny - 1, int((b[4] - y0 - 1e-6) // WALK_BUCKET)) + 1):
            for i in range(int((b[0] - x0) // WALK_BUCKET), min(nx - 1, int((b[3] - x0 - 1e-6) // WALK_BUCKET)) + 1):
                cells[j * nx + i].append(n)
    start, items = [], []
    for c in cells:
        start.append(len(items))
        items.extend(c)
    return {"WalkCentre": [u.Vector((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2) for b in boxes],
            "WalkExtent": [u.Vector((b[3] - b[0]) / 2, (b[4] - b[1]) / 2, (b[5] - b[2]) / 2) for b in boxes],
            "WalkCode": list(w["codes"]), "WalkTop": w["y1"] * 100.0, "WalkX0": x0, "WalkY0": y0, "WalkCell": WALK_BUCKET,
            "WalkNX": nx, "WalkNY": ny, "WalkStart": start, "WalkCount": [len(c) for c in cells], "WalkItems": items}


def install(world, actors, contract, cls, ball_tag, baked, walk):
    for actor in actors.get_all_level_actors():
        if (actor.actor_has_tag(TAG) or actor.actor_has_tag("basket:controller")) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace " + actor.get_actor_label())
    hoop = contract["hoop"]
    base_box = hoop["local"]["base"]
    for i, part in enumerate(hoop["parts"]):
        # the base tank is solid for the player (Hoop.segments); the ball meets every part through Hoop.collide
        solid = part["shape"] == "box" and abs(part["size"][2] - (base_box["max"][1] - base_box["min"][1])) < 0.5
        mesh_actor(actors, part["shape"], part["centre"], part["x"], part["z"], part["size"], part["colour"], f"Basket hoop part {i}",
                   "BlockAllDynamic" if solid else "NoCollision")
    net = hoop["net"]
    centre = u.Vector(*net["centre"])
    holder = actors.spawn_actor_from_class(u.StaticMeshActor, centre)
    holder.set_actor_label("Basket hoop net")
    holder.tags = [u.Name(TAG), u.Name("basket:net")]
    holder.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    for i, strand in enumerate(net["strands"]):
        a, b = u.Vector(*strand["a"]), u.Vector(*strand["b"])
        along = b - a
        side = u.Vector(0, 0, 1).cross(along)
        if side.length() < 1e-3:
            side = u.Vector(1, 0, 0)
        xyz = lambda v: [v.x, v.y, v.z]
        piece = mesh_actor(actors, "cylinder", xyz((a + b) / 2), xyz(side.normal()), xyz(along.normal()),
                           [net["strandCm"], net["strandCm"], along.length()], 0xf2f2f2, f"Basket hoop net strand {i}")
        piece.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        piece.attach_to_actor(holder, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    # #3007: the free throw line's E box (Hoop's ftTrigger): invisible, seen only by Visibility traces (the hand's look); the
    # ball's own traces skip it (TAG: Ignore)
    ft = contract["freeThrow"]
    line = mesh_actor(actors, "box", ft["centre"], ft["x"], [0, 0, 1], ft["size"], 0xffffff, "Basket free throw line")
    line.tags = [u.Name(TAG), u.Name("basket:freethrow")]
    comp = line.static_mesh_component
    comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
    comp.set_editor_property("cast_shadow", False)
    line.set_actor_hidden_in_game(True)
    controller = actors.spawn_actor_from_class(cls, u.Vector(*hoop["origin"]))
    controller.set_actor_label("Basketball controller")
    controller.tags = [u.Name("basket:controller")]  # (not TAG: the controller is no part to skip)
    local = hoop["local"]
    court = contract["court"]
    controller.set_editor_properties({
        "Origin": u.Vector(*hoop["origin"]), "AxisX": u.Vector(*hoop["axisX"]), "AxisY": u.Vector(*hoop["axisY"]),
        "AxisZ": u.Vector(*hoop["axisZ"]), "RimCentre": u.Vector(*hoop["rimCentre"]), "RimLocal": u.Vector(*local["rim"]),
        "BoardMin": u.Vector(*local["board"]["min"]), "BoardMax": u.Vector(*local["board"]["max"]),
        "BaseMin": u.Vector(*local["base"]["min"]), "BaseMax": u.Vector(*local["base"]["max"]),
        "PoleA": u.Vector(*local["pole"]["a"]), "PoleB": u.Vector(*local["pole"]["b"]),
        "ReturnSpot": u.Vector(*court["returnSpot"]), "BoundsMin": u.Vector(*court["unrealBounds"]["min"]),
        "BoundsMax": u.Vector(*court["unrealBounds"]["max"]), "Jitter": contract["constants"]["jitter"],
        "BallTag": u.Name(ball_tag), "Net": holder, "LastShot": -10.0,
        # #3007
        "FreeLine": line, "LastDribble": -10.0, "BounceSound": baked["Bounce"], "SwishSound": baked["Swish"],
        **walk,  # #3217
        "ShotSound": baked["Shot"], "Attenuation": ASSETS.load_asset(ATTENUATION),
        "Volume": json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"],
    })
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the hoop in the Interaction level")


def validate(actors, contract, cls):
    live = actors.get_all_level_actors()
    controllers = [a for a in live if a.actor_has_tag("basket:controller")]
    parts = [a for a in live if a.actor_has_tag(TAG)]
    want = len(contract["hoop"]["parts"]) + len(contract["hoop"]["net"]["strands"]) + 2  # (+ the net's holder and the free throw line)
    if len(controllers) != 1 or controllers[0].get_class() != cls or len(parts) != want:
        raise RuntimeError(f"Expected one basketball controller and {want} hoop parts, found {len(controllers)}, {len(parts)}")
    u.log(f"LUNDEN_BASKETBALL_OK parts={len(parts)} shots={len(contract['fixtures']['shots'])}")


def build(check):
    contract = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    measured = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    ball_tag, = [i["id"] for i in measured["interaction"]["carry"]["items"] if i["id"].startswith("furn_basketball_")]
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
    else:
        cls = make_controller(contract, badge_widget())
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world or not cls:
        raise RuntimeError("The kvarteret Interaction level and the basketball controller are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        install(world, actors, contract, cls, ball_tag, sounds(contract), walk_index(measured))
    validate(actors, contract, cls)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
