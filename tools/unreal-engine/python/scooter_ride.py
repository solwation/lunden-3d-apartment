"""#3040: what the web's e-scooter adds to the bicycle's ride (src/main.js scooterFrame / scooterChase, src/scootermotion.js,
src/scooters.js buildSpeedo), for BP_LundenScooter (build_scooters.py through build_yard_bicycle.py):

- the standing rider's eye: SCOOTER.eye over the ground (BaseEyeHeight while riding, the walking eye back after);
- the slow motion of a big jump (slowMoStep): latched once a flight is SCOOTER.jump.slowmo clear of the ground, ended
  by the landing; SlowK eases toward it at jump.ease per second of real time, and RideFrame scales only this ride's own
  step by 1 + (jump.scale - 1) * SlowK (yard_bicycle_ride.py, `slowScale`); the world keeps its time;
- the chase camera while SlowK > 0 (chaseCamera): SCOOTER.chase.back behind the scooter, chase.up over its ground,
  looking at chase.look over it, blended from the first-person view by smoothstep(SlowK) (the ChaseCamera component,
  this actor the view target while it shows);
- the jumps in the statistics (trackJump, main.js scooterFrame): a landing after a flight at least jump.min clear counts
  `scooterJumps`, the highest is kept in `scooterJumpCm`, and a new record of RECORD_BADGE_CM or more is said;
- the speedometer (WBP_LundenSpeedo): whole km/h at the bottom centre and the profile's line under it, while riding;
- the tuning (src/scooters.js Tuner, src/scootermotion.js tuneStep, src/main.js updateFocus): with the tool
  (scooter-contract.json tune.tool, the screwdriver's carry id) in the hand, E on a scooter aimed within hatch.aimCm of
  its hatch (hatchLocal) starts the hold instead of the mount; while E (the pad's X) stays down and the hatch stays
  aimed at, TuneProgress grows by the real frame time (looking away pauses it, letting go ends the hold, nothing is
  lost), a click sounds every tune.tinkerS and WBP_LundenTunePrompt shows the web's prompt with its teal fill; at
  tune.timeS the scooter is Tuned: the ride takes SCOOTER.tuned (yard_bicycle_ride.profile: 90 km/h, its motor, brake,
  lift and travel step), the speedometer says "TRIMMAD · MAX 90" in the web's tuned colour and `scooterTunes` counts.
  A tuned scooter's hatch says the web's blocked line. Not saved, as on the web (a reload puts every scooter back
  untuned).

The take-off itself is the bicycle's (#3033) with the scooter's launch speed and lift cap (build_yard_bicycle.py)."""

import math

import unreal as u

import player_parts as pp
import yard_bicycle_ride as ride
import build_stats as stats
import menu_look as look
import say_hud
import jump_view
import ride_crash
from build_drawings import ensure_asset, save

WIDGET = "/Game/Lunden/Generated/Scooters/WBP_LundenSpeedo"
PROMPT = "/Game/Lunden/Generated/Scooters/WBP_LundenTunePrompt"
CLICK = "/Game/Lunden/Generated/Flashlight/SW_LundenFlashlightClick"  # build_flashlight.py: the web's sfx.click
CONTROLLER = "/Script/Engine.PlayerController"
UMG = "/Script/UMG."
PAWN = "/Script/Engine.Pawn"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
RECORD_BADGE_CM = 50  # src/main.js scooterFrame: `cm >= 50` shows the record badge

VARIABLES = {"SlowOn": pp.BOOL, "SlowK": pp.REAL, "ChaseOn": pp.BOOL, "StandEye": pp.REAL, "SpeedoKey": pp.STRING, "Clear": pp.REAL,
             "JumpAir": pp.BOOL, "JumpTop": pp.REAL, "JumpCm": pp.INT,  # (src/scootermotion.js newJump)
             # the tuning (Tuner): sc.tuned, sc.tuneProgress, holding, tinkerT; the prompt's last words
             "Tuned": pp.BOOL, "TuneProgress": pp.REAL, "TuneHolding": pp.BOOL, "TinkerT": pp.REAL, "TuneKey": pp.STRING,
             "ToolTag": pp.NAME,
             "TunedUntil": pp.REAL, "NextUse": pp.REAL}  # #3473 (real seconds of this game)
