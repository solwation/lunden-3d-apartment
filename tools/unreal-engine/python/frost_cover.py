"""#2610: the web's hoar frost (src/frost.js) for the Unreal materials and the real weather.

The numbers come from tools/unreal-engine/frost-params.json, which tools/unreal-engine/tests/frost-cover-fixture.mjs writes from
src/config.js FROST and checks without --write.

- The cover lives in the season collection MPC_LundenVegetation (`FrostCover` 0…1) beside `Month`, `SnowCover` and
  `SnowLies`, for the same reason as the snow (#2609): M_LundenTiled already reads two collections, the engine's limit.
  BP_LundenRealWeather (build_real_weather.py: FrostTarget, UpdateFrost) writes it every tick.
- #2792: the parked cars' paint (`car`) and glass (`glass`, also on the sides) outdoors and the bus-stop and courtyard
  benches (`wood`) keep their Interchange instances, re-parented by import_world.py (material-map.json `instanceOverrides`)
  onto generated copies of the glTF master (build_materials.py graph `gltf-frost`) that run the same step on the copy's base
  colour and roughness (hlsl(GLTF_KINDS, amount=True)) and lerp its metallic to 0 by the extra output FrostA, as the web.
- `LundenFrost`, a Custom node after the #2609 `LundenSnow` step of M_LundenGrass (kind grass) and M_LundenTiled (kind roof
  where the instance is a roof, `SnowRoof` 1; nothing elsewhere), is the web's frost fragment step in its phone (`lite`)
  form: a whitish, grained film on faces that look up (FROST.kinds[kind].up), patchy by two octaves of world-xz value noise
  skewed by the height (frostP), against the cover, mixing in FROST.color and the kind's roughness. No shelter texture
  (the web's desktop grass keeps frost longer under crowns and along north facades). The kind comes from the graph, so the
  instances in material-map.json need no new parameters.
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PARAMS = json.loads((REPO / "tools/unreal-engine/frost-params.json").read_text(encoding="utf-8"))
NAMES = ("FrostCover",)
INPUTS = ("Base", "WorldCm", "Normal", "FrostCover", "Kind")
DESCRIPTION = "LundenFrost"
KINDS = ("grass", "roof")  # Kind 1, 2 (0: none)
MASTERS = {"grass": "grass", "tiled": "roof"}  # graph → kind (tiled: only where SnowRoof is 1)
# #2792: the parked cars' paint and glass and the benches, on generated copies of Interchange's glTF master
# (build_materials.py graph `gltf-frost`, material-map.json `instanceOverrides`): Kind 1, 2, 3 of their own node code,
# which also gives the frost amount as the extra output FrostA (the web mixes the metalness to 0 under the film).
GLTF_KINDS = ("car", "glass", "wood")
AMOUNT = "FrostA"


def linear(hex_text):
    """sRGB #rrggbb → linear (THREE.Color does the same for a hex colour)."""
    out = []
    for i in (1, 3, 5):
        c = int(hex_text[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return out


def f(x):
    return f"{float(x):.4f}"


def choose(values):
    """HLSL choosing values[Kind - 1] (Kind 1…n): `Kind < 1.5 ? a : b` for two kinds, nested for more."""
    out = f(values[-1])
    for i in range(len(values) - 2, -1, -1):
        out = f"Kind < {i + 1.5:g} ? {f(values[i])} : {out}"
    return out


def hlsl(kinds=KINDS, amount=False):
    """The LundenFrost node's code (float4 Base = rgb + roughness in, the same out); src/frost.js frostGLSL (lite).
    `kinds` are Kind 1…n; with `amount` the node also writes the frost amount 0…1 to its extra output FrostA (#2792)."""
    p = PARAMS
    kinds = [p["kinds"][k] for k in kinds]
    pick = lambda key: choose([k[key] for k in kinds])  # noqa: E731
    up0 = choose([k["up"][0] for k in kinds])
    up1 = choose([k["up"][1] for k in kinds])
    code = f"""float4 o = Base;
if (FrostCover <= 0.0 || Kind < 0.5) return o;
float frostUp = max({pick('side')}, smoothstep({up0}, {up1}, normalize(Normal).z));
if (frostUp <= 0.0) return o;
float3 frostW = WorldCm * 0.01;
float2 frostP = frostW.xy + float2(frostW.z * 0.7, frostW.z * 0.4);
float frostN[3];
for (int i = 0; i < 3; i++) {{
  float2 q = i == 0 ? frostP / {f(p['scale'][0])} : i == 1 ? frostP / {f(p['scale'][1])} + 3.1 : frostP / {f(p['grain'])};
  float2 c = floor(q), t = frac(q);
  t = t * t * (3.0 - 2.0 * t);
  float a = frac(sin(dot(c, float2(127.1, 311.7))) * 43758.5453);
  float b = frac(sin(dot(c + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
  float d = frac(sin(dot(c + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  float e = frac(sin(dot(c + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  frostN[i] = lerp(lerp(a, b, t.x), lerp(d, e, t.x), t.y);
}}
float frostH = clamp(0.5 + (frostN[0] * 0.6 + frostN[1] * 0.4 - 0.5) * {f(p['noise'])}, 0.05, 0.95);
float frostA = smoothstep(frostH - 0.12, frostH + 0.12, FrostCover * 1.15 - 0.1 * (1.0 - FrostCover)) * frostUp * ({pick('strength')});
if (frostA <= 0.0) return o;
float frostG = frostN[2];
frostA = clamp(frostA * (0.8 + 0.4 * frostG), 0.0, 1.0);
o.rgb = lerp(o.rgb, float3({', '.join(map(f, linear(p['color'])))}) * (0.92 + 0.12 * frostG), frostA);
o.a = lerp(o.a, {pick('rough')}, frostA);
return o;"""
    if amount:  # the extra output is written before any return
        code = f"{AMOUNT} = 0.0;\n" + code.replace("o.a = lerp(", f"{AMOUNT} = frostA;\no.a = lerp(")
    return code


def ensure_collection(check=False):
    """Add FrostCover (default 0) to the season collection, keeping every existing parameter's GUID (python/snow_cover.py)."""
    import snow_cover
    return snow_cover.ensure_collection(check, NAMES)
