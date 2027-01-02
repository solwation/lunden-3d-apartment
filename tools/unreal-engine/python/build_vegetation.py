"""#2281: the site's trees, shrubs and hedges as Unreal foliage, built from the #2245 import of the zone `vegetation`.

    run-python.ps1 tools/unreal-engine/python/build_vegetation.py [<export dir>] [--force | --check]

The exporter puts the vegetation that #2280's ground zones leave out (SITE_SKIP) into its own zone, `vegetation`: the
site's trees as one node per trunk and per crown (#3585: a grown tree of Realism Foundry 3D per species, `tree-trunks|crowns
<species>` from export-trees.js; the weeping trees still as `tree-trunks|birches|crowns <cell>` with a node per crown lobe),
the river park's understory, the pavement shrubs, the courtyard plantings and pergola vines, the river bank's growth and
the entrance boxwood.
import_world.py imports it like any zone (Generated/vegetation/, one actor per node, a handful of
shared meshes); that level belongs to the importer and is never edited here. This builder turns it into foliage:

1. Materials (versioned, /Game/Lunden/Vegetation/): `M_LundenFoliage`, a two-sided masked leaf master whose per-instance
   colours and leaf cover follow BPC_LundenSeasons' month and the export's web palette (times vertex AO), whose opacity mask samples the source atlas in the cards' UVs, and whose world position
   offset sways it in the wind (a Custom HLSL node after
   src/sitewind.js: sway in the wind's direction with a gust envelope, a small flutter, clamped to the web's maximum
   displacement); the weather's WindX/Y drive the wind with the web's speed-to-power curve. #2432: the colour is
   multiplied by the leaf atlas's mean tint (`look.atlasTint`, cards and core), and a month with fewer leaves shrinks
   each lobe about its instance origin like src/seasons.js (also a world position offset) instead of thinning its cards.
   #2437: Two Sided Foliage shading with the leaf colour as transmission colour and `LEAF_OPTICAL_OPACITY`, so the
   sun through the cards brightens the self-shadowed crown interiors (the web lights a crown as one unshadowed volume).
   MI_LundenLeaf serves the trees, MI_LundenVine the pergola's still vines (seasonal, no sway), MI_LundenPerennial
   stays green year-round. #3585: M_LundenTreeLeaf is the same master for the grown trees, whose crowns are one instance each:
   the twig picture of the tree's species (T_LundenTwigs_<species>) gives the cut-out and the leaves' own shades, the month's
   colour comes from the species' row in `look.trees`, leaves that are not out are masked card by card instead of shrunk, and
   the sway grows with the height above the foot. MI_LundenTree_<species> serve them. All use measurements.json `vegetation.look`. Built only when its spec hash changes
   (metadata Lunden.SpecHash, as build_materials.py).
2. Derived assets (not versioned, /Game/Lunden/Generated/VegetationWorld/): a copy of every imported vegetation mesh
   with Nanite off (the full mesh, not the fallback, #2298), no collision, and MI_LundenLeaf / MI_LundenVine /
   MI_LundenPerennial on the leaf-card slots (`look.leafKeys`); one FoliageType_InstancedStaticMesh per copy; and the sub-level `Level_vegetation_foliage`: an
   InstancedFoliageActor with one instance per imported actor on that actor's transform. Hedges the export lists in a zone
   that world-levels.json does not stream (L1007's own patio hedge in `l1007-uteplats`) are copied in as a plain
   StaticMeshActor tagged with the hedge's id; hedges of streamed zones (Hus L's patio hedges in `hus-l`) stay there.
   #2308: every trunk the web stops the walker at (measurements.json `vegetation.trees[].blocks`, src/farwalk.js:
   outside the home block, a diamond of half-width WALK.trunk[kind] round the foot) gets a hidden BlockAll engine cube
   in the same level, turned 45 degrees so its corners lie on the diamond's, from the foot up to the tree's height.
   Trunks inside the home block do not block, as on the web.
   #2882, #2883: every hedge blocks with the web's own plan rectangles (`vegetation.hedges[].collision`: L1007's and the
   neighbours' patio hedges, the entrance hedge's runs between its doorway gaps), one hidden BlockAll cube each from the
   hedge's foot to its top. The entrance boxwood is foliage without collision and L1007's hedge copy has none; the
   rounded, dented hedge meshes would let the capsule through their corners where the web stops it.
3. `vegetation-index.json` next to the level: each mesh copy's role (trunk, crown, hedge, other) and instance count, read
   by tests/test_vegetation.py.

Build the season and lighting collections with build_seasons.py and build_lighting.py before rebuilding the leaf master.
The build is skipped when the imports, the export's vegetation data, this script and every output package are
unchanged (build-stamp.json). --check verifies the materials' spec hashes and the level without writing. Both check
that every foliage mesh slot has persisted InstancedStaticMeshes usage (instanced_materials.py, #2550).
"""
import base64
import hashlib
import json
import re
import os
from pathlib import Path
import shutil
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_nanite_materials import static_mesh_editor  # noqa: E402  set_editor_property leaves the fallback (#2297)
import instanced_materials  # noqa: E402  #2550: every foliage slot needs persisted InstancedStaticMeshes usage

MATERIALS = "/Game/Lunden/Vegetation"
MASTER = MATERIALS + "/M_LundenFoliage"
LEAF = MATERIALS + "/MI_LundenLeaf"
PERENNIAL = MATERIALS + "/MI_LundenPerennial"
VINE = MATERIALS + "/MI_LundenVine"
ATLAS_MASK = MATERIALS + "/T_LundenLeafMask"
TREE_MASTER = MATERIALS + "/M_LundenTreeLeaf"
TREE_LEAF = MATERIALS + "/MI_LundenTree_"  # + species (#3585)
TWIGS = MATERIALS + "/T_LundenTwigs_"  # + species
ATLAS_MASK_HASH = "Lunden.TexelHash"
CALENDAR = "/Game/Lunden/Seasons/MPC_LundenVegetation"
FOLDER = "/Game/Lunden/Generated/VegetationWorld"
TARGET = FOLDER + "/Level_vegetation_foliage"
ZONE = "vegetation"
BUILDER = "tools/unreal-engine/python/build_vegetation.py (#2281)"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
# src/config.js WIND.power for #2281 measurements exported before the curve was included.
LEGACY_WIND_CURVE = {"full": 13, "gamma": 0.9, "knee": 0.6, "top": 0.8}
# #2437: the leaf master uses Unreal's Two Sided Foliage shading (the leaf's own colour as its transmission colour) with
# this optical opacity, so sun through the cards lights the shadowed crown interiors as the web's soft, unshadowed
# volume reads. Visual calibration (guess) against the locked courtyard crown crops at graphics profile Hög (#2437):
# right crown's saturation 1.31x the web's with the old default-lit leaves, 1.15 at 0.06, 1.14 at 0.04, 1.12 at 0.02.
LEAF_OPTICAL_OPACITY = 0.02

content = Path(u.Paths.project_content_dir())
out_dir = content / "Lunden/Generated/VegetationWorld"
stamp_path = out_dir / "build-stamp.json"
index_path = out_dir / "vegetation-index.json"
eal = u.EditorAssetLibrary
mel = u.MaterialEditingLibrary