EDITABLE = ("SlowOn", "SlowK", "ChaseOn", "Clear", "JumpTop", "Tuned", "TuneProgress", "TuneHolding", "ToolTag")


def rgba(values):
    r, g, b, a = values
    return look.css("#%02x%02x%02x" % (r, g, b), a)


def make_widget(contract):
    """The web's #speedo (buildSpeedo): a dark teal rounded box, a 2 px teal ring, the km/h big and the line small."""
    S, texts = contract["speedo"], contract["texts"]
    pt = lambda px: px * .75  # noqa: E731 (Slate sizes are points at 96 dpi)
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "LineText"):
        add(bp, u.CanvasPanel, "Root", "")
        add(bp, u.Border, "Panel", "Root")
        add(bp, u.VerticalBox, "Body", "Panel")
        add(bp, u.HorizontalBox, "Row", "Body")
        for name, parent in (("Value", "Row"), ("Line", "Body")):
            holder = add(bp, u.InvalidationBox, name, parent)
            holder.set_editor_property("can_cache", False)
            add(bp, u.TextBlock, name + "Text", name)
        add(bp, u.TextBlock, "UnitText", "Row")
    panel = lookup(bp, "Panel")
    slot = panel.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, 1), maximum=u.Vector2D(.5, 1)))
    slot.set_alignment(u.Vector2D(.5, 1))
    slot.set_position(u.Vector2D(0, -S["bottomPx"]))
    slot.set_auto_size(True)
    panel.set_editor_property("background", look.box_brush(rgba(S["background"]), 12, rgba(S["ring"]), 2))
    panel.set_padding(u.Margin(14, 6, 14, 5))
    panel.set_editor_property("horizontal_alignment", u.HorizontalAlignment.H_ALIGN_CENTER)

    def text(name, px, bold, words, colour, spacing=0):
        block = lookup(bp, name)
        font = block.get_editor_property("font")
        font.set_editor_property("size", pt(px))
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        font.set_editor_property("letter_spacing", spacing)
        block.set_editor_property("font", font)
        block.set_text(u.Text(words))
        block.set_editor_property("color_and_opacity", look.slate(colour))
        block.set_editor_property("justification", u.TextJustify.CENTER)
        return block

    text("ValueText", S["valuePx"], True, "0", look.css(S["text"]))
    text("UnitText", S["unitPx"], True, texts["unit"], look.css(S["text"], .85))
    text("LineText", S["linePx"], True, texts["untuned"].upper(), look.css(S["untunedColor"]), 80)  # (.08em, upper case)
    unit_slot = lookup(bp, "UnitText").get_editor_property("slot")
    unit_slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_BOTTOM)
    unit_slot.set_padding(u.Margin(0, 0, 0, 3))
    row = lookup(bp, "Row").get_editor_property("slot")
    row.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
    line = lookup(bp, "Line").get_editor_property("slot")
    line.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_CENTER)
    line.set_padding(u.Margin(0, 3, 0, 0))
    lookup(bp, "ValueText").set_editor_property("min_desired_width", 40.0)
    lookup(bp, "LineText").set_editor_property("min_desired_width", 68.0)  # (min-width 96 px less the padding)
    names = [str(n) for n in pp.BP.list_graph_names(bp)]
    if "ShowSpeed" in names:
        pp.BP.remove_function_graph(bp, "ShowSpeed")
    g, p = pp.function(bp, "ShowSpeed", [("Value", pp.STRING), ("Line", pp.STRING), ("Tuned", pp.BOOL)])
    for key in ("Value", "Line"):
        block = g.pure(UMG + "ContentWidget:GetContent", g.get(key))
        label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p[key]))
    # #3040: the line's colour, the web's `t.style.color = tuned ? '#ffb199' : '#9fe8d8'`
    plain = g.fork(g.branch(p["Tuned"]), g.y + 300)
    for chain, colour in ((g, S["tunedColor"]), (plain, S["untunedColor"])):
        chain.run(UMG + "TextBlock:SetColorAndOpacity", label, InColorAndOpacity=slate_literal(look.css(colour)))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def slate_literal(colour):
    """A SlateColor pin default for a LinearColor."""
    return ("(SpecifiedColor=(R=%.6f,G=%.6f,B=%.6f,A=%.6f),ColorUseRule=UseColor_Specified)"
            % (colour.r, colour.g, colour.b, colour.a))


