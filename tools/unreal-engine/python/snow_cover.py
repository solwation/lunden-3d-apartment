"""#2609: the web's snow cover (src/snowcover.js, src/snowground.js, the roof switch in src/seasons.js) for the Unreal materials.

The numbers come from tools/unreal-engine/snow-params.json, which tools/unreal-engine/tests/snow-cover-fixture.mjs writes from
src/config.js (SNOW_COVER, SEASON.snowMonths, SEASON.snow) and checks without --write.

- The cover lives in the season collection MPC_LundenVegetation (`SnowCover` 0…1, `SnowLies` 0/1), beside the `Month` the
  ground masters already read: M_LundenTiled reads two collections already (the engine's limit), so a third is not possible.
  BP_LundenRealWeather (build_real_weather.py) writes both every tick. `ensure_collection` adds the two parameters to the
  committed collection without touching Month's GUID (#2408).
- `LundenSnow`, a Custom node after each ground master's own (M_LundenTiled, M_LundenGrass, M_LundenGravel), is the web's
  snowGround step in its desktop form: the class's hold spread by two octaves of world-xz value noise and lowered by the
  shelter map (#2782: R under the crowns and along the north facades, G the plough ridge along the road edges, which also
  greys the snow) against the cover, on faces whose normal points up (SNOW_COVER.up), mixing in the snow colour and
  roughness. The map is the export's measurements.json site.snowShelter (src/snowground.js shelterData), imported as
  T_LundenSnowShelter (linear, uncompressed, clamped, bilinear, no mips: the web's DataTexture). Instance parameter `SnowHold` (the class's
  SNOW_COVER.hold; below 0: no snow) and `SnowRoof` (1: the web's whole-material roof switch, SEASON.snow.roof while snow
  lies, the canvas pattern gone, roughness kept), `SnowWhole` (1: the same switch to SEASON.snow.ground: #2784, the web's
  main terrain, src/grass.js's `bed` lawn variant with the river banks) and `SnowCap` (1: the thin cap of #2783 instead).
"""
import base64
import json
import re
from pathlib import Path

import unreal as u

REPO = Path(__file__).resolve().parents[3]
PARAMS = json.loads((REPO / "tools/unreal-engine/snow-params.json").read_text(encoding="utf-8"))
COLLECTION = "/Game/Lunden/Seasons/MPC_LundenVegetation"
NAMES = ("SnowCover", "SnowLies")
INPUTS = ("Base", "WorldCm", "Normal", "SnowCover", "SnowLies", "SnowHold", "SnowRoof", "ShelterMap", "SnowCap", "SnowWhole")
# #2783: the thin snow cap (src/snowcap.js) as its own node on generated glTF copies, with the amount as an extra output
CAP_INPUTS = ("Base", "WorldCm", "Normal", "SnowCover")
CAP_DESCRIPTION = "LundenSnowCap"
CAP_AMOUNT = "CapA"
SHELTER = "/Game/Lunden/Materials/Textures/T_LundenSnowShelter"
DESCRIPTION = "LundenSnow"
MASTER_HOLD = {"tiled": -1.0, "grass": PARAMS["hold"]["grass"], "gravel": PARAMS["hold"]["gravel"]}


