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
- the speedometer (WBP_LundenSpeedo): whole km/h at the bottom centre and the profile's line under it, while riding.

The take-off itself is the bicycle's (#3033) with the scooter's launch speed and lift cap (build_yard_bicycle.py)."""

import math

import unreal as u

import player_parts as pp
import yard_bicycle_ride as ride
import build_stats as stats
import menu_look as look
import say_hud
from build_drawings import ensure_asset, save

WIDGET = "/Game/Lunden/Generated/Scooters/WBP_LundenSpeedo"
UMG = "/Script/UMG."
PAWN = "/Script/Engine.Pawn"
RECORD_BADGE_CM = 50  # src/main.js scooterFrame: `cm >= 50` shows the record badge

VARIABLES = {"SlowOn": pp.BOOL, "SlowK": pp.REAL, "ChaseOn": pp.BOOL, "StandEye": pp.REAL, "SpeedoKey": pp.STRING, "Clear": pp.REAL,
             "JumpAir": pp.BOOL, "JumpTop": pp.REAL, "JumpCm": pp.INT}  # (src/scootermotion.js newJump)
EDITABLE = ("SlowOn", "SlowK", "ChaseOn", "Clear", "JumpTop")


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
    g, p = pp.function(bp, "ShowSpeed", [("Value", pp.STRING), ("Line", pp.STRING)])
    for key in ("Value", "Line"):
        block = g.pure(UMG + "ContentWidget:GetContent", g.get(key))
        label = g.cast(block, ["CastToTextBlock"], u.TextBlock.static_class())
        g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p[key]))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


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


def install(bp, contract, widget_cls):
    """Before the ride's functions: ScooterMount, ScooterEnd and ScooterFrame(Delta) (build_yard_bicycle.py calls them)."""
    pp.variables(bp, {**VARIABLES, "Speedo": pp.BP.get_object_reference_type(widget_cls)})
    for name in EDITABLE:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    camera(bp)
    J, C = contract["jump"], contract["chase"]
    eye = contract["view"]["eyeCm"]
    me = ride.ME
    widget = pp.class_path(WIDGET)

    say_hud.build(bp)

    # ScooterMount: the standing rider's eye over the ground (the rider's centre is CentreHeight over it)
    g, _ = pp.function(bp, "ScooterMount")
    for name, value in (("SlowOn", False), ("SlowK", 0.0), ("ChaseOn", False), ("Clear", 0.0), ("SpeedoKey", ""), ("JumpAir", False), ("JumpTop", 0.0)):
        g.set(name, value)
    g.branch(ride.valid(g, g.get("Rider")))
    g.set("StandEye", g.get("BaseEyeHeight", PAWN, g.get("Rider")))
    g.set("BaseEyeHeight", ride.minus(g, eye, g.get("CentreHeight")), PAWN, g.get("Rider"))

    # ScooterEnd: no slow motion, the first-person view, the walking eye, the speedometer hidden
    g, _ = pp.function(bp, "ScooterEnd")
    for name, value in (("SlowOn", False), ("SlowK", 0.0), ("Clear", 0.0), ("JumpAir", False), ("JumpTop", 0.0)):
        g.set(name, value)
    view = g.fork(g.branch(g.get("ChaseOn")), g.y + 300)
    g.set("ChaseOn", False)
    g.run("PlayerController:SetViewTargetWithBlend", g.get("Controller"), NewViewTarget=g.get("Rider"), BlendTime=0)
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
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=kmh, B=g.get("SpeedoKey")))
    g.set("SpeedoKey", kmh)
    g.run(widget + ":ShowSpeed", g.get("Speedo"), Value=g.get("SpeedoKey"), Line=contract["texts"]["untuned"].upper())

    # ScooterChase: the chase camera blended in by smoothstep(SlowK), or the first-person view back
    g, _ = pp.function(bp, "ScooterChase")
    k = g.op("FClamp", Value=g.get("SlowK"), Min=0, Max=1)
    smooth = ride.number(g, "Multiply", ride.number(g, "Multiply", k, k), ride.minus(g, 3.0, ride.number(g, "Multiply", 2.0, k)))
    off = g.fork(g.branch(ride.number(g, "Greater", g.get("SlowK"), 0)), g.y + 400)
    off.branch(off.get("ChaseOn"))
    off.set("ChaseOn", False)
    off.run("PlayerController:SetViewTargetWithBlend", off.get("Controller"), NewViewTarget=off.get("Rider"), BlendTime=0)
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