def make_prompt(contract):
    """The web's #prompt (index.html) at the hatch: under the crosshair, a dark rounded box, the words in white 14 px, and
    the tuning's teal fill from the left (main.js `linear-gradient(90deg, rgba(22,168,143,.9) pct%, transparent pct%)`)."""
    pt = lambda px: px * .75  # noqa: E731
    bp = ensure_asset(PROMPT, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "WordsText"):
        add(bp, u.CanvasPanel, "Root", "")
        add(bp, u.Overlay, "Panel", "Root")
        add(bp, u.Border, "Back", "Panel")
        add(bp, u.ProgressBar, "Fill", "Panel")
        add(bp, u.Border, "Pad", "Panel")
        holder = add(bp, u.InvalidationBox, "Words", "Pad")
        holder.set_editor_property("can_cache", False)
        add(bp, u.TextBlock, "WordsText", "Words")
    slot = lookup(bp, "Panel").get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, 0))
    slot.set_position(u.Vector2D(0, 28))  # (top: calc(50% + 28px))
    slot.set_auto_size(True)
    for name in ("Back", "Fill", "Pad"):
        child = lookup(bp, name).get_editor_property("slot")
        child.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_FILL)
        child.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_FILL)
    lookup(bp, "Back").set_editor_property("background", look.box_brush(look.css("#14232d", .8), 6))
    bar = lookup(bp, "Fill")
    style = bar.get_editor_property("widget_style")
    style.set_editor_property("background_image", look.box_brush(u.LinearColor(0, 0, 0, 0), 6))
    style.set_editor_property("fill_image", look.box_brush(rgba(contract["speedo"]["ring"][:3] + [.9]), 6))
    bar.set_editor_property("widget_style", style)
    bar.set_editor_property("fill_color_and_opacity", u.LinearColor(1, 1, 1, 1))
    bar.set_editor_property("percent", 0.0)
    pad = lookup(bp, "Pad")
    pad.set_editor_property("background", look.box_brush(u.LinearColor(0, 0, 0, 0), 6))
    pad.set_padding(u.Margin(12, 6, 12, 6))
    words = lookup(bp, "WordsText")
    font = words.get_editor_property("font")
    font.set_editor_property("size", pt(14))
    font.set_editor_property("typeface_font_name", "Regular")
    words.set_editor_property("font", font)
    words.set_text(u.Text(""))
    words.set_editor_property("color_and_opacity", look.slate(look.css("#ffffff")))
    names = [str(n) for n in pp.BP.list_graph_names(bp)]
    if "ShowTune" in names:
        pp.BP.remove_function_graph(bp, "ShowTune")
    g, p = pp.function(bp, "ShowTune", [("Words", pp.STRING), ("Fraction", pp.REAL)])
    label = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Words")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Words"]))
    g.run(UMG + "ProgressBar:SetPercent", g.get("Fill"), InPercent=p["Fraction"])
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def defaults(cdo, contract):
    """The class defaults: the tool that tunes (the screwdriver's carry id) and the click."""
    cdo.set_editor_property("ToolTag", u.Name(contract["tune"]["tool"]))
    cdo.set_editor_property("TuneClick", u.load_asset(CLICK))