WIND_HLSL = r"""
// #2281 after src/sitewind.js: a lobe sways in the wind's direction (its own phase), under a slow gust envelope, and its
// cards flutter a little; the offset never exceeds the web's SITE_WIND.maxDisplacement. Units: metres in, centimetres out.
// WindX/Y in MPC_LundenWeather are downwind on the Unreal ground plane in m/s (build_lighting.py).
float speed = length(Wind);
if (speed <= 0.0) return float3(0, 0, 0);
float p = saturate(pow(speed / FullSpeed, Gamma));
float range = Top - Knee;
float power = p <= Knee ? p : Knee + range * (1.0 - exp(-(p - Knee) / range)); // src/windsim.js windPower
float2 d = Wind / speed;
float ph = Rand * 6.2831853;
float gust = 1.0 - GustDepth + GustDepth * sin(Time * GustFreq + ph * 0.5);
float sway = sin(Time * Freq + ph) * Amp * power * gust;
float flut = sin(Time * FlutterFreq + dot(WP, float3(0.05, 0.07, 0.03))) * Flutter * min(power, FlutterCap);
float3 o = float3(d * (sway + flut), 0.0) * 100.0;
float len = length(o), cap = MaxDisp * 100.0;
if (len > cap) o *= cap / len;
return o;
"""


# #3585: the same wind on a whole tree: nothing moves at the foot, the top the most (src/sitewind.js TREE; the wood stands still here)
TREE_WIND_HLSL = WIND_HLSL.replace("sin(Time * Freq + ph) * Amp", "sin(Time * Freq + ph) * Amp * pow(saturate(Local.z / (TreeHeight * 100.0)), 2)")

MASK_HLSL = r"""
// #2281 after src/foliage.js leafAtlas(): the atlas does not travel (a canvas texture), so its cut-out is drawn here in the
// cards' own UVs. 2 x 2 cells: cell (1, 0) is the opaque core; the others are round leaf clusters (radius 0.46 of the
// cell, 0.92 as high as wide) of small pointed leaves on a transparent ground, thinning towards the edge. #2432: the
// density no longer follows the month: the web keeps every card and shrinks the whole lobe instead (src/seasons.js,
// the world position offset below); Cover only masks a leafless month.
if (Cover <= 0.0) return 0.0;
float2 cell = floor(UV * 2.0);
if (cell.x >= 1.0 && cell.y < 1.0) return 1.0;
float2 p = frac(UV * 2.0) - 0.5;
float r = length(float2(p.x, p.y / 0.92)) / 0.46;
if (r >= 1.0) return 0.0;
float2 g = UV * 2.0 * Leaves;
float2 id = floor(g);
float best = 0.0;
for (int i = -1; i <= 1; i++) {
  for (int j = -1; j <= 1; j++) {
    float2 c = id + float2(i, j);
    float h1 = frac(sin(dot(c, float2(127.1, 311.7))) * 43758.5453);
    float h2 = frac(sin(dot(c, float2(269.5, 183.3))) * 43758.5453);
    float h3 = frac(sin(dot(c, float2(419.2, 371.9))) * 43758.5453);
    if (h3 > 1.25 - r * r) continue;  // fewer leaves towards the cluster's edge
    float a = h1 * 6.2831853;
    float2 d = g - (c + float2(h1, h2));
    float2 q = float2(cos(a) * d.x + sin(a) * d.y, -sin(a) * d.x + cos(a) * d.y);
    best = max(best, 1.0 - length(q / float2(0.8, 0.34)));
  }
}
return best > 0.0 ? 1.0 : 0.0;
"""

ATLAS_MASK_HLSL = "return Cover > 0.0 ? Alpha : 0.0;"

