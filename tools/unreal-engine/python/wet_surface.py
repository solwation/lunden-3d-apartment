"""#2798: the web's rain on the imported glTF surfaces (src/wetsurface.js wetSurface, src/wetground.js wetGround) for the
material copies import_world.py re-parents Interchange's own instances onto (build_materials.py graph `gltf-wet`, and the
`wet` option of a `gltf-frost` copy).

The ground masters' LundenWet step (python/wet_ground.py, #2611) knows the kinds asphalt, paving, gravel, road paint, brick,
render and roof. Everything the web wets with an imported glTF material stayed dry: the parked cars' paint and trim, the
benches' and the pergola's wood, the rails, cappings and sheet metal, the render and the brick pilasters that keep
Interchange's instance, the backdrops' access roads and paths, and a few ground strips without a hand-made material. This
module writes the same step for those copies:

- `LundenWet` over WetKind 1…10: wet_ground.KINDS (the same indices as the ground masters' WetKind) and car, wood, metal
  (src/config.js WET_SURFACE.kinds, tools/unreal-engine/wet-surface-params.json from tests/wet-ground-fixture.mjs). The
  car paint also gets the web's dropwise beads: where world value noise at `drops.scale` lies over 0.5, `drops` (0.4) of a
  glossier `drops.rough` under wet². The kind is the copy's scalar parameter WetKind: the frost copies keep their own
  (car, wood) as its default; the shared copies (`"wet": true`: gltf-wet, and the #2783 snow-cap copies) are dry by default
  and take it per instance from material-map.json `instanceOverrides.wetKinds`.
- `LundenWetSky`: the web's explicit sky reflection on the film (wetSkyAdd: the daycycle gradient x Fresnel x shine x wet²;
  in the puddles of a ground kind as wet_ground's), added to the copy's own emissive in display units, since the world has
  no engine reflections (#2424).
Not carried: the rain rings and splashes (#2799, ground masters only) and the web's own sky uniform smoothing; the copies
use the vertex normal (a glTF normal map is not bent), turned towards the eye on a two-sided face seen from behind as the
web's faceDirection does (otherwise the back of a rail slat would mirror the sky at full Fresnel). The ground masters' code (wet_ground.py, hashed into the lighting
receipt) is unchanged: this module builds its own text from the same helpers.
"""
import json
from pathlib import Path

import wet_ground as wg

REPO = Path(__file__).resolve().parents[3]
SURFACE = json.loads((REPO / "tools/unreal-engine/wet-surface-params.json").read_text(encoding="utf-8"))
KINDS = wg.KINDS + ("car", "wood", "metal")  # WetKind 1…10 (1…7 as on the ground masters; 0: stays dry)
INPUTS = ("Base", "WorldCm", "Normal", "Wet", "WetPool", "SnowCover", "WetKind")
SKY_INPUTS = INPUTS[1:] + ("EyeVector", "SunDir", "Overcast")
WEATHER_NAMES = ("Wet", "WetPool", "SunDir", "Overcast")  # MPC_LundenWeather
DESCRIPTION = "LundenWet"
SKY_DESCRIPTION = "LundenWetSky"
PARAMETER = "WetKind"
f = wg.f


def kind_index(name):
    """The WetKind value of a kind name (KINDS index + 1); `True` (a copy whose instances each get their kind from
    material-map.json `instanceOverrides.wetKinds`) is 0: dry unless listed."""
    return 0.0 if name is True else float(KINDS.index(name) + 1)


def kind_of(name):
    return SURFACE["kinds"].get(name) or wg.kind_of(name)


def pick(key, default=0.0):
    """A ternary chain over WetKind for one number of every kind (wet_ground.pick over the longer list)."""
    values = [kind_of(k).get(key, default) for k in KINDS]
    text = f(values[-1])
    for i in range(len(KINDS) - 2, -1, -1):
        text = f"(WetKind < {i + 1.5:.1f} ? {f(values[i])} : {text})"
    return text