def tuning(bp, contract):
    """HatchPoint, ToolHeld, HatchAimed, TryTune, StopTune and TuneFrame(Delta): the Tuner at this scooter's hatch."""
    T, H, texts = contract["tune"], contract["hatch"], contract["texts"]
    me = ride.ME
    hand_path = pp.class_path(pp.HAND)
    prompt = pp.class_path(PROMPT)

    # HatchPoint(): the model's hatch (scooters.js hatchLocal) in the world (the scooter's pose: x forward, z up)
    g, _ = pp.function(bp, "HatchPoint", [], [("Point", pp.VEC)])
    g.branch(ride.valid(g, g.get("Bike")))
    frame = g.pure("Actor:GetTransform", g.get("Bike"))
    g.ret(Point=g.op("TransformLocation", T=frame, Location=ride.xyz((H["forwardCm"], 0, H["upCm"]))))

    # ToolHeld(): the player's hand holds the tool (main.js heldItem() === screwdriver)
    g, _ = pp.function(bp, "ToolHeld", [], [("Held", pp.BOOL)])
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(ride.valid(g, pawn))
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", pawn, ComponentClass=hand_path), pp.HAND)
    g.set("Hand", hand)
    g.branch(ride.valid(g, g.get("Hand")))
    index = g.get("Held", hand_path, g.get("Hand"))
    tags = g.get("ItemTags", hand_path, g.get("Hand"))
    inside = ride.both(g, g.op("GreaterEqual_IntInt", A=index, B=0),
                       g.op("Less_IntInt", A=index, B=g.pure(ride.ARR + "Array_Length", TargetArray=tags)))
    g.branch(inside)
    g.ret(Held=g.op("EqualEqual_NameName", A=g.item(tags, index), B=g.get("ToolTag")))

    # HatchAimed(): the view's ray passes within hatch.aimCm of the hatch, at most hatch.reachCm ahead (main.js: the focus
    # point on the scooter within SCOOTER.hatch.aim of hatchWorld, inside HOLD.reach)
    g, _ = pp.function(bp, "HatchAimed", [], [("Aimed", pp.BOOL)])
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(ride.valid(g, cam))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", cam)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", cam))
    hatch = pp.out(g.run(me + "HatchPoint"), "Point")
    to = ride.vector(g, "Subtract", hatch, eye)
    along = g.op("Dot_VectorVector", A=to, B=ahead)
    off = g.op("VSize", A=ride.vector(g, "Subtract", to, ride.scale(g, ahead, along)))
    g.ret(Aimed=ride.both(g, ride.number(g, "Greater", along, 0), ride.number(g, "LessEqual", along, H["reachCm"]),
                          ride.number(g, "Less", off, H["aimCm"])))

    # StopTune(): the hold ends (released, the tool gone, or tuned); the prompt goes; the tick only while riding
    g, _ = pp.function(bp, "StopTune")
    g.set("TuneHolding", False)
    g.set("TuneKey", "")
    shown = g.fork(g.branch(g.op("Not_PreBool", A=ride.valid(g, g.get("TunePrompt")))), g.y + 300)
    shown.run(UMG + "Widget:SetVisibility", shown.get("TunePrompt"), InVisibility="Collapsed")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(shown.exec, pp.inp(merge, "execute"))
    g.branch(g.op("Not_PreBool", A=g.get("Active")))
    g.run("Actor:SetActorTickEnabled", bEnabled=False)

    # TryTune() -> Started: E on this scooter (OnInteractableChanged) with the tool aimed at the hatch starts the hold
    # instead of the mount (main.js: focused = tuneTarget; use(): tuner.start, or the blocked line once tuned)
    g, _ = pp.function(bp, "TryTune", [], [("Started", pp.BOOL)])
    no = g.fork(g.branch(ride.both(g, g.op("Not_PreBool", A=g.get("Active")), pp.out(g.run(me + "ToolHeld"), "Held"))), g.y + 600)
    no.ret(Started=False)
    no = g.fork(g.branch(pp.out(g.run(me + "HatchAimed"), "Aimed")), g.y + 600)
    no.ret(Started=False)
    g.run(me + "ReadTuned")  # #3473: somebody else may have tuned it, or its time is out
    fresh = g.fork(g.branch(g.get("Tuned")), g.y + 300)
    g.run(me + "Say", Text=texts["tunedBlocked"])
    g.ret(Started=True)
    fresh.set("Controller", fresh.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    fresh.set("TuneHolding", True)
    fresh.set("TinkerT", 0.0)
    fresh.set("TuneKey", "")
    fresh.run("Actor:SetActorTickEnabled", bEnabled=True)
    fresh.ret(Started=True)

    # TuneFrame(Delta): Tuner.update with the real frame time; the prompt with its percent (main.js updateFocus)
    g, p = pp.function(bp, "TuneFrame", [("Delta", pp.REAL)])
    g.branch(g.get("TuneHolding"))
    pad = g.pure(CONTROLLER + ":IsInputKeyDown", g.get("Controller"), Key="Gamepad_FaceButton_Left")
    held = g.op("BooleanOR", A=g.pure(CONTROLLER + ":IsInputKeyDown", g.get("Controller"), Key="E"), B=pad)
    keep = ride.both(g, ride.valid(g, g.get("Controller")), held, g.op("Not_PreBool", A=g.get("Tuned")),
                     pp.out(g.run(me + "ToolHeld"), "Held"))
    stop = g.fork(g.branch(keep), g.y + 700)
    stop.run(me + "StopTune")
    aimed = pp.out(g.run(me + "HatchAimed"), "Aimed")
    away = g.fork(g.branch(aimed), g.y + 400)
    # looking away pauses it (nothing is lost) and the hatch's prompt goes with the focus
    away.set("TuneKey", "")
    away.branch(ride.valid(away, away.get("TunePrompt")))
    away.run(UMG + "Widget:SetVisibility", away.get("TunePrompt"), InVisibility="Collapsed")
    step = g.op("FMax", A=0.0, B=p["Delta"])
    g.set("TuneProgress", g.op("FMin", A=T["timeS"], B=ride.number(g, "Add", g.get("TuneProgress"), step)))
    g.set("TinkerT", ride.minus(g, g.get("TinkerT"), step))
    quiet = g.fork(g.branch(ride.number(g, "LessEqual", g.get("TinkerT"), 0)), g.y + 300)
    g.set("TinkerT", T["tinkerS"])
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("TuneClick"), Location=pp.out(g.run(me + "HatchPoint"), "Point"))
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(quiet.exec, pp.inp(merge, "execute"))
    done = g.fork(g.branch(ride.number(g, "Less", g.get("TuneProgress"), T["timeS"])), g.y + 700)
    done.set("Tuned", True)
    done.run(me + "UseTuned")  # #3473
    done.run(me + "StopTune")
    done.run(me + "CountScooterStat", Key=T["stat"], Amount=1)  # (main.js: tuner.onDone = () => bump('scooterTunes'))
    # the prompt: made once, its words set when the whole percent (or the device) changes
    once = g.fork(g.branch(ride.valid(g, g.get("TunePrompt"))), g.y + 400)
    made = once.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", prompt)
    pp.feed(made, "OwningPlayer", once.get("Controller"))
    once.step(made)
    once.set("TunePrompt", pp.out(made, "ReturnValue"))
    once.run(UMG + "UserWidget:AddToViewport", once.get("TunePrompt"), ZOrder=3)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(once.exec, pp.inp(merge, "execute"))
    g.branch(ride.valid(g, g.get("TunePrompt")))
    fraction = ride.number(g, "Divide", g.get("TuneProgress"), T["timeS"])
    pct = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("Round", A=ride.number(g, "Multiply", fraction, 100)))
    lead = g.op("SelectString", A=texts["tunePrompt"]["pad"], B=texts["tunePrompt"]["keyboard"], bPickA=pad)
    words = stats.cat(g, lead, pct, " %")
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=words, B=g.get("TuneKey")))
    g.set("TuneKey", words)
    g.run(prompt + ":ShowTune", g.get("TunePrompt"), Words=g.get("TuneKey"), Fraction=fraction)
    g.run(UMG + "Widget:SetVisibility", g.get("TunePrompt"), InVisibility="HitTestInvisible")