TREE_MASK_HLSL = r"""
// #3585: a month with fewer leaves drops whole twigs (src/sitetrees.js draws a share of the shuffled cards). The cards have no
// number here, so a twig goes by the half-metre of the tree it hangs in.
if (Cover <= 0.0) return 0.0;
float3 cell = floor(Local / 50.0);
return frac(sin(dot(cell, float3(12.9898, 78.233, 37.719)) + Rand * 6.2831853) * 43758.5453) < Cover ? Alpha : 0.0;
"""


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_sha(path):
    # line endings normalised, so a CRLF (autocrlf) checkout hashes the script like LF (#2309)
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def linear(hex_text):
    v = hex_text.lstrip("#")

    def lin(c):
        c = int(c, 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return u.LinearColor(lin(v[0:2]), lin(v[2:4]), lin(v[4:6]), 1.0)


ATLAS_TINT_HLSL = r"""
// #2432 after src/foliage.js leafAtlas(): the web multiplies a leaf's instance colour by the atlas, a linear grey-green
// mask (cards light, the opaque core darker). The canvas does not travel; the export gives each part's mean tint.
return UV.x >= 0.5 && UV.y < 0.5 ? CoreTint.rgb : CardTint.rgb;
"""

SHRINK_HLSL = r"""
// #2432 after src/seasons.js applySeason: a month with fewer leaves shrinks each lobe about its own centre (the instance
// origin) instead of thinning its cards. Scale is the month's lobe size relative to the exported one (1 in the export month).
return Local * (Scale - 1.0);
"""


def read_vegetation(export_dir):
    m = json.loads((Path(export_dir) / "measurements.json").read_text(encoding="utf-8"))
    veg = m.get("vegetation")
    if not veg:
        raise RuntimeError("measurements.json has no `vegetation`: export with the zone vegetation (#2281)")
    return veg


def world_packages():
    root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parents[1]
    world = json.loads((root / "tools/unreal-engine/world-levels.json").read_text(encoding="utf-8"))
    return {e["package"].lower() for e in world["levels"]}


def level(zone):
    return f"/Game/Lunden/Generated/{zone}/Level_{zone}"


# ---------------------------------------------------------------- materials (versioned)
def tree_shader(look):
    """#3585: a tree's leaf colour this month: its species' row, between `low` and `high` by its own r1, lighter or darker by r3."""
    rows = [look["trees"]["species"][s]["months"][str(m)] for s in tree_species(look) for m in range(1, 13)]
    table = {end: ", ".join("float3(" + ", ".join(map(str, r[end])) + ")" for r in rows) for end in ("low", "high")}
    return """
const float3 low[COUNT] = { LOW };
const float3 high[COUNT] = { HIGH };
const float cover[COUNT] = { COVER };
int i = clamp((int)round(Species), 0, COUNT / 12 - 1) * 12 + clamp((int)round(Month), 1, 12) - 1;
float3 seed = frac(Rand * float3(37.17, 23.43, 71.31));
float4 r = Seed.x >= 0 ? Seed : float4(Rand, seed);
return float4(lerp(low[i], high[i], r.x) * (1.0 + (r.z - 0.5) * 2.0 * LIGHT), cover[i]);
""".replace("COUNT", str(len(rows))).replace("LOW", table["low"]).replace("HIGH", table["high"]) \
        .replace("COVER", ", ".join(str(r["cover"]) for r in rows)).replace("LIGHT", str(look["trees"]["light"]))


def tree_species(look):
    return sorted(look.get("trees", {}).get("species", {}))


def crown_shader(look):
    if "months" not in look:
        return "return float4(Evergreen.rgb, 1.0);"  # #2281 export with a single palette
    # rgb = this month's HSL in three.js's linear working space; a = the lobe's size relative to the export's. The web scales
    # a lobe by leaves x (0.85 + 0.3 r2), at most 1 (src/seasons.js), and the export holds its month's size (#2432).
    rows = ["float4(" + ", ".join(map(str, look["months"][str(m)])) + ")" for m in range(1, 13)]
    exported = float(look.get("leaves", 1))
    blossom = " || ".join("m == " + str(m) for m in look["blossomMonths"]) or "false"
    return """
// Courtyard perennials store the source linear RGB in the same four floats
// used for deciduous seeds. Older exports use the previous palette.
if (Seasonal < 0.5) return float4(Seed.a > 0.5 ? Seed.rgb : Evergreen.rgb, 1.0);
const float4 months[12] = { ROWS };
int m = clamp((int)round(Month), 1, 12);
float4 row = months[m - 1];
// #2432: the web's own seeds of the lobe's tree (per-instance custom data 0-3, measurements.json vegetation.seeds), so a
// tree keeps one colour and leaf size as on the web; an instance without them falls back to its instance random
float3 seed = frac(Rand * float3(37.17, 23.43, 71.31));
float4 r = Seed.x >= 0 ? Seed : float4(Rand, seed);
float hue = frac(row.x + (r.x - 0.5) * (m >= 9 && m <= 11 ? 0.12 : 0.04));
float sat = saturate(row.y + (r.y - 0.5) * 0.15), light = saturate(row.z + (r.z - 0.5) * 0.10);
if ((BLOSSOM) && r.w < 0.18) { hue = r.x < 0.5 ? 0.95 : 0; sat = r.x < 0.5 ? 0.5 : 0; light = 0.88; }
float3 rgb = saturate(abs(frac(hue + float3(0, 2.0/3.0, 1.0/3.0)) * 6 - 3) - 1);
float f = 0.85 + r.y * 0.3, now = saturate(row.w * f), was = saturate(EXPORTED * f);
return float4(light + (rgb - 0.5) * (1 - abs(2 * light - 1)) * sat, was > 0 ? now / was : (now > 0 ? 1 : 0));
""".replace("ROWS", ", ".join(rows)).replace("BLOSSOM", blossom).replace("EXPORTED", repr(exported))


def collection_ids():
    """#2383: the GUIDs of the collection parameters the master reads (WindX, WindY, Month). A CollectionParameter
    expression stores the parameter's GUID and finds its name through it, so a collection rebuilt with new structs
    left the master's wind reading nothing although the material still compiled. The GUIDs go into the master's spec
    hash: a new GUID rebuilds the master, and --check fails on a master built against other GUIDs. The structs' Id is
    protected from Python; export_text carries it."""
    out = {}
    for path, names in ((WEATHER, ("WindX", "WindY")), (CALENDAR, ("Month",))):
        mpc = eal.load_asset(path)
        if mpc is None:
            raise RuntimeError(f"{path} is missing: run build_lighting.py / build_seasons.py first")
        ids = {}
        for prop in ("scalar_parameters", "vector_parameters"):
            for p in mpc.get_editor_property(prop):
                text = p.export_text()
                g, n = re.search(r"Id=([0-9A-F]{32})", text), re.search(r'ParameterName="?([^",)]+)', text)
                if g and n:
                    ids[n.group(1)] = g.group(1)
        missing = [n for n in names if n not in ids]
        if missing:
            raise RuntimeError(f"{path} has no parameter(s) {missing}")
        out[path] = {n: ids[n] for n in names}
    return out


def material_specs(look):
    w = look["wind"]
    master = {"what": "two-sided leaf master with monthly colour and lobe size per vertex, atlas tint, leaf cut-out and weather-driven sway",
              "hlsl": WIND_HLSL, "mask": MASK_HLSL, "tint": ATLAS_TINT_HLSL, "shrink": SHRINK_HLSL, "weather": WEATHER,
              "calendar": CALENDAR, "crown": crown_shader(look), "collectionIds": collection_ids(),
              "shading": "two-sided foliage, subsurface = base colour, opacity = OpticalOpacity (#2437)",
              "normal": "world-space vertex normal, kept on a card's back face like src/foliage.js (#2516)"}
    if atlas := look.get("atlasMask"):
        master["mask"] = ATLAS_MASK_HLSL
        master["atlasMask"] = {key: atlas[key] for key in ("size", "alphaTest", "hash")}
    tint = look.get("atlasTint") or {"cards": [1, 1, 1], "core": [1, 1, 1]}  # an export before #2432: untinted
    curve = w.get("power", LEGACY_WIND_CURVE)
    leaf = {"parent": MASTER, "vectors": {"LeafDark": look["leafDark"], "LeafLight": look["leafLight"],
                                          "CardTint": tint["cards"], "CoreTint": tint["core"]},
            "scalars": {"Roughness": 0.92, "OpticalOpacity": LEAF_OPTICAL_OPACITY, "Amp": w["amp"], "Freq": w["freq"], "Flutter": w["flutter"],
                        "FlutterFreq": w["flutterFreq"], "GustFreq": w["gustFreq"], "GustDepth": w["gustDepth"],
                        "MaxDisp": w["maxDisplacement"], "FlutterCap": w.get("flutterCap", 0.6),
                        "FullSpeed": curve["full"], "Gamma": curve["gamma"], "Knee": curve["knee"], "Top": curve["top"]},
            "source": look["source"] + f" (month {look['month']})",
            "assumption": "Leaf-card density, per-instance colour variation and sway amplitude are visual calibration (guess)."}
    perennial = {**leaf, "scalars": {**leaf["scalars"], "Seasonal": 0.0}}
    # #2432: the pergola's vines follow the season like the crowns (colour and lobe size), but stand still in the wind
    vine = {**leaf, "scalars": {**leaf["scalars"], "Amp": 0.0, "Flutter": 0.0}}
    specs = {MASTER: master, LEAF: leaf, PERENNIAL: perennial, VINE: vine}
    if trees := look.get("trees"):  # #3585
        species = tree_species(look)
        specs[TREE_MASTER] = {**{k: v for k, v in master.items() if k not in ("tint", "shrink", "atlasMask")},
                              "what": "two-sided leaf master of the grown trees: twig picture, monthly colour per species, sway by height",
                              "hlsl": TREE_WIND_HLSL, "mask": TREE_MASK_HLSL, "crown": tree_shader(look), "alphaTest": trees["alphaTest"],
                              "twigs": TWIGS + species[0], "tree": True, "source": trees["source"]}
        for i, name in enumerate(species):
            specs[TREE_LEAF + name] = {"parent": TREE_MASTER, "vectors": {}, "textures": {"Twigs": TWIGS + name},
                                       "scalars": {**{k: v for k, v in leaf["scalars"].items()}, "Roughness": 0.85, "Species": i, "TreeHeight": trees["height"]},
                                       "twigs": trees["species"][name]["twigs"]["hash"], "source": trees["source"],
                                       "assumption": "Sway amplitude and optical opacity are visual calibration (guess)."}
    return specs


def spec_hash(path, spec):
    return hashlib.sha256(json.dumps([path, spec], sort_keys=True).encode("utf-8")).hexdigest()[:16]


def stamp(asset, path, spec):
    eal.set_metadata_tag(asset, "Lunden.Source", spec.get("source") or "src/foliage.js, src/sitewind.js")
    eal.set_metadata_tag(asset, "Lunden.Assumption", spec.get("assumption") or "none")
    eal.set_metadata_tag(asset, "Lunden.SpecHash", spec_hash(path, spec))
    eal.set_metadata_tag(asset, "Lunden.Builder", BUILDER)


def expr(m, cls, x, y):
    return mel.create_material_expression(m, cls, x, y)


def param(m, cls, name, value, x, y):
    e = expr(m, cls, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", value)
    return e


def custom_inputs(node, names):
    inputs = []
    for name in names:
        slot = u.CustomInput()
        slot.set_editor_property("input_name", name)
        inputs.append(slot)
    node.set_editor_property("inputs", inputs)


def atlas_mask_settings():
    return {"srgb": False, "compression_settings": u.TextureCompressionSettings.TC_GRAYSCALE,
            "mip_gen_settings": u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE, "filter": u.TextureFilter.TF_TRILINEAR,
            "address_x": u.TextureAddress.TA_CLAMP, "address_y": u.TextureAddress.TA_CLAMP}


def twig_settings():  # #3585: colour and cut-out in one picture, tiled like on the web
    return {"srgb": True, "compression_settings": u.TextureCompressionSettings.TC_DEFAULT,
            "mip_gen_settings": u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE, "filter": u.TextureFilter.TF_TRILINEAR,
            "address_x": u.TextureAddress.TA_WRAP, "address_y": u.TextureAddress.TA_WRAP}


def texture_matches(texture, picture, settings):
    return (isinstance(texture, u.Texture2D)
            and eal.get_metadata_tag(texture, ATLAS_MASK_HASH) == picture["hash"]
            and all(texture.get_editor_property(key) == value for key, value in settings.items()))


def atlas_mask_texture(atlas, check):
    return picture_texture(ATLAS_MASK, atlas, atlas_mask_settings(), check) if atlas else None


def picture_texture(path, picture, settings, check):
    """The texture `path` with the export's picture (`png`, `hash`), imported when it is missing or stale."""
    existing = eal.load_asset(path) if eal.does_asset_exist(path) else None
    if texture_matches(existing, picture, settings):
        return existing
    if check:
        raise RuntimeError(f"LUNDEN_VEGETATION_CHECK failed: {path} missing or stale")
    folder, name = path.rsplit("/", 1)
    file = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_intermediate_dir())) / (name + ".png")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(base64.b64decode(picture["png"], validate=True))
    task = u.AssetImportTask()
    task.filename = str(file)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    texture = eal.load_asset(path)
    if not isinstance(texture, u.Texture2D):
        raise RuntimeError(f"Could not import {path}")
    for key, value in settings.items():
        texture.set_editor_property(key, value)
    eal.set_metadata_tag(texture, ATLAS_MASK_HASH, picture["hash"])
    if not eal.save_loaded_asset(texture, only_if_is_dirty=False):
        raise RuntimeError(f"Cannot save {path}")
    return texture


