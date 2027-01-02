"""#2709: New Year on the L1007 TVs, the champagne flutes on the coffee table and the midnight fireworks (src/newyear.js,
src/fireworks.js, #1199/#1200/#1222), from tools/unreal-engine/newyear-contract.json (newyear-contract.mjs).

BP_LundenNewYear (tag new-year:l1007, on the L1007 interaction map with the TVs) reads the civil date and hour every frame
from the ordinary Sky clock, which carries #2349's shared world time, and follows NewYear.update:
  * the phase (newYearPhase): 'count' in the last NEW_YEAR.count seconds of 31 December (10 ... 1), 'cheer' for
    NEW_YEAR.cheer seconds from 00:00 on 1 January, else none;
  * the phase begins: every home TV (BP_LundenLoungeTV) that is off is switched on through its own Toggle, and its power
    and programme before are kept (the web keeps the ones it switched on); every open TV shows the overlay: the
    background gradient on the screen (M_LundenNewYearScreen), "Nyårsafton <year>" and the number, or "Gott nytt år!"
    and the year (two TextRenders per set on the screen, sizes and places from drawNewYear), and its Ambilight takes the
    overlay's colour;
  * the phase ends: the overlay goes, the sets it switched on go off through Toggle and get their programme back, the
    others show their programme again;
  * the phase becomes 'cheer' (also when the countdown was never seen: a late start, a jump or a pause over midnight,
    as the web): the fireworks start (fireworks.js start) for FIREWORKS.seconds;
  * glassesOut: from the countdown to NEW_YEAR.glassesUntil o'clock on 1 January the four flutes stand full on the
    coffee table (NEW_YEAR.glasses), else they are hidden.
The fireworks: FIREWORKS.shells shell meshes (SM_LundenFireworkShell: a rocket and FIREWORKS.sparks sparks, each a
camera-facing quad) whose material (M_LundenFireworkSpark, additive) moves the rocket up and the sparks out, down and
out of sight from the launch the Blueprint writes into the shell's custom primitive data (fireworks.js launch / update);
a launch every FIREWORKS.interval s (finale: finaleInterval) into a free shell. Each burst moves one unshadowed point
light there and lifts it by the web's flash (#2952: a real light where the web lifts its hemisphere light).
#3048 (new_year_flutes.py, fireworks_audio.py): the flutes are real glasses (E takes and puts down, the left button drinks,
the right button toasts with the web's lines and the clink), the fireworks' launch, bang and crackle are heard from the
web's near stand-in position after the sound's delay, and the TVs switch on for New Year only while the mains are on
and furniture is visible (#3409). The generated furniture listener joins the interaction level here, after the balloon.
Not ported: the room's toast (others hear it and toast back), a second real client joining late (#2349).
    run-python.ps1 tools/unreal-engine/python/build_new_year.py [--check]     (after build_balloon.py)
Logs LUNDEN_NEW_YEAR_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse  # noqa: E402  #3161
import patio_glass_runtime as patio
import player_parts as pp
import sign_font
import river_material
import build_stats  # noqa: E402  #3048: the champagne sip's stats count
import drinks_motion  # noqa: E402  #3048: the baked gulp
import fireworks_audio  # noqa: E402  #3048
import furniture_media_listener as media
import furniture_interrupt
import furniture_media
import new_year_flutes as nyf  # noqa: E402  #3048
import shared_toast  # noqa: E402  #3238
import say_hud  # noqa: E402  #3048: the toast's line on the badge
import tv_audio  # noqa: E402  #3048: sfx.click on take / put
from build_network_peers import local_value
from river_fish import custom, expr, primitive, mask, linear

FOLDER = "/Game/Lunden/Generated/NewYear"
PATH = FOLDER + "/BP_LundenNewYear"
SCREEN = FOLDER + "/M_LundenNewYearScreen"
TEXT = FOLDER + "/M_LundenNewYearText"
SPARK = FOLDER + "/M_LundenFireworkSpark"
GLASS = FOLDER + "/M_LundenFluteGlass"
WINE = FOLDER + "/M_LundenFluteChampagne"
SHELL = FOLDER + "/SM_LundenFireworkShell"
FLUTE = FOLDER + "/SM_LundenFlute"
FILL = FOLDER + "/SM_LundenFluteChampagne"     # (#3048: + "_<level>" for the levels after each sip)
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
CLAIM_TAG = "lunden:use-claim"                  # picnic_hand.py: a marker with this tag and collision on ends the hand's press
TEMPLATE = "/Engine/BasicShapes/Plane"
TV = "/Game/Lunden/Generated/LoungeTV/BP_LundenLoungeTV"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/newyear-contract.json"
TV_CONTRACT = PROJECT.parents[1] / "tools/unreal-engine/tv-contract.json"
TAG = "new-year:l1007"
PART = "new-year:part"
STAMP = "Lunden.NewYear"
ME = pp.class_path(PATH) + ":"
TVC = pp.class_path(TV)
TVF = TVC + ":"
UMG_TEXT = "TextRenderComponent:"
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
NANITE = u.MaterialUsage.MATUSAGE_NANITE
TEXT_OUT = 0.6       # cm the overlay's words stand in front of the screen (as the caption, *guess*)
# three.js Points with size attenuation draw `size` world units at tan(fov / 2) of the depth: FIREWORKS' sizes 2.0 (rockets)
# and 2.4 (sparks) at PLAYER.fov 72 degrees
POINT = math.tan(math.radians(72 / 2)) * 100
FLASH_CD = 1500.0    # cd at the full flash (*guess*: about 0.5 lx on the ground from a burst 55 m off)
FLASH_RADIUS = 9000.0
BOUNDS = u.Vector(9000, 9000, 9000)  # cm: the shell meshes are moved in the shader (the courtyard area and the heights)
FUNCTIONS = ("ReadClock", "Engage", "Release", "ShowTv", "Overlay", "Launch", "StartShow", "LaunchShells", "CountBursts", "UpdateShow", "Flutes",
             "TickNewYear", "ClearFurniture", "Say", "CountStat") + nyf.FUNCTIONS

SHELL_CODE = r"""
float t = Now - Start;
float3 top = float3(Tx, Ty, Tz);
float k = floor(Uv.x / 4.0);
float2 corner = float2(Uv.x - 4.0 * k, Uv.y) * 2.0 - 1.0;
float3 p = top; float3 c = 0; float a = 0; float size = Spark;
if (k >= Sparks - 0.5) {
  size = Rocket;
  if (t >= 0 && t < Pop) {
    float q = 1.0 - pow(1.0 - t / Pop, 2.0);
    p = lerp(float3(Ox, Oy, Oz), top, q);
    float b = 0.5 + 0.5 * sin(t * 40.0);
    c = float3(1.0, 0.8, 0.5) * b; a = 1;
  }
} else {
  float e = t - Pop;
  float3 h = frac(sin(float3(k * 12.9898 + Seed * 78.233, k * 39.3468 + Seed * 11.135, k * 73.156 + Seed * 52.235)) * 43758.5453);
  float3 d = h * 2.0 - 1.0; float l = length(d);
  d = (l > 0.1 && l <= 1.0) ? d / l : float3(0, 0, 1);
  d *= 0.75 + 0.25 * frac(sin(k * 91.7 + Seed * 3.1) * 43758.5453);
  float r = Radius * (1.0 - exp(-max(e, 0.0) * Spread));
  p = top + d * r - float3(0, 0, Fall * e * e);
  if (e >= 0 && e <= Life) {
    float j = k + Seed * 97.0;
    float f = pow(1.0 - e / Life, 1.3) * (Crackle > 0.5 ? (sin(e * 40.0 + j * 7.0) > 0.2 ? 1.0 : 0.15) : 0.75 + 0.25 * sin(e * 16.0 + j));
    c = float3(Cr, Cg, Cb) * f; a = 1;
  }
}
"""
WPO_CODE = SHELL_CODE + r"""
float3 side = (corner.x * ResolvedView.ViewRight + corner.y * ResolvedView.ViewUp) * size * 0.5 * a;
return p + side - Vertex;
"""
GLOW_CODE = SHELL_CODE + r"""
float dist = length(corner);
float g = dist < 0.3 ? lerp(1.0, 0.55, dist / 0.3) : lerp(0.55, 0.0, saturate((dist - 0.3) / 0.7));
return c * g * Gain;
"""
SCREEN_CODE = r"""
float2 p = float2((UV.x - 0.5) * Aspect, UV.y - 0.5);
float r = length(p);
float a = Inner, b = 0.7 * Aspect;
float s = saturate((r - a) / (b - a));
return lerp(InnerColour, OuterColour, s) * Gain;
"""


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def source(path):
    return Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")


def signature():
    digest = hashlib.sha256(source(__file__).encode())
    for path in (CONTRACT_FILE, TV_CONTRACT, pp.__file__, nyf.__file__, media.__file__, furniture_interrupt.__file__,
                 furniture_media.__file__, shared_toast.__file__, fireworks_audio.__file__):
        digest.update(source(path).encode())
    digest.update(str(river_material.display_gain()).encode())
    return digest.hexdigest()


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


# #3161: asset_reuse.fresh_material empties existing materials in place and resets settings to defaults
fresh_material = asset_reuse.fresh_material


def connect(source_node, prop):
    if not MEL.connect_material_property(source_node, "", prop):
        raise RuntimeError(f"Cannot wire {prop}")


# materials -----------------------------------------------------------------------------------------------------------------

def screen_material(C, stamp):
    """drawNewYear's background: a radial gradient from the middle (inner 0.1 h) to 0.7 w, unlit on the TV's screen."""
    m = fresh_material(SCREEN)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    bg = C["overlay"]["background"]
    inner, outer = linear(bg["inner"]), linear(bg["outer"])
    node = custom(m, "Lunden New Year screen (newyear.js drawNewYear)", SCREEN_CODE, {
        "UV": (expr(m, u.MaterialExpressionTextureCoordinate, -900, 0), ""),
        "Aspect": (expr(m, u.MaterialExpressionScalarParameter, -900, 100, parameter_name="Aspect", default_value=16 / 9), ""),
        "Inner": (expr(m, u.MaterialExpressionConstant, -900, 200, r=float(bg["innerRadius"])), ""),
        "InnerColour": (expr(m, u.MaterialExpressionConstant3Vector, -900, 300, constant=u.LinearColor(inner.r, inner.g, inner.b, 1)), ""),
        "OuterColour": (expr(m, u.MaterialExpressionConstant3Vector, -900, 400, constant=u.LinearColor(outer.r, outer.g, outer.b, 1)), ""),
        # #3049: the web's screens are untonemapped, so the picture shines as drawn at the game's locked exposure
        "Gain": (expr(m, u.MaterialExpressionConstant, -900, 500, r=river_material.display_gain()), ""),
    }, -500, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    connect(node, u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.set_base_material_usage(m, NANITE, True)
    MEL.recompile_material(m)
    save(m, stamp)
    return m


def text_material(stamp):
    """The overlay's words glow like the canvas they are drawn on: a copy of the engine's own TextRender material (its
    distance-field font edge) made unlit, its colour as the emission (the stock material is lit and goes dark in a dark room)."""
    m = asset_reuse.unlit_text_material(TEXT)  # #3161: kept in place, not deleted (Level_l1007_interaction uses it)
    # #3049: the locked exposure's gain, as build_billiards.board_ink; a material kept from before already has the node
    emissive, tag = u.MaterialProperty.MP_EMISSIVE_COLOR, "Lunden.TextGain"
    boost = MEL.get_material_property_input_node(m, emissive)
    if not ASSETS.get_metadata_tag(m, tag):
        colour, boost = boost, MEL.create_material_expression(m, u.MaterialExpressionMultiply, -240, -340)
        if not (MEL.connect_material_expressions(colour, "", boost, "A") and MEL.connect_material_property(boost, "", emissive)):
            raise RuntimeError("Cannot wire the New Year text's gain")
    boost.set_editor_property("const_b", river_material.display_gain())
    MEL.recompile_material(m)
    ASSETS.set_metadata_tag(m, tag, str(river_material.display_gain()))
    save(m, stamp)
    return m


def spark_material(C, stamp):
    F = C["fireworks"]
    m = fresh_material(SPARK)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    names = ("Start", "Ox", "Oy", "Oz", "Tx", "Ty", "Tz", "Pop", "Radius", "Cr", "Cg", "Cb", "Crackle", "Seed")

    def inputs(x):
        pins = {"Now": (expr(m, u.MaterialExpressionScalarParameter, x, -200, parameter_name="Now"), ""),
                "Uv": (expr(m, u.MaterialExpressionTextureCoordinate, x, -100, coordinate_index=0), "")}
        for i, name in enumerate(names):
            pins[name] = (primitive(m, name, i, x, i * 90), "")
        for i, (name, value) in enumerate((("Sparks", F["sparks"]), ("Life", F["life"]), ("Spread", F["spreadRate"]),
                                           ("Fall", F["fallCmPerS2"]), ("Spark", 2.4 * POINT), ("Rocket", 2.0 * POINT))):
            pins[name] = (expr(m, u.MaterialExpressionConstant, x, 1400 + i * 90, r=float(value)), "")
        return pins
    wpo_in = inputs(-1500)
    wpo_in["Vertex"] = (expr(m, u.MaterialExpressionWorldPosition, -1500, 2000,
                              world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), "")
    wpo = custom(m, "Lunden firework shell (fireworks.js update)", WPO_CODE, wpo_in, -800, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    glow_in = inputs(-2400)
    glow_in["Gain"] = (expr(m, u.MaterialExpressionConstant, -2400, 2000, r=river_material.display_gain()), "")
    glow = custom(m, "Lunden firework glow (fireworks.js glowTexture, additive)", GLOW_CODE, glow_in, -800, 800,
                  u.CustomMaterialOutputType.CMOT_FLOAT3)
    connect(wpo, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    connect(glow, u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    save(m, stamp)
    return m


# #3237: the flute's glass shows its rim and silhouette as real glass does: its opacity rises towards EDGE_OPACITY where
# the surface turns away from the eye (a Fresnel-like weight (1 - |N.V|)^EDGE_EXPONENT, as build_materials.py's crystal
# edge, #3146); *guess*, chosen by eye against the web's flute at midnight
EDGE_OPACITY, EDGE_EXPONENT = 0.8, 3.0
GLASS_METALLIC = 0.1  # src/newyear.js fluteShapes: the glass material's metalness


def glass_material(path, spec, stamp, two_sided, edge=False):
    """#3237: lit per pixel (Surface ForwardShading: the lamps' and the TV's highlights and the reflection captures; the
    translucency volume's surface lighting left the glass and the champagne nearly black in the dark living room)."""
    m = fresh_material(path)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("two_sided", two_sided)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    c = linear(spec["colour"])
    connect(expr(m, u.MaterialExpressionConstant3Vector, -400, 0, constant=u.LinearColor(c.r, c.g, c.b, 1)), u.MaterialProperty.MP_BASE_COLOR)
    if edge:
        weight = ("pow(1.0 - saturate(abs(dot(normalize(Parameters.WorldNormal), normalize(Parameters.CameraVector)))), "
                  f"{EDGE_EXPONENT:g})")
        connect(custom(m, "Glass edge opacity", f"return lerp({float(spec['opacity']):g}, {EDGE_OPACITY:g}, {weight});", {}, -400, 200,
                       u.CustomMaterialOutputType.CMOT_FLOAT1), u.MaterialProperty.MP_OPACITY)
        connect(expr(m, u.MaterialExpressionConstant, -400, 400, r=GLASS_METALLIC), u.MaterialProperty.MP_METALLIC)
    else:
        connect(expr(m, u.MaterialExpressionConstant, -400, 200, r=float(spec["opacity"])), u.MaterialProperty.MP_OPACITY)
    connect(expr(m, u.MaterialExpressionConstant, -400, 300, r=float(spec["roughness"])), u.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    save(m, stamp)
    return m


# meshes --------------------------------------------------------------------------------------------------------------------

FRESH = "--fresh-meshes" in sys.argv


def mesh_current(path, key):
    """A mesh built from the same inputs is kept: rebuilding one in place crashed the editor's mesh build here."""
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), STAMP + ".Mesh") == key


