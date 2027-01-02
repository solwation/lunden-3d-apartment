"""#3041: the jetpack (#359, src/jetpack.js Jetpack; its flight in src/player.js update) on the world interaction level,
from tools/unreal-engine/jetpack-contract.json (jetpack-contract.mjs: the model's triangles, the hook, JETPACK, jetThin, the
web's words and sampled flights).

    run-python.ps1 tools/unreal-engine/python/build_jetpack.py [--check]

Generated (/Game/Lunden/Generated/Jetpack): SM_LundenJetpack (packGeometry: one mesh, a material slot per paint colour),
SM_LundenJetpackFlames (flameGeometry), M_LundenJetpack and its colour instances (the web's MeshStandardMaterial:
roughness .45, metalness .35), M_LundenJetpackFlame (additive, the nozzle-to-tip gradient, opacity in custom primitive data
0), WBP_LundenJetpackHeat (the HUD's heat bar, index.html #jetpack) and BP_LundenJetpack. In Level_kvarteret_interaction
(tag jetpack:3041): the hook's three bars, the sign over it, the pack on the hook with its E button (pick box as the web's),
the flames and the controller.

BP_LundenJetpack follows Jetpack and player.js:
  * E on the pack (the button: "Ta på dig jetpacken") puts it on (putOn): worn on the back, the hands stay free, the
    character cannot jump (JumpMaxCount 0: Space is the thrust), the heat bar shows;
  * every frame while it is worn (Fly): Space (pad A) is the thrust, C / Ctrl (pad B) down faster (Jetpack.lift: the
    heat rises `up` per s of thrust, falls `cool` in the air and `ground` standing, cuts out at 1 until `resume`); off
    the ground, or lifting, the character flies (MOVE_Flying, its braking friction 0, the volume's fluid friction made
    up for) with the web's vertical rule (thin air by the height over what is under the feet: climb, speed and gravity
    factors; the climb and sink caps; the ceiling) and steers across towards JETPACK.speed with JETPACK.accel's inertia
    (the WASD / stick input, consumed before the movement component reads it); walls take the speed (the velocity the
    movement component moved by). Landing (on the ground or a roof): the last bit is an ordinary fall whose start is set
    so the player's own fall damage gets the web's impact² / 2g;
  * indoors (the step surface's `indoor`) it gives no thrust and says "Här inne går det inte att flyga" once, under a
    roof (a stairwell, the garage) "Inte inomhus" (main.js onIndoors / onRoofed);
  * E with nothing to use, standing (canTakeOff), stands it down a step in front of the feet when that is level and
    clear, else at the feet (takeOff); E on it puts it on again; a death (the player's Revives) sends it home (goHome);
  * the flames under the nozzles with the thrust (k eased at 14 / 8 per s, the flicker), the stats' `flights` at each
    take-off and `jetpackMetres` for every whole metre of rise;
  * the sounds (#3232, jetpack_audio.py): the roar from the first thrusting frame, its volume k, until k falls under 0.02
    without thrust (SoundRoar); the warning beeps every 0.5 s while it thrusts above the warn heat and the hiss as it cuts
    out (Fly, Jetpack.lift).
Other players' packs: jetpack_peers.py; the smoke, the glow and the saved place: jetpack_smoke.py; Cheat: the chat's
`jetpack` (shared_commands.py). SwimLift: the thrust lifts out of the river; sign_ink: the sign's frame and gull. Not ported: the touch buttons (no touch
in Windows) and F sending it home (the web's empty-flat view, which Windows leaves out). Ends with LUNDEN_JETPACK_OK.
"""

import hashlib
import math
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse  # noqa: E402
import player_parts as pp  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
import jetpack_audio  # noqa: E402
import jetpack_peers  # noqa: E402
import jetpack_smoke  # noqa: E402
from build_network_peers import local_value  # noqa: E402
import river_material  # noqa: E402
import say_hud  # noqa: E402
import sign_font  # noqa: E402
from build_drawings import ensure_asset  # noqa: E402
from build_interaction import DOOR, KIND_BUTTON, attach, interactable, visibility_pick  # noqa: E402
from river_fish import expr, linear, mask  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/jetpack-contract.json"
FOLDER = "/Game/Lunden/Generated/Jetpack"
PATH = FOLDER + "/BP_LundenJetpack"
WIDGET = FOLDER + "/WBP_LundenJetpackHeat"
PACK_MESH = FOLDER + "/SM_LundenJetpack"
FLAME_MESH = FOLDER + "/SM_LundenJetpackFlames"
SIGN_INK = FOLDER + "/SM_LundenJetpackSignInk"
# src/jetpack.js's sign canvas (512 x 256 px): the frame and the gull, drawn as flat ink in front of the plate (#3232)
SIGN_FRAME = "g.strokeStyle = '#111'; g.lineWidth = 10; g.strokeRect(5, 5, 502, 246);"
SIGN_GULL = "g.lineWidth = 9; g.lineCap = 'round'; g.beginPath(); g.moveTo(30, 150); g.quadraticCurveTo(62, 104, 92, 146); g.quadraticCurveTo(122, 104, 154, 150); g.stroke();"
PACK_MAT = FOLDER + "/M_LundenJetpack"
FLAME_MAT = FOLDER + "/M_LundenJetpackFlame"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
TAG = "jetpack:3041"
STAMP = "Lunden.Jetpack"
ME = pp.class_path(PATH) + ":"
UMG = "/Script/UMG."
CHARACTER = "/Script/Engine.Character"
CMC = "/Script/Engine.CharacterMovementComponent"
MOVEMENT = "/Script/Engine.MovementComponent"
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
STEP = "/Game/Lunden/Player/BPC_LundenStepSurface"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
HAND, REST = inputs.HAND, inputs.REST
DOOR_CLASS = pp.class_path(DOOR)
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
FAR = u.Vector(0, 0, -100000)  # where the pack waits while it is worn: out of every reach
REACH = 220.0  # cm, HOLD.reach: E's view ray (a pick box there takes E instead of the stand-down)
LAND_SLACK = 1.0  # cm over the floor (the feet less the walking float) within which the flight hands the last bit to a fall
STATE_HOOK, STATE_WORN, STATE_GROUND = 0, 1, 2
SWIM = "/Game/Lunden/Generated/SiteWorld/BP_LundenRiverSwim"  # river_swim.py (built by build_site.py)
WADE_CM = 15.0  # src/config.js WALK.waterDepth: the feet this far under the water line are in the river
# src/main.js cheats.jetpack's answers; "on" without the web's "eller pil upp" (the arrow keys walk here)
CHEAT = {"worn": "Jetpacken är redan på.", "out": "Gå ut först. Jetpacken tas på utomhus.",
         "roofed": "Jetpacken på. Ingen flygning under tak.", "on": "Jetpacken på. Mellanslag ger lyft."}
FUNCTIONS = ("Say", "ShowHud", "Place", "GoHome", "WearOff", "PutOn", "StandDown", "Poll", "Ground", "SwimLift", "Fly", "UpdateFlames",
             "TakeOffKey", "CountStat", "SoundRoar", *jetpack_peers.FUNCTIONS, *jetpack_smoke.FUNCTIONS)
SOUNDS = tuple(effect + "Sound" for effect in jetpack_audio.EFFECTS)
CONSTANTS = ("Thrust", "Down", "Climb", "Sink", "Speed", "Accel", "Ceiling", "Drop", "Gravity", "Headroom", "HeatUp",
             "HeatCool", "HeatGround", "HeatWarn", "HeatResume", "ThinFrom", "ThinFull", "ThinClimb", "ThinSpeed", "ThinGravity")