def material_uses_atlas_mask(master, texture, spec):
    node = mel.get_material_property_input_node(master, u.MaterialProperty.MP_OPACITY_MASK)
    if (not isinstance(node, u.MaterialExpressionCustom) or node.get_editor_property("code") != spec["mask"]
            or abs(master.get_editor_property("opacity_mask_clip_value") - spec["atlasMask"]["alphaTest"]) > 1e-6):
        return False
    pins = dict(zip(mel.get_material_expression_input_names(node), mel.get_inputs_for_material_expression(master, node)))
    alpha, cover = pins.get("Alpha"), pins.get("Cover")
    return (isinstance(alpha, u.MaterialExpressionTextureSample) and alpha.get_editor_property("texture") == texture
            and alpha.get_editor_property("sampler_type") == u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
            and isinstance(cover, u.MaterialExpressionComponentMask) and cover.get_editor_property("a")
            and not any(cover.get_editor_property(channel) for channel in "rgb"))


def build_master(path, spec, existing, texture):
    tree = spec.get("tree", False)  # #3585: the grown trees' master; the differences are marked `tree` below
    weather = eal.load_asset(spec["weather"])
    if not weather:
        raise RuntimeError("Build the lighting weather collection before the vegetation: " + spec["weather"])
    calendar = eal.load_asset(spec["calendar"])
    if not calendar:
        raise RuntimeError("Run build_seasons.py before the vegetation: " + spec["calendar"])
    folder, name = path.rsplit("/", 1)
    m = existing or u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if existing:
        mel.delete_all_material_expressions(m)
        # #2383: delete_all_material_expressions left one old collection expression (WindX, its GUID orphaned by a
        # collection rebuild) in the graph; remove whatever expression the material still owns
        for e in [e for e in u.ObjectIterator(u.MaterialExpression) if e.get_outer() == m]:
            mel.delete_material_expression(m, e)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("opacity_mask_clip_value", spec["alphaTest"] if tree else spec["atlasMask"]["alphaTest"] if texture else 0.5)
    mask = expr(m, u.MaterialExpressionCustom, -350, 250)
    custom_inputs(mask, ("Alpha", "Cover", "Local", "Rand") if tree else ("Alpha", "Cover") if texture else ("UV", "Leaves", "Cover"))
    mask.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    mask.set_editor_property("description", "LundenLeafMask")
    mask.set_editor_property("code", spec["mask"].strip())
    if tree:
        sample = expr(m, u.MaterialExpressionTextureSampleParameter2D, -600, 250)
        sample.set_editor_property("parameter_name", "Twigs")
        sample.set_editor_property("texture", texture)
        sample.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        if not mel.connect_material_expressions(sample, "A", mask, "Alpha"):
            raise RuntimeError("Could not connect the twig picture's alpha to the leaf mask")
    elif texture:
        sample = expr(m, u.MaterialExpressionTextureSample, -600, 250)
        sample.set_editor_property("texture", texture)
        sample.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        if not mel.connect_material_expressions(sample, "R", mask, "Alpha"):
            raise RuntimeError("Could not connect source atlas alpha to the leaf mask")
    else:
        # Compatibility with earlier exports that did not carry the leaf atlas.
        mel.connect_material_expressions(expr(m, u.MaterialExpressionTextureCoordinate, -600, 250), "", mask, "UV")
        mel.connect_material_expressions(param(m, u.MaterialExpressionScalarParameter, "Leaves", 14.0, -600, 320), "", mask, "Leaves")
    mel.connect_material_property(mask, "", u.MaterialProperty.MP_OPACITY_MASK)
    # colour: dark → light per instance, times the export's vertex AO
    dark = param(m, u.MaterialExpressionVectorParameter, "LeafDark", linear("#3b5a3a"), -900, -200)
    light = param(m, u.MaterialExpressionVectorParameter, "LeafLight", linear("#5a8a5a"), -900, -50)
    rand = expr(m, u.MaterialExpressionPerInstanceRandom, -900, 100)
    lerp = expr(m, u.MaterialExpressionLinearInterpolate, -600, -100)
    mel.connect_material_expressions(dark, "", lerp, "A")
    mel.connect_material_expressions(light, "", lerp, "B")
    mel.connect_material_expressions(rand, "", lerp, "Alpha")
    month = expr(m, u.MaterialExpressionCollectionParameter, -900, -500)
    month.set_editor_property("collection", calendar)
    month.set_editor_property("parameter_name", "Month")
    seasonal = param(m, u.MaterialExpressionScalarParameter, "Seasonal", 1.0, -900, -430)
    crown = expr(m, u.MaterialExpressionCustom, -350, -350)
    seed = expr(m, u.MaterialExpressionAppendVector, -650, -300)
    seed_xy = expr(m, u.MaterialExpressionAppendVector, -750, -330)
    seed_xyz = expr(m, u.MaterialExpressionAppendVector, -700, -315)
    data = []
    for k in range(4):  # #2432: r1..r4 of the web's seeds; -1 marks an instance without them
        d = expr(m, u.MaterialExpressionPerInstanceCustomData, -950, -360 + 25 * k)
        d.set_editor_property("data_index", k)
        d.set_editor_property("const_default_value", -1.0)
        data.append(d)
    mel.connect_material_expressions(data[0], "", seed_xy, "A")
    mel.connect_material_expressions(data[1], "", seed_xy, "B")
    mel.connect_material_expressions(seed_xy, "", seed_xyz, "A")
    mel.connect_material_expressions(data[2], "", seed_xyz, "B")
    mel.connect_material_expressions(seed_xyz, "", seed, "A")
    mel.connect_material_expressions(data[3], "", seed, "B")
    crown_inputs = {"Month": month, "Rand": rand, "Seed": seed}
    if tree:
        crown_inputs["Species"] = param(m, u.MaterialExpressionScalarParameter, "Species", 0.0, -900, -560)
    else:
        crown_inputs |= {"Seasonal": seasonal, "Evergreen": lerp}
    custom_inputs(crown, crown_inputs)
    crown.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    crown.set_editor_property("description", "LundenMonthlyCrown")
    crown.set_editor_property("code", spec["crown"])
    for key, node in crown_inputs.items():
        if not mel.connect_material_expressions(node, "", crown, key):
            raise RuntimeError("Could not connect crown input " + key)
    # Month and the instance seed are constant across the leaf cards. Calculate this once per vertex in the masked material.
    vertex = expr(m, u.MaterialExpressionVertexInterpolator, -160, -350)
    if not mel.connect_material_expressions(crown, "", vertex, ""):
        raise RuntimeError("Could not connect seasonal colour and coverage to the vertex interpolator")
    outputs = []
    for channels in ("rgb", "a"):
        selector = expr(m, u.MaterialExpressionComponentMask, -100, -350 if channels == "rgb" else -200)
        for channel in "rgba":
            selector.set_editor_property(channel, channel in channels)
        mel.connect_material_expressions(vertex, "", selector, "")
        outputs.append(selector)
    color, cover = outputs
    if not mel.connect_material_expressions(cover, "", mask, "Cover"):
        raise RuntimeError("Could not connect monthly leaf cover to the mask")
    vc = expr(m, u.MaterialExpressionVertexColor, -600, 50)
    mul = expr(m, u.MaterialExpressionMultiply, -350, -50)
    mel.connect_material_expressions(color, "", mul, "A")
    mel.connect_material_expressions(vc, "", mul, "B")
    tinted = expr(m, u.MaterialExpressionMultiply, -200, -50)
    mel.connect_material_expressions(mul, "", tinted, "A")
    if tree and not mel.connect_material_expressions(sample, "RGB", tinted, "B"):  # the twig picture's own shades
        raise RuntimeError("Could not connect the twig picture to the leaf colour")
    if not tree:
        atlas_tint(m, spec, tinted)
    finish_leaf(m, tinted)
    leaf_offset(path, m, spec, tree, rand, weather, crown, mask)
    return m