def camera(bp):
    """The ChaseCamera component on the scooter's controller (moved in world space while it shows)."""
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    existing = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = existing.get("ChaseCamera")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=handles[0], new_class=u.CameraComponent,
                                                                       blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("ChaseCamera")):
            raise RuntimeError(f"Could not add the chase camera: {reason}")
    cam = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    cam.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    cam.set_editor_property("use_pawn_control_rotation", False)
    cam.set_editor_property("constrain_aspect_ratio", False)
    u.BlueprintEditorLibrary.compile_blueprint(bp)


def shared_tuning(bp, contract):
    """#3473: a tuned scooter is tuned for everybody until half an hour after its last ride (src/scootertuning.js). The launcher
    keeps the room's list (SharedScooters.cs: the row `sk`, the tuned scooters' ids, `.`); our own tuning and rides count here
    too, for a game without the room. Nobody can tell a parked scooter's tuning, so it is only read when one is used."""
    K = contract["keep"]
    network = pp.class_path(NETWORK)
    now = lambda g: g.pure("GameplayStatics:GetRealTimeSeconds")  # noqa: E731

    def transport(g):
        found = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0), ComponentClass=network)
        g.branch(ride.valid(g, found))
        return pp.cast_component(g, found, NETWORK)

    # UseTuned(): it is tuned and in use now
    g, _ = pp.function(bp, "UseTuned")
    g.branch(g.get("Tuned"))
    g.set("TunedUntil", ride.number(g, "Add", now(g), K["seconds"]))
    g.set("NextUse", ride.number(g, "Add", now(g), K["everyS"]))
    part = transport(g)
    g.run(network + ":WritePacket", part, Packet=stats.cat(g, "shared\tsk\t", g.get("UseId")))

    # ReadTuned(): before a ride or a tuning; one that has run out can be tuned again from the start
    g, _ = pp.function(bp, "ReadTuned")
    g.set("Tuned", ride.number(g, "Less", now(g), g.get("TunedUntil")))
    g.branch(g.op("Not_PreBool", A=g.get("Tuned")))
    g.set("TuneProgress", ride.pick(g, 0.0, g.get("TuneProgress"), ride.number(g, "GreaterEqual", g.get("TuneProgress"), contract["tune"]["timeS"])))
    part = transport(g)
    rows = g.pure("KismetStringTableLibrary:GetTableEntrySourceString", TableId=g.get("PeerTableId", network, part), Key="Shared")
    g.set("Tuned", g.pure("KismetStringLibrary:Contains", SearchIn=rows, Substring=stats.cat(g, "\t", g.get("UseId"), "\t")))