def new_mesh(path):
    if FRESH and ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)
    sm = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else ASSETS.duplicate_asset(TEMPLATE, path)
    if not sm:
        raise RuntimeError("Could not create " + path)
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
    return sm, desc, group


def corner(desc, position, normal, uv):
    vertex = desc.create_vertex()
    desc.set_vertex_position(vertex, position)
    made = desc.create_vertex_instance(vertex)
    if hasattr(desc, "set_vertex_instance_normal"):
        desc.set_vertex_instance_normal(made, normal)
    desc.set_vertex_instance_uv(made, u.Vector2D(*uv))
    return made


def shell_mesh(C, stamp, material):
    """One rocket and FIREWORKS.sparks sparks: a quad each; UV x = 4 k + corner x (k: the spark, the last the rocket)."""
    key = hashlib.sha256(json.dumps([C["fireworks"]["sparks"], [BOUNDS.x, BOUNDS.y, BOUNDS.z]]).encode()).hexdigest()
    if mesh_current(SHELL, key):
        sm = ASSETS.load_asset(SHELL)
        sm.set_material(0, material)
        return sm
    sm, desc, group = new_mesh(SHELL)
    for k in range(C["fireworks"]["sparks"] + 1):
        quad = [corner(desc, u.Vector(cx * 2, k * 3.0, cy * 2), u.Vector(0, -1, 0), (4 * k + cx, cy)) for cx, cy in ((0, 0), (1, 0), (1, 1), (0, 1))]
        desc.create_triangle(group, [quad[0], quad[2], quad[1]])
        desc.create_triangle(group, [quad[0], quad[3], quad[2]])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_editor_property("positive_bounds_extension", BOUNDS)
    sm.set_editor_property("negative_bounds_extension", BOUNDS)
    sm.set_material(0, material)
    ASSETS.set_metadata_tag(sm, STAMP + ".Mesh", key)
    save(sm, stamp)
    return sm