def atlas_tint(m, spec, tinted):
    """#2432: times the leaf atlas's mean tint (cards or core by the cell the UV lies in)."""
    tint = expr(m, u.MaterialExpressionCustom, -350, 100)
    custom_inputs(tint, ("UV", "CardTint", "CoreTint"))
    tint.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    tint.set_editor_property("description", "LundenAtlasTint")
    tint.set_editor_property("code", spec["tint"].strip())
    tint_sources = {"UV": expr(m, u.MaterialExpressionTextureCoordinate, -600, 120),
                    "CardTint": param(m, u.MaterialExpressionVectorParameter, "CardTint", u.LinearColor(1, 1, 1, 1), -600, 160),
                    "CoreTint": param(m, u.MaterialExpressionVectorParameter, "CoreTint", u.LinearColor(1, 1, 1, 1), -600, 230)}
    for key, node in tint_sources.items():
        if not mel.connect_material_expressions(node, "", tint, key):
            raise RuntimeError("Could not connect atlas tint input " + key)
    mel.connect_material_expressions(tint, "", tinted, "B")


def finish_leaf(m, tinted):
    """The leaf colour lit, and let through, as thin leaves are."""
    mel.connect_material_property(tinted, "", u.MaterialProperty.MP_BASE_COLOR)
    # #2437: Two Sided Foliage; light through a card takes the leaf's own colour
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    if not mel.connect_material_property(tinted, "", u.MaterialProperty.MP_SUBSURFACE_COLOR):
        raise RuntimeError("Could not connect the leaf colour to the foliage transmission")
    if not mel.connect_material_property(param(m, u.MaterialExpressionScalarParameter, "OpticalOpacity", 1.0, -600, 20), "",
                                         u.MaterialProperty.MP_OPACITY):
        raise RuntimeError("Could not connect the leaves' optical opacity")
    mel.connect_material_property(param(m, u.MaterialExpressionScalarParameter, "Roughness", 0.92, -600, 200), "",
                                  u.MaterialProperty.MP_ROUGHNESS)
    # #2516: src/foliage.js keeps a card's radial normal on its back face (faceDirection = 1), so a lobe's sunlit half is
    # bright on both sides of its cards. A tangent-space normal is flipped on back faces (MaterialTemplate.ush
    # TwoSidedSign), which left about half the sunlit cards dark; a world-space normal is not flipped.
    m.set_editor_property("tangent_space_normal", False)
    if not mel.connect_material_property(expr(m, u.MaterialExpressionVertexNormalWS, -600, 260), "", u.MaterialProperty.MP_NORMAL):
        raise RuntimeError("Could not connect the leaves' radial vertex normal")