def install(bp, contract, widget_cls):
    """Before the ride's functions: ScooterMount, ScooterEnd and ScooterFrame(Delta) (build_yard_bicycle.py calls them)."""
    prompt_cls = make_prompt(contract)
    pp.variables(bp, {**VARIABLES, "Speedo": pp.BP.get_object_reference_type(widget_cls),
                      "TunePrompt": pp.BP.get_object_reference_type(prompt_cls),
                      "TuneClick": pp.BP.get_object_reference_type(u.SoundBase.static_class())})
    for name in EDITABLE:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    camera(bp)
    J, C = contract["jump"], contract["chase"]
    eye = contract["view"]["eyeCm"]
    me = ride.ME
    widget = pp.class_path(WIDGET)

    say_hud.build(bp)
    stats.count_function(bp, "CountScooterStat")
    shared_tuning(bp, contract)

    # ScooterMount: the standing rider's eye over the ground (the rider's centre is CentreHeight over it)
    g, _ = pp.function(bp, "ScooterMount")
    for name, value in (("SlowOn", False), ("SlowK", 0.0), ("ChaseOn", False), ("Clear", 0.0), ("SpeedoKey", ""), ("JumpAir", False), ("JumpTop", 0.0)):
        g.set(name, value)
    g.run(me + "ReadTuned")  # #3473
    g.run(me + "UseTuned")
    g.branch(ride.valid(g, g.get("Rider")))
    g.set("StandEye", g.get("BaseEyeHeight", PAWN, g.get("Rider")))
    g.set("BaseEyeHeight", ride.minus(g, eye, g.get("CentreHeight")), PAWN, g.get("Rider"))

    # ScooterEnd: no slow motion, the first-person view, the walking eye, the speedometer hidden
    g, _ = pp.function(bp, "ScooterEnd")
    g.run(me + "UseTuned")  # #3473: the half hour starts now
    for name, value in (("SlowOn", False), ("SlowK", 0.0), ("Clear", 0.0), ("JumpAir", False), ("JumpTop", 0.0)):
        g.set(name, value)
    view = g.fork(g.branch(g.get("ChaseOn")), g.y + 300)
    g.set("ChaseOn", False)
    g.run("PlayerController:SetViewTargetWithBlend", g.get("Controller"), NewViewTarget=g.get("Rider"), BlendTime=0)
    jump_view.call(ride_crash.side(g), False, 0.0)  # #3537
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(view.exec, pp.inp(merge, "execute"))
    hide = g.fork(g.branch(ride.valid(g, g.get("Speedo"))), g.y + 300)
    g.run(UMG + "Widget:SetVisibility", g.get("Speedo"), InVisibility="Collapsed")
    g.set("SpeedoKey", "")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(hide.exec, pp.inp(merge, "execute"))
    g.branch(ride.valid(g, g.get("Rider")))
    g.set("BaseEyeHeight", g.get("StandEye"), PAWN, g.get("Rider"))

    # ScooterSpeedo: made once, shown while riding, its words set when the whole km/h change
    g, _ = pp.function(bp, "ScooterSpeedo")
    once = g.fork(g.branch(ride.valid(g, g.get("Speedo"))), 700)
    made = once.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", widget)
    pp.feed(made, "OwningPlayer", once.get("Controller"))
    once.step(made)
    once.set("Speedo", pp.out(made, "ReturnValue"))
    once.run(UMG + "UserWidget:AddToViewport", once.get("Speedo"), ZOrder=3)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(once.exec, pp.inp(merge, "execute"))
    g.branch(ride.valid(g, g.get("Speedo")))
    g.run(UMG + "Widget:SetVisibility", g.get("Speedo"), InVisibility="HitTestInvisible")
    kmh = g.pure("KismetStringLibrary:Conv_IntToString",
                 InInt=g.op("Round", A=ride.number(g, "Multiply", g.op("Abs", A=g.get("Speed")), .036)))
    # (src/scooters.js show: `${kmh(speed)}|${tuned}`)
    key = stats.cat(g, kmh, g.op("SelectString", A="|t", B="|u", bPickA=g.get("Tuned")))
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=key, B=g.get("SpeedoKey")))
    g.set("SpeedoKey", key)
    line = g.op("SelectString", A=contract["texts"]["tuned"].upper(), B=contract["texts"]["untuned"].upper(), bPickA=g.get("Tuned"))
    g.run(widget + ":ShowSpeed", g.get("Speedo"), Value=kmh, Line=line, Tuned=g.get("Tuned"))

    # ScooterChase: the chase camera blended in by smoothstep(SlowK), or the first-person view back
    g, _ = pp.function(bp, "ScooterChase")
    k = g.op("FClamp", Value=g.get("SlowK"), Min=0, Max=1)
    smooth = ride.number(g, "Multiply", ride.number(g, "Multiply", k, k), ride.minus(g, 3.0, ride.number(g, "Multiply", 2.0, k)))
    off = g.fork(g.branch(ride.number(g, "Greater", g.get("SlowK"), 0)), g.y + 400)
    off.branch(off.get("ChaseOn"))
    off.set("ChaseOn", False)
    off.run("PlayerController:SetViewTargetWithBlend", off.get("Controller"), NewViewTarget=off.get("Rider"), BlendTime=0)
    jump_view.call(off, False, 0.0)  # #3537
    seen = g.node_of("Actor:GetActorEyesViewPoint", target=g.get("Rider"))
    first = pp.out(seen, "OutLocation")
    facing = g.pure("Controller:GetControlRotation", g.get("Controller"))
    forward = g.op("GetForwardVector", InRot=ride.rotation(g, g.get("Heading")))
    behind = ride.vector(g, "Subtract", g.get("Feet"), ride.scale(g, forward, C["backCm"]))
    at = ride.vector(g, "Add", behind, ride.vertical(g, C["upCm"]))
    pitch = math.degrees(math.atan2(C["lookCm"] - C["upCm"], C["backCm"]))
    aim = ride.rotation(g, g.get("Heading"), pitch)
    blend_at = g.op("VLerp", A=first, B=at, Alpha=smooth)
    blend_aim = g.op("RLerp", A=facing, B=aim, Alpha=smooth, bShortestPath=True)
    cam = g.get("ChaseCamera")
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", cam, NewLocation=blend_at, NewRotation=blend_aim, bSweep=False, bTeleport=True)
    jump_view.call(ride_crash.side(g), True, g.get("Heading"))  # #3537: our own figure on it
    g.branch(g.op("Not_PreBool", A=g.get("ChaseOn")))
    g.set("ChaseOn", True)
    me_actor = g.pure("ActorComponent:GetOwner", g.get("ChaseCamera"))
    g.run("PlayerController:SetViewTargetWithBlend", g.get("Controller"), NewViewTarget=me_actor, BlendTime=0)

    # CountJump(Cm): main.js scooterFrame: bump('scooterJumps'), recordBest('scooterJumpCm') and its badge
    g, p = pp.function(bp, "CountJump", [("Cm", pp.INT)])
    mine = stats.local_stats(g)
    g.run(stats.ME + "Bump", mine, Key="scooterJumps", Amount=1)
    record = g.node_of(stats.ME + "RecordBest", mine, Key="scooterJumpCm", Value=p["Cm"])
    g.branch(ride.both(g, pp.out(record, "New"), g.op("GreaterEqual_IntInt", A=p["Cm"], B=RECORD_BADGE_CM)))
    g.run(me + "Say", Text=stats.cat(g, "Nytt rekordhopp: ", stats.num(g, p["Cm"]), " cm"))

    # TrackJump: src/scootermotion.js trackJump: the highest clearance of a flight, judged on the landing
    g, _ = pp.function(bp, "TrackJump")
    down = g.fork(g.branch(ride.both(g, g.get("Active"), g.get("Airborne"))), 700)
    g.set("JumpAir", True)
    g.set("JumpTop", g.op("FMax", A=g.get("JumpTop"), B=g.get("Clear")))
    down.branch(down.get("JumpAir"))
    down.set("JumpAir", False)
    down.set("JumpCm", down.op("Round", A=down.op("FMin", A=down.get("JumpTop"), B=J["maxCm"])))
    down.set("JumpTop", 0.0)
    down.branch(ride.both(down, down.get("Active"), down.op("GreaterEqual_IntInt", A=down.get("JumpCm"), B=int(J["minCm"]))))
    down.run(me + "CountJump", Cm=down.get("JumpCm"))

    tuning(bp, contract)

    # ScooterFrame(Delta): after RideFrame, with the real frame time (main.js scooterFrame, then scooterChase)
    g, p = pp.function(bp, "ScooterFrame", [("Delta", pp.REAL)])
    g.branch(ride.valid(g, g.get("Controller")))
    g.branch(ride.valid(g, g.get("Rider")))
    g.run(me + "TrackJump")
    flying = ride.both(g, g.get("Active"), g.get("Airborne"))
    high = ride.number(g, "GreaterEqual", g.get("Clear"), J["slowmoCm"])
    g.set("SlowOn", ride.both(g, flying, g.op("BooleanOR", A=g.get("SlowOn"), B=high)))
    a = ride.ease(g, ride.number(g, "Multiply", J["ease"], g.op("FClamp", Value=p["Delta"], Min=0, Max=.25)))
    goal = g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.get("SlowOn"))
    k = ride.number(g, "Add", g.get("SlowK"), ride.number(g, "Multiply", ride.minus(g, goal, g.get("SlowK")), a))
    gone = ride.both(g, g.op("Not_PreBool", A=g.get("SlowOn")), ride.number(g, "Less", k, 1e-3))
    g.set("SlowK", ride.pick(g, 0.0, k, gone))
    g.run(me + "ScooterSpeedo")
    g.run(me + "ScooterChase")
    g.branch(ride.both(g, g.get("Tuned"), ride.number(g, "GreaterEqual", g.pure("GameplayStatics:GetRealTimeSeconds"), g.get("NextUse"))))
    g.run(me + "UseTuned")  # #3473: a long ride goes on