def lathe(path, profile, segments, material, stamp, close_top):
    """THREE.LatheGeometry of `profile` ([radius, height] cm) round the Z axis."""
    key = hashlib.sha256(json.dumps([profile, segments]).encode()).hexdigest()
    if mesh_current(path, key):
        sm = ASSETS.load_asset(path)
        sm.set_material(0, material)
        return sm
    sm, desc, group = new_mesh(path)
    rings = []
    for i, (r, z) in enumerate(profile):
        a, b = profile[max(i - 1, 0)], profile[min(i + 1, len(profile) - 1)]
        dr, dz = b[0] - a[0], b[1] - a[1]
        ring = []
        for s in range(segments + 1):
            phi = 2 * math.pi * s / segments
            radial = u.Vector(math.cos(phi), math.sin(phi), 0)
            normal = u.Vector(radial.x * dz, radial.y * dz, -dr).normal()
            ring.append(corner(desc, u.Vector(r * radial.x, r * radial.y, z), normal, (s / segments, i / (len(profile) - 1))))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for s in range(segments):
            desc.create_triangle(group, [a[s], b[s], b[s + 1]])
            desc.create_triangle(group, [a[s], b[s + 1], a[s + 1]])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    sm.set_material(0, material)
    ASSETS.set_metadata_tag(sm, STAMP + ".Mesh", key)
    save(sm, stamp)
    return sm