def leaf_offset(path, m, spec, tree, rand, weather, crown, mask):
    """The wind, and the season's shrink of a lobe, as a world position offset; then compile."""
    custom = expr(m, u.MaterialExpressionCustom, -350, 400)
    names = ["Time", "WP", "Rand", "Wind", "Amp", "Freq", "Flutter", "FlutterFreq", "FlutterCap", "GustFreq", "GustDepth",
             "FullSpeed", "Gamma", "Knee", "Top", "MaxDisp"] + (["TreeHeight", "Local"] if tree else [])
    custom_inputs(custom, names)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "LundenWind")
    custom.set_editor_property("code", spec["hlsl"].strip())
    wind = expr(m, u.MaterialExpressionAppendVector, -1100, 420)
    for name, pin in (("WindX", "A"), ("WindY", "B")):
        scalar = expr(m, u.MaterialExpressionCollectionParameter, -1350, 420 if pin == "A" else 500)
        scalar.set_editor_property("collection", weather)
        scalar.set_editor_property("parameter_name", name)
        if not mel.connect_material_expressions(scalar, "", wind, pin):
            raise RuntimeError("Could not connect " + name + " to the vegetation wind")
    sources = {"Time": expr(m, u.MaterialExpressionTime, -900, 300), "WP": expr(m, u.MaterialExpressionWorldPosition, -900, 360),
               "Rand": rand, "Wind": wind}
    y = 480
    for n, v in (("Amp", 0.06), ("Freq", 0.9), ("Flutter", 0.03), ("FlutterFreq", 5.3), ("GustFreq", 0.31),
                 ("GustDepth", 0.45), ("FlutterCap", 0.6), ("FullSpeed", 13.0), ("Gamma", 0.9),
                 ("Knee", 0.6), ("Top", 0.8), ("MaxDisp", 0.35)) + ((("TreeHeight", 9.0),) if tree else ()):
        sources[n] = param(m, u.MaterialExpressionScalarParameter, n, v, -900, y)
        y += 60
    # the vertex relative to its own instance (a lobe's centre, a grown tree's foot), turned and scaled into world space by it
    vertex_local = expr(m, u.MaterialExpressionLocalPosition, -600, 640)
    vertex_local.set_editor_property("local_origin", u.LocalPositionOrigin.INSTANCE)
    vertex_local.set_editor_property("included_offsets", u.PositionIncludedOffsets.EXCLUDE_OFFSETS)
    local = expr(m, u.MaterialExpressionTransform, -350, 640)
    local.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE)
    local.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    mel.connect_material_expressions(vertex_local, "", local, "")
    if tree:
        sources["Local"] = local
        # a card's place in its own tree, interpolated: the mask reads it per pixel, where instance data is not at hand
        for node, pin in ((vertex_local, "Local"), (rand, "Rand")):
            carried = expr(m, u.MaterialExpressionVertexInterpolator, -600, 320 if pin == "Local" else 380)
            if not (mel.connect_material_expressions(node, "", carried, "") and mel.connect_material_expressions(carried, "", mask, pin)):
                raise RuntimeError(f"Could not connect {pin} to the twig mask")
    for n in names:
        if not mel.connect_material_expressions(sources[n], "", custom, n):
            raise RuntimeError("could not connect " + n)
    offset = custom if tree else season_shrink(m, spec, crown, custom, local)
    if not mel.connect_material_property(offset, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Could not connect the weather-driven foliage displacement")
    mel.set_base_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    if errors := list(mel.recompile_material(m)):
        raise RuntimeError(f"{path} failed material compilation: {errors}")


def season_shrink(m, spec, crown, custom, local):
    """#2432: the wind's offset plus the season's shrink of the lobe about its instance origin (in the vertex shader, from the crown node)."""
    scale = expr(m, u.MaterialExpressionComponentMask, -100, 560)
    for channel in "rgba":
        scale.set_editor_property(channel, channel == "a")
    mel.connect_material_expressions(crown, "", scale, "")
    shrink = expr(m, u.MaterialExpressionCustom, -100, 640)
    custom_inputs(shrink, ("Local", "Scale"))
    shrink.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    shrink.set_editor_property("description", "LundenSeasonShrink")
    shrink.set_editor_property("code", spec["shrink"].strip())
    if not (mel.connect_material_expressions(local, "", shrink, "Local") and mel.connect_material_expressions(scale, "", shrink, "Scale")):
        raise RuntimeError("Could not connect the seasonal lobe shrink")
    offset = expr(m, u.MaterialExpressionAdd, 0, 480)
    mel.connect_material_expressions(custom, "", offset, "A")
    mel.connect_material_expressions(shrink, "", offset, "B")
    return offset


def build_leaf(path, spec, existing):
    folder, name = path.rsplit("/", 1)
    mi = existing or u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.MaterialInstanceConstant,
                                                                         u.MaterialInstanceConstantFactoryNew())
    if existing:
        mel.clear_all_material_instance_parameters(mi)
    mel.set_material_instance_parent(mi, eal.load_asset(spec["parent"]))
    scalars, vectors = [], []
    for key, value in spec["vectors"].items():
        info = u.MaterialParameterInfo()
        info.set_editor_property("name", key)
        v = u.VectorParameterValue()
        v.set_editor_property("parameter_info", info)
        v.set_editor_property("parameter_value", linear(value) if isinstance(value, str) else u.LinearColor(*value, 0.0))
        vectors.append(v)
    for key, value in spec["scalars"].items():
        info = u.MaterialParameterInfo()
        info.set_editor_property("name", key)
        v = u.ScalarParameterValue()
        v.set_editor_property("parameter_info", info)
        v.set_editor_property("parameter_value", float(value))
        scalars.append(v)
    mi.set_editor_property("scalar_parameter_values", scalars)
    mi.set_editor_property("vector_parameter_values", vectors)
    for key, value in spec.get("textures", {}).items():  # #3585
        mel.set_material_instance_texture_parameter_value(mi, key, eal.load_asset(value))
    mel.update_material_instance(mi)
    return mi


def materials(look, check=False):
    """Builds (or with check only verifies) the versioned vegetation materials; returns the paths it wrote."""
    wrote, problems = [], []
    texture = atlas_mask_texture(look.get("atlasMask"), check)
    for name in tree_species(look):  # #3585
        picture_texture(TWIGS + name, look["trees"]["species"][name]["twigs"], twig_settings(), check)
    for path, spec in material_specs(look).items():
        existing = eal.load_asset(path) if eal.does_asset_exist(path) else None
        want = spec_hash(path, spec)
        if (existing is not None and eal.get_metadata_tag(existing, "Lunden.SpecHash") == want
                and (path != MASTER or not texture or material_uses_atlas_mask(existing, texture, spec))):
            u.log(f"LUNDEN_VEGETATION_MATERIAL {path}: unchanged")
            continue
        if check:
            problems.append(f"{path}: {'missing' if existing is None else 'stale spec hash'}")
            continue
        asset = (build_master(path, spec, existing, eal.load_asset(spec["twigs"]) if spec.get("tree") else texture) if "parent" not in spec
                 else build_leaf(path, spec, existing))
        stamp(asset, path, spec)
        if not eal.save_loaded_asset(asset, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + path)
        wrote.append(path)
        u.log(f"LUNDEN_VEGETATION_MATERIAL {path}: built (spec {want})")
    if problems:
        raise RuntimeError("LUNDEN_VEGETATION_CHECK failed: " + "; ".join(problems))
    return wrote


# ---------------------------------------------------------------- derived level (not versioned)
def package_files():
    return sorted(p for p in out_dir.rglob("*") if p.suffix in (".umap", ".uasset"))


