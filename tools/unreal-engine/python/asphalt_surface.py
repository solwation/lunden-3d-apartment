"""#2843: source aggregate for asphalt and repair patches before litter, frost, snow and rain.

#2868, #2571: the web's street wear (src/streetwear.js) on the roads and the zebra crossings, with STREET_WEAR's numbers from
profile.json. UV1 is the lane frame: metres across the centre line, half the road's width (export-scene.js plainGeometry).
"""
import hashlib
import json
from pathlib import Path

import unreal as u

import ground_litter

SOURCE = Path(__file__).resolve().parents[1] / "asphalt-textures"
PROFILE = json.loads((SOURCE / "profile.json").read_text(encoding="utf-8"))
TEXTURES = {"AggregateColour": ground_litter.FOLDER + "/T_LundenAsphaltColour",
            "AggregateSurface": ground_litter.FOLDER + "/T_LundenAsphaltSurface",
            "CrackMap": ground_litter.FOLDER + "/T_LundenAsphaltCracks"}  # #2868: read texel by texel


def texture_specs():
    specs = {}
    for pin, path in TEXTURES.items():
        colour, cracks = pin == "AggregateColour", pin == "CrackMap"
        data = (SOURCE / ("Colour.png" if colour else "Cracks.png" if cracks else "Surface.png")).read_bytes()
        # The source PNGs are checked pixel-for-pixel by export-asphalt-textures.mjs --check.
        # Colour quantization in a 4x4 compression block is visible at this scale. Keep both maps' source precision.
        compression = u.TextureCompressionSettings.TC_EDITOR_ICON
        specs[path] = (data, hashlib.sha256(data).hexdigest(), colour, cracks, not cracks, compression)
    return specs


# scalar parameters of M_LundenAsphalt: a repair patch, a worn road, a zebra crossing's paint
PARAMETERS = {"AsphaltPatch": 0.0, "RoadWear": 0.0, "ZebraPaint": 0.0}
PAINT = (0.8550, 0.8550, 0.8228, 0.7)  # src/street.js: #eeeeea (linear), roughness 0.7


def n(value):
    return f"{float(value):.4f}"


def helpers():
    """src/streetwear.js commonGLSL; the pixel's size comes in (no derivative inside a branch, also right with Nanite)."""
    k = PROFILE["wear"]["tracks"]
    return f"""struct RoadWearLib {{
  float hash(float2 p) {{ return frac(sin(dot(p, float2(41.37, 289.13))) * 43758.5453); }}
  float noise(float2 p) {{ float2 i = floor(p), u = frac(p); u = u * u * (3.0 - 2.0 * u);
    return lerp(lerp(hash(i), hash(i + float2(1.0, 0.0)), u.x), lerp(hash(i + float2(0.0, 1.0)), hash(i + float2(1.0, 1.0)), u.x), u.y); }}
  float2 track(float2 frame, float sigma) {{
    float hw = frame.y, a = abs(frame.x);
    if (hw < 0.5 || a >= hw) return float2(0.0, 0.0);
    float lane = hw * 2.0 >= {n(k['twoLanes'])} ? hw * 0.5 : 0.0;
    float u = lane > 0.0 ? abs(a - lane) : a;
    float d = (u - {n(k['gauge'])}) / sigma, c = u / {n(k['oilSigma'])};
    return float2(exp(-d * d), exp(-c * c)); }}
  float stroke(float d, float w, float px) {{ px = max(px, 1e-5); return saturate(0.5 + (0.5 * w - abs(d)) / px) * saturate(w / px); }}
}} road;"""