# the Blueprint -------------------------------------------------------------------------------------------------------------

def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def both(g, *values):
    result = values[0]
    for v in values[1:]:
        result = g.op("BooleanAND", A=result, B=v)
    return result


def join(g, other):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    pp.link(other.exec, pp.inp(node, "execute"))


def set_item(g, array, index, value):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=value, bSizeToFit=True)


def read_clock(bp, C):
    """ReadClock() -> Ok: the Sky's civil date and hour; newYearPhase and glassesOut, as the web computes them."""
    g, _ = pp.function(bp, "ReadClock", [], [("Ok", pp.BOOL)])
    sky = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=sky)), 300).ret(Ok=False)
    sky = g.cast(sky, ("CastToActor",), u.Actor.static_class(), u.load_class(None, SKY))
    year, month, day = (g.get(name, SKY, sky) for name in ("Year", "Month", "Day"))
    hour = local_value(g, "H", pp.REAL, g.get("Hour", SKY, sky))
    N = C["newYear"]
    s = local_value(g, "S", pp.REAL, mul(g, g.op("Subtract_DoubleDouble", A=24, B=hour), 3600))
    eve = both(g, ieq(g, month, 12), ieq(g, day, 31))
    first = both(g, ieq(g, month, 1), ieq(g, day, 1))
    count = local_value(g, "Count", pp.BOOL, both(g, eve, num(g, s, "LessEqual", N["count"])))
    cheer = both(g, first, num(g, mul(g, hour, 3600), "Less", N["cheer"]))
    g.set("PhaseNow", g.op("SelectInt", A=1, B=g.op("SelectInt", A=2, B=0, bPickA=cheer), bPickA=count))
    g.set("Left", g.op("SelectInt", A=g.op("Max", A=1, B=g.op("FCeil", A=s)), B=0, bPickA=count))
    g.set("Frac", g.op("SelectFloat", A=g.op("Fraction", A=s), B=0, bPickA=count))
    g.set("ShowYear", g.op("SelectInt", A=year, B=g.op("Add_IntInt", A=year, B=1), bPickA=ieq(g, month, 1)))
    g.set("GlassesNow", g.op("BooleanOR", A=count, B=both(g, first, num(g, hour, "Less", N["glassesUntil"]))))
    g.set("CivilHour", hour)
    g.set("CivilDate", g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=year, B=10000),
                             B=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=month, B=100), B=day)))
    g.ret(Ok=True)


def engage(bp):
    """Engage(): NewYear.update's start: each TV that is off is switched on (kept as forced); power and programme kept."""
    g, _ = pp.function(bp, "Engage")
    g.set("Engaged", True)
    g.set("Engagements", g.op("Add_IntInt", A=g.get("Engagements"), B=1))
    tv, i, _ = g.loop(g.get("Tvs"))
    on = g.get("Powered", TVC, tv)
    set_item(g, "SavedPowered", i, on)
    set_item(g, "SavedChannel", i, g.get("Channel", TVC, tv))
    set_item(g, "Forced", i, g.op("Not_PreBool", A=on))
    g.branch(g.op("Not_PreBool", A=on))
    g.run(TVF + "Toggle", tv)


def release(bp):
    """Release(): the phase is over: no overlay; the sets switched on go off and get their programme back."""
    g, _ = pp.function(bp, "Release")
    tv, i, _ = g.loop(g.get("Tvs"))
    for name in ("Titles", "Digits"):
        g.run("SceneComponent:SetHiddenInGame", g.item(g.get(name), i), NewHidden=True, bPropagateToChildren=False)
    forced = both(g, g.item(g.get("Forced"), i), g.get("Powered", TVC, tv))
    kept = g.fork(g.branch(forced), g.y + 500)
    g.run(TVF + "Toggle", tv)
    g.set("Channel", g.item(g.get("SavedChannel"), i), TVC, tv)
    set_item(g, "Forced", i, False)
    join(g, kept)
    g.run(TVF + "RefreshScreen", tv)


def show_tv(bp, C):
    """ShowTv(Index): the overlay on an open set (newyear.js drawNewYear through Screen.overlay; the Ambilight's HSL)."""
    g, p = pp.function(bp, "ShowTv", [("Index", pp.INT)])
    i = p["Index"]
    tv = g.item(g.get("Tvs"), i)
    title, digit = g.item(g.get("Titles"), i), g.item(g.get("Digits"), i)
    off = g.fork(g.branch(g.get("Powered", TVC, tv)), 300)
    for text in (title, digit):
        off.run("SceneComponent:SetHiddenInGame", text, NewHidden=True, bPropagateToChildren=False)
    screen, slot = g.get("Screen", TVC, tv), g.get("ScreenSlot", TVC, tv)
    mat = g.item(g.get("Mats"), i)
    same = g.fork(g.branch(g.op("NotEqual_ObjectObject", A=g.pure("PrimitiveComponent:GetMaterial", screen, ElementIndex=slot), B=mat)), g.y + 300)
    g.run("PrimitiveComponent:SetMaterial", screen, ElementIndex=slot, Material=mat)
    join(g, same)
    bounds = g.node_of("KismetSystemLibrary:GetComponentBounds", Component=screen)
    caption = g.get("Caption", TVC, tv)
    front = g.pure("SceneComponent:GetForwardVector", caption)
    turn = g.pure("SceneComponent:K2_GetComponentRotation", caption)
    base = g.op("Add_VectorVector", A=pp.out(bounds, "Origin"), B=g.op("Multiply_VectorFloat", A=front, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=TEXT_OUT)))  # #3208: a number literal on B would be dropped (zero)
    h = g.item(g.get("Heights"), i)
    O = C["overlay"]
    count = ieq(g, g.get("Phase"), 1)
    pick = lambda a, b: g.op("SelectFloat", A=a, B=b, bPickA=count)  # noqa: E731
    pop = add(g, 1, mul(g, O["count"]["digit"]["pop"]["gain"], g.op("Divide_DoubleDouble",
              A=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("Frac"), B=O["count"]["digit"]["pop"]["from"])),
              B=1 - O["count"]["digit"]["pop"]["from"])))
    year = g.get("ShowYear")
    words = {
        "title": g.op("SelectString", A=g.pure("KismetStringLibrary:Concat_StrStr", A="Nyårsafton ",
                                                B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("Subtract_IntInt", A=year, B=1))),
                      B=O["cheer"]["title"]["text"], bPickA=count),
        "digit": g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("SelectInt", A=g.get("Left"), B=year, bPickA=count)),
    }
    for key, text in (("title", title), ("digit", digit)):
        y = pick(O["count"][key]["y"], O["cheer"][key]["y"])
        size = pick(O["count"][key]["size"], O["cheer"][key]["size"])
        if key == "digit":
            size = g.op("SelectFloat", A=mul(g, size, pop), B=size, bPickA=count)
        at = g.op("Add_VectorVector", A=base, B=g.op("MakeVector", Z=mul(g, g.op("Subtract_DoubleDouble", A=0.5, B=y), h)))
        g.run("SceneComponent:K2_SetWorldLocationAndRotation", text, NewLocation=at, NewRotation=turn, bSweep=False, bTeleport=True)
        g.run(UMG_TEXT + "SetWorldSize", text, Value=mul(g, size, h))
        g.run(UMG_TEXT + "K2_SetText", text, Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=words[key]))
        g.run("SceneComponent:SetHiddenInGame", text, NewHidden=False, bPropagateToChildren=False)
    hsl = g.op("SelectVector", A=g.op("MakeVector", X=O["count"]["glow"][0], Y=O["count"]["glow"][1], Z=O["count"]["glow"][2]),
               B=g.op("MakeVector", X=O["cheer"]["glow"][0], Y=O["cheer"]["glow"][1], Z=O["cheer"]["glow"][2]), bPickA=count)
    colour = g.pure(TVF + "Colour", tv, result="Colour", Hsl=hsl)
    g.set("Glow", colour, TVC, tv)
    light, _, _ = g.loop(g.get("Lights", TVC, tv))
    g.run("LightComponent:SetLightColor", light, NewLightColor=colour, bSRGB=True)