def linear(hex_text):
    """sRGB #rrggbb → linear (THREE.Color does the same for a hex colour)."""
    out = []
    for i in (1, 3, 5):
        c = int(hex_text[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def f(x):
    return f"{float(x):.4f}"


def hlsl(cls=None):
    """The LundenSnow node's code (float4 Base = rgb + roughness in, the same out). `cls` (#2784: car) takes that class's
    SNOW_COVER.upBy slope range instead of SNOW_COVER.up."""
    p = PARAMS
    up = p.get("upBy", {}).get(cls, p["up"]) if cls else p["up"]
    snow, roof, ridge, box = linear(p["color"]), linear(p["roof"]), linear(p["ridge"]["color"]), p["shelterMap"]
    ground = linear(p["ground"])
    return f"""float4 o = Base;
if (SnowRoof > 0.5) {{
  if (SnowLies > 0.5) o.rgb = float3({', '.join(map(f, roof))});
  return o;
}}
if (SnowWhole > 0.5) {{
  if (SnowLies > 0.5) o.rgb = float3({', '.join(map(f, ground))});
  return o;
}}
if (SnowCap > 0.5) {{
{cap_body()}
  return o;
}}
if (SnowHold < 0.0 || SnowCover <= 0.0) return o;
float snowUp = smoothstep({f(up[0])}, {f(up[1])}, normalize(Normal).z);
if (snowUp <= 0.0) return o;
float2 snowW = WorldCm.xy * 0.01;
float snowNz = 0.0;
for (int i = 0; i < 2; i++) {{
  float2 q = i == 0 ? snowW / {f(p['scale'][0])} : snowW / {f(p['scale'][1])} + 7.3;
  float2 c = floor(q), t = frac(q);
  t = t * t * (3.0 - 2.0 * t);
  float a = frac(sin(dot(c, float2(127.1, 311.7))) * 43758.5453);
  float b = frac(sin(dot(c + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
  float d = frac(sin(dot(c + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  float e = frac(sin(dot(c + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  snowNz += lerp(lerp(a, b, t.x), lerp(d, e, t.x), t.y) * (i == 0 ? 0.6 : 0.4);
}}
float2 snowUV = (snowW - float2({f(box['x0'])}, {f(box['z0'])})) / {f(box['width'])};
float2 snowSh = Texture2DSampleLevel(ShelterMap, ShelterMapSampler, snowUV, 0.0).rg;
float snowHold = clamp(SnowHold + (snowNz - 0.5) * {f(p['noise'])} - snowSh.x * {f(p['shelter'])} - snowSh.y * {f(p['ridge']['hold'])}, 0.0, 0.9);
float snowA = smoothstep(snowHold - 0.04, snowHold + 0.05, SnowCover) * snowUp;
float3 snowC = lerp(float3({', '.join(map(f, snow))}), float3({', '.join(map(f, ridge))}), snowSh.y * {f(p['ridge']['mix'])});
o.rgb = lerp(o.rgb, snowC, snowA);
o.a = lerp(o.a, {f(p['rough'])}, snowA);
return o;"""


def cap_body(amount=False):
    """#2783: src/snowcap.js snowCapGLSL on `o` (rgb + roughness): on = min(1, SnowCover x gain) (snowCapOn; the calendar's
    cover is 1 in the snow months, as the web's switch without a cover driver), the world normal's up share, a world-xz
    noise thinning it; with `amount` the mix amount goes to CAP_AMOUNT (the web mixes the metalness to 0 under it)."""
    c = PARAMS["cap"]
    out = f"\n  {CAP_AMOUNT} = capA;" if amount else ""
    code = f"""float capOn = saturate(SnowCover * {f(c['gain'])});
float capUp = smoothstep({f(c['up'][0])}, {f(c['up'][1])}, normalize(Normal).z);
if (capOn > 0.0 && capUp > 0.0) {{
  float2 q = WorldCm.xy * 0.01 / {f(c['scale'])};
  float2 cc = floor(q), t = frac(q);
  t = t * t * (3.0 - 2.0 * t);
  float a = frac(sin(dot(cc, float2(127.1, 311.7))) * 43758.5453);
  float b = frac(sin(dot(cc + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
  float d = frac(sin(dot(cc + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  float e = frac(sin(dot(cc + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  float capA = capOn * capUp * {f(c['strength'])} * (1.0 - {f(c['patch'])} * (1.0 - lerp(lerp(a, b, t.x), lerp(d, e, t.x), t.y)));
  o.rgb = lerp(o.rgb, float3({', '.join(map(f, linear(c['color'])))}), capA);
  o.a = lerp(o.a, {f(c['rough'])}, capA);{out}
}}"""
    return "\n".join("  " + line for line in code.splitlines())


def cap_hlsl():
    """The LundenSnowCap node's code (#2783, generated glTF copies): float4 Base in and out, CapA the amount."""
    return f"{CAP_AMOUNT} = 0.0;\nfloat4 o = Base;\n" + cap_body(True) + "\nreturn o;"


def instance_params(surface):
    """The snow parameters an instance of the given web surface class gets ({} when the master's default holds)."""
    if surface == "roof":
        return {"SnowRoof": 1.0}
    if surface in PARAMS["hold"]:
        return {"SnowHold": float(PARAMS["hold"][surface])}
    return {}


def texture_specs(measurements):
    """{T_LundenSnowShelter: (png bytes, texel hash, sRGB, clamp, mips, compression)} for ground_litter.build_textures (#2782)."""
    sh = measurements.get("site", {}).get("snowShelter")
    if not sh:
        raise RuntimeError("Re-export the world: measurements.json has no site.snowShelter (#2782)")
    box, want = sh["box"], PARAMS["shelterMap"]
    if sh["size"] != want["size"] or abs(box["x0"] - want["x0"]) > 1e-6 or abs(box["z0"] - want["z0"]) > 1e-6 \
            or abs(box["x1"] - box["x0"] - want["width"]) > 1e-6:
        raise RuntimeError(f"site.snowShelter's box {box} / size {sh['size']} differs from snow-params.json {want}: re-run the "
                           "snow fixture (--write) and the export")
    return {SHELTER: (base64.b64decode(sh["png"]), sh["hash"], False, True, False,
                      u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)}


def _ids(asset):
    out = {}
    for p in asset.get_editor_property("scalar_parameters"):
        g = re.search(r"Id=([0-9A-F]{32})", p.export_text())
        out[str(p.get_editor_property("parameter_name"))] = g.group(1) if g else None
    return out


def ensure_collection(check=False, names=NAMES):
    """Add `names` (SnowCover and SnowLies; #2610 FrostCover) at default 0 to the season collection, keeping every existing
    parameter's GUID."""
    assets = u.EditorAssetLibrary
    asset = assets.load_asset(COLLECTION) if assets.does_asset_exist(COLLECTION) else None
    if asset is None:
        raise RuntimeError(COLLECTION + " is missing: run build_seasons.py first")
    before = _ids(asset)
    missing = [n for n in names if n not in before]
    if not missing:
        return asset
    if check:
        raise RuntimeError(f"{COLLECTION} has no {missing} yet: run build_materials.py (#2609, #2610)")
    params = list(asset.get_editor_property("scalar_parameters"))
    for name in missing:
        p = u.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", 0.0)
        params.append(p)
    asset.set_editor_property("scalar_parameters", params)
    after = _ids(asset)
    changed = [n for n, g in before.items() if after.get(n) != g]
    if changed:
        raise RuntimeError(f"Adding {missing} changed the GUIDs of {changed} in {COLLECTION}; not saved")
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {COLLECTION} (is its .uasset locked with git lfs lock?)")
    u.log(f"LUNDEN_SNOW_COLLECTION added {missing} to {COLLECTION}")
    return asset
