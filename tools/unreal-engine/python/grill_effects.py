"""#2873: the kettle grills' smoke and sparks for BP_LundenGrill (build_grill.py).

The web (src/grill.js Grill constructor and update, read from its sources here; a change fails --check and the build):
  * smoke: 6 soft sprites (softTexture white 0.8 -> 0, colour 0x8a8d90, normal blending). Each has the phase ph = i / 6 and
    runs p = (t / 4 + ph) % 1: at (top.x + 0.1 sin(5 p + 9 ph) + 0.4 p, 1.3 + 1.8 p, top.z + 0.2 p) m in the kettle's
    frame, 0.3 + 0.8 p m wide, opacity k 0.35 sin(pi p).
  * sparks: GRILL.sparks points (PointsMaterial size 0.035, 0xffb040, additive, opacity k), each with random ph, dx and dz
    in +-0.2 m and a life of 1.2 + 1.5 random s: p = (t / life + ph) % 1 at (top.x + dx p + 0.03 sin(3 t + i),
    top.y + 1.6 p, top.z + dz p).
Both show while k > 0.01 (k: the fire's fade, Grill.k).

In Unreal the motion is computed in the materials' world position offset (as coffee_steam.py and the New Year fireworks,
#2709): each kettle has one mesh of tiny quads per effect, attached to its BP_LundenGrill at the kettle's root; the shader
lays each quad out in the kettle's own frame (a Local -> World transform, so the patio kettle's smoke turns with the piece,
as on the web) and turns it to the camera. The Blueprint writes the custom primitive data each frame: 0 = k, 1 = the top's
height (cm over the root). The randomness is a per-quad hash instead of Math.random (only its statistics match).
#2952: the smoke is lit translucency (the sun, the evening and the fire's own light reach it) with a share of the web's
unlit grey as emission (SMOKE_GLOW, *guess*); the sparks are round glowing dots, a little brighter at birth and cooling
towards the end of their rise (the web draws flat squares at k), at the web's count, size, colour and paths.

Plain `python3 grill_effects.py --check` checks that the transcribed web bodies are unchanged (no editor needed).
"""
import hashlib
import json
import math
from pathlib import Path
import re
import sys

REPO = Path(__file__).resolve().parents[3]
FOLDER = "/Game/Lunden/Generated/Outdoor/GrillEffects"
SMOKE_MATERIAL = FOLDER + "/M_LundenGrillSmoke"
SPARK_MATERIAL = FOLDER + "/M_LundenGrillSparks"
SMOKE_MESH = FOLDER + "/SM_LundenGrillSmoke"
SPARK_MESH = FOLDER + "/SM_LundenGrillSparks"
STAMP = "Lunden.GrillEffects"
TINY = 0.001        # the rest geometry's scale (cm per quad index)
SMOKE_GLOW = 0.35   # *guess*: emission as a share of the web's unlit grey (the rest is the scene's light)
SPARK_GLOW = 1.6    # *guess*: a hot spark at birth, cooling to SPARK_GLOW x (1 - SPARK_COOL) at the top of its rise
SPARK_COOL = 0.75
REACH = 340.0       # cm: the effects' reach from the root (smoke to 1.3 + 1.8 m up, 0.5 m aside; sparks rim + 1.6 m)
# The web bodies the numbers below are transcribed from (sha256 of the text, LF).
TRANSCRIBED = {
    "src/grill.js smoke and sparks (constructor)": "47b4d8118d31720eba93b4c1dd2337c8d80f0088f013a0c49639b055692717ed",
    "src/grill.js smoke and sparks (update)": "415282ab9437c6d97f5852d2e1c63a52b79d3b967c650b00cbc77622a266ae22",
}