def overlay(bp):
    g, _ = pp.function(bp, "Overlay")
    _, i, _ = g.loop(g.get("Tvs"))
    g.run(ME + "ShowTv", Index=i)


def launch(bp, C):
    """Launch(Index): fireworks.js launch into the shell: origin, top, rise, colour, radius, crackle (custom primitive data)."""
    F = C["fireworks"]
    g, p = pp.function(bp, "Launch", [("Index", pp.INT)])
    i = p["Index"]
    shell = g.item(g.get("Shells"), i)
    rnd = lambda lo, hi: g.op("RandomFloatInRange", Min=lo, Max=hi)  # noqa: E731
    x = local_value(g, "X", pp.REAL, rnd(*F["areaUnreal"]["x"]))
    y = local_value(g, "Y", pp.REAL, rnd(*F["areaUnreal"]["y"]))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    pop = local_value(g, "Pop", pp.REAL, rnd(*F["rise"]))
    top = local_value(g, "Top", pp.VEC, g.op("MakeVector", X=add(g, x, rnd(-400, 400)), Y=add(g, y, rnd(-400, 400)), Z=rnd(*F["heightCm"])))
    colour = local_value(g, "Col", pp.VEC, g.item(g.get("Palette"), g.op("RandomIntegerInRange", Min=0, Max=len(F["palette"]) - 1)))
    oz = local_value(g, "Oz", pp.REAL, rnd(-100, 100))
    crackle = local_value(g, "Crackle", pp.BOOL, num(g, g.op("RandomFloat"), "Less", F["crackle"]))
    tx, ty, tz = (pp.out(n, c) for n in [g.node_of("KismetMathLibrary:BreakVector", InVec=top)] for c in ("X", "Y", "Z"))
    cr, cg, cb = (pp.out(n, c) for n in [g.node_of("KismetMathLibrary:BreakVector", InVec=colour)] for c in ("X", "Y", "Z"))
    values = [now, x, y, oz, tx, ty, tz, pop, rnd(*F["radiusCm"]), cr, cg, cb, g.op("SelectFloat", A=1, B=0, bPickA=crackle), rnd(0, 100)]
    for index, value in enumerate(values):
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", shell, DataIndex=index, Value=value)
    set_item(g, "Starts", i, now)
    set_item(g, "Pops", i, add(g, now, pop))
    set_item(g, "Tops", i, top)
    set_item(g, "Colours", i, colour)
    set_item(g, "Popped", i, False)
    set_item(g, "Crackles", i, crackle)
    g.run("SceneComponent:SetHiddenInGame", shell, NewHidden=False, bPropagateToChildren=False)
    g.set("Launches", g.op("Add_IntInt", A=g.get("Launches"), B=1))
    g.run(ME + "QueueSound", Kind=0, From=g.op("MakeVector", X=x, Y=y, Z=oz))  # #3048: sfx.firework(soundPos(o), 'launch')


def start_show(bp, C):
    g, _ = pp.function(bp, "StartShow")
    g.set("ShowLeft", float(C["fireworks"]["seconds"]))
    g.set("ShowTimer", 0.0)
    g.set("Shows", g.op("Add_IntInt", A=g.get("Shows"), B=1))