def role_of(node_id):
    if node_id.startswith(("mesh_tree-trunks", "mesh_tree-birches", "mesh_south-trunks")):  # (south-*: exports before #3585)
        return "trunk"
    if node_id.startswith(("mesh_tree-crowns", "mesh_south-crowns")):
        return "crown"
    return "other"


def inputs(veg, copies):
    stamps = {}
    for zone in [ZONE] + sorted({h["zone"] for h in copies}):
        path = content / f"Lunden/Generated/{zone}/import-stamp.json"
        if not path.exists():
            raise RuntimeError(f"Zone {zone} is not imported: run import_world.py --zones {zone}")
        s = json.loads(path.read_text(encoding="utf-8"))
        stamps[zone] = {"fingerprint": s["contentFingerprint"], "glb": s["export"]["sha256"]}
    data = hashlib.sha256(json.dumps(veg, sort_keys=True).encode()).hexdigest()
    return {"zones": stamps, "vegetation": data, "builder": text_sha(__file__), "engine": u.SystemLibrary.get_engine_version()}


def unchanged(wanted):
    if not stamp_path.exists():
        return False
    old = json.loads(stamp_path.read_text(encoding="utf-8"))
    files = {p.relative_to(out_dir).as_posix(): sha(p) for p in package_files()}
    return old.get("inputs") == wanted and old.get("files") == files and files


def collect(veg, copies):
    """Every imported vegetation mesh actor as plain values: (root node id, transform, mesh path), and the hedges to copy."""
    hedge_ids = {h["id"] for h in veg["hedges"] if h["zone"] == ZONE}
    seeds = veg.get("seeds", {})
    perennial_colors = veg.get("perennialColors", {})
    if not u.EditorLoadingAndSavingUtils.load_map(level(ZONE)):
        raise RuntimeError(f"Missing {level(ZONE)}: run import_world.py --zones {ZONE} first")
    found = []
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if not isinstance(a, u.StaticMeshActor) or not a.static_mesh_component.static_mesh:
            continue
        tags = {str(t) for t in a.tags}
        parent = next((t[7:] for t in tags if t.startswith("parent:")), None)
        node = parent or a.get_name()
        role = "hedge" if node in hedge_ids else role_of(node)
        seed = seeds.get(a.get_name()) or seeds.get(node)  # #2432: a lobe's own id, a vine part's id
        color = perennial_colors.get(a.get_name()) or perennial_colors.get(node)
        if color is not None:
            seed = [*color, 1.0]
        found.append((node, role, a.get_actor_transform(), a.static_mesh_component.static_mesh.get_path_name(), seed))
    found.sort(key=lambda f: f[0])
    copied = []
    for zone in sorted({h["zone"] for h in copies}):
        if not u.EditorLoadingAndSavingUtils.load_map(level(zone)):
            raise RuntimeError(f"Missing {level(zone)}: run import_world.py --zones {zone} first")
        actors = {a.get_name(): a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()}
        for h in (h for h in copies if h["zone"] == zone):
            a = actors.get(h["id"])
            if not a or not isinstance(a, u.StaticMeshActor):
                raise RuntimeError(f"Missing imported hedge {h['id']} in {level(zone)}")
            copied.append((h, a.get_actor_transform(), a.static_mesh_component.static_mesh.get_path_name()))
    return found, copied


def build(veg, found, copied):
    tools = u.AssetToolsHelpers.get_asset_tools()
    leaf_keys = set(veg["look"]["leafKeys"])
    still_keys = set(veg["look"].get("stillLeafKeys", []))
    grown = {look["suffix"]: eal.load_asset(TREE_LEAF + name) for name, look in veg["look"].get("trees", {}).get("species", {}).items()}
    leaf = eal.load_asset(LEAF)
    perennial = eal.load_asset(PERENNIAL)
    vine = eal.load_asset(VINE)
    roles = {}
    for node, role, _, mesh_path, _ in found:
        roles.setdefault(mesh_path, {}).setdefault(role, 0)
        roles[mesh_path][role] += 1
    types, index = {}, {"meshes": {}, "builder": BUILDER}
    for mesh_path, count in sorted(roles.items()):
        role = max(count, key=count.get)
        src = eal.load_asset(mesh_path)
        name = f"SM_Veg_{role}_{src.get_name()}"
        mesh = tools.duplicate_asset(name, FOLDER + "/Meshes", src)
        if not mesh:
            raise RuntimeError(f"Cannot copy {mesh_path}")
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):  # the full mesh in game and in captures (#2298)
            nanite.set_editor_property("enabled", False)
            static_mesh_editor().set_nanite_settings(mesh, nanite, True)  # rebuilds the render data now
        body = mesh.get_editor_property("body_setup")
        if body:
            body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        leafed = 0
        for k, slot in enumerate(mesh.get_editor_property("static_materials")):
            mat = slot.get_editor_property("material_interface")
            if mat and mat.get_name() in leaf_keys:
                key = mat.get_name()
                tree = next((m for suffix, m in grown.items() if key.endswith("_" + suffix)), None)
                mesh.set_material(k, tree or (perennial if key.endswith("_perennial") else vine if key in still_keys else leaf))
                leafed += 1
        if not eal.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + mesh.get_path_name())
        ft = tools.create_asset("FT_" + name[3:], FOLDER + "/FoliageTypes", u.FoliageType_InstancedStaticMesh,
                                u.FoliageType_InstancedStaticMeshFactory())
        ft.set_editor_property("mesh", mesh)
        ft.set_editor_property("cast_shadow", True)
        if leafed:  # wind on crowns and perennials; the season's lobe shrink on crowns and the still vines (#2432)
            ft.set_editor_property("evaluate_world_position_offset", True)
        if not eal.save_loaded_asset(ft, only_if_is_dirty=False):
            raise RuntimeError("Cannot save " + ft.get_path_name())
        types[mesh_path] = ft
        index["meshes"][name] = {"role": role, "source": mesh_path, "instances": sum(count.values()), "leafSlots": leafed,
                                 "roles": count}
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    if not world:
        raise RuntimeError("Cannot create a blank map")
    seeded = {}
    for mesh_path, ft in types.items():
        rows = [(t, sd) for _, _, t, p, sd in found if p == mesh_path]
        u.InstancedFoliageActor.add_instances(world, ft, [t for t, _ in rows])
        if any(sd for _, sd in rows):
            seeded[ft.get_editor_property("mesh").get_path_name()] = {location_key(t.translation): sd for t, sd in rows if sd}
    index["seeded"] = seed_instances(world, seeded)
    spawner = u.get_editor_subsystem(u.EditorActorSubsystem)
    for h, transform, mesh_path in copied:
        actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0))
        actor.set_actor_label(h["id"])
        actor.static_mesh_component.set_static_mesh(eal.load_asset(mesh_path))
        actor.static_mesh_component.set_collision_profile_name("NoCollision")
        actor.tags = [u.Name(t) for t in (h["id"], "kind:structure", "zone:" + h["zone"], "derived:vegetation-copy")]
        actor.set_actor_transform(transform, False, False)
    index["copies"] = [{"id": h["id"], "zone": h["zone"]} for h, _, _ in copied]
    index["trunkCollision"] = trunk_collision(veg, spawner)
    index["hedgeCollision"] = hedge_collision(veg, spawner)
    if not u.EditorLoadingAndSavingUtils.save_map(world, TARGET):
        raise RuntimeError("Cannot save " + TARGET)
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    return index