def _read(rel):
    return (REPO / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


def _body(text, start, end, what):
    i = text.find(start)
    j = text.find(end, i + len(start)) if i >= 0 else -1
    if i < 0 or j < 0:
        raise RuntimeError(f"grill_effects: {what} not found in the web source")
    return text[i:j + len(end)]


def bodies():
    grill = _read("src/grill.js")
    return {
        "src/grill.js smoke and sparks (constructor)": _body(
            grill, "    const smat = new THREE.SpriteMaterial(",
            "life: 1.2 + Math.random() * 1.5 }));\n", "the smoke's and sparks' construction"),
        "src/grill.js smoke and sparks (update)": _body(grill, "    for (const s of this.smoke) {",
                                                         "this.sparks.visible = k > 0.01;\n", "the smoke's and sparks' update"),
    }


def digests():
    return {name: hashlib.sha256(text.encode()).hexdigest() for name, text in bodies().items()}


def stale():
    have = digests()
    return [name for name, want in TRANSCRIBED.items() if have[name] != want]


def spec():
    """The web's numbers (cm, s) and this port's own: part of BP_LundenGrill's signature and the assets' stamp."""
    found = re.search(r"export const GRILL = \{ flames: (\d+), height: [\d.]+, sparks: (\d+),", _read("src/config.js"))
    smoke = re.search(r"this\.smoke = \[\.\.\.Array\((\d+)\)\]", _read("src/grill.js"))
    if not found or not smoke:
        raise RuntimeError("grill_effects: GRILL.sparks or the smoke's count not found in the web source")
    return {
        "smoke": {"count": int(smoke.group(1)), "period": 4.0, "wobble": 10.0, "drift": [40.0, 20.0], "base": 130.0,
                  "rise": 180.0, "size": [30.0, 80.0], "opacity": 0.35, "centre": 0.8, "colour": 0x8a8d90, "glow": SMOKE_GLOW},
        # (PointsMaterial size, attenuated: size x tan(fov / 2) of the depth at PLAYER.fov 72, as build_new_year.py POINT)
        "sparks": {"count": int(found.group(2)), "spread": 40.0, "life": [1.2, 1.5], "sway": 3.0, "rise": 160.0,
                   "size": 3.5 * math.tan(math.radians(72 / 2)), "colour": 0xffb040, "glow": SPARK_GLOW, "cool": SPARK_COOL},
        "reach": REACH, "tiny": TINY,
    }


# k = the quad, c = its corner (-1..1); per-quad hashes h1, h2 (as coffee_steam.py's PUFF_CORE)
CORE = r"""
float k = floor(Uv.x * 0.25 + 0.001);
float2 c = float2(Uv.x - 4.0 * k, Uv.y) * 2.0 - 1.0;
float3 h1 = frac(sin(float3(k * 12.9898 + 7.0, k * 39.3468 + 3.0, k * 73.156 + 5.0)) * 43758.5453);
float3 h2 = frac(sin(float3(k * 26.651 + 1.0, k * 63.7264 + 9.0, k * 10.873 + 4.0)) * 43758.5453);
"""
SMOKE_CORE = CORE + r"""
float ph = k / Count;
float p = frac(T / Period + ph);
float size = Size0 + Size1 * p;
"""
SMOKE_CENTRE = SMOKE_CORE + r"""
return float3(sin(p * 5.0 + ph * 9.0) * Wobble + DriftX * p, DriftY * p, Base + Rise * p);
"""
SMOKE_OPACITY = SMOKE_CORE + r"""
float r = length(c);
float soft = saturate(1.0 - r) * Centre;
return saturate(K * Opacity * sin(3.14159265 * p) * soft);
"""
SPARK_CORE = CORE + r"""
float life = Life0 + Life1 * h2.x;
float p = frac(T / life + h1.x);
float size = Size;
"""
SPARK_CENTRE = SPARK_CORE + r"""
return float3((h1.y - 0.5) * Spread * p + sin(T * 3.0 + k) * Sway, (h1.z - 0.5) * Spread * p, TopZ + Rise * p);
"""
SPARK_GLOWING = SPARK_CORE + r"""
float disc = 1.0 - smoothstep(0.35, 1.0, length(c));
return Colour * (K * disc * Glow * (1.0 - Cool * p) * Gain);
"""
# the camera-facing quad around the centre (world): Origin + C, its corner along the view's right and up
PLACE = r"""
float3 side = (c.x * ResolvedView.ViewRight + c.y * ResolvedView.ViewUp) * size * 0.5;
return Origin + C + side - Vertex;
"""


# Unreal: assets -------------------------------------------------------------------------------------------------------

def _unreal():
    import unreal as u
    return u


def _key():
    return hashlib.sha256((Path(__file__).read_text(encoding="utf-8").replace("\r\n", "\n") +
                           json.dumps(spec(), sort_keys=True)).encode()).hexdigest()


def _material(path, key, label, centre_code, core_code, pins, lit, colour, glow, alpha_code=None, glow_code=None):
    """A two-sided material whose world position offset lays out the quads: smoke (translucent, lit, `alpha_code` the
    opacity) or sparks (additive, unlit, `glow_code` the emission)."""
    from river_fish import custom, expr, linear, primitive
    import river_material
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
    m.set_editor_property("two_sided", True)
    if lit:
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    else:
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    gain = river_material.display_gain()
    c = linear(colour)

    def inputs(x, extra=()):
        made = {"Uv": (expr(m, u.MaterialExpressionTextureCoordinate, x, -200, coordinate_index=0), ""),
                "T": (expr(m, u.MaterialExpressionTime, x, -100), "")}
        for name, row in pins.items():
            y = len(made) * 90
            if row[0] == "data":
                made[name] = (primitive(m, name, row[1], x, y), "")
            else:
                made[name] = (expr(m, u.MaterialExpressionConstant, x, y, r=float(row[1])), "")
        for name, node in extra:
            made[name] = (node, "")
        return made
    centre = custom(m, label + " (centre, local)", centre_code, inputs(-2600), -1800, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    world = expr(m, u.MaterialExpressionTransform, -1400, 0,
                 transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    if not mel.connect_material_expressions(centre, "", world, ""):
        raise RuntimeError(f"{path}: cannot transform the centre")
    place_in = inputs(-1600, (
        ("C", world), ("Origin", expr(m, u.MaterialExpressionObjectPositionWS, -1600, 1800)),
        ("Vertex", expr(m, u.MaterialExpressionWorldPosition, -1600, 1900,
                        world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS))))
    place = custom(m, label + " (camera-facing quad)", core_code + PLACE, place_in, -900, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    wires = [(place, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)]
    if lit:
        alpha = custom(m, label + " (opacity)", alpha_code, inputs(-2600), -900, 900, u.CustomMaterialOutputType.CMOT_FLOAT1)
        wires += [(alpha, u.MaterialProperty.MP_OPACITY),
                  (expr(m, u.MaterialExpressionConstant3Vector, -400, 1400, constant=u.LinearColor(c.r, c.g, c.b, 1)), u.MaterialProperty.MP_BASE_COLOR),
                  (expr(m, u.MaterialExpressionConstant, -400, 1600, r=1.0), u.MaterialProperty.MP_ROUGHNESS),
                  (expr(m, u.MaterialExpressionConstant3Vector, -400, 1800,
                        constant=u.LinearColor(c.r * glow * gain, c.g * glow * gain, c.b * glow * gain, 1)), u.MaterialProperty.MP_EMISSIVE_COLOR)]
    else:
        extra = (("Colour", expr(m, u.MaterialExpressionConstant3Vector, -2600, 2000, constant=u.LinearColor(c.r, c.g, c.b, 1))),
                 ("Gain", expr(m, u.MaterialExpressionConstant, -2600, 2100, r=gain)))
        emit = custom(m, label + " (glow)", glow_code, inputs(-2600, extra), -900, 900, u.CustomMaterialOutputType.CMOT_FLOAT3)
        wires.append((emit, u.MaterialProperty.MP_EMISSIVE_COLOR))
    for source, prop in wires:
        if not mel.connect_material_property(source, "", prop):
            raise RuntimeError(f"{path}: cannot wire {prop}")
    mel.recompile_material(m)
    assets.set_metadata_tag(m, STAMP, key)
    if not assets.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return m


def _quads(count):
    return [[((cx * TINY, k * TINY, cy * TINY), (4 * k + cx, cy)) for cx, cy in ((0, 0), (1, 0), (1, 1), (0, 1))]
            for k in range(count)]


def build_assets():
    """M_/SM_LundenGrillSmoke and M_/SM_LundenGrillSparks; returns (smoke mesh, spark mesh)."""
    if stale():
        raise RuntimeError("grill_effects: the web's smoke or sparks changed (" + ", ".join(stale()) +
                           "); transcribe them again and update TRANSCRIBED")
    from coffee_steam import _mesh
    s = spec()
    sm, sp = s["smoke"], s["sparks"]
    key = _key()
    smoke_pins = {"K": ("data", 0), "Count": ("const", sm["count"]), "Period": ("const", sm["period"]),
                  "Wobble": ("const", sm["wobble"]), "DriftX": ("const", sm["drift"][0]), "DriftY": ("const", sm["drift"][1]),
                  "Base": ("const", sm["base"]), "Rise": ("const", sm["rise"]), "Size0": ("const", sm["size"][0]),
                  "Size1": ("const", sm["size"][1]), "Opacity": ("const", sm["opacity"]), "Centre": ("const", sm["centre"])}
    smoke_mat = _material(SMOKE_MATERIAL, key, "Lunden grill smoke (grill.js update)", SMOKE_CENTRE, SMOKE_CORE, smoke_pins,
                          True, sm["colour"], sm["glow"], alpha_code=SMOKE_OPACITY)
    spark_pins = {"K": ("data", 0), "TopZ": ("data", 1), "Life0": ("const", sp["life"][0]), "Life1": ("const", sp["life"][1]),
                  "Spread": ("const", sp["spread"]), "Sway": ("const", sp["sway"]), "Rise": ("const", sp["rise"]),
                  "Size": ("const", sp["size"]), "Glow": ("const", sp["glow"]), "Cool": ("const", sp["cool"])}
    spark_mat = _material(SPARK_MATERIAL, key, "Lunden grill sparks (grill.js update)", SPARK_CENTRE, SPARK_CORE, spark_pins,
                          False, sp["colour"], sp["glow"], glow_code=SPARK_GLOWING)
    # symmetric: the shaders' ObjectPositionWS is the bounds' centre, so it stays the mesh's pivot (the kettle's root) only so
    bounds = ((REACH,) * 3, (REACH,) * 3)
    smoke = _mesh(SMOKE_MESH, key, _quads(sm["count"]), smoke_mat, bounds)
    sparks = _mesh(SPARK_MESH, key, _quads(sp["count"]), spark_mat, bounds)
    return smoke, sparks


if __name__ == "__main__" and "--check" in sys.argv:
    gone = stale()
    if gone:
        print("grill_effects: transcribe again:", ", ".join(gone), json.dumps(digests(), indent=1))
        sys.exit(1)
    print("grill_effects: web bodies unchanged", json.dumps(spec()))