def update_show(bp, C):
    """UpdateShow(Dt): fireworks.js update: LaunchShells (while the show lasts) then CountBursts (the bursts' count, flash and light)."""
    F = C["fireworks"]
    g, p = pp.function(bp, "LaunchShells", [("At", pp.REAL), ("Dt", pp.REAL)])
    now = p["At"]
    g.branch(num(g, g.get("ShowLeft"), "Greater", 0))
    g.set("ShowLeft", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("ShowLeft"), B=p["Dt"])))
    g.set("ShowTimer", g.op("Subtract_DoubleDouble", A=g.get("ShowTimer"), B=p["Dt"]))
    g.branch(num(g, g.get("ShowTimer"), "LessEqual", 0))
    finale = num(g, g.get("ShowLeft"), "Less", F["finale"])
    g.set("ShowTimer", g.op("SelectFloat", A=F["finaleInterval"], B=g.op("RandomFloatInRange", Min=F["interval"][0], Max=F["interval"][1]), bPickA=finale))
    g.set("Free", -1)
    start, i, done = g.loop(g.get("Starts"))
    g.branch(both(g, ieq(g, g.get("Free"), -1), num(g, g.op("Subtract_DoubleDouble", A=now, B=start), "Greater", F["slotFree"])))
    g.set("Free", i)
    after = g.fork(done, g.y + 400)
    after.branch(after.op("GreaterEqual_IntInt", A=after.get("Free"), B=0))
    after.run(ME + "Launch", Index=after.get("Free"))

    b, p = pp.function(bp, "CountBursts", [("At", pp.REAL), ("Dt", pp.REAL)])
    now = p["At"]
    pop_at, j, popped_done = b.loop(b.get("Pops"))
    b.branch(both(b, b.op("Not_PreBool", A=b.item(b.get("Popped"), j)), num(b, now, "GreaterEqual", pop_at)))
    set_item(b, "Popped", j, True)
    b.set("Bursts", b.op("Add_IntInt", A=b.get("Bursts"), B=1))
    top = b.item(b.get("Tops"), j)
    eye = b.pure("PlayerCameraManager:GetCameraLocation", b.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    metres = b.op("Divide_DoubleDouble", A=b.op("Vector_Distance", V1=top, V2=eye), B=100)
    flash = b.op("FMin", A=1, B=add(b, mul(b, 1.2, b.op("Divide_DoubleDouble", A=60, B=add(b, 60, metres))), 0.2))
    b.set("Flash", b.op("FMax", A=b.get("Flash"), B=flash))
    light = b.get("FlashLight")
    b.run("SceneComponent:K2_SetWorldLocation", light, NewLocation=top, bSweep=False, bTeleport=True)
    c = b.node_of("KismetMathLibrary:BreakVector", InVec=b.item(b.get("Colours"), j))
    b.run("LightComponent:SetLightColor", light, NewLightColor=b.op("MakeColor", R=pp.out(c, "X"), G=pp.out(c, "Y"), B=pp.out(c, "Z"), A=1),
          bSRGB=False)
    # #3048: sfx.firework(soundPos(at), crackle ? 'crackle' : 'bang')
    b.run(ME + "QueueSound", Kind=b.op("SelectInt", A=2, B=1, bPickA=b.item(b.get("Crackles"), j)), From=top)
    f = b.fork(popped_done, b.y + 600)
    f.set("Flash", f.op("SelectFloat", A=0, B=mul(f, f.get("Flash"), f.op("Exp", A=mul(f, -F["flash"]["decay"], p["Dt"]))),
                        bPickA=num(f, f.get("Flash"), "Less", .003)))
    f.run("LightComponent:SetIntensity", f.get("FlashLight"), NewIntensity=mul(f, f.get("Flash"), FLASH_CD))
    f.run("SceneComponent:SetVisibility", f.get("FlashLight"), bNewVisibility=num(f, f.get("Flash"), "Greater", 0), bPropagateToChildren=False)

    g, p = pp.function(bp, "UpdateShow", [("Dt", pp.REAL)])
    now = local_value(g, "Now", pp.REAL, g.pure("GameplayStatics:GetTimeSeconds"))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", g.get("ShellMid"), ParameterName="Now", Value=now)
    g.run(ME + "LaunchShells", At=now, Dt=p["Dt"])
    g.run(ME + "CountBursts", At=now, Dt=p["Dt"])


def flutes(bp):
    """Flutes(): glassesOut changes; #3048: the flutes at home are full again when they come out (updateFlutes: decor)."""
    g, _ = pp.function(bp, "Flutes")
    g.branch(g.op("NotEqual_BoolBool", A=g.get("GlassesOut"), B=g.get("GlassesNow")))
    g.set("GlassesOut", g.get("GlassesNow"))
    g.branch(g.get("GlassesOut"))
    state, i, _ = g.loop(g.get("FluteState"))
    g.branch(ieq(g, state, 0))
    set_item(g, "FluteFill", i, g.get("FullFill"))
    set_item(g, "FluteUsed", i, False)


def clear_furniture(bp):
    """#3409: remove overlays immediately (also while paused), return loose flutes."""
    g, _ = pp.function(bp, "ClearFurniture")
    g.run(ME + "Release")
    g.set("Holding", -1)
    g.set("Hint", "")
    g.set("Claim", False)
    g.run("Actor:SetActorEnableCollision", g.get("Marker"), bNewActorEnableCollision=False)
    g.run(ME + "FluteHint")
    _, i, done = g.loop(g.get("FluteState"))
    g.branch(g.op("NotEqual_IntInt", A=g.item(g.get("FluteState"), i), B=0))
    set_item(g, "FluteState", i, 0)
    set_item(g, "FluteFill", i, g.get("FullFill"))
    set_item(g, "FluteUsed", i, False)
    g.fork(done, 500).run(ME + "FluteShow")


def tick(bp):
    g, p = pp.function(bp, "TickNewYear", [("Dt", pp.REAL)])
    g.branch(pp.out(g.node_of(ME + "ReadClock"), "Ok"))
    g.set("Engaged", both(g, g.get("Engaged"), g.op("Greater_IntInt", A=g.get("PhaseNow"), B=0)))
    # #3048: NewYear's `allowed`: the sets switch on only while the mains are on (retried while the phase lasts, #1239)
    g.set("PowerOk", num(g, g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable"), "Greater", .5))
    begin = g.fork(g.branch(both(g, g.op("Greater_IntInt", A=g.get("PhaseNow"), B=0), g.op("Not_PreBool", A=g.get("Engaged")),
                                 g.get("PowerOk"), g.op("Not_PreBool", A=g.get("FurnitureOff")))), g.y + 300)
    g.run(ME + "Engage")
    join(g, begin)
    end = g.fork(g.branch(both(g, ieq(g, g.get("PhaseNow"), 0), g.op("Greater_IntInt", A=g.get("Phase"), B=0))), g.y + 300)
    g.run(ME + "Release")
    join(g, end)
    cheer = g.fork(g.branch(both(g, ieq(g, g.get("PhaseNow"), 2), g.op("NotEqual_IntInt", A=g.get("Phase"), B=2))), g.y + 300)
    g.run(ME + "StartShow")
    join(g, cheer)
    g.set("Phase", g.get("PhaseNow"))
    shown = g.fork(g.branch(g.op("Greater_IntInt", A=g.get("Phase"), B=0)), g.y + 300)
    g.run(ME + "Overlay")
    join(g, shown)
    g.run(ME + "Flutes")
    g.run(ME + "UpdateShow", Dt=p["Dt"])
    nyf.tick(g, ME, p["Dt"])  # #3048: the flutes as glasses, the toast, the prompt, the fireworks' sounds


def build_blueprint(C, stamp, sounds):
    from build_pilot_doors import blueprint
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    obj = lambda cls: pp.BP.get_object_reference_type(cls)  # noqa: E731
    tv_class = u.load_class(None, TVC)
    if not tv_class:
        raise RuntimeError("Build the L1007 TVs first (build_lounge_tv.py)")
    kinds = {
        "FurnitureOff": pp.BOOL, "Tvs": pp.array(obj(tv_class)), "Titles": pp.array(obj(u.TextRenderComponent.static_class())),
        "Digits": pp.array(obj(u.TextRenderComponent.static_class())), "Heights": pp.array(pp.REAL), "Aspects": pp.array(pp.REAL),
        "Mats": pp.array(obj(u.MaterialInstanceDynamic.static_class())), "ScreenMaterial": obj(u.MaterialInterface.static_class()),
        "SavedPowered": pp.array(pp.BOOL), "SavedChannel": pp.array(pp.INT), "Forced": pp.array(pp.BOOL),
        "Shells": pp.array(obj(u.StaticMeshComponent.static_class())),
        "ShellMaterial": obj(u.MaterialInterface.static_class()), "ShellMid": obj(u.MaterialInstanceDynamic.static_class()),
        "FlashLight": obj(u.PointLightComponent.static_class()), "Palette": pp.array(pp.VEC),
        "Starts": pp.array(pp.REAL), "Pops": pp.array(pp.REAL), "Tops": pp.array(pp.VEC), "Colours": pp.array(pp.VEC), "Popped": pp.array(pp.BOOL),
        "Phase": pp.INT, "PhaseNow": pp.INT, "Left": pp.INT, "Frac": pp.REAL, "ShowYear": pp.INT, "GlassesNow": pp.BOOL,
        "GlassesOut": pp.BOOL, "Engaged": pp.BOOL, "Engagements": pp.INT, "CivilHour": pp.REAL, "CivilDate": pp.INT,
        "ShowLeft": pp.REAL, "ShowTimer": pp.REAL, "Free": pp.INT, "Shows": pp.INT, "Launches": pp.INT, "Bursts": pp.INT, "Flash": pp.REAL,
    }
    kinds.update(nyf.variables())
    pp.variables(bp, kinds)
    for name in nyf.EDITABLE:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    for name in ("Tvs", "Titles", "Digits", "Heights", "Aspects", "ScreenMaterial", "ShellMaterial", "SavedPowered",
                 "Shells", "FlashLight", "Phase", "Left", "ShowYear", "Engaged", "Engagements",
                 "Forced", "SavedChannel", "SavedPowered", "GlassesOut", "Shows", "Launches", "Bursts", "ShowLeft", "Flash", "CivilHour", "CivilDate"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    say_hud.build(bp)
    build_stats.count_function(bp)
    nyf.build_functions(bp, ME, C)  # #3048 (before Launch and CountBursts, which queue the sounds)
    read_clock(bp, C)
    engage(bp)
    release(bp)
    show_tv(bp, C)
    overlay(bp)
    launch(bp, C)
    start_show(bp, C)
    update_show(bp, C)
    flutes(bp)
    clear_furniture(bp)
    tick(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    # the TVs tick first (their Frame sets the Ambilight; the overlay's colour goes over it), and the Sky (the clock)
    tv, i, done = g.loop(g.get("Tvs"))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=tv)
    mid = g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=g.get("ScreenMaterial"))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", mid, ParameterName="Aspect", Value=g.item(g.get("Aspects"), i))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Mats"), NewItem=mid)
    rest = g.fork(done, 500)
    sky = rest.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    rest.branch(rest.pure("KismetSystemLibrary:IsValid", Object=sky))
    rest.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=sky)
    shells = rest
    shells.set("ShellMid", shells.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=shells.get("ShellMaterial")))
    shell, _, _ = shells.loop(shells.get("Shells"))
    shells.run("PrimitiveComponent:SetMaterial", shell, ElementIndex=0, Material=shells.get("ShellMid"))
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 1200)
    g.run(ME + "TickNewYear", Dt=pp.out(tick_event, "DeltaSeconds"))
    pp.compiled(bp)
    F = C["fireworks"]
    n = F["shells"]
    default = u.get_default_object(bp.generated_class())
    for name, value in (("Palette", [u.Vector(*c) for c in F["palette"]]), ("Starts", [-1e9] * n), ("Pops", [1e18] * n),
                        ("Tops", [u.Vector()] * n), ("Colours", [u.Vector(1, 1, 1)] * n), ("Popped", [True] * n),
                        *nyf.defaults(C, sounds).items()):
        default.set_editor_property(name, value)
    save(bp, "pending")  # (the stamp once the level holds it too)
    return bp.generated_class()