def location_key(v):
    return (round(v.x), round(v.y), round(v.z))  # cm; no two lobes share a centre


def instance_transform(comp, i):
    r = comp.get_instance_transform(i, True)
    if isinstance(r, tuple):
        r = r[-1] if isinstance(r[-1], u.Transform) else r[0]
    return r


def seed_instances(world, seeded):
    """Write crown seeds or perennial RGB as per-instance custom data 0–3.
    Returns the count per mesh; every data row must find its foliage instance."""
    counts = {}
    for ifa in u.GameplayStatics.get_all_actors_of_class(world, u.InstancedFoliageActor):
        for comp in ifa.get_components_by_class(u.InstancedStaticMeshComponent):
            want = seeded.get(comp.static_mesh.get_path_name()) if comp.static_mesh else None
            if not want:
                continue
            comp.set_num_custom_data_floats(4)
            hit = 0
            for i in range(comp.get_instance_count()):
                sd = want.get(location_key(instance_transform(comp, i).translation))
                if sd:
                    for channel, value in enumerate(sd):
                        if not comp.set_custom_data_value(i, channel, value, channel == 3):
                            raise RuntimeError(f"{comp.static_mesh.get_name()}: cannot bind foliage data {i}:{channel}")
                    hit += 1
            if hit != len(want):
                raise RuntimeError(f"{comp.static_mesh.get_name()}: seeds for {hit} of {len(want)} instances")
            counts[comp.static_mesh.get_name()] = hit
    return counts


def trunk_collision(veg, spawner):
    """#2308: the web's trunk diamonds (src/farwalk.js) as hidden BlockAll cubes: a square of half-diagonal `blocks` m,
    corners on the axes (yaw 45 degrees), from the foot to the tree's height. Returns the count per kind."""
    if "trunkCollision" not in veg:
        u.log_warning("LUNDEN_VEGETATION measurements.json has no vegetation.trunkCollision (export before #2308): no trunk collision")
        return {}
    cube = eal.load_asset("/Engine/BasicShapes/Cube.Cube")  # 100 cm, simple box collision
    counts = {}
    for t in veg["trees"]:
        r = t.get("blocks")
        if r is None:
            continue
        x, y, z = t["foot"]["unreal"]
        side, height = r * 100 * 2 ** 0.5, max(t["height"], 0.01) * 100
        actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x, y, z + height / 2), u.Rotator(roll=0, pitch=0, yaw=45))
        actor.set_actor_label("Trunk collision " + t["id"])
        comp = actor.static_mesh_component
        comp.set_static_mesh(cube)
        comp.set_collision_profile_name("BlockAll")
        actor.set_actor_scale3d(u.Vector(side / 100, side / 100, height / 100))
        actor.set_actor_hidden_in_game(True)
        actor.tags = [u.Name(n) for n in ("kind:collision", "derived:trunk-collision", "tree:" + t["id"], "trunkKind:" + t["kind"])]
        counts[t["kind"]] = counts.get(t["kind"], 0) + 1
    return counts


def hedge_collision(veg, spawner):
    """#2882, #2883: the web's hedge rectangles (src/world.js, src/exterior.js, src/boxwood.js segments) as hidden BlockAll
    cubes, from the hedge's foot to its top. Returns the box count per hedge id."""
    if not any("collision" in h for h in veg["hedges"]):
        u.log_warning("LUNDEN_VEGETATION measurements.json has no vegetation.hedges[].collision (export before #2882): no hedge collision")
        return {}
    cube = eal.load_asset("/Engine/BasicShapes/Cube.Cube")  # 100 cm, simple box collision
    counts = {}
    for h in veg["hedges"]:
        for i, b in enumerate(h.get("collision", [])):
            c, size = b["unreal"]["centre"], b["unreal"]["size"]
            actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*c))
            actor.set_actor_label(f"Hedge collision {h['id']} {i}")
            comp = actor.static_mesh_component
            comp.set_static_mesh(cube)
            comp.set_collision_profile_name("BlockAll")
            comp.set_cast_shadow(False)
            actor.set_actor_scale3d(u.Vector(*(v / 100 for v in size)))
            actor.set_actor_hidden_in_game(True)
            actor.tags = [u.Name(n) for n in ("kind:collision", "derived:hedge-collision", "hedge:" + h["id"], f"box:{i}")]
            counts[h["id"]] = counts.get(h["id"], 0) + 1
    return counts


def foliage_usage():
    """#2550: the importer persists the usage on the zone's materials and the leaf master sets it; this builder only
    checks, since Generated/vegetation/ belongs to import_world.py (its stamp hashes every package)."""
    try:
        instanced_materials.check_folder(FOLDER + "/Meshes", u)
    except RuntimeError as err:
        raise RuntimeError(f"{err}: run import_world.py --zones {ZONE} (#2550)") from err


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if a and not a.startswith("--")]
    export_dir = args[0] if args else os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()), "Import")
    veg = read_vegetation(export_dir)
    if "--check" in flags:
        materials(veg["look"], check=True)
        if not eal.does_asset_exist(TARGET):
            raise RuntimeError(f"LUNDEN_VEGETATION_CHECK failed: {TARGET} missing")
        foliage_usage()
        u.log("LUNDEN_VEGETATION_CHECK_OK")
        return
    wrote = materials(veg["look"])
    streamed = world_packages()
    copies = [h for h in veg["hedges"] if h["zone"] != ZONE and level(h["zone"]).lower() not in streamed]
    wanted = inputs(veg, copies)
    wanted["materials"] = {p: spec_hash(p, s) for p, s in material_specs(veg["look"]).items()}
    if "--force" not in flags and not wrote and unchanged(wanted):
        u.log(f"LUNDEN_VEGETATION_BUILD skipped, unchanged since the import of {ZONE}")
    else:
        # Generated/VegetationWorld/ is this builder's alone: clear it on disk before any of its packages is loaded (the
        # editor's asset deletion leaves referenced foliage types behind), then let the registry forget them
        if out_dir.exists():
            shutil.rmtree(out_dir)
        u.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([FOLDER], True)
        found, copied = collect(veg, copies)
        index = build(veg, found, copied)
        index_path.write_text(json.dumps(index, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        files = {p.relative_to(out_dir).as_posix(): sha(p) for p in package_files()}
        stamp_path.write_text(json.dumps({"inputs": wanted, "files": files}, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        counts = {k: v["instances"] for k, v in index["meshes"].items()}
        u.log(f"LUNDEN_VEGETATION_BUILD {TARGET}: {len(found)} instances in {len(index['meshes'])} foliage types {counts}; "
              f"{len(copied)} hedge copies {[h['id'] for h, _, _ in copied]}; trunk collision {index.get('trunkCollision')}; "
              f"hedge collision {sum(index.get('hedgeCollision', {}).values())} boxes; "
              f"{len(files)} packages")
    foliage_usage()
    u.log("LUNDEN_VEGETATION_BUILD_OK")


main([a for a in sys.argv[1:] if a])
