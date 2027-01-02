"""#2875: the steam over a cup of coffee and the coffee dust in the filter for BP_LundenCoffee (build_coffee.py).

The web (read from its sources here, never typed in by hand where a number has a name):
  * src/cups.js `Steam` / `Cup.updateSteam` / `steamLevel` (#216, CUP_STEAM in src/config.js): CUP_STEAM.strips thin
    ribbons of CUP_STEAM.segments quads rise CUP_STEAM.height over the coffee and sway; each turns to the camera about
    the vertical. Fresh coffee heats the cup, it cools over CUP_STEAM.seconds; the strength is heat x (0.45 + 0.55 x
    fill); a moving cup leans the wisps back (CUP_STEAM.drift x the velocity, at most 6 cm).
  * src/coffee.js `addScoop` / `update` (#334): a scoop into the filter lets 24 grains of COFFEE_JAR.ground fall into
    the basket for 0.7 s from 2 cm over its rim.
In Unreal the shapes are computed in the materials' world position offset (as the New Year fireworks, #2709): each cup
has one mesh of tiny quads (SM_LundenCupSteam) attached to it whose custom primitive data the Blueprint writes each
frame (strength, lean, seed); the brewer has one puff mesh (SM_LundenCoffeePuff) whose data is the puff's age and seed.
Steam and dust are lit translucency (#2952: they take the kitchen's light) with part of the web's unlit colour as emission
(STEAM_GLOW, *guess*; PUFF_GLOW), scaled by river_material.display_gain() so an emission renders as bright as on the web.
Milk in a coffee cup (#2913, coffee_milk.py: CupMilk, the milk part of CupAmounts) cools the coffee by CUP_STEAM.milk x
its share and weakens the steam by the coffee's share, as the web's milk term.
The rest geometry is sub-millimetre: the carried thing's placement ghost (hand_place.py) copies attached meshes without
their material, and so shows nothing of them.

Plain `python3 coffee_steam.py --check` checks that the transcribed web bodies are unchanged (no editor needed).
"""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[3]
FOLDER = "/Game/Lunden/Generated/Kitchen/CoffeeEffects"
STEAM_MATERIAL = FOLDER + "/M_LundenCupSteam"
PUFF_MATERIAL = FOLDER + "/M_LundenCoffeePuff"
STEAM_MESH = FOLDER + "/SM_LundenCupSteam"
PUFF_MESH = FOLDER + "/SM_LundenCoffeePuff"
TEMPLATE = "/Engine/BasicShapes/Plane"
STAMP = "Lunden.CoffeeEffects"
FUNCTIONS = ("TickCoffeeEffects", "StartPuff")
TINY = 0.001        # the rest geometry's scale (cm per unit of the shader's own layout)
STEAM_GLOW = 0.6    # *guess*: emission as a share of the web's unlit white (the rest is the kitchen's light)
PUFF_GLOW = 1.0     # the grains keep the web's unlit brown (dark either way; else lost on the dark filter)
SURFACE_CM = 0.4    # the web's y0 = the coffee's surface + 0.004 m
# The web bodies the numbers below are transcribed from (sha256 of the text, LF): a change fails --check and the build.
TRANSCRIBED = {
    "src/cups.js wispTexture": "d63759f56097efaf3991f3b29d33173aa6736740a5ed70872818f56c779a5dab",
    "src/cups.js Steam": "e9054cfe2f9514936725d1ad84c1bd6cad476707c06bcced1d562b429fc66b15",
    "src/cups.js steamLevel/updateSteam": "11dad93e270e753c443eb3dae2464cbfe00818001668f0dde0fb2dbc908f90f2",
    "src/coffee.js puff": "525150cee9403cbd7f5d19d4cc8971336cce2b05d5bf71df5e1f514b9e66cf23",
    "src/coffee.js addScoop": "8b6517b76f6200293eed65f4f3696fd6fb6be3840b22cc927536c4dec4a75a93",
    "src/coffee.js update puff": "787a4238c73331ebe0de66bb7812a213b8447a1da0ada5123fe8f348eaddae22",
}
# src/coffee.js, in cm and s: 24 grains, 0.7 s, start 2 cm over the rim in a 3 cm square, velocity (+-2, 2..8, +-2) cm/s,
# falling with 0.3 m/s2 x the age (z = vz t - 15 t2), opacity min(1, 2 x left) x 0.8, PointsMaterial size 0.006
# drawn as size x tan(fov / 2) of the depth at PLAYER.fov 72 (as build_new_year.py POINT)
PUFF = {"count": 24, "seconds": 0.7, "over": 2.0, "spread": 3.0, "vxy": 4.0, "vz": 2.0, "vzRange": 6.0, "fall": 15.0,
        "fade": 2.0, "opacity": 0.8, "size": 0.6 * math.tan(math.radians(72 / 2))}