# the level -----------------------------------------------------------------------------------------------------------------

def build_level(cls, C, tv_contract, assets):
    loader = u.EditorLoadingAndSavingUtils
    world = loader.load_map(patio.LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction map first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    available = list(actors.get_all_level_actors())
    for actor in available:
        if actor.actor_has_tag(PART) or actor.actor_has_tag(TAG):
            actors.destroy_actor(actor)
    available = list(actors.get_all_level_actors())
    tv_class = u.load_class(None, TVC)
    sizes = {t["id"]: t for t in tv_contract["tvs"]}
    tvs = sorted((a for a in available if a.get_class() == tv_class), key=lambda a: str(a.get_editor_property("TvId")))
    if len(tvs) != len(sizes):
        raise RuntimeError(f"Expected {len(sizes)} L1007 TVs, found {len(tvs)}")
    overlay = C["overlay"]
    titles, digits = [], []
    for tv in tvs:
        made = []
        for key, colour in (("title", overlay["count"]["title"]["colour"]), ("digit", overlay["count"]["digit"]["colour"])):
            text = actors.spawn_actor_from_class(u.TextRenderActor, tv.get_actor_location())
            text.set_actor_label(f"New Year {key} {tv.get_editor_property('TvId')}")
            text.tags = [u.Name(PART)]
            comp = text.text_render
            rgb = bytes.fromhex(colour.lstrip("#"))
            comp.set_editor_properties({"horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                        "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER,
                                        "world_size": 10.0, "text_render_color": u.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255)})
            sign_font.use(comp)
            comp.set_editor_property("text", "")
            comp.set_text_material(assets["text"])
            comp.set_hidden_in_game(True)
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            made.append(comp)
        titles.append(made[0])
        digits.append(made[1])
    F = C["fireworks"]
    shells = []
    for k in range(F["shells"]):
        shell = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(-1600, 3000, 0))
        shell.set_actor_label(f"New Year firework shell {k}")
        shell.tags = [u.Name(PART)]
        comp = shell.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(assets["shell"])
        comp.set_collision_profile_name("NoCollision")
        comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        comp.set_editor_property("cast_shadow", False)
        comp.set_hidden_in_game(True)
        shells.append(comp)
    light = actors.spawn_actor_from_class(u.PointLight, u.Vector(-1600, 3000, 4000))
    light.set_actor_label("New Year firework flash")
    light.tags = [u.Name(PART)]
    lc = light.point_light_component
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_properties({"intensity_units": u.LightUnits.CANDELAS, "intensity": 0.0, "attenuation_radius": FLASH_RADIUS,
                              "cast_shadows": False, "source_radius": 100.0})
    lc.set_visibility(False)
    # the flutes (#3048: real glasses): the glass, its champagne (the level mesh swapped by FluteShow) and a pick box that
    # blocks only the view's trace, both attached to the glass, which BP_LundenNewYear moves
    glasses, wines, picks = [], [], []
    fl = C["flutes"]
    top = max(z for _, z in fl["outer"])
    rim = max(r for r, _ in fl["outer"])
    for k, place in enumerate(fl["places"]):
        made = []
        for mesh, name in ((assets["flute"], "glass"), (assets["fills"][0], "champagne")):
            a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*place))
            a.set_actor_label(f"New Year flute {k} {name}")
            a.tags = [u.Name(PART)]
            comp = a.static_mesh_component
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            comp.set_static_mesh(mesh)
            # The saved profile wins when reloading the level. With BlockAll
            # an invisible flute still stopped the player at the old table.
            comp.set_collision_profile_name("NoCollision")
            comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            comp.set_editor_property("cast_shadow", name == "glass")
            made.append(a)
        glass, wine = made
        wine.attach_to_actor(glass, u.Name(), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        wine.static_mesh_component.set_hidden_in_game(True)
        glass.set_actor_hidden_in_game(True)
        box = actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*place) + u.Vector(0, 0, top / 2))
        box.set_actor_label(f"New Year flute {k} pick")
        box.tags = [u.Name(PART)]
        shape = box.get_component_by_class(u.BoxComponent)
        shape.set_mobility(u.ComponentMobility.MOVABLE)
        shape.set_box_extent(u.Vector(rim + 1.5, rim + 1.5, top / 2 + 1.5))  # (the web's pick box: the model's box + 3 cm)
        shape.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
        shape.set_editor_property("generate_overlap_events", False)
        shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        shape.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
        box.attach_to_actor(glass, u.Name(), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        box.set_actor_enable_collision(False)
        glasses.append(glass)
        wines.append(wine.static_mesh_component)
        picks.append(box)
    marker = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*fl["places"][0]))
    marker.set_actor_label("New Year flutes use claim")
    marker.tags = [u.Name(PART), u.Name(CLAIM_TAG)]
    marker.set_actor_enable_collision(False)  # (the claim flag; a TargetPoint has nothing to collide with)
    receiver = actors.spawn_actor_from_class(assets["receiver"], u.Vector(400, 1000, 100))
    receiver.set_actor_label("Furniture media switch")
    receiver.tags = [u.Name(PART), u.Name(media.MEDIA)]
    actor = actors.spawn_actor_from_class(cls, u.Vector(400, 1000, 100))
    actor.set_actor_label("New Year")
    actor.tags = [u.Name(TAG)]
    ids = [str(t.get_editor_property("TvId")) for t in tvs]
    table, spots = nyf.coffee_table(actors.get_all_level_actors(), fl["places"])  # #3491
    actor.set_editor_properties({
        "Tvs": tvs, "Titles": titles, "Digits": digits, "Heights": [sizes[i]["h"] * 100 for i in ids],
        "Aspects": [sizes[i]["w"] / sizes[i]["h"] for i in ids], "ScreenMaterial": assets["screen"],
        "SavedPowered": [False] * len(tvs), "SavedChannel": [0] * len(tvs), "Forced": [False] * len(tvs),
        "Shells": shells, "ShellMaterial": assets["spark"], "FlashLight": lc,
        "Glasses": glasses, "WineComps": wines, "Picks": picks, "Marker": marker, "WineMeshes": assets["fills"],
        "Places": [u.Vector(*p) for p in fl["places"]], "Table": table, "TableSpots": spots})
    if not loader.save_map(world, patio.LEVEL):
        raise RuntimeError("Could not save " + patio.LEVEL)
    return ids