STATE = {"State": pp.INT, "Heat": pp.REAL, "Cut": pp.BOOL, "K": pp.REAL, "Vy": pp.REAL, "Jv": pp.VEC, "Lift": pp.REAL,
         "On": pp.BOOL, "Up": pp.BOOL, "DownKey": pp.BOOL, "Thrusting": pp.BOOL, "Lifting": pp.BOOL, "Grounded": pp.BOOL,
         "Touchdown": pp.BOOL, "Stopped": pp.BOOL, "SwimLifts": pp.INT, "Swim": pp.BP.get_object_reference_type(u.Actor.static_class()), "CanFly": pp.BOOL, "Outdoor": pp.BOOL, "Indoor": pp.BOOL, "IndoorHint": pp.BOOL,
         "Floor": pp.REAL, "Height": pp.REAL, "FeetZ": pp.REAL, "TC": pp.REAL, "TS": pp.REAL, "TG": pp.REAL, "Input": pp.VEC,
         "SavedBrake": pp.REAL, "SavedJumps": pp.INT, "SeenRevives": pp.INT, "ButtonSeen": pp.INT, "Pending": pp.REAL,
         "Rise": pp.REAL, "LastDt": pp.REAL, "WornAt": pp.REAL, "Ordered": pp.BOOL, "Spot": pp.VEC, "SpotYaw": pp.REAL,
         "Flights": pp.INT, "PutOns": pp.INT, "TakeOffs": pp.INT, "Landings": pp.INT, "Homes": pp.INT, "LastImpact": pp.REAL,
         "LastLandingDrop": pp.REAL, "Hints": pp.INT, "LastHint": pp.STRING, "FlameScale": pp.REAL,
         "HomeLoc": pp.VEC, "HomeYaw": pp.REAL, "FlameBack": pp.VEC, "Clearance": pp.REAL,
         "TextIndoors": pp.STRING, "TextRoofed": pp.STRING, "TextHot": pp.STRING,
         # #3232: the sounds' state (Roar is None with -nosound) and what was played, for the tests
         "Roaring": pp.BOOL, "RoarK": pp.REAL, "RoarStarts": pp.INT, "WarnT": pp.REAL, "Warns": pp.INT, "Hisses": pp.INT}


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def save(asset, stamp=None):
    if stamp:
        ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def current(path, stamp):
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), STAMP) == stamp


# materials and meshes ------------------------------------------------------------------------------------------------------

def fresh_material(path):
    if ASSETS.does_asset_exist(path):
        m = ASSETS.load_asset(path)
        MEL.delete_all_material_expressions(m)
        return m
    folder, name = path.rsplit("/", 1)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError("Cannot create " + path)
    return m


def wire(source, prop, output=""):
    if not MEL.connect_material_property(source, output, prop):
        raise RuntimeError(f"Cannot wire {prop}")


def pack_material(C, stamp):
    """The web's one MeshStandardMaterial (vertex colours, roughness .45, metalness .35) as a master with a Colour."""
    if current(PACK_MAT, stamp):
        return ASSETS.load_asset(PACK_MAT)
    m = fresh_material(PACK_MAT)
    m.set_editor_property("two_sided", True)  # (the straps' open half tori)
    colour = expr(m, u.MaterialExpressionVectorParameter, -500, 0, parameter_name="Colour", default_value=u.LinearColor(1, 1, 1, 1))
    wire(colour, u.MaterialProperty.MP_BASE_COLOR, "RGB")
    wire(expr(m, u.MaterialExpressionConstant, -500, 200, r=float(C["look"]["roughness"])), u.MaterialProperty.MP_ROUGHNESS)
    wire(expr(m, u.MaterialExpressionConstant, -500, 300, r=float(C["look"]["metalness"])), u.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(m)
    save(m, stamp)
    return m


def colour_instance(master, hex_, stamp):
    path = f"{FOLDER}/MI_LundenJetpack_{hex_.lstrip('#')}"
    if current(path, stamp):
        return ASSETS.load_asset(path)
    mi = ensure_asset(path, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_vector_parameter_value(mi, "Colour", linear(hex_))
    save(mi, stamp)
    return mi


def flame_material(C, stamp):
    """flameGeometry's vertex colours (hot at the nozzle, red at the tip, along the cone's 40 cm) added to the picture at
    the web's opacity (custom primitive data 0), in the game's emissive units (river_material.display_gain)."""
    if current(FLAME_MAT, stamp):
        return ASSETS.load_asset(FLAME_MAT)
    m = fresh_material(FLAME_MAT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    world = expr(m, u.MaterialExpressionWorldPosition, -1400, 0)
    local = expr(m, u.MaterialExpressionTransformPosition, -1200, 0,
                 transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
                 transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
    MEL.connect_material_expressions(world, "", local, "")
    z = mask(m, local, "b", -1000, 0)
    along = expr(m, u.MaterialExpressionDivide, -800, 0, const_b=-float(C["flameLength"]))
    MEL.connect_material_expressions(z, "", along, "A")
    t = expr(m, u.MaterialExpressionSaturate, -600, 0)
    MEL.connect_material_expressions(along, "", t, "")
    hot, tip = linear(C["flameHot"]), linear(C["flameTip"])
    lerp = expr(m, u.MaterialExpressionLinearInterpolate, -400, 0)
    MEL.connect_material_expressions(expr(m, u.MaterialExpressionConstant3Vector, -600, 200, constant=u.LinearColor(hot.r, hot.g, hot.b, 1)), "", lerp, "A")
    MEL.connect_material_expressions(expr(m, u.MaterialExpressionConstant3Vector, -600, 300, constant=u.LinearColor(tip.r, tip.g, tip.b, 1)), "", lerp, "B")
    MEL.connect_material_expressions(t, "", lerp, "Alpha")
    opacity = expr(m, u.MaterialExpressionScalarParameter, -600, 500, parameter_name="Opacity", use_custom_primitive_data=True,
                   primitive_data_index=0, default_value=0.0)
    scaled = expr(m, u.MaterialExpressionMultiply, -200, 0)
    MEL.connect_material_expressions(lerp, "", scaled, "A")
    MEL.connect_material_expressions(opacity, "", scaled, "B")
    glow = expr(m, u.MaterialExpressionMultiply, 0, 0, const_b=float(river_material.display_gain()))
    MEL.connect_material_expressions(scaled, "", glow, "A")
    wire(glow, u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    save(m, stamp)
    return m


def build_mesh(path, groups, stamp):
    """A static mesh from the contract's triangles: groups = [(slot name, material, [[a, b, c, na, nb, nc], ...])] in cm.
    Unreal's front face: (c - a) x (b - a) along the outward normal (billiard_look.py)."""
    if current(path, stamp):
        sm = ASSETS.load_asset(path)
        for i, (_, material, _) in enumerate(groups):
            sm.set_material(i, material)
        return sm
    sm = asset_reuse.fresh_mesh(path)  # #3161
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_interface=m, material_slot_name=u.Name(k))
                                                for k, m, _ in groups])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    for name, _, tris in groups:
        group = desc.create_polygon_group()
        desc.set_polygon_group_material_slot_name(group, u.Name(name))
        for t in tris:
            corners = []
            for p, n in zip(t[:3], t[3:6]):
                vertex = desc.create_vertex()
                desc.set_vertex_position(vertex, u.Vector(*p))
                made = desc.create_vertex_instance(vertex)
                if hasattr(desc, "set_vertex_instance_normal"):
                    desc.set_vertex_instance_normal(made, u.Vector(*n))
                desc.set_vertex_instance_uv(made, u.Vector2D(p[1] * .01, p[2] * .01))  # (planar: a flat mesh with one UV point crashed MeshUtilities)
                corners.append((made, u.Vector(*p)))
            outward = u.Vector(*[sum(n[i] for n in t[3:6]) for i in range(3)])
            (ia, pa), (ib, pb), (ic, pc) = corners
            if (pc - pa).cross(pb - pa).dot(outward) < 0:
                ib, ic = ic, ib
            desc.create_triangle(group, [ia, ib, ic])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    for i, (_, material, _) in enumerate(groups):
        sm.set_material(i, material)
    save(sm, stamp)
    return sm


# the HUD's heat bar --------------------------------------------------------------------------------------------------------

def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def heat_widget(C, stamp):
    """index.html #jetpack: under the score at the left, a dark panel with the bar (yellow to orange, red when hot) and
    "För varm!" while it has cut out. SetHeat(Heat, Hot, Cut)."""
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if ASSETS.get_metadata_tag(bp, STAMP) == stamp:
        return bp.generated_class()
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Bar"):
        add(bp, u.CanvasPanel, "Root", "")
        add(bp, u.Border, "Panel", "Root")
        add(bp, u.VerticalBox, "Rows", "Panel")
        for box, name, kind in (("LabelBox", "Label", u.TextBlock), ("BarBox", "Bar", u.ProgressBar)):
            add(bp, u.InvalidationBox, box, "Rows").set_editor_property("can_cache", False)
            add(bp, kind, name, box)
    jetpack_smoke.glow_widget(bp, lookup, add)
    slot = lookup(bp, "Panel").get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(0, 0)))
    slot.set_alignment(u.Vector2D(0, 0))
    slot.set_position(u.Vector2D(16, 150))
    slot.set_auto_size(True)
    panel = lookup(bp, "Panel")
    panel.set_padding(u.Margin(10, 4, 10, 6))
    panel.set_brush_color(u.LinearColor(srgb(20), srgb(35), srgb(45), .45))
    label = lookup(bp, "Label")
    font = label.get_editor_property("font")
    font.set_editor_property("size", 11)
    label.set_editor_property("font", font)
    label.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    label.set_editor_property("text", C["texts"]["hud"])
    bar = lookup(bp, "Bar")
    bar.set_editor_property("percent", 0.0)
    for name in ("SetHeat", "SetGlow"):
        if pp.BP.find_graph(bp, name):
            pp.BP.remove_function_graph(bp, name)
    g, p = pp.function(bp, "SetHeat", [("Heat", pp.REAL), ("Hot", pp.BOOL), ("Cut", pp.BOOL)])
    named = lambda box, cls, native: g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get(box)), [native], cls)  # noqa: E731
    bar_w = named("BarBox", u.ProgressBar.static_class(), "CastToProgressBar")
    label_w = named("LabelBox", u.TextBlock.static_class(), "CastToTextBlock")
    g.run(UMG + "ProgressBar:SetPercent", bar_w, InPercent=p["Heat"])
    orange, red = linear("#e8642a"), linear("#e5484d")  # index.html: the bar's gradient end, .hot
    fill = g.pure("KismetMathLibrary:SelectColor", A=f"(R={red.r},G={red.g},B={red.b},A=1)", B=f"(R={orange.r},G={orange.g},B={orange.b},A=1)", bPickA=p["Hot"])
    g.run(UMG + "ProgressBar:SetFillColorAndOpacity", bar_w, InColor=fill)
    words = g.pure("KismetMathLibrary:SelectString", A=C["texts"]["hot"], B=C["texts"]["hud"], bPickA=p["Cut"])
    g.run(UMG + "TextBlock:SetText", label_w, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))
    jetpack_smoke.glow_graph(bp)
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


