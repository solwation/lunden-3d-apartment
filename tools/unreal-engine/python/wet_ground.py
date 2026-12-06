"""#2611: the web's wet ground and wet surfaces (src/wetground.js, src/wetsurface.js) for the Unreal sky and materials.

The numbers come from tools/unreal-engine/wet-params.json, which tools/unreal-engine/tests/wet-ground-fixture.mjs writes from
src/config.js (WET_GROUND, WET_SURFACE) and daycycle.js skyGradientPalette, and checks without --write.

- BP_LundenSky's `StepWet(Wet, Pool, Dh, Falling, Daylight, Overcast, Temp)` is src/wetground.js wetStep: the film `Wet` and
  the puddles `Pool` (0…1) after `Dh` game hours of rain or hail `Falling` (0…1), drying faster in sun (daylight × clear sky)
  and warmth. The sky's Tick feeds it the clock's game hours (seconds × TimeScale), its Rain, Daylight and overcast and its
  `Temperature` (10 °C, the web's weather.temp ?? 10, unless something writes it), and publishes `Wet` and `WetPool` in
  MPC_LundenWeather.
- `LundenWet`, a Custom node after the ground masters' snow / frost steps (M_LundenTiled, M_LundenGravel), is the fragment
  step of wetGround (asphalt, paving, gravel, road paint: darker, glossier, puddles where world-xz value noise is under the
  pool level on flat ground) and wetSurface (brick, render, roof: darker, glossier, faint run streaks on walls). The kind
  comes from the instance parameter `WetKind` (KINDS index + 1; 0: stays dry, so indoor tiles and the sheltered patio
  paving under the balcony keep dry, as the web's sheltered paving does); the gravel master is always gravel. Lying snow
  fades it out (the web's `bare`).
- `LundenWetSky` is the web's explicit sky reflection on the film and in the puddles (uWetHorizon / uWetZenith, daycycle.js's
  gradient for the sky's daylight and overcast), added as emissive in display units (python/river_material.py
  display_gain): the authored world has no engine reflections (#2424), so the low roughness alone would show nothing.
- #2799: the web's rain rings and splashes (#2119, src/wetground.js rippleGLSL, RAIN_RIPPLES): BP_LundenSky's
  `StepRipple(Ripple, Rain, Hail, On, Dt)` is rippleStep (the rain that rings the puddles, eased over `fade` real seconds;
  rain only, not hail or snow; 0 at once when there is nothing to ring), run on Tick's DeltaSeconds and published as
  `Ripple` in MPC_LundenWeather. `LundenWetRipple` bends the vertex normal by the web's two offset grids of expanding drop
  rings in the puddles and its small flashing splashes on the film (same hashes, cells and timing in web metres, the
  clock the material Time wrapped at `wrap` s), faded out with the view distance as on the web. Like the web's bent lit
  normal it feeds the material's normal (World → Tangent), so the sun and sky light show them, and `LundenWetSky`
  reflects the sky in it (`Bent`). Not carried: the splashes' lower roughness.
Not ported here (follow-up): car paint, wood and metal (Interchange instances), the backdrop facades and roofs, and the
web's spin-up of the last 12 hours of weather on a clock jump.
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PARAMS = json.loads((REPO / "tools/unreal-engine/wet-params.json").read_text(encoding="utf-8"))
KINDS = ("asphalt", "paving", "gravel", "paint", "brick", "render", "roof")  # WetKind 1…7 (0: dry)
GROUND = ("asphalt", "paving", "gravel", "paint")  # wetGround kinds (the rest are wetSurface kinds)
WEATHER_NAMES = ("Wet", "WetPool", "SunDir", "Overcast", "Ripple")  # MPC_LundenWeather: what the two nodes read
CALENDAR_NAMES = ("SnowCover",)
INPUTS = ("Base", "WorldCm", "Normal", "Wet", "WetPool", "SnowCover", "WetKind")
SKY_INPUTS = INPUTS[1:] + ("EyeVector", "SunDir", "Overcast", "Bent")  # #2799: Bent = LundenWetRipple's normal
RIPPLE_INPUTS = INPUTS[1:] + ("Ripple", "RainTime", "EyeCm")  # #2799: LundenWetRipple
RIPPLE_DESCRIPTION = "LundenWetRipple"
RIPPLES = PARAMS["ripples"]  # #2799: src/config.js RAIN_RIPPLES (#2119)
DESCRIPTION = "LundenWet"
SKY_DESCRIPTION = "LundenWetSky"
MASTER_KIND = {"tiled": 0.0, "gravel": float(KINDS.index("gravel") + 1)}  # graph → the master's WetKind default
FUNCTION = "StepWet"
RIPPLE_FUNCTION = "StepRipple"  # #2799


def f(x):
    return f"{float(x):.4f}"


def kind_of(name):
    return PARAMS["kinds"].get(name) or PARAMS["surface"][name]


def pick(key, default=0.0):
    """A ternary chain over WetKind for one number of every kind."""
    values = [kind_of(k).get(key, default) for k in KINDS]
    text = f(values[-1])
    for i in range(len(KINDS) - 2, -1, -1):
        text = f"(WetKind < {i + 1.5:.1f} ? {f(values[i])} : {text})"
    return text


def _noise(target, point):
    return f"""{{
  float2 nq = {point};
  float2 nc = floor(nq), nt = frac(nq);
  nt = nt * nt * (3.0 - 2.0 * nt);
  float h0 = frac(sin(dot(nc, float2(127.1, 311.7))) * 43758.5453);
  float h1 = frac(sin(dot(nc + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
  float h2 = frac(sin(dot(nc + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  float h3 = frac(sin(dot(nc + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
  {target} = lerp(lerp(h0, h1, nt.x), lerp(h2, h3, nt.x), nt.y);
}}"""


def _prelude():
    """Shared head of both nodes: the film w, the puddle mask wetP (world: Unreal XY = the web's xz, in m)."""
    q = PARAMS["puddle"]
    return f"""if (Wet <= 0.0 || WetKind < 0.5) return {{ZERO}};
float wetBare = 1.0 - saturate((SnowCover - 0.08) / 0.32);
float w = min(1.0, Wet) * wetBare, pool = WetPool * wetBare;
if (w <= 0.0) return {{ZERO}};
float3 W = WorldCm * 0.01;
float3 n = normalize(Normal);
float wetPud = {pick('puddles')};
float wetP = 0.0;
if (wetPud > 0.0 && pool > 0.0) {{
  float n0 = 0.0, n1 = 0.0;
  {_noise('n0', f'W.xy / {f(q["scale"][0])}')}
  {_noise('n1', f'W.xy / {f(q["scale"][1])} + 17.3')}
  float wetT = 1.0 - wetPud * pool;
  wetP = smoothstep(wetT, wetT + {f(q['edge'])}, n0 * 0.68 + n1 * 0.32) * smoothstep({f(q['flat'][0])}, {f(q['flat'][1])}, abs(n.z));
}}
"""


def hlsl():
    """The LundenWet node (float4 Base = rgb + roughness in, the same out): wetGLSL's surface step and wetSurfaceGLSL's body."""
    q, s = PARAMS["puddle"], PARAMS["streak"]
    return (f"float4 o = Base;\n" + _prelude().replace("{ZERO}", "o") + f"""float d = lerp(1.0, {pick('dark', 1.0)}, min(1.0, w * 1.6)) * lerp(1.0, {f(q['dark'])}, wetP);
float wetStreak = {pick('streak')};
if (wetStreak > 0.0) {{
  float wall = smoothstep({f(s['wall'][0])}, {f(s['wall'][1])}, abs(n.z));
  if (wall > 0.0) {{
    float sn = 0.0;
    {_noise('sn', f"float2((W.x + W.y) * {f(s['cols'])}, W.z / {f(s['stretch'])} + (W.x - W.y) * 0.05)")}
    d *= 1.0 - wetStreak * wall * smoothstep(0.55, 0.85, sn) * smoothstep({f(s['wet'])}, 1.0, w);
  }}
}}
o.rgb *= d;
o.a = lerp(o.a, min(o.a, {pick('rough', 1.0)}), w * w);
o.a = lerp(o.a, {f(q['rough'])}, wetP);
return o;""")


def _hash(v):
    """The web's wetRipHash (rippleGLSL), inline: a Custom node cannot declare functions."""
    return f"frac(sin(dot({v}, float2(269.5, 183.3))) * 43758.5453)"


def ripple_hlsl():
    """#2799: src/wetground.js rippleGLSL's body for the sky node: bend `n` by the drop rings (in the puddles) and the splashes
    (on the film) while it rains (`Ripple` > 0), in web metres (W.xy = the web's xz). Off where the web's `on` is false
    (lying snow: bare <= 0.5)."""
    g, sp = RIPPLES["rings"], RIPPLES["splash"]
    keep = 1 - 2 * (g["radius"] + 2 * g["width"]) / g["cell"]  # (the front and its tail stay inside the cell)
    splash = [float(RIPPLES["kinds"].get(k, 0)) for k in KINDS]
    kind = f(splash[-1])
    for i in range(len(KINDS) - 2, -1, -1):
        kind = f"(WetKind < {i + 1.5:.1f} ? {f(splash[i])} : {kind})"
    return f"""float ripK = Ripple * step(0.5, wetBare);
if (ripK > 0.0) {{
  float ripD = length(WorldCm - EyeCm) * 0.01;
  float2 ripS = float2(0.0, 0.0);
  if (wetP > 0.0 && ripD < {f(g['near'][1])}) {{
    for (int lay = 0; lay < 2; lay++) {{
      float fl = (float)lay;
      float2 p = W.xy + fl * {f(g['cell'] / 2)};
      float2 c = floor(p / {f(g['cell'])});
      float ph = RainTime / {f(g['period'])} + {_hash('c + fl * 7.31')};
      float a = frac(ph);
      float2 s = c + floor(ph) * float2(0.731, 1.37) + fl * 3.1;
      if ({_hash('s')} <= lerp({f(g['drops'][0])}, {f(g['drops'][1])}, ripK)) {{
        float2 d = p - (c + 0.5 + (float2({_hash('s + 5.17')}, {_hash('s + 9.83')}) - 0.5) * {f(keep)}) * {f(g['cell'])};
        float r = length(d), x = (r - a * {f(g['radius'])}) / ({f(g['width'])} * (1.0 + a));
        float env = (1.0 - a) * (1.0 - a) * smoothstep(0.0, 0.06, a);
        ripS += d / max(r, 1e-4) * exp(-x * x) * (2.4 * cos(2.4 * x) - 2.0 * x * sin(2.4 * x)) / 2.4 * env
          * {f(g['tilt'])} * wetP * (1.0 - smoothstep({f(g['near'][0])}, {f(g['near'][1])}, ripD));
      }}
    }}
  }}
  float ripA = {kind} * w * w * (1.0 - wetP) * (1.0 - smoothstep({f(sp['near'][0])}, {f(sp['near'][1])}, ripD));
  if (ripA > 0.0) {{
    float2 c = floor(W.xy / {f(sp['cell'])});
    float ph = RainTime * {f(sp['rate'])} + {_hash('c + 41.7')};
    float a = frac(ph);
    float2 s = c + floor(ph) * float2(1.13, 0.37);
    float2 q = frac(W.xy / {f(sp['cell'])}) - 0.5 - (float2({_hash('s + 6.1')}, {_hash('s + 3.3')}) - 0.5) * 0.3;
    float fl = step({_hash('s + 2.9')}, {f(sp['share'])} * ripK) * (1.0 - a) * (1.0 - a) * (1.0 - smoothstep(0.18, 0.42, length(q)));
    ripS += normalize(q + 1e-4) * {f(sp['tilt'])} * fl * ripA;
  }}
  n = normalize(n - float3(ripS, 0.0));
}}
"""


def ripple_node_hlsl():
    """#2799: the LundenWetRipple node (float3, world): the vertex normal bent by the rings and splashes while it rains, else
    the vertex normal. It feeds the material's normal (lit, as the web bends the lit normal) and LundenWetSky's `Bent`."""
    return _prelude().replace("{ZERO}", "normalize(Normal)") + ripple_hlsl() + "return n;"


def _vec(values):
    return f"float3({', '.join(f(v) for v in values)})"


def sky_hlsl():
    """The LundenWetSky node (float3, before the display gain): the reflected sky gradient × Fresnel × the film / puddles."""
    p, sky = PARAMS["palette"], PARAMS["sky"]
    ground = len(GROUND) + 0.5
    return (_prelude().replace("{ZERO}", "float3(0.0, 0.0, 0.0)") + f"""n = normalize(Bent);  // #2799: the rain rings and splashes
float sun = SunDir.z;
float day = smoothstep(-0.08, 0.18, sun);
float oc = saturate(Overcast);
float glow = (1.0 - smoothstep(0.0, 0.35, abs(sun))) * smoothstep(-0.15, 0.05, sun);
float3 horizon = lerp({_vec(p['nightHorizon'])}, {_vec(p['dayHorizon'])}, day);
horizon = lerp(horizon, {_vec(p['duskHorizon'])}, glow * 0.6);
horizon = lerp(horizon, {_vec(p['overcast'])} * (0.2 + 0.8 * day), oc * 0.7);
float3 zenith = lerp({_vec(p['nightZenith'])}, {_vec(p['dayZenith'])}, day);
zenith = lerp(zenith, {_vec(p['overcast'])} * (0.15 + 0.85 * day), oc * 0.85);
float3 V = normalize(EyeVector);
float3 R = reflect(-V, n);
float3 skyC = lerp(horizon, zenith, sqrt(saturate(R.z)));
float facing = pow(1.0 - saturate(dot(n, V)), 5.0);
if (WetKind < {ground:.1f}) return skyC * (0.02 + 0.98 * facing) * ({f(sky['film'])} * w * w * (1.0 - wetP) + {f(sky['pool'])} * wetP);
return skyC * (0.04 + 0.96 * facing) * {pick('shine')} * w * w;""")


# --------------------------------------------------------------------------------------------- the sky's step ----

def step_function(bp):
    """StepWet on BP_LundenSky (impure, so its two outputs are computed once from the same old state)."""
    import unreal as u
    import player_parts as pp
    names = {str(n) for n in pp.BP.list_graph_names(bp)}
    if FUNCTION in names:
        pp.BP.remove_function_graph(bp, FUNCTION)
    g, p = pp.function(bp, FUNCTION, [(n, pp.REAL) for n in ("Wet", "Pool", "Dh", "Falling", "Daylight", "Overcast", "Temp")],
                       [("NewWet", pp.REAL), ("NewPool", pp.REAL)])
    P = PARAMS
    op = g.op
    mul = lambda a, b: op("Multiply_DoubleDouble", A=a, B=b)  # noqa: E731
    add = lambda a, b: op("Add_DoubleDouble", A=a, B=b)  # noqa: E731
    sub = lambda a, b: op("Subtract_DoubleDouble", A=a, B=b)  # noqa: E731
    sel = lambda a, b, c: op("SelectFloat", A=a, B=b, bPickA=c)  # noqa: E731
    wet, pool, dh, fall = p["Wet"], p["Pool"], p["Dh"], p["Falling"]
    # rain: the film first, the puddles only once it is soaked
    wet_up = op("FMin", A=1.0, B=add(wet, mul(mul(fall, dh), 1.0 / P["wetUp"])))
    pool_up = sel(op("FMin", A=1.0, B=add(pool, mul(mul(fall, dh), 1.0 / P["poolUp"]))), pool,
                  op("GreaterEqual_DoubleDouble", A=wet_up, B=1.0))
    # dry: 1 + sun × daylight × clear sky + warmth; a damp film stays round the puddles while they last
    rate = add(add(1.0, mul(mul(float(P["sun"]), p["Daylight"]), sub(1.0, p["Overcast"]))),
               mul(float(P["warm"]), op("FMax", A=0.0, B=p["Temp"])))
    pool_dn = op("FMax", A=0.0, B=sub(pool, mul(mul(rate, dh), 1.0 / P["poolDry"])))
    ring = sel(op("FMin", A=wet, B=add(0.15, mul(0.35, pool_dn))), 0.0, op("Greater_DoubleDouble", A=pool_dn, B=0.0))
    wet_dn = op("FMax", A=ring, B=sub(wet, mul(mul(rate, dh), 1.0 / P["dry"])))
    raining = op("Greater_DoubleDouble", A=fall, B=0.0)
    moves = op("Greater_DoubleDouble", A=dh, B=0.0)
    g.ret(NewWet=sel(sel(wet_up, wet_dn, raining), wet, moves), NewPool=sel(sel(pool_up, pool_dn, raining), pool, moves))
    u.BlueprintEditorLibrary.compile_blueprint(bp)


def ripple_function(bp):
    """#2799: StepRipple on BP_LundenSky, src/wetground.js rippleStep: NewRipple = 0 unless On; else the rain (0 in hail)
    eased from Ripple over Dt real seconds by exp(-Dt / fade), snapped to the target within 1e-3; no time, no change."""
    import unreal as u
    import player_parts as pp
    names = {str(n) for n in pp.BP.list_graph_names(bp)}
    if RIPPLE_FUNCTION in names:
        pp.BP.remove_function_graph(bp, RIPPLE_FUNCTION)
    g, p = pp.function(bp, RIPPLE_FUNCTION, [("Ripple", pp.REAL), ("Rain", pp.REAL), ("Hail", pp.BOOL), ("On", pp.BOOL), ("Dt", pp.REAL)],
                       [("NewRipple", pp.REAL)])
    op = g.op
    target = op("SelectFloat", A=0.0, B=op("FClamp", Value=p["Rain"], Min=0.0, Max=1.0), bPickA=p["Hail"])
    gap = op("Subtract_DoubleDouble", A=p["Ripple"], B=target)
    eased = op("Add_DoubleDouble", A=target, B=op("Multiply_DoubleDouble", A=gap,
               B=op("Exp", A=op("Multiply_DoubleDouble", A=p["Dt"], B=-1.0 / float(RIPPLES["fade"])))))
    near = op("Less_DoubleDouble", A=op("Abs", A=op("Subtract_DoubleDouble", A=eased, B=target)), B=1e-3)
    moved = op("SelectFloat", A=target, B=eased, bPickA=near)
    timed = op("SelectFloat", A=moved, B=p["Ripple"], bPickA=op("Greater_DoubleDouble", A=p["Dt"], B=0.0))
    g.ret(NewRipple=op("SelectFloat", A=timed, B=0.0, bPickA=p["On"]))
    u.BlueprintEditorLibrary.compile_blueprint(bp)