def _prelude():
    """wet_ground._prelude over this module's kinds: the film w and the puddle mask wetP."""
    q = wg.PARAMS["puddle"]
    return f"""{wg.FACE}if (Wet <= 0.0 || WetKind < 0.5) return {{ZERO}};
float wetBare = 1.0 - saturate((SnowCover - 0.08) / 0.32);
float w = min(1.0, Wet) * wetBare, pool = WetPool * wetBare;
if (w <= 0.0) return {{ZERO}};
float3 W = WorldCm * 0.01;
float3 n = normalize(Normal);
float wetPud = {pick('puddles')};
float wetP = 0.0;
if (wetPud > 0.0 && pool > 0.0) {{
  float n0 = 0.0, n1 = 0.0;
  {wg._noise('n0', f'W.xy / {f(q["scale"][0])}')}
  {wg._noise('n1', f'W.xy / {f(q["scale"][1])} + 17.3')}
  float wetT = 1.0 - wetPud * pool;
  wetP = smoothstep(wetT, wetT + {f(q['edge'])}, n0 * 0.68 + n1 * 0.32) * smoothstep({f(q['flat'][0])}, {f(q['flat'][1])}, wetFlat);
}}
"""


def hlsl():
    """The LundenWet node of the glTF copies (float4 Base = rgb + roughness in, the same out): wet_ground.hlsl's step over
    KINDS, plus the web's beads on car paint (wetSurfaceGLSL `drops`, before the kind's own roughness)."""
    q, s, d = wg.PARAMS["puddle"], wg.PARAMS["streak"], SURFACE["drops"]
    return (f"float4 o = Base;\n" + _prelude().replace("{ZERO}", "o") + f"""float d = lerp(1.0, {pick('dark', 1.0)}, min(1.0, w * 1.6)) * lerp(1.0, {f(q['dark'])}, wetP);
float wetStreak = {pick('streak')};
if (wetStreak > 0.0) {{
  float wall = smoothstep({f(s['wall'][0])}, {f(s['wall'][1])}, abs(n.z));
  if (wall > 0.0) {{
    float sn = 0.0;
    {wg._noise('sn', f"float2((W.x + W.y) * {f(s['cols'])}, W.z / {f(s['stretch'])} + (W.x - W.y) * 0.05)")}
    d *= 1.0 - wetStreak * wall * smoothstep(0.55, 0.85, sn) * smoothstep({f(s['wet'])}, 1.0, w);
  }}
}}
o.rgb *= d;
float wetDrops = {pick('drops')};
if (wetDrops > 0.0) {{
  float dn = 0.0;
  {wg._noise('dn', f"float2(W.x, W.y + W.z) / {f(d['scale'])}")}
  o.a = lerp(o.a, min(o.a, {f(d['rough'])}), step(0.5, dn) * wetDrops * w * w);
}}
o.a = lerp(o.a, min(o.a, {pick('rough', 1.0)}), w * w);
o.a = lerp(o.a, {f(q['rough'])}, wetP);
return o;""")


def sky_hlsl():
    """The LundenWetSky node of the glTF copies (float3, before the display gain): wet_ground.sky_hlsl over KINDS with the
    vertex normal (no rain rings)."""
    p, sky = wg.PARAMS["palette"], wg.PARAMS["sky"]
    ground = len(wg.GROUND) + 0.5
    return (_prelude().replace("{ZERO}", "float3(0.0, 0.0, 0.0)") + f"""float sun = SunDir.z;
float day = smoothstep(-0.08, 0.18, sun);
float oc = saturate(Overcast);
float glow = (1.0 - smoothstep(0.0, 0.35, abs(sun))) * smoothstep(-0.15, 0.05, sun);
float3 horizon = lerp({wg._vec(p['nightHorizon'])}, {wg._vec(p['dayHorizon'])}, day);
horizon = lerp(horizon, {wg._vec(p['duskHorizon'])}, glow * 0.6);
horizon = lerp(horizon, {wg._vec(p['overcast'])} * (0.2 + 0.8 * day), oc * 0.7);
float3 zenith = lerp({wg._vec(p['nightZenith'])}, {wg._vec(p['dayZenith'])}, day);
zenith = lerp(zenith, {wg._vec(p['overcast'])} * (0.15 + 0.85 * day), oc * 0.85);
float3 V = normalize(EyeVector);
n = dot(n, V) < 0.0 ? -n : n;  // a two-sided face seen from behind: the web's faceDirection flip
float3 R = reflect(-V, n);
float3 skyC = lerp(horizon, zenith, sqrt(saturate(R.z)));
float facing = pow(1.0 - saturate(dot(n, V)), 5.0);
if (WetKind < {ground:.1f}) return skyC * (0.02 + 0.98 * facing) * ({f(sky['film'])} * w * w * (1.0 - wetP) + {f(sky['pool'])} * wetP);
return skyC * (0.04 + 0.96 * facing) * {pick('shine')} * w * w;""")