# src/cups.js Steam.update, in cm: the strips' spacing, the sway's two waves, the width's growth and wobble
STEAM = {"spacing": 1.2, "sway1": 1.8, "sway2": 0.9, "lean": 6.0, "leanRate": 4.0, "low": 0.01, "basket": 4.5}


def _read(rel):
    return (REPO / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _body(text, start, end, what):
    i = text.find(start)
    j = text.find(end, i + len(start)) if i >= 0 else -1
    if i < 0 or j < 0:
        raise RuntimeError(f"coffee_steam: {what} not found in the web source")
    return text[i:j + len(end)]


def bodies():
    cups, coffee = _read("src/cups.js"), _read("src/coffee.js")
    return {
        "src/cups.js wispTexture": _body(cups, "function wispTexture() {", "\n}\n", "wispTexture"),
        "src/cups.js Steam": _body(cups, "export class Steam {", "\n}\n", "class Steam"),
        "src/cups.js steamLevel/updateSteam": _body(cups, "  get steamLevel() {", "this.steam.lean);\n  }\n", "updateSteam"),
        "src/coffee.js puff": _body(coffee, "    const pn = 24", "g.add(this.puff);\n", "the puff's points"),
        "src/coffee.js addScoop": _body(coffee, "  addScoop(scoop = this.scoop) {", "\n  }\n", "addScoop"),
        "src/coffee.js update puff": _body(coffee, "    if (this.puffT > 0) {", "\n    }\n", "the puff's update"),
    }


def digests():
    return {name: hashlib.sha256(text.encode()).hexdigest() for name, text in bodies().items()}


def stale():
    have = digests()
    return [name for name, want in TRANSCRIBED.items() if have[name] != want]


def config():
    """CUP_STEAM and COFFEE_JAR.ground from src/config.js (cm, s)."""
    text = _read("src/config.js")
    found = re.search(r"export const CUP_STEAM = (\{[^}]*\});", text)
    ground = re.search(r"export const COFFEE_JAR = \{[^}]*?ground: 0x([0-9a-fA-F]{6})", text)
    cup = re.search(r"export const CUPS = \{[^}]*?\bh: ([\d.]+)", text)
    if not found or not ground or not cup:
        raise RuntimeError("coffee_steam: CUP_STEAM, COFFEE_JAR.ground or CUPS.h not found in src/config.js")
    s = json.loads(re.sub(r"(\w+):", r'"\1":', found.group(1)))
    return {"seconds": float(s["seconds"]), "strips": int(s["strips"]), "segments": int(s["segments"]),
            "height": s["height"] * 100, "width": s["width"] * 100, "opacity": float(s["opacity"]),
            "milk": float(s["milk"]), "drift": float(s["drift"]), "steamColour": 0xf3f5f7,
            "ground": int(ground.group(1), 16),
            # Cup.show: the coffee's surface at 0.006 + (CUPS.h - 0.02) x fill over the cup's base, the steam 0.004 over it
            "surfaceBase": 0.6 + SURFACE_CM, "surfaceSpan": (float(cup.group(1)) - 0.02) * 100}


def spec():
    """Everything the builder bakes in: part of BP_LundenCoffee's signature and the assets' stamp."""
    return {"steam": {**config(), **STEAM}, "puff": PUFF, "glow": [STEAM_GLOW, PUFF_GLOW], "surface": SURFACE_CM, "tiny": TINY}


STEAM_WPO = r"""
float i = floor(Uv.x * 0.5);
float e = Uv.x - 2.0 * i;
float a = Uv.y;
float ph = frac(sin(i * 12.9898 + Seed * 78.233 + 1.0) * 43758.5453) * 6.2831853;
float H = Height * (0.6 + 0.4 * K);
float sway = sin(a * 5.5 - T * 1.7 + ph) * Sway1 * a + sin(a * 2.3 - T * 0.9 + ph * 1.7) * Sway2 * a;
float w = Width * (0.5 + a * 1.4) * (0.8 + 0.2 * sin(T * 1.3 + ph + a * 3.0));
float3 side = float3(ResolvedView.ViewRight.x, ResolvedView.ViewRight.y, 0);
side = dot(side, side) > 1e-6 ? normalize(side) : float3(1, 0, 0);
float x0 = (i - (Strips - 1.0) * 0.5) * Spacing;
float s = x0 * (1.0 - a * 0.5) + sway + (e - 0.5) * w;
float3 p = Origin + side * s + float3(LeanX, LeanY, 0) * a * a + float3(0, 0, Y0 + a * H);
return p - Vertex;
"""
STEAM_OPACITY = r"""
float i = floor(Uv.x * 0.5);
float u = saturate(Uv.x - 2.0 * i);
float v = saturate(Uv.y);
float across = exp(-(u - 0.5) * (u - 0.5) / 0.045);
float along = min(1.0, v / 0.15) * pow(max(1.0 - v, 0.0), 1.4);
return saturate(Opacity * K * across * along);
"""
PUFF_CORE = r"""
float k = floor(Uv.x * 0.25);
float2 corner = float2(Uv.x - 4.0 * k, Uv.y) * 2.0 - 1.0;
float3 h1 = frac(sin(float3(k * 12.9898 + Seed * 78.233, k * 39.3468 + Seed * 11.135, k * 73.156 + Seed * 52.235)) * 43758.5453);
float3 h2 = frac(sin(float3(k * 26.651 + Seed * 9.151, k * 63.7264 + Seed * 3.721, k * 10.873 + Seed * 31.4159)) * 43758.5453);
float t = max(Age, 0.0);
"""
PUFF_WPO = PUFF_CORE + r"""
float3 start = float3((h1.x - 0.5) * Spread, (h1.y - 0.5) * Spread, 0);
float3 vel = float3((h1.z - 0.5) * Vxy, (h2.x - 0.5) * Vxy, Vz + h2.y * VzRange);
float3 p = Origin + start + vel * t - float3(0, 0, Fall * t * t);
float3 side = (corner.x * ResolvedView.ViewRight + corner.y * ResolvedView.ViewUp) * Size * 0.5;
return p + side - Vertex;
"""
PUFF_OPACITY = PUFF_CORE + r"""
float disc = 1.0 - smoothstep(0.55, 1.0, length(corner));
return saturate(disc * min(1.0, (Seconds - t) * Fade) * Opacity);
"""


# Unreal: assets (built with the level) --------------------------------------------------------------------------------

def _unreal():
    import unreal as u
    return u


def _key():
    return hashlib.sha256((Path(__file__).read_text(encoding="utf-8").replace("\r\n", "\n") +
                           json.dumps(spec(), sort_keys=True)).encode()).hexdigest()


def _save(asset, key):
    u = _unreal()
    u.EditorAssetLibrary.set_metadata_tag(asset, STAMP, key)
    if not u.EditorAssetLibrary.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def _material(path, key, label_wpo, wpo_code, label_alpha, alpha_code, pins, colour, glow):
    from river_fish import custom, expr, primitive, linear
    u = _unreal()
    assets, mel = u.EditorAssetLibrary, u.MaterialEditingLibrary
    if assets.does_asset_exist(path) and assets.get_metadata_tag(assets.load_asset(path), STAMP) == key:
        return assets.load_asset(path)
    if assets.does_asset_exist(path):
        m = assets.load_asset(path)
        mel.delete_all_material_expressions(m)
    else:
        folder, name = path.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
        if not m:
            raise RuntimeError("Cannot create " + path)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)

    def inputs(x):
        made = {"Uv": (expr(m, u.MaterialExpressionTextureCoordinate, x, -200, coordinate_index=0), "")}
        for name, row in pins.items():
            y = len(made) * 90
            if row[0] == "data":
                made[name] = (primitive(m, name, row[1], x, y), "")
            elif row[0] == "time":
                made[name] = (expr(m, u.MaterialExpressionTime, x, y), "")
            elif row[0] == "origin":
                made[name] = (expr(m, u.MaterialExpressionObjectPositionWS, x, y), "")
            else:
                made[name] = (expr(m, u.MaterialExpressionConstant, x, y, r=float(row[1])), "")
        return made
    wpo_in = inputs(-1600)
    wpo_in["Vertex"] = (expr(m, u.MaterialExpressionWorldPosition, -1600, 2400,
                              world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), "")
    wpo = custom(m, label_wpo, wpo_code, wpo_in, -800, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    alpha_in = {name: row for name, row in inputs(-2600).items()}
    alpha = custom(m, label_alpha, alpha_code, alpha_in, -800, 900, u.CustomMaterialOutputType.CMOT_FLOAT1)
    c = linear(colour)
    base = expr(m, u.MaterialExpressionConstant3Vector, -400, 1400, constant=u.LinearColor(c.r, c.g, c.b, 1))
    for source, prop in ((wpo, u.MaterialProperty.MP_WORLD_POSITION_OFFSET), (alpha, u.MaterialProperty.MP_OPACITY),
                         (base, u.MaterialProperty.MP_BASE_COLOR),
                         (expr(m, u.MaterialExpressionConstant, -400, 1600, r=1.0), u.MaterialProperty.MP_ROUGHNESS)):
        if not mel.connect_material_property(source, "", prop):
            raise RuntimeError(f"{path}: cannot wire {prop}")
    if glow > 0:
        import river_material
        k = glow * river_material.display_gain()
        emit = expr(m, u.MaterialExpressionConstant3Vector, -400, 1800, constant=u.LinearColor(c.r * k, c.g * k, c.b * k, 1))
        if not mel.connect_material_property(emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError(f"{path}: cannot wire the emission")
    mel.recompile_material(m)
    _save(m, key)
    return m


def _mesh(path, key, quads, material, bounds):
    """A static mesh of quads, each [(position, uv)] x 4 in cm; `bounds` = how far the shader moves them."""
    u = _unreal()
    assets = u.EditorAssetLibrary
    if assets.does_asset_exist(path) and assets.get_metadata_tag(assets.load_asset(path), STAMP + ".Mesh") == key:
        sm = assets.load_asset(path)  # (rebuilding a mesh in place once crashed the editor: build_new_year.py)
    else:
        sm = assets.load_asset(path) if assets.does_asset_exist(path) else assets.duplicate_asset(TEMPLATE, path)
        if not sm:
            raise RuntimeError("Could not create " + path)
        sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
        desc = u.StaticMesh.create_static_mesh_description(sm)
        group = desc.create_polygon_group()
        desc.set_polygon_group_material_slot_name(
            group, sm.get_editor_property("static_materials")[0].get_editor_property("material_slot_name"))
        for quad in quads:
            made = []
            for position, uv in quad:
                vertex = desc.create_vertex()
                desc.set_vertex_position(vertex, u.Vector(*position))
                instance = desc.create_vertex_instance(vertex)
                if hasattr(desc, "set_vertex_instance_normal"):
                    desc.set_vertex_instance_normal(instance, u.Vector(0, -1, 0))
                desc.set_vertex_instance_uv(instance, u.Vector2D(*uv))
                made.append(instance)
            desc.create_triangle(group, [made[0], made[2], made[1]])
            desc.create_triangle(group, [made[0], made[3], made[2]])
        sm.build_from_static_mesh_descriptions([desc], False, False)
        u.EditorAssetLibrary.set_metadata_tag(sm, STAMP + ".Mesh", key)
    low, high = bounds
    sm.set_editor_property("negative_bounds_extension", u.Vector(*low))
    sm.set_editor_property("positive_bounds_extension", u.Vector(*high))
    sm.set_material(0, material)
    _save(sm, key)
    return sm


def build_assets():
    """M_LundenCupSteam, M_LundenCoffeePuff and their meshes; returns (steam mesh, puff mesh)."""
    if stale():
        raise RuntimeError("coffee_steam: the web's steam or puff changed (" + ", ".join(stale()) +
                           "); transcribe it again and update TRANSCRIBED")
    s, p = spec()["steam"], PUFF
    key = _key()
    steam_pins = {"K": ("data", 0), "LeanX": ("data", 1), "LeanY": ("data", 2), "Seed": ("data", 3), "Y0": ("data", 4),
                  "T": ("time",),
                  "Origin": ("origin",), "Height": ("const", s["height"]), "Width": ("const", s["width"]),
                  "Sway1": ("const", s["sway1"]), "Sway2": ("const", s["sway2"]), "Strips": ("const", s["strips"]),
                  "Spacing": ("const", s["spacing"]), "Opacity": ("const", s["opacity"])}
    steam_mat = _material(STEAM_MATERIAL, key, "Lunden cup steam (cups.js Steam.update)", STEAM_WPO,
                          "Lunden cup steam wisp (cups.js wispTexture)", STEAM_OPACITY, steam_pins, s["steamColour"],
                          STEAM_GLOW)
    puff_pins = {"Age": ("data", 0), "Seed": ("data", 1), "Origin": ("origin",), "Spread": ("const", p["spread"]),
                 "Vxy": ("const", p["vxy"]), "Vz": ("const", p["vz"]), "VzRange": ("const", p["vzRange"]),
                 "Fall": ("const", p["fall"]), "Size": ("const", p["size"]), "Seconds": ("const", p["seconds"]),
                 "Fade": ("const", p["fade"]), "Opacity": ("const", p["opacity"])}
    puff_mat = _material(PUFF_MATERIAL, key, "Lunden coffee dust (coffee.js addScoop/update)", PUFF_WPO,
                         "Lunden coffee dust grain", PUFF_OPACITY, puff_pins, s["ground"], PUFF_GLOW)
    m = s["segments"]
    steam_quads = []
    for i in range(s["strips"]):
        for j in range(m):
            a, b = j / m, (j + 1) / m
            steam_quads.append([((e * TINY, i * TINY, z * 10 * TINY), (2 * i + e, z)) for e, z in
                                ((0, a), (1, a), (1, b), (0, b))])
    # symmetric: the shaders' ObjectPositionWS is the bounds' centre, so it stays the mesh's pivot only so
    reach = s["surfaceBase"] + s["surfaceSpan"] + s["height"] + STEAM["lean"] + 2
    steam = _mesh(STEAM_MESH, key, steam_quads, steam_mat, ((reach,) * 3, (reach,) * 3))
    puff_quads = [[((cx * TINY, k * TINY, cy * TINY), (4 * k + cx, cy)) for cx, cy in ((0, 0), (1, 0), (1, 1), (0, 1))]
                  for k in range(p["count"])]
    puff = _mesh(PUFF_MESH, key, puff_quads, puff_mat, ((10,) * 3, (10,) * 3))
    return steam, puff


def place(actors, mesh, label, at, parent, attach):
    """A movable, unshadowed, hidden StaticMeshActor of `mesh` at `at`, attached to `parent`; returns its component."""
    u = _unreal()
    actor = actors.spawn_actor_from_class(u.StaticMeshActor, at)
    actor.set_actor_label(label)
    comp = actor.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    # the profile, not only CollisionEnabled: a StaticMeshActor's BlockAll profile came back in the saved level and its
    # (template plane's) body then caught the hand's trace in front of the filter
    comp.set_collision_profile_name("NoCollision")
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", False)
    comp.set_editor_property("can_ever_affect_navigation", False)
    comp.set_visibility(False)
    attach(actor, parent)
    return comp


def cup_base(row):
    """The steam's mesh sits at the cup's base (its root, the web's cup group origin); the shader lifts it to the coffee."""
    return _unreal().Vector(*row["position"])


def top_of(actor, over):
    u = _unreal()
    origin, extent = actor.get_actor_bounds(False)
    return u.Vector(origin.x, origin.y, origin.z + extent.z + over)


# Unreal: Blueprint graphs ---------------------------------------------------------------------------------------------

def variables(pp):
    comp = pp.BP.get_object_reference_type(_unreal().StaticMeshComponent)
    return {"CupSteams": pp.array(comp), "CupHeat": pp.array(pp.REAL), "CupWas": pp.array(pp.REAL),
            "CupMilkWas": pp.array(pp.REAL),
            "CupSteamLevel": pp.array(pp.REAL), "CupLean": pp.array(pp.VEC), "CupLast": pp.array(pp.VEC),
            "PuffMesh": comp, "PuffAge": pp.REAL, "Puffs": pp.INT}


def local_value(pp, g, name, kind, source):
    """A function-local copy of `source` (pure pins evaluate again after an Array_Set; as build_network_peers.py)."""
    if not g.g.add_local_variable(name, kind, ""):
        raise RuntimeError("Could not add local " + name)
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, source)
    return pp.out(g.at(g.g.add_get_local_variable_node(name)), name)


def build(bp, pp):
    """TickCoffeeEffects(Delta): Cup.updateSteam for each cup and Moccamaster.update's puff; StartPuff(Play): addScoop."""
    def local(g, name, kind, source):
        return local_value(pp, g, name, kind, source)
    s, p = spec()["steam"], PUFF
    g, args = pp.function(bp, "TickCoffeeEffects", [("Delta", pp.REAL)])
    dt = args["Delta"]
    # (#2341: CupWhisky as long as CupAmounts: a level built before the whisky left it empty; coffee_save.fit_whisky)
    g.run("KismetArrayLibrary:Array_Resize", TargetArray=g.get("CupWhisky"),
          Size=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("CupAmounts")))
    steam, i, done = g.loop(g.get("CupSteams"))
    amount = local(g, "SteamAmount", pp.REAL, g.item(g.get("CupAmounts"), i))
    # #2913: the milk part of the fill (coffee_milk.py); the coffee is the rest. CupWas follows the coffee (coffeeWas).
    milk = local(g, "SteamMilk", pp.REAL, g.op("FClamp", Value=g.item(g.get("CupMilk"), i), Min=0, Max=amount))
    coffee = local(g, "SteamCoffee", pp.REAL, g.op("FMax", A=0, B=g.op(  # (#2341: and whisky is not coffee)
        "Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=amount, B=milk), B=g.item(g.get("CupWhisky"), i))))
    was = local(g, "SteamWas", pp.REAL, g.item(g.get("CupWas"), i))
    milk_was = local(g, "SteamMilkWas", pp.REAL, g.item(g.get("CupMilkWas"), i))
    heat = local(g, "SteamHeat", pp.REAL, g.item(g.get("CupHeat"), i))
    # fresh coffee in: hot again; milk in: cooler by CUP_STEAM.milk x its share; then it cools over CUP_STEAM.seconds;
    # under 0.02 of coffee: cold
    gained = g.op("FMin", A=1, B=g.op("Add_DoubleDouble", A=heat, B=g.op("Multiply_DoubleDouble", B=2, A=g.op(
        "Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=coffee, B=was), B=g.op("FMax", A=0.05, B=amount)))))
    rose = g.op("Greater_DoubleDouble", A=coffee, B=g.op("Add_DoubleDouble", A=was, B=0.005))
    warm = local(g, "SteamWarm", pp.REAL, g.op("SelectFloat", A=gained, B=heat, bPickA=rose))
    chilled = g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=warm, B=g.op("Multiply_DoubleDouble", A=s["milk"], B=g.op(
        "Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=milk, B=milk_was), B=g.op("FMax", A=0.001, B=amount)))))
    milked = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=milk, B=g.op("Add_DoubleDouble", A=milk_was, B=0.005)),
                  B=g.op("Greater_DoubleDouble", A=amount, B=0))
    cooled = g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.op("SelectFloat", A=chilled, B=warm, bPickA=milked),
                                      B=g.op("Divide_DoubleDouble", A=dt, B=s["seconds"])))
    hot = local(g, "SteamHot", pp.REAL, g.op("SelectFloat", A=0, B=cooled,
                                              bPickA=g.op("Less_DoubleDouble", A=coffee, B=0.02)))
    # steamLevel: heat x min(1, coffee's share x 1.15) x (0.45 + 0.55 x fill)
    share = g.op("FMin", A=1, B=g.op("Multiply_DoubleDouble", A=1.15, B=g.op(
        "Divide_DoubleDouble", A=coffee, B=g.op("FMax", A=0.001, B=amount))))
    level = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=hot, B=share), B=g.op(
        "Add_DoubleDouble", A=0.45, B=g.op("Multiply_DoubleDouble", A=0.55, B=g.op("FMin", A=1, B=amount))))
    k = local(g, "SteamK", pp.REAL, g.op("SelectFloat", A=0, B=level,
                                          bPickA=g.op("LessEqual_DoubleDouble", A=level, B=s["low"])))
    for name, item in (("CupHeat", hot), ("CupWas", coffee), ("CupMilkWas", milk), ("CupSteamLevel", k)):
        g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(name), Index=i, Item=item, bSizeToFit=False)
    # the drift (from how the cup moves): -drift x the velocity, level, at most `lean` cm, eased at leanRate per s
    at = local(g, "SteamAt", pp.VEC, g.pure("SceneComponent:K2_GetComponentLocation", target=steam))
    velocity = g.op("Divide_VectorFloat", A=g.op("Subtract_VectorVector", A=at, B=g.item(g.get("CupLast"), i)),
                    B=g.op("FMax", A=dt, B=0.001))
    flat = g.node_of("KismetMathLibrary:BreakVector", InVec=velocity)
    want = g.op("ClampVectorSize", A=g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=pp.out(flat, "X"), B=-s["drift"]),
                                          Y=g.op("Multiply_DoubleDouble", A=pp.out(flat, "Y"), B=-s["drift"]), Z=0),
                Min=0, Max=s["lean"])
    lean = local(g, "SteamLean", pp.VEC, g.op("VLerp", A=g.item(g.get("CupLean"), i), B=want,
                                               Alpha=g.op("FMin", A=1, B=g.op("Multiply_DoubleDouble", A=dt, B=s["leanRate"]))))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupLean"), Index=i, Item=lean, bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CupLast"), Index=i, Item=at, bSizeToFit=False)
    shown = g.op("Greater_DoubleDouble", A=k, B=0)
    g.run("SceneComponent:SetVisibility", target=steam, bNewVisibility=shown, bPropagateToChildren=False)
    g.branch(shown)
    leaned = g.node_of("KismetMathLibrary:BreakVector", InVec=lean)
    surface = g.op("Add_DoubleDouble", A=s["surfaceBase"], B=g.op("Multiply_DoubleDouble", A=s["surfaceSpan"],
                                                                   B=g.op("FMin", A=1, B=amount)))
    for index, value in enumerate((k, pp.out(leaned, "X"), pp.out(leaned, "Y"), g.op("Conv_IntToDouble", InInt=i), surface)):
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=steam, DataIndex=index, Value=value)

    # the puff: its age into the material until it is over
    g = g.fork(done, 900)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("PuffAge"), B=0))
    g.set("PuffAge", g.op("Add_DoubleDouble", A=g.get("PuffAge"), B=dt))
    over = g.branch(g.op("Less_DoubleDouble", A=g.get("PuffAge"), B=p["seconds"]))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("PuffMesh"), DataIndex=0, Value=g.get("PuffAge"))
    g = g.fork(over, 1200)
    g.set("PuffAge", -1.0)
    g.run("SceneComponent:SetVisibility", target=g.get("PuffMesh"), bNewVisibility=False, bPropagateToChildren=False)

    # StartPuff(Play): Moccamaster.addScoop's puff (fresh grains each time)
    g, args = pp.function(bp, "StartPuff", [("Play", pp.BOOL)])
    g.branch(args["Play"])
    g.set("PuffAge", 0.0)
    g.set("Puffs", g.op("Add_IntInt", A=g.get("Puffs"), B=1))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("PuffMesh"), DataIndex=0, Value=0.0)
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("PuffMesh"), DataIndex=1,
          Value=g.op("RandomFloatInRange", Min=0, Max=100))
    g.run("SceneComponent:SetVisibility", target=g.get("PuffMesh"), bNewVisibility=True, bPropagateToChildren=False)


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(json.dumps(digests(), indent=1))
    bad = stale()
    if bad:
        print("LUNDEN_COFFEE_EFFECTS_STALE " + ", ".join(bad))
        sys.exit(1)
    print("LUNDEN_COFFEE_EFFECTS_OK " + json.dumps(spec()["steam"], sort_keys=True))