# the Blueprint -------------------------------------------------------------------------------------------------------------

def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def sub(g, a, b):
    return g.op("Subtract_DoubleDouble", A=a, B=b)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def both(g, a, b):
    return g.op("BooleanAND", A=a, B=b)


def either(g, a, b):
    return g.op("BooleanOR", A=a, B=b)


def no(g, a):
    return g.op("Not_PreBool", A=a)


def split(g, v):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=v)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def merge(g, *others):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    for other in others:
        pp.link(other.exec if isinstance(other, pp.Graph) else other, pp.inp(node, "execute"))
    return g


def movement(g, who):
    return g.get("CharacterMovement", CHARACTER, who)


def is_mode(g, move, what):
    for owner in ("NavMovementComponent", "PawnMovementComponent", "MovementComponent", "CharacterMovementComponent"):
        node = g.g.add_call_function_node(f"/Script/Engine.{owner}:{what}")
        if node:
            g.at(node)
            pp.link(move, pp.inp(node, "self"))
            return pp.out(node, "ReturnValue")
    raise RuntimeError("No " + what)


def key_down(g, keys):
    pc = inputs.controller(g)
    result = None
    for key in keys:
        down = g.pure("PlayerController:IsInputKeyDown", target=pc, Key=key)
        result = down if result is None else either(g, result, down)
    return result


def key_pressed(g, keys):
    pc = inputs.controller(g)
    result = None
    for key in keys:
        down = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
        result = down if result is None else either(g, result, down)
    return result


def player_of(g, who):
    return g.cast(who, ["CastToCharacter"], u.Character.static_class(), u.load_class(None, pp.class_path(PLAYER)))


def step_of(g, who):
    return inputs.typed_component(g, who, pp.class_path(STEP))


def set_mode(g, move, mode):
    g.run("CharacterMovementComponent:SetMovementMode", target=move, NewMovementMode=mode, NewCustomMode=0)