def placed(bp):
    """#2359: build_interaction.py rebuilds Level_l1007_interaction from the import and drops the actor this builder
    placed, so an up-to-date class alone is not enough: the level must hold exactly one actor of it with TAG."""
    if not u.EditorLoadingAndSavingUtils.load_map(patio.LEVEL):
        return False
    found = [a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if a.actor_has_tag(TAG)]
    receivers = [a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if a.actor_has_tag(media.MEDIA)]
    return (len(found) == 1 and found[0].get_class() == bp.generated_class()
            and len(receivers) == 1 and receivers[0].get_class().get_path_name() == pp.class_path(media.PATH))


def main(argv):
    C = contract()
    stamp = signature()
    bp = ASSETS.load_asset(PATH) if ASSETS.does_asset_exist(PATH) else None
    exact = bp is not None and ASSETS.get_metadata_tag(bp, STAMP) == stamp and placed(bp)
    if "--check" in argv:
        if not exact:
            raise RuntimeError("The New Year assets are missing, stale or not placed: run build_new_year.py")
        u.log(f"LUNDEN_NEW_YEAR_OK check {stamp[:16]}")
        return
    if exact and "--force" not in argv:
        u.log(f"LUNDEN_NEW_YEAR_OK unchanged {stamp[:16]}")
        return
    tv_contract = json.loads(TV_CONTRACT.read_text(encoding="utf-8"))
    spark = spark_material(C, stamp)
    assets = {"screen": screen_material(C, stamp), "text": text_material(stamp), "spark": spark, "shell": shell_mesh(C, stamp, spark)}
    fl = C["flutes"]
    glass = glass_material(GLASS, fl["glass"], stamp, True, edge=True)
    wine = glass_material(WINE, fl["champagne"], stamp, False)
    assets["flute"] = lathe(FLUTE, fl["outer"], fl["segments"], glass, stamp, False)
    # #3048: one champagne lathe per level after each sip (the first, full, is the old SM_LundenFluteChampagne)
    assets["fills"] = [lathe(FILL + (f"_{k}" if k else ""), profile, fl["liquidSegments"], wine, stamp, True)
                       for k, profile in enumerate(fl["levelProfiles"])]
    sounds = fireworks_audio.build(PROJECT, float(C["fireworks"]["volume"]))
    sounds["click"] = tv_audio.build(PROJECT, False)["RemoteClick"]
    sounds["gulp"] = drinks_motion.gulp_wave(PROJECT)
    cls = build_blueprint(C, stamp, sounds)
    assets["receiver"] = media.build()
    ids = build_level(cls, C, tv_contract, assets)
    save(ASSETS.load_asset(PATH), stamp)
    u.log(f"LUNDEN_NEW_YEAR_OK tvs={','.join(ids)} {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