def wear():
    """src/streetwear.js asphaltGLSL: wheel tracks, scattered cracks (some sealed) and the crack along the road's edge."""
    w = PROFILE["wear"]
    t, c, e = w["tracks"], w["cracks"], w["edge"]
    return f"""if (RoadWear > 0.5) {{
  float2 tr = road.track(RoadFrame, {n(t['sigma'])});
  float vary = {n(1 - t['vary'])} + {n(2 * t['vary'])} * road.noise(P / {n(t['scale'])} + 3.1);
  asphalt.rgb *= 1.0 - ({n(t['dark'])} * tr.x + {n(t['oil'])} * tr.y) * vary;
  asphalt.a *= 1.0 - {n(t['polish'])} * tr.x * vary;
  int2 cell = int2(floor(P / {n(c['cell'])}));
  int2 texel = cell + {PROFILE['crackCells'] // 2};
  float4 crack = all(texel >= 0) && all(texel < {PROFILE['crackCells']}) ? round(CrackMap.Load(int3(texel, 0)) * 255.0) : 0.0;
  if (crack.r > 0.0) {{
    bool isSealed = crack.r >= 128.0;
    float2 mid = (float2(cell) + crack.gb / 255.0) * {n(c['cell'])};
    float ang = crack.a / 255.0 * 6.2832;
    float2 dir = float2(cos(ang), sin(ang)), side = float2(-dir.y, dir.x), q = P - mid;
    float s = dot(q, dir), off = dot(q, side), px = abs(dot(Px, side)) + abs(dot(Py, side));
    float len = 0.5 * lerp({n(c['length'][0])}, {n(c['length'][1])}, (crack.r - (isSealed ? 128.0 : 1.0)) / 126.0);
    off += 0.07 * sin(s * 2.3 + ang * 7.0) + 0.03 * sin(s * 7.9 + ang * 13.0) + 0.012 * sin(s * 23.0);
    float body = 1.0 - smoothstep(len * 0.6, len, abs(s));
    if (body > 0.0) {{
      if (isSealed) {{
        float seal = road.stroke(off, {n(c['sealWidth'])}, px) * (1.0 - smoothstep(len, len + 0.25, abs(s)));
        asphalt.rgb *= 1.0 - {n(1 - c['sealDark'])} * seal;
        asphalt.a = lerp(asphalt.a, roughness * {n(c['sealRough'])}, seal);
      }} else asphalt.rgb *= 1.0 - {n(c['dark'])} * road.stroke(off, {n(c['width'])} * (0.35 + 0.65 * body), px) * body;
    }}
  }}
  float hw = RoadFrame.y;
  if (hw > 0.5) {{
    float off = abs(RoadFrame.x) - (hw - {n(e['inset'])}) + {n(e['wave'])} * (road.noise(P * 0.45) - 0.5) + 0.02 * sin(dot(P, float2(3.1, 2.3)));
    float present = smoothstep({n(1 - e['share'])}, {n(1 - e['share'] + 0.06)}, road.noise(P * 0.09 + 11.0));
    asphalt.rgb *= 1.0 - {n(e['dark'])} * present * road.stroke(off, {n(e['width'])}, framePx);
  }}
}}"""


def paint():
    """src/streetwear.js paintGLSL: the crossing's bars flake where the wheels run; here to the real asphalt below them."""
    k = PROFILE["wear"]["paint"]
    r, g, b, rough = PAINT
    return f"""if (ZebraPaint > 0.5) {{
  float tr = road.track(RoadFrame, {n(k['sigma'])}).x;
  float flake = road.noise(P * 7.0) * 0.55 + road.noise(P * 23.0 + 5.0) * 0.3 + road.noise(P * 61.0 + 9.0) * 0.15;
  float edge = {n(k['base'])} + {n(k['track'])} * tr;
  float worn = 1.0 - smoothstep(edge - {n(k['edge'])}, edge + {n(k['edge'])}, flake);
  asphalt = lerp(float4(float3({r}, {g}, {b}) * (0.94 + 0.06 * flake), {rough}), float4(asphalt.rgb, {n(k['rough'])}), worn);
}}"""


def base_code():
    p = PROFILE
    x, y, z, w = p["broadScale"]
    return f"""{helpers()}
float2 P = WorldCm.xy * 0.01, Px = ddx(P), Py = ddy(P);
float framePx = fwidth(RoadFrame.x);
float2 metres = ZebraPaint > 0.5 ? P : UV;
float2 uv = metres / {p['tile']};
float3 stones = Texture2DSample(AggregateColour, AggregateColourSampler, uv).rgb;
float roughness = Texture2DSample(AggregateSurface, AggregateSurfaceSampler, uv).g;
float broad = sin(dot(metres, float2({x}, {y}))) * sin(dot(metres, float2({z}, {w})) + 1.7);
float tone = lerp(1.0 + {p['broadStrength']} * broad, {p['patchTone']}, AsphaltPatch);
float4 asphalt = float4(stones * tone, roughness * lerp(1.0, {p['patchRoughness']}, AsphaltPatch));
{wear()}
{paint()}
return asphalt;"""