def build_functions(bp, C):
    say_hud.build(bp)
    J = C["jetpack"]

    # CountStat(Key, Amount): BPC_LundenStats.Bump on the local controller (main.js bump)
    g, p = pp.function(bp, "CountStat", [("Key", pp.STRING), ("Amount", pp.INT)])
    pc = inputs.controller(g)
    g.branch(inputs.valid(g, pc))
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(STATS))
    g.branch(inputs.valid(g, found))
    stats = pp.cast_component(g, found, STATS)
    g.run(pp.class_path(STATS) + ":Bump", stats, Key=p["Key"], Amount=p["Amount"])

    # ShowHud(On): the heat bar (made once)
    g, p = pp.function(bp, "ShowHud", [("On", pp.BOOL)])
    have = g.fork(g.branch(no(g, inputs.valid(g, g.get("Board")))), 400)
    widget = g.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", inputs.controller(g))
    g.step(widget)
    g.set("Board", pp.out(widget, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Board"), ZOrder=3)
    merge(g, have)
    g.run(UMG + "Widget:SetVisibility", g.get("Board"), InVisibility="HitTestInvisible")
    hide = g.fork(g.branch(p["On"]), 700)
    hide.run(UMG + "Widget:SetVisibility", hide.get("Board"), InVisibility="Collapsed")

    # Place(At, Yaw): the pack (and its E button and pick, attached) stands there
    g, p = pp.function(bp, "Place", [("At", pp.VEC), ("Yaw", pp.REAL)])
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Pack"), NewLocation=p["At"],
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=p["Yaw"]), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", g.get("Pack"), bNewHidden=False)

    # WearOff(): off the back (wearOff): the jump back, no flight, no flames or heat bar
    g, _ = pp.function(bp, "WearOff")
    who = inputs.pawn(g)
    g.set("Thrusting", False)
    g.set("On", False)
    g.set("K", 0.0)
    g.set("Touchdown", False)
    g.run("Actor:SetActorHiddenInGame", g.get("Flames"), bNewHidden=True)
    g.run(ME + "ShowHud", On=False)
    g.branch(inputs.valid(g, who))
    g.set("JumpMaxCount", g.get("SavedJumps"), CHARACTER, who)
    move = movement(g, who)
    flying = g.branch(is_mode(g, move, "IsFlying"))
    g.set("BrakingFrictionFactor", g.get("SavedBrake"), CMC, movement(g, who))
    set_mode(g, movement(g, who), "MOVE_Falling")
    del flying

    # GoHome(): back on its hook (goHome)
    g, _ = pp.function(bp, "GoHome")
    worn = g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("State"), B=STATE_WORN)), 300)
    g.run(ME + "WearOff")
    merge(g, worn)
    g.set("State", STATE_HOOK)
    g.set("Homes", g.op("Add_IntInt", A=g.get("Homes"), B=1))
    g.run(ME + "Place", At=g.get("HomeLoc"), Yaw=g.get("HomeYaw"))

    # PutOn(): on the back (putOn)
    g, _ = pp.function(bp, "PutOn")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.op("NotEqual_IntInt", A=g.get("State"), B=STATE_WORN))
    player = player_of(g, who)
    g.set("State", STATE_WORN)
    g.run(ME + "Place", At=str(FAR.x) + "," + str(FAR.y) + "," + str(FAR.z), Yaw=0.0)
    g.run("Actor:SetActorHiddenInGame", g.get("Pack"), bNewHidden=True)
    g.set("Heat", 0.0)
    g.set("Cut", False)
    g.set("Lifting", False)
    g.set("IndoorHint", False)
    g.set("Touchdown", False)
    g.set("Pending", -1.0)
    g.set("SavedJumps", g.get("JumpMaxCount", CHARACTER, who))
    g.set("JumpMaxCount", 0, CHARACTER, who)
    g.set("SavedBrake", g.get("BrakingFrictionFactor", CMC, movement(g, who)))
    g.set("SeenRevives", g.get("Revives", pp.class_path(PLAYER), player))
    g.set("PutOns", g.op("Add_IntInt", A=g.get("PutOns"), B=1))
    g.set("WornAt", inputs.game_time(g))
    g.run(ME + "ShowHud", On=True)

    # Ground(): Floor = the height of what is under the feet (a ray down from just over them), FeetZ, Height over it
    g, _ = pp.function(bp, "Ground")
    who = inputs.pawn(g)
    feet = pp.out(g.node_of(pp.class_path(STEP) + ":FeetLocation", step_of(g, who)), "Location")
    fx, fy, fz = split(g, feet)
    g.set("FeetZ", fz)
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the ground ray's ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    trace = g.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=g.op("MakeVector", X=fx, Y=fy, Z=add(g, g.get("FeetZ"), 5.0)),
                      End=g.op("MakeVector", X=fx, Y=fy, Z=sub(g, g.get("FeetZ"), 40000.0)), ProfileName="Pawn", bTraceComplex=False,
                      ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    hit_z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit")), "ImpactPoint"))
    g.set("Floor", g.op("SelectFloat", A=hit_z, B=sub(g, g.get("FeetZ"), 40000.0), bPickA=pp.out(trace, "ReturnValue")))
    g.set("Height", g.op("FMax", A=0, B=sub(g, g.get("FeetZ"), g.get("Floor"))))

    # StandDown(): takeOff: a step in front of the feet when that is level and clear, else at the feet
    g, _ = pp.function(bp, "StandDown")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    feet = pp.out(g.node_of(pp.class_path(STEP) + ":FeetLocation", step_of(g, who)), "Location")
    g.set("Spot", feet)
    yaw = g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.pure("Controller:GetControlRotation", inputs.controller(g)))
    g.set("SpotYaw", add(g, yaw, 90.0))  # (Unreal yaw of the model = the control yaw + 90°: its +Y behind the view)
    ahead = g.op("Add_VectorVector", A=g.get("Spot"), B=g.op("Multiply_VectorFloat", A=g.op("GetForwardVector", InRot=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw)),
                                                                     B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=J["drop"])))  # (#3208: a literal B is dropped)
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the stand-down ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    down = g.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=g.op("Add_VectorVector", A=ahead, B="0,0,20"),
                     End=g.op("Subtract_VectorVector", A=ahead, B="0,0,30"), ProfileName="Pawn", bTraceComplex=False,
                     ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    there = pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(down, "OutHit")), "ImpactPoint")
    across = g.node_of("KismetSystemLibrary:LineTraceSingleByProfile", Start=g.op("Add_VectorVector", A=g.get("Spot"), B="0,0,30"),
                       End=g.op("Add_VectorVector", A=ahead, B="0,0,30"), ProfileName="Pawn", bTraceComplex=False,
                       ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    level = num(g, g.op("Abs", A=sub(g, g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=there),
                                        g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.get("Spot")))), "Less", 12.0)
    ok = both(g, both(g, pp.out(down, "ReturnValue"), level), no(g, pp.out(across, "ReturnValue")))
    at_feet = g.branch(ok)
    g.set("Spot", there)
    merge(g, at_feet)
    g.run(ME + "WearOff")
    g.set("State", STATE_GROUND)
    g.set("TakeOffs", g.op("Add_IntInt", A=g.get("TakeOffs"), B=1))
    g.run(ME + "Place", At=g.get("Spot"), Yaw=g.get("SpotYaw"))

    # Poll(): E on the pack (its button) puts it on
    g, _ = pp.function(bp, "Poll")
    button = g.get("Button")
    g.branch(inputs.valid(g, button))
    g.branch(g.op("NotEqual_IntInt", A=g.get("ChangeCount", DOOR_CLASS, button), B=g.get("ButtonSeen")))
    g.set("ButtonSeen", g.get("ChangeCount", DOOR_CLASS, g.get("Button")))
    # (any change: a button whose pack went out of reach while worn may not have sprung back after its Seconds, so the next
    # press is its release; a release while it is worn changes nothing, PutOn only acts when it is not on the back)
    g.run(ME + "PutOn")

    # TakeOffKey(): E with nothing else to use (no pick box in the view ray), standing outdoors (canTakeOff): the next frame,
    # when that E did not put a thing in the hand or sit down, stands it down
    g, _ = pp.function(bp, "TakeOffKey")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    hand = inputs.typed_component(g, who, HAND)
    rest = inputs.typed_component(g, who, REST)
    waiting = g.fork(g.branch(num(g, g.get("Pending"), "Less", 0)), 2400)
    # a fresh press
    g.branch(key_pressed(g, ("E", "Gamepad_FaceButton_Left")))
    g.branch(num(g, inputs.game_time(g), "Greater", g.get("WornAt")))  # (not the E that just put it on)
    g.branch(is_mode(g, movement(g, who), "IsMovingOnGround"))
    g.branch(no(g, g.get("Indoor")))
    g.branch(g.op("Less_IntInt", A=g.get("Held", HAND, hand), B=0))
    g.branch(g.op("Less_IntInt", A=g.get("Spot", REST, rest), B=0))
    eye, ray = inputs.eye(g), inputs.forward(g)
    if not g.g.add_local_variable("Ignore", pp.array(inputs.ACTOR), ""):
        raise RuntimeError("Could not add the E ray's ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignore")), "Ignore")
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=ignored, NewItem=who)
    seen = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=eye, End=g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=ray, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=REACH))),
                     TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    actor = pp.out(g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(seen, "OutHit")), "HitActor")
    pick = g.op("ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=actor), ParentClass="/Script/Engine.TriggerBox")
    g.branch(no(g, both(g, pp.out(seen, "ReturnValue"), pick)))
    g.set("Pending", inputs.game_time(g))
    # the frame after
    w = waiting
    w.branch(num(w, inputs.game_time(w), "Greater", w.get("Pending")))
    hand2 = inputs.typed_component(w, inputs.pawn(w), HAND)
    rest2 = inputs.typed_component(w, inputs.pawn(w), REST)
    # (the hand's LastUse also moves for an E that found nothing: a pick-up or a seat taken by that E is what counts)
    used = either(w, w.op("GreaterEqual_IntInt", A=w.get("Spot", REST, rest2), B=0), w.op("GreaterEqual_IntInt", A=w.get("Held", HAND, hand2), B=0))
    taken = w.op("Not_PreBool", A=used)
    w.set("Pending", -1.0)
    w.branch(taken)
    w.run(ME + "StandDown")

    # SwimLift() -> Go: player.js swimStep's jet branch (#3232). Swimming (BP_LundenRiverSwim holds the pawn in MOVE_None)
    # the pack does not fly; its thrust lifts out of the water: the swim ends, the feet 2 cm over the river's wading depth,
    # 1 m/s up, and the ordinary flight goes on. (Space's swim stroke still starts with it: the stroke ends with the swim.)
    g, _ = pp.function(bp, "SwimLift", [], [("Go", pp.BOOL)])
    looked = g.fork(g.branch(no(g, inputs.valid(g, g.get("Swim")))), 300)  # (until the site's level is in)
    if pp.ASSETS.does_asset_exist(SWIM):
        g.set("Swim", g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(SWIM)))
    merge(g, looked)
    swim = g.get("Swim")
    dry = g.branch(inputs.valid(g, swim))
    g.fork(dry, 600).ret(Go=True)
    if pp.ASSETS.does_asset_exist(SWIM):
        typed = g.cast(swim, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(SWIM)))
        who = inputs.pawn(g)
        swimming = both(g, g.op("NotEqual_IntInt", A=g.get("Phase", pp.class_path(SWIM), typed), B=0),
                        g.op("EqualEqual_ObjectObject", A=g.get("Swimmer", pp.class_path(SWIM), typed), B=who))
        land = g.branch(swimming)
        g.fork(land, 900).ret(Go=True)
        rest = g.branch(both(g, g.get("Up"), no(g, g.get("Cut"))))
        r = g.fork(rest, 1200)
        r.set("Thrusting", False)
        r.set("On", False)
        r.set("Lift", 0.0)
        r.ret(Go=False)
        here = local_value(g, "SwimAt", pp.VEC, inputs.location(g, who))
        frame = g.node_of(pp.class_path(SWIM) + ":WaterFrame", typed, Point=here)
        water = local_value(g, "WaterZ", pp.REAL, pp.out(frame, "Water"))
        g.run(pp.class_path(SWIM) + ":LeaveWater", typed)
        half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=g.get("CapsuleComponent", CHARACTER, who))
        z = add(g, sub(g, water, WADE_CM - 2.0), half)
        at = g.op("MakeVector", X=g.pure("KismetMathLibrary:BreakVector", result="X", InVec=here),
                  Y=g.pure("KismetMathLibrary:BreakVector", result="Y", InVec=here), Z=z)
        g.run("Actor:K2_SetActorLocation", who, NewLocation=at, bSweep=False, bTeleport=True)
        set_mode(g, movement(g, who), "MOVE_Falling")
        g.set("Velocity", "0,0,100", MOVEMENT, movement(g, who))
        g.set("SwimLifts", g.op("Add_IntInt", A=g.get("SwimLifts"), B=1))
    g.ret(Go=True)

    # Fly(DeltaSeconds): player.js update's jet branch and Jetpack.lift, every frame while it is worn
    g, p = pp.function(bp, "Fly", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    player = player_of(g, who)
    # a death wakes you without it: home to its hook (fall.onWake)
    woke = g.fork(g.branch(g.op("EqualEqual_IntInt", A=g.get("Revives", pp.class_path(PLAYER), player), B=g.get("SeenRevives"))), 300)
    woke.run(ME + "GoHome")
    rest = inputs.typed_component(g, who, REST)
    seated = g.fork(g.branch(g.op("Less_IntInt", A=g.get("Spot", REST, rest), B=0)), 600)
    seated.set("Thrusting", False)
    seated.set("On", False)
    info = g.node_of(pp.class_path(STEP) + ":FeetInfo", step_of(g, who))
    g.set("Outdoor", pp.out(info, "Outdoor"))
    g.set("Indoor", g.op("EqualEqual_NameName", A=pp.out(info, "Where"), B="indoor"))
    g.set("Up", key_down(g, ("SpaceBar", "Gamepad_FaceButton_Bottom")))
    g.set("DownKey", key_down(g, ("C", "LeftControl", "RightControl", "Gamepad_FaceButton_Right")))
    g.set("Grounded", is_mode(g, movement(g, who), "IsMovingOnGround"))
    g.branch(pp.out(g.node_of(ME + "SwimLift"), "Go"))
    clear = g.fork(g.branch(g.get("Grounded")), 900)
    clear.set("Touchdown", False)
    merge(g, clear)
    g.run(ME + "Ground")
    air = either(g, is_mode(g, movement(g, who), "IsFlying"), is_mode(g, movement(g, who), "IsFalling"))
    g.set("CanFly", either(g, g.get("Outdoor"), both(g, air, no(g, g.get("Indoor")))))
    cooled = g.fork(g.branch(both(g, g.get("Cut"), num(g, g.get("Heat"), "LessEqual", J["heat"]["resume"]))), 1200)
    g.set("Cut", False)
    merge(g, cooled)
    # indoors / under a roof: no thrust (#1783, #441), the hint once per entry; it cools
    inside = g.fork(g.branch(g.get("CanFly")), 1500)
    s = inside
    s.set("Heat", s.op("FMax", A=0, B=sub(s, s.get("Heat"), mul(s, J["heat"]["ground"], dt))))
    s.set("Thrusting", False)
    s.set("On", False)
    s.set("Lift", 0.0)
    hinted = s.fork(s.branch(both(s, s.get("Up"), no(s, s.get("IndoorHint")))), 1800)
    s.set("IndoorHint", True)
    s.set("Hints", s.op("Add_IntInt", A=s.get("Hints"), B=1))
    s.set("LastHint", s.op("SelectString", A=s.get("TextIndoors"), B=s.get("TextRoofed"), bPickA=s.get("Indoor")))
    s.run(ME + "Say", Text=s.get("LastHint"))
    merge(s, hinted)
    s.branch(is_mode(s, movement(s, inputs.pawn(s)), "IsFlying"))
    s.set("BrakingFrictionFactor", s.get("SavedBrake"), CMC, movement(s, inputs.pawn(s)))
    set_mode(s, movement(s, inputs.pawn(s)), "MOVE_Falling")
    # outdoors: Jetpack.lift
    g.set("IndoorHint", False)
    g.set("On", both(g, g.get("Up"), no(g, g.get("Cut"))))
    rate = g.op("SelectFloat", A=J["heat"]["up"], B=g.op("SelectFloat", A=-J["heat"]["ground"], B=-J["heat"]["cool"], bPickA=g.get("Grounded")), bPickA=g.get("On"))
    g.set("Heat", g.op("FClamp", Value=add(g, g.get("Heat"), mul(g, rate, dt)), Min=0, Max=1))
    hot = g.fork(g.branch(both(g, g.get("On"), num(g, g.get("Heat"), "GreaterEqual", 1))), 2100)
    g.set("Cut", True)
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("HissSound"))  # sfx.hiss(null, 1.6) (#3232)
    g.set("Hisses", g.op("Add_IntInt", A=g.get("Hisses"), B=1))
    merge(g, hot)
    # the warning beeps: every 0.5 s while it thrusts above the warn heat (#3232)
    g.set("WarnT", sub(g, g.get("WarnT"), dt))
    calm = g.fork(g.branch(both(g, both(g, g.get("On"), num(g, g.get("Heat"), "Greater", J["heat"]["warn"])),
                                num(g, g.get("WarnT"), "LessEqual", 0.0))), 2250)
    g.run("GameplayStatics:PlaySound2D", Sound=g.get("WarnSound"))
    g.set("Warns", g.op("Add_IntInt", A=g.get("Warns"), B=1))
    g.set("WarnT", jetpack_audio.WARN_EVERY)
    merge(g, calm)
    off = g.fork(g.branch(both(g, both(g, g.get("On"), g.get("Grounded")), no(g, g.get("Lifting")))), 2400)
    g.set("Lifting", True)
    g.set("Flights", g.op("Add_IntInt", A=g.get("Flights"), B=1))
    g.run(ME + "CountStat", Key="flights", Amount=1)
    merge(g, off)
    on_ground = g.fork(g.branch(both(g, g.get("Grounded"), no(g, g.get("On")))), 2700)
    g.set("Lifting", False)
    merge(g, on_ground)
    g.set("Thrusting", g.get("On"))
    pushing = both(g, g.get("DownKey"), no(g, g.get("Grounded")))
    g.set("Lift", g.op("SelectFloat", A=J["thrust"], B=g.op("SelectFloat", A=-J["down"], B=0.0, bPickA=pushing), bPickA=g.get("On")))
    # flying: off the ground, or lifting off (a landing's last bit is an ordinary fall)
    flying = both(g, either(g, no(g, g.get("Grounded")), num(g, g.get("Lift"), "Greater", J["gravity"])),
                  no(g, both(g, g.get("Touchdown"), no(g, g.get("Up")))))
    g.branch(flying)
    g.set("Touchdown", False)
    g.set("Stopped", False)
    move = movement(g, who)
    entering = g.fork(g.branch(is_mode(g, move, "IsFlying")), 3000)
    e = entering
    e.set("SavedBrake", e.get("BrakingFrictionFactor", CMC, movement(e, inputs.pawn(e))))
    e.set("BrakingFrictionFactor", 0.0, CMC, movement(e, inputs.pawn(e)))
    vel = e.get("Velocity", MOVEMENT, movement(e, inputs.pawn(e)))
    e.set("Vy", e.pure("KismetMathLibrary:BreakVector", result="Z", InVec=vel))
    e.set("Jv", e.op("Multiply_VectorVector", A=e.get("Velocity", MOVEMENT, movement(e, inputs.pawn(e))), B="1,1,0"))
    set_mode(e, movement(e, inputs.pawn(e)), "MOVE_Flying")
    # already flying: walls and roofs take the speed (what the movement component moved by)
    actual = g.get("Velocity", MOVEMENT, movement(g, who))
    g.set("Jv", g.op("Multiply_VectorVector", A=actual, B="1,1,0"))
    vz = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.get("Velocity", MOVEMENT, movement(g, who)))
    rose = g.fork(g.branch(num(g, vz, "Greater", 0)), 3300)
    g.set("Rise", add(g, g.get("Rise"), mul(g, vz, g.get("LastDt"))))
    whole = g.op("FFloor", A=g.op("Divide_DoubleDouble", A=g.get("Rise"), B=100.0))
    some = g.fork(g.branch(g.op("Greater_IntInt", A=whole, B=0)), 3600)
    g.run(ME + "CountStat", Key="jetpackMetres", Amount=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=g.get("Rise"), B=100.0)))
    g.set("Rise", sub(g, g.get("Rise"), mul(g, g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=g.get("Rise"), B=100.0))), 100.0)))
    merge(g, rose, some)
    # a roof over the head stopped the climb (the ceiling rule: vy = min(0, vy)); a floor under the feet stopped the drop
    blocked_up = both(g, num(g, g.get("Vy"), "Greater", 0), num(g, vz, "Less", mul(g, g.get("Vy"), .5)))
    g.set("Stopped", both(g, num(g, g.get("Vy"), "Less", -50.0), num(g, vz, "Greater", mul(g, g.get("Vy"), .5))))
    roofed = g.fork(g.branch(blocked_up), 3900)
    g.set("Vy", 0.0)
    merge(g, roofed)
    merge(g, entering)
    # thin air (jetThin) by the height over what is under the feet
    t = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=sub(g, g.get("Height"), g.get("ThinFrom")), B=sub(g, g.get("ThinFull"), g.get("ThinFrom"))), Min=0, Max=1)
    g.set("TS", t)  # (stored: smoothstep reads t three times)
    ease = mul(g, mul(g, g.get("TS"), g.get("TS")), sub(g, 3.0, mul(g, 2.0, g.get("TS"))))
    g.set("TC", add(g, 1.0, mul(g, sub(g, g.get("ThinClimb"), 1.0), ease)))
    g.set("TG", add(g, 1.0, mul(g, sub(g, g.get("ThinGravity"), 1.0), mul(g, mul(g, g.get("TS"), g.get("TS")), sub(g, 3.0, mul(g, 2.0, g.get("TS")))))))
    g.set("TS", add(g, 1.0, mul(g, sub(g, g.get("ThinSpeed"), 1.0), mul(g, mul(g, g.get("TS"), g.get("TS")), sub(g, 3.0, mul(g, 2.0, g.get("TS")))))))
    # across: towards Speed in the steered direction (the WASD / stick input, taken from the movement component)
    raw = g.pure("Pawn:ConsumeMovementInputVector", target=who)
    g.set("Input", g.op("Multiply_VectorVector", A=raw, B="1,1,0"))
    amount = g.op("FMin", A=1, B=g.op("VSize", A=g.get("Input")))
    target = g.op("Multiply_VectorFloat", A=g.op("Normal", A=g.get("Input"), Tolerance=0.0001), B=mul(g, mul(g, g.get("Speed"), g.get("TS")), amount))
    k = g.op("FMin", A=1, B=mul(g, mul(g, g.get("Accel"), g.get("TS")), dt))
    g.set("Jv", g.op("Add_VectorVector", A=g.get("Jv"), B=g.op("Multiply_VectorFloat", A=g.op("Subtract_VectorVector", A=target, B=g.get("Jv")), B=k)))
    # up and down: the thrust (thin air's climb), gravity (thin air's), the climb and sink caps
    g.set("Vy", add(g, g.get("Vy"), mul(g, sub(g, mul(g, g.get("Lift"), g.get("TC")), mul(g, g.get("Gravity"), g.get("TG"))), dt)))
    lifting = g.fork(g.branch(num(g, g.get("Lift"), "Greater", 0)), 4200)
    g.set("Vy", g.op("FMin", A=g.get("Vy"), B=mul(g, g.get("Climb"), g.get("TC"))))
    l = lifting
    pushed = l.fork(l.branch(num(l, l.get("Lift"), "Less", 0)), 4500)
    l.set("Vy", l.op("FMax", A=l.get("Vy"), B=l.op("FMin", A=mul(l, l.get("Sink"), -1.0), B=sub(l, l.get("Vy"), mul(l, l.get("Lift"), dt)))))
    merge(g, l, pushed)
    # the ceiling (JETPACK.ceiling less the headroom, for the feet)
    top = sub(g, g.get("Ceiling"), g.get("Headroom"))
    g.set("Vy", g.op("FMin", A=g.get("Vy"), B=g.op("Divide_DoubleDouble", A=g.op("FMax", A=0, B=sub(g, top, g.get("FeetZ"))), B=g.op("FMax", A=dt, B=.001))))
    # landing: the step would reach what is under the feet (or the floor stopped it): an ordinary fall for the last bit,
    # its start set so the player's fall damage gets the web's impact² / 2g
    near = num(g, add(g, g.get("Height"), mul(g, g.get("Vy"), dt)), "LessEqual", LAND_SLACK)
    stopped = g.get("Stopped")
    landing = both(g, num(g, g.get("Lift"), "LessEqual", g.get("Gravity")), both(g, num(g, g.get("Vy"), "LessEqual", 0), either(g, near, stopped)))
    cruising = g.fork(g.branch(landing), 4800)
    g.set("Touchdown", True)
    g.set("LastImpact", mul(g, g.get("Vy"), -1.0))
    g.set("LastLandingDrop", g.op("Divide_DoubleDouble", A=mul(g, g.get("Vy"), g.get("Vy")), B=mul(g, 2.0, g.get("Gravity"))))
    g.set("Landings", g.op("Add_IntInt", A=g.get("Landings"), B=1))
    g.set("BrakingFrictionFactor", g.get("SavedBrake"), CMC, movement(g, who))
    set_mode(g, movement(g, who), "MOVE_Falling")
    landed_z = sub(g, g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=inputs.location(g, who)), g.get("Height"))  # (the actor's height there)
    g.set("FallFromZ", add(g, landed_z, g.get("LastLandingDrop")), pp.class_path(PLAYER), player)
    jx, jy, _ = split(g, g.get("Jv"))
    g.set("Velocity", g.op("MakeVector", X=jx, Y=jy, Z=g.get("Vy")), MOVEMENT, movement(g, who))
    # flying on: the velocity the movement component moves by this frame (its fluid friction made up for)
    c = cruising
    friction = mul(c, .5, c.get("FluidFriction", "/Script/Engine.PhysicsVolume", c.pure("MovementComponent:GetPhysicsVolume", movement(c, inputs.pawn(c)))))
    keep = c.op("FMax", A=.01, B=sub(c, 1.0, c.op("FMin", A=1, B=mul(c, friction, dt))))
    cx, cy, _ = split(c, c.get("Jv"))
    c.set("Velocity", c.op("Divide_VectorFloat", A=c.op("MakeVector", X=cx, Y=cy, Z=c.get("Vy")), B=keep), MOVEMENT, movement(c, inputs.pawn(c)))
    c.set("LastDt", dt)

    # UpdateFlames(DeltaSeconds): the flames under the nozzles follow the thrust (update: k, the flicker, the opacity)
    g, p = pp.function(bp, "UpdateFlames", [("DeltaSeconds", pp.REAL)])
    dt = p["DeltaSeconds"]
    on = both(g, g.op("EqualEqual_IntInt", A=g.get("State"), B=STATE_WORN), g.get("Thrusting"))
    rate = g.op("FMin", A=1, B=mul(g, dt, g.op("SelectFloat", A=14.0, B=8.0, bPickA=on)))
    g.set("K", add(g, g.get("K"), mul(g, sub(g, g.op("SelectFloat", A=1.0, B=0.0, bPickA=on), g.get("K")), rate)))
    shown = num(g, g.get("K"), "Greater", .03)
    g.run("Actor:SetActorHiddenInGame", g.get("Flames"), bNewHidden=no(g, shown))
    g.branch(shown)
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    feet = pp.out(g.node_of(pp.class_path(STEP) + ":FeetLocation", step_of(g, who)), "Location")
    yaw = add(g, g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.pure("Controller:GetControlRotation", inputs.controller(g))), 90.0)
    facing = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw)
    at = g.op("Add_VectorVector", A=feet, B=g.op("GreaterGreater_VectorRotator", A=g.get("FlameBack"), B=facing))
    g.set("FlameScale", mul(g, g.get("K"), add(g, .75, mul(g, g.op("RandomFloat"), .5))))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Flames"), NewLocation=at, NewRotation=facing, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", g.get("Flames"), NewScale3D=g.op("MakeVector", X=1.0, Y=1.0, Z=g.op("FMax", A=.01, B=g.get("FlameScale"))))
    mesh = g.pure("Actor:GetComponentByClass", target=g.get("Flames"), ComponentClass="/Script/Engine.StaticMeshComponent")
    typed = g.cast(mesh, ["CastToPrimitiveComponent"], u.PrimitiveComponent.static_class())
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", typed, DataIndex=0, Value=mul(g, .9, g.op("FMin", A=1, B=mul(g, g.get("K"), 1.5))))

    # SoundRoar(): sfx.jetRoar on your own back (update: from the first thrusting frame, set(k), stop under 0.02 without thrust)
    g, _ = pp.function(bp, "SoundRoar")
    on = both(g, g.op("EqualEqual_IntInt", A=g.get("State"), B=STATE_WORN), g.get("Thrusting"))
    quiet = g.fork(g.branch(both(g, on, no(g, g.get("Roaring")))), 300)
    g.set("Roaring", True)
    g.set("RoarStarts", g.op("Add_IntInt", A=g.get("RoarStarts"), B=1))
    merge(g, quiet)
    g.branch(g.get("Roaring"))
    g.set("RoarK", g.get("K"))
    # (the spawn gives no voice without an audio device: tried again next frame)
    heard = g.fork(g.branch(no(g, inputs.valid(g, g.get("Roar")))), 600)
    g.set("Roar", g.pure("GameplayStatics:SpawnSound2D", Sound=g.get("RoarSound"), VolumeMultiplier=0.01, bAutoDestroy=True))
    merge(g, heard)
    silent = g.fork(g.branch(inputs.valid(g, g.get("Roar"))), 900)
    g.run("AudioComponent:SetVolumeMultiplier", target=g.get("Roar"), NewVolumeMultiplier=g.op("FMax", A=0.01, B=g.get("K")))
    merge(g, silent)
    g.branch(both(g, num(g, g.get("K"), "Less", jetpack_audio.ROAR_OFF_K), no(g, on)))
    g.set("Roaring", False)
    g.set("RoarK", 0.0)
    gone = g.fork(g.branch(inputs.valid(g, g.get("Roar"))), 1200)
    g.run("AudioComponent:FadeOut", target=g.get("Roar"), FadeOutDuration=jetpack_audio.ROAR_FADE, FadeVolumeLevel=0.0, FadeCurve="Linear")
    g.step(g.g.add_set_member_variable_node("Roar"))  # cleared: the faded voice destroys itself
    merge(g, gone)

    jetpack_peers.build(bp, ME, PROJECT.parents[1], STATE_WORN)  # #3232: the other players'

    jetpack_smoke.build(bp, ME, STATE_WORN, STATE_GROUND, lambda g: both(g, g.op("EqualEqual_IntInt", A=g.get("State"), B=STATE_WORN), g.get("Thrusting")))

    # Cheat() -> Answer: the chat's `jetpack` (src/main.js cheats.jetpack; shared_commands.py runs it)
    g, _ = pp.function(bp, "Cheat", [], [("Answer", pp.STRING)])
    who = inputs.pawn(g)
    none = g.branch(inputs.valid(g, who))
    g.fork(none, 300).ret(Answer=CHEAT["out"])
    on = g.branch(g.op("NotEqual_IntInt", A=g.get("State"), B=STATE_WORN))
    g.fork(on, 600).ret(Answer=CHEAT["worn"])
    info = g.node_of(pp.class_path(STEP) + ":FeetInfo", step_of(g, who))
    outdoor = local_value(g, "WasOutdoor", pp.BOOL, pp.out(info, "Outdoor"))
    inside = g.branch(no(g, g.op("EqualEqual_NameName", A=pp.out(info, "Where"), B="indoor")))
    g.fork(inside, 900).ret(Answer=CHEAT["out"])
    g.run(ME + "PutOn")
    g.ret(Answer=g.op("SelectString", A=CHEAT["on"], B=CHEAT["roofed"], bPickA=outdoor))

    # the event graph: the order (after the controller's keys, before the movement component), the button, E, the flight
    g = pp.events(bp)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    dt = pp.out(tick, "DeltaSeconds")
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    g.branch(no(g, g.get("Ordered")))
    g.branch(inputs.valid(g, inputs.controller(g)))
    g.branch(inputs.valid(g, inputs.pawn(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.run("ActorComponent:AddTickPrerequisiteActor", movement(g, inputs.pawn(g)), PrerequisiteActor=g.get("Me"))
    g.set("Ordered", True)
    p2 = play
    p2.run(ME + "LoadJetpack")
    p2.run(ME + "Poll")
    # (#3476: dead, it neither lifts nor burns until we wake)
    alive = p2.op("Less_DoubleDouble", A=p2.get("BlackoutT", pp.class_path(PLAYER), player_of(p2, inputs.pawn(p2))), B=0.0)
    idle = p2.fork(p2.branch(p2.op("BooleanAND", A=p2.op("EqualEqual_IntInt", A=p2.get("State"), B=STATE_WORN), B=alive)), 1200)
    idle.set("K", 0.0)
    p2.run(ME + "TakeOffKey")
    p2.run(ME + "Fly", DeltaSeconds=dt)
    p2.run(pp.class_path(WIDGET) + ":SetHeat", p2.get("Board"), Heat=p2.get("Heat"), Hot=num(p2, p2.get("Heat"), "Greater", J["heat"]["warn"]), Cut=p2.get("Cut"))
    p2.run(pp.class_path(WIDGET) + ":SetGlow", p2.get("Board"), K=p2.op("SelectFloat", A=0.0, B=p2.get("K"), bPickA=p2.get("SelfSeen")))
    merge(p2, idle)
    p2.run(ME + "UpdateFlames", DeltaSeconds=dt)
    p2.run(ME + "WearSelf")  # #3475
    p2.run(ME + "Smoke", Delta=dt)
    p2.run(ME + "SaveJetpack")
    p2.run(ME + "SendState")
    p2.run(ME + "DrawPeers", Delta=dt)
    p2.run(ME + "SoundRoar")


def build_blueprint(C, stamp):
    if current(PATH, stamp):
        return ASSETS.load_asset(PATH).generated_class()
    if ASSETS.does_asset_exist(PATH):  # (the level's controller references it: emptied, not deleted)
        bp = ASSETS.load_asset(PATH)
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        editor.remove_nodes(list(editor.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    actor_ref = pp.BP.get_object_reference_type(u.Actor.static_class())
    board = pp.BP.get_object_reference_type(u.load_class(None, pp.class_path(WIDGET)))
    pp.variables(bp, {**{k: pp.REAL for k in CONSTANTS}, **STATE, "Pack": actor_ref, "Flames": actor_ref, "Me": actor_ref,
                      "Button": pp.BP.get_object_reference_type(u.load_class(None, DOOR_CLASS)), "Board": board,
                      **{name: pp.BP.get_object_reference_type(u.SoundBase) for name in SOUNDS},
                      "Roar": pp.BP.get_object_reference_type(u.AudioComponent), **jetpack_peers.VARIABLES, **jetpack_smoke.VARIABLES})
    for name in ("Pack", "Flames", "Me", "Button", *CONSTANTS, *STATE, *SOUNDS, *jetpack_peers.VARIABLES, *jetpack_smoke.VARIABLES):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    jetpack_smoke.component(bp, ASSETS.load_asset(jetpack_smoke.MATERIAL))
    pp.BP.compile_blueprint(bp)
    build_functions(bp, C)
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


# the level -----------------------------------------------------------------------------------------------------------------

def sign_ink(S):
    """SIGN_FRAME and SIGN_GULL as triangles in the plate's frame (cm): X out of the plate, canvas x -> -Y, canvas y -> -Z
    (the words' layout in place()), 0.3 cm in front of the plate's 0.2 cm face."""
    k, x0 = S["w"] / 512, 0.3
    n = [1.0, 0.0, 0.0]

    def p(x, y):
        return [x0, -(x - 256) * k, -(y - 128) * k]

    tris = []

    def quad(a, b, c, d):
        tris.extend([[a, b, c, n, n, n], [a, c, d, n, n, n]])

    def box(x1, y1, x2, y2):
        quad(p(x1, y1), p(x2, y1), p(x2, y2), p(x1, y2))

    for x1, y1, x2, y2 in ((0, 0, 512, 10), (0, 246, 512, 256), (0, 10, 10, 246), (502, 10, 512, 246)):  # lineWidth 10 on 5..507
        box(x1, y1, x2, y2)
    half = 9 / 2
    points = []
    for (ax, ay), (cx, cy), (bx, by) in (((30, 150), (62, 104), (92, 146)), ((92, 146), (122, 104), (154, 150))):
        for i in range(0 if not points else 1, 17):
            t = i / 16
            points.append(((1 - t) ** 2 * ax + 2 * (1 - t) * t * cx + t * t * bx, (1 - t) ** 2 * ay + 2 * (1 - t) * t * cy + t * t * by))
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        ox, oy = -dy / length * half, dx / length * half
        quad(p(ax + ox, ay + oy), p(bx + ox, by + oy), p(bx - ox, by - oy), p(ax - ox, ay - oy))
    for cx, cy in points:  # round joins and caps (lineCap 'round')
        ring = [p(cx + half * math.cos(a * math.pi / 6), cy + half * math.sin(a * math.pi / 6)) for a in range(13)]
        for a, b in zip(ring, ring[1:]):
            tris.append([p(cx, cy), a, b, n, n, n])
    return tris


def defaults(C):
    J = C["jetpack"]
    H, T = J["heat"], J["thin"]
    return {"Thrust": J["thrust"], "Down": J["down"], "Climb": J["climb"], "Sink": J["sink"], "Speed": J["speed"], "Accel": J["accel"],
            "Ceiling": J["ceiling"], "Drop": J["drop"], "Gravity": J["gravity"], "Headroom": J["headroom"],
            "HeatUp": H["up"], "HeatCool": H["cool"], "HeatGround": H["ground"], "HeatWarn": H["warn"], "HeatResume": H["resume"],
            "ThinFrom": T["from"], "ThinFull": T["full"], "ThinClimb": T["climb"], "ThinSpeed": T["speed"], "ThinGravity": T["gravity"],
            "HomeLoc": u.Vector(*C["home"]["at"]), "HomeYaw": float(C["home"]["yaw"]), "FlameBack": u.Vector(*C["flamesOnBack"]),
            "Clearance": 2.15, "Pending": -1.0, "SavedJumps": 1, "SavedBrake": 2.0, "LastDt": 1 / 60,
            "TextIndoors": C["texts"]["indoors"], "TextRoofed": C["texts"]["roofed"], "TextHot": C["texts"]["hot"]}


def place(actors, cls, C, pack_mesh, flame_mesh, colour, digest, ink_mesh):
    still = u.Rotator(0, 0, 0)

    def marked(a, label, role):
        if not a:
            raise RuntimeError("Could not place " + label)
        a.set_actor_label(label)
        a.tags = [*a.tags, u.Name(TAG), u.Name(role)]
        return a

    def mesh_actor(mesh, at, rotation, label, role, scale=None):
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*at), rotation)
        c = a.static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_static_mesh(mesh)
        c.set_collision_profile_name("NoCollision")  # (the flames once pushed the flyer out of them every frame)
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if scale:
            a.set_actor_scale3d(u.Vector(*scale))
        return marked(a, label, role)

    cube = ASSETS.load_asset("/Engine/BasicShapes/Cube.Cube")
    dark = colour(C["hook"]["colour"])
    for i, bar in enumerate(C["hook"]["bars"]):
        a = mesh_actor(cube, bar["centre"], still, f"Jetpack krok {i + 1}", "jetpack:hook", [h / 50 for h in bar["half"]])
        a.static_mesh_component.set_material(0, dark)
    S = C["hook"]["sign"]
    facing = u.Rotator(0, 0, 180 if S["face"] < 0 else 0)  # (the plate faces the way the wall faces: -X for face -1)
    plate = mesh_actor(cube, S["centre"], facing, "Jetpack skylt", "jetpack:sign", [0.004, S["w"] / 100, S["h"] / 100])
    plate.static_mesh_component.set_material(0, colour(S["colour"]))
    # the words (drawn at 300 of 512 px across, rows 62 / 112 / 168 / 206 of 256 px, 44 / 36 / 30 / 30 px)
    for line, (row, px) in zip(S["lines"], ((62, 44), (112, 36), (168, 30), (206, 30))):
        across = (300 - 256) / 512 * S["w"] * -S["face"]
        up = (128 - row) / 256 * S["h"]
        at = u.Vector(S["centre"][0] + S["face"] * 0.6, S["centre"][1] + across, S["centre"][2] + up)
        text = actors.spawn_actor_from_class(u.TextRenderActor, at, facing)
        comp = sign_font.use(text.text_render)  # (#3310: "Låna", "fiskmåsar": the engine font cuts å's ring)
        comp.set_text(line)
        comp.set_editor_property("horizontal_alignment", u.HorizTextAligment.EHTA_CENTER)
        comp.set_editor_property("vertical_alignment", u.VerticalTextAligment.EVRTA_TEXT_CENTER)
        comp.set_world_size(px / 256 * S["h"] * .95)
        comp.set_text_render_color(u.Color(r=17, g=17, b=17, a=255))
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        marked(text, f"Jetpack skylt: {line}", "jetpack:sign")
    mesh_actor(ink_mesh, S["centre"], facing, "Jetpack skylt: kant och fiskmås", "jetpack:sign")
    home = C["home"]
    pack = mesh_actor(pack_mesh, home["at"], u.Rotator(0, 0, home["yaw"]), "Jetpack", "jetpack:pack")
    pack.static_mesh_component.set_cast_shadow(True)
    button = u.load_class(None, DOOR_CLASS)
    pick = C["pick"]
    centre = pack.get_actor_transform().transform_location(u.Vector(*pick["centre"]))
    use = interactable(actors, button, "jetpack", KIND_BUTTON, (centre.x, centre.y, centre.z), pack.get_actor_rotation(), TargetOpen=False, Seconds=.1)
    marked(use, C["texts"]["on"], "jetpack:use")
    box = visibility_pick(actors, use, f"{C['texts']['on']} | E", "jetpack:pick", (centre.x, centre.y, centre.z), pick["half"], pack.get_actor_rotation())
    marked(box, f"{C['texts']['on']} | E", "jetpack:pick")
    attach(use, pack)
    # #3278: even a button runs MoveComponentTo on E. Keep both stops in the attached frame.
    rel = use.root_component
    here, turn = rel.get_editor_property("relative_location"), rel.get_editor_property("relative_rotation")
    use.set_editor_properties({"OpenLocation": here, "ClosedLocation": here, "OpenRotation": turn, "ClosedRotation": turn})
    flames = mesh_actor(flame_mesh, (home["at"][0], home["at"][1], FAR.z), still, "Jetpack lågor", "jetpack:flames")
    flames.static_mesh_component.set_cast_shadow(False)
    flames.set_actor_hidden_in_game(True)
    controller = marked(actors.spawn_actor_from_class(cls, u.Vector(*home["at"]), still), "Jetpack (styrning)", "jetpack:controller")
    controller.tags = [*controller.tags, u.Name(digest)]
    sounds = {effect + "Sound": sound for effect, sound in jetpack_audio.build(PROJECT).items()}  # #3232
    others = jetpack_peers.place(mesh_actor, pack_mesh, flame_mesh, FAR, C["look"]["flameOpacity"])
    for name, value in {**defaults(C), **sounds, **others, "SavedState": 0, "Pack": pack, "Flames": flames, "Button": use, "Me": controller}.items():
        controller.set_editor_property(name, value)
    return controller


def build(check=False):
    C = contract()
    source = b"".join(Path(f).read_bytes().replace(b"\r\n", b"\n") for f in (__file__, jetpack_peers.__file__, jetpack_smoke.__file__))
    stamp = hashlib.sha256(source + json.dumps(C, sort_keys=True).encode() + jetpack_audio.SPEC.encode()).hexdigest()
    look = hashlib.sha256(json.dumps([C["pack"], C["flames"], C["look"], C["flameHot"], C["flameTip"], C["hook"]], sort_keys=True).encode()
                          + b"look-1").hexdigest()
    if check:
        for path in (PATH, PACK_MESH, FLAME_MESH, WIDGET):
            if not ASSETS.does_asset_exist(path):
                raise RuntimeError("Missing " + path + ": run build_jetpack.py")
        if not current(PATH, stamp):
            raise RuntimeError("BP_LundenJetpack is stale: run build_jetpack.py")
    master = pack_material(C, look)
    colours = {}

    def colour(hex_):
        if hex_ not in colours:
            colours[hex_] = colour_instance(master, hex_, look)
        return colours[hex_]
    pack_mesh = build_mesh(PACK_MESH, [(k.lstrip("#"), colour(k), tris) for k, tris in C["pack"].items()], look)
    flame_mesh = build_mesh(FLAME_MESH, [("flame", flame_material(C, look), [t[:6] for t in C["flames"]])], look)
    ink_mesh = build_mesh(SIGN_INK, [("ink", colour(C["hook"]["sign"]["ink"]), sign_ink(C["hook"]["sign"]))], look)
    if not check:
        jetpack_smoke.check_web(PROJECT.parents[1])
        jetpack_smoke.materials(fresh_material, save, stamp, current)
        heat_widget(C, stamp)
    cls = build_blueprint(C, stamp) if not check else ASSETS.load_asset(PATH).generated_class()
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the world interaction level before adding the jetpack")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    present = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    owners = [a for a in present if a.actor_has_tag("jetpack:controller")]
    exact = len(owners) == 1 and owners[0].actor_has_tag(stamp) and owners[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("The world interaction level must hold the current jetpack: run build_jetpack.py")
        for actor in present:
            for child in actor.get_attached_actors(recursively_include_attached_actors=True) if actor.actor_has_tag("jetpack:pack") else []:
                actors.destroy_actor(child)
        for actor in [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old jetpack")
        place(actors, cls, C, pack_mesh, flame_mesh, colour, stamp, ink_mesh)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the jetpack")
    u.log(f"LUNDEN_JETPACK_OK triangles={sum(len(v) for v in C['pack'].values())} stamp={stamp[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
