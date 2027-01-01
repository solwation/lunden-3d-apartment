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
- #2800: the catch-up after a clock jump (src/wetground.js GroundWetness.update / spinUp). BP_LundenSky's
  `WetClock(Dh, Overcast)` replaces Tick's plain StepWet: it takes the game hours (`GameHours`: whole days since
  2000-01-01 × 24 + Hour, + Dh) and compares them with the last step's (`WetT`). Forward by up to `jump` h it is one StepWet
  of that difference with the weather now (also when the shared clock or a test moved the hour); the first call, a jump of
  more than `jump` h or one backwards runs `SpinUpWet(Now)`: from dry, StepWet in `step` h steps over the last `spinUp` hours
  with `WetFallAt(T)` (what fell then), the web's rough daylight shape `dayShape` for the hour, overcast 1 while it falls
  else 0.4, and the temperature now. `WetFallAt` is Weather.fallAt: the real weather's history where it has one
  (BP_LundenRealWeather.WriteHistory copies the table rows of the 13 hours `HistWant` asks for into the sky's `HistRA`,
  `HistKA`, `HistRB`, `HistKB` (each row's hour and next hour: rain, kind) and sets `HistBase`; RealWeather.at's blend and
  kind pick), else the sky's own weather now (`HistBase` −2: the player's weather or no table, the web's forced weather).
  A jump waits for the history (`HistBase` = `HistWant`) for at most two ticks (`WetWait`), since the clock can move after
  the real weather actor has ticked; without a real weather actor it then spins up from the sky's own weather. An hour
  without a row counts as dry (the web draws one from its seeded calendar, which Unreal does not port).
Not ported here (follow-up): car paint, wood and metal (Interchange instances) and the backdrop facades and roofs.
"""
import json
import math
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
FALL_FUNCTION, SPIN_FUNCTION, CLOCK_FUNCTION = "WetFallAt", "SpinUpWet", "WetClock"  # #2800
HISTORY = ("HistRA", "HistKA", "HistRB", "HistKB")  # #2800: per history hour, the row's rain and kind for the hour and the next
HISTORY_HOURS = int(PARAMS["spinUp"]) + 1  # rows floor(now) - spinUp … floor(now)
NO_HISTORY = -2  # HistBase: the real weather has no history to give (the player's own weather, no table); -1: none written yet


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


# How level the drawn face itself is, the web's `wetFlat` (#2797). The shaded normal leans at kerbs and on small
# stones, which kept puddles off level ground. First in the node, so the derivatives are outside its branches; a
# pass without derivatives falls back to the shaded normal.
FACE = """float3 wetFace = cross(ddx(WorldCm), ddy(WorldCm));
float wetSpan = length(wetFace), wetFlat = wetSpan > 1e-9 ? abs(wetFace.z) / wetSpan : abs(normalize(Normal).z);
"""


def _prelude():
    """Shared head of both nodes: the film w, the puddle mask wetP (world: Unreal XY = the web's xz, in m)."""
    q = PARAMS["puddle"]
    return f"""{FACE}if (Wet <= 0.0 || WetKind < 0.5) return {{ZERO}};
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
  wetP = smoothstep(wetT, wetT + {f(q['edge'])}, n0 * 0.68 + n1 * 0.32) * smoothstep({f(q['flat'][0])}, {f(q['flat'][1])}, wetFlat);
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
    for name in (CLOCK_FUNCTION, SPIN_FUNCTION, FALL_FUNCTION):  # #2800: they call StepWet; rebuilt after it
        _replace(bp, name)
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


# ------------------------------------------------------------------------------------- #2800: the catch-up ----

def _replace(bp, name):
    import player_parts as pp
    if name in {str(n) for n in pp.BP.list_graph_names(bp)}:
        pp.BP.remove_function_graph(bp, name)


def clock_functions(bp):
    """#2800: WetFallAt, SpinUpWet and WetClock on BP_LundenSky (after StepWet). The scalar variables (WetT, WetWait, HistWant,
    HistBase) come from build_lighting.py's variable list; the history arrays are added here."""
    import unreal as u
    import player_parts as pp
    have = {str(n) for n in pp.BP.list_member_variable_names(bp)}
    for name in HISTORY:
        if name not in have and not pp.BP.add_member_variable(bp, name, pp.array(pp.REAL)):
            raise RuntimeError("Could not add the variable " + name)
    for name in (CLOCK_FUNCTION, SPIN_FUNCTION, FALL_FUNCTION):
        _replace(bp, name)
    me = bp.generated_class().get_path_name() + ":"
    P = PARAMS

    # WetFallAt(T): src/weather.js fallAt → wetting: the real history's RealWeather.at (the hour's row: lerp of its rain and the
    # next hour's, the kind of the hour that weighs more, nothing at ≤ 0.01; rain and hail wet) or the sky's own weather now
    g, p = pp.function(bp, FALL_FUNCTION, [("T", pp.REAL)], [("Falling", pp.REAL)])
    op = g.op
    h0 = op("FFloor", A=p["T"])
    idx = op("Subtract_IntInt", A=h0, B=g.get("HistBase"))
    ok = op("BooleanAND", A=op("GreaterEqual_IntInt", A=g.get("HistBase"), B=0),
            B=op("BooleanAND", A=op("GreaterEqual_IntInt", A=idx, B=0),
                 B=op("Less_IntInt", A=idx, B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("HistKA")))))
    own = g.fork(g.branch(ok), 500)
    own.ret(Falling=own.op("FMax", A=own.get("Rain"), B=0.0))
    ka = g.item(g.get("HistKA"), idx)
    none = g.fork(g.branch(op("GreaterEqual_DoubleDouble", A=ka, B=0.0)), 800)  # (an hour without a row: dry)
    none.ret(Falling=0.0)
    ra, rb, kb = g.item(g.get("HistRA"), idx), g.item(g.get("HistRB"), idx), g.item(g.get("HistKB"), idx)
    f = op("Subtract_DoubleDouble", A=p["T"], B=op("Conv_IntToDouble", InInt=h0))
    rain = op("Add_DoubleDouble", A=ra, B=op("Multiply_DoubleDouble", A=op("Subtract_DoubleDouble", A=rb, B=ra), B=f))
    weighs = op("GreaterEqual_DoubleDouble", A=op("Multiply_DoubleDouble", A=op("Subtract_DoubleDouble", A=1.0, B=f), B=ra),
                B=op("Multiply_DoubleDouble", A=f, B=rb))
    pick_a = op("BooleanAND", A=op("NotEqual_DoubleDouble", A=ka, B=0.0),
                B=op("BooleanOR", A=op("EqualEqual_DoubleDouble", A=kb, B=0.0), B=weighs))
    kind = op("SelectFloat", A=ka, B=kb, bPickA=pick_a)
    wets = op("BooleanOR", A=op("EqualEqual_DoubleDouble", A=kind, B=1.0), B=op("EqualEqual_DoubleDouble", A=kind, B=3.0))
    falls = op("BooleanAND", A=op("Greater_DoubleDouble", A=rain, B=0.01), B=wets)
    g.ret(Falling=op("SelectFloat", A=op("FMax", A=rain, B=0.0), B=0.0, bPickA=falls))

    # SpinUpWet(Now): GroundWetness.spinUp: from dry, StepWet every `step` h over the last `spinUp` h of the history
    g, p = pp.function(bp, SPIN_FUNCTION, [("Now", pp.REAL)])
    op = g.op
    g.set("Wet", 0.0)
    g.set("Pool", 0.0)
    count = int(math.ceil(P["spinUp"] / P["step"])) + 1
    i, _ = g.count(0, count)
    t = op("Add_DoubleDouble", A=op("Subtract_DoubleDouble", A=p["Now"], B=float(P["spinUp"])),
           B=op("Multiply_DoubleDouble", A=op("Conv_IntToDouble", InInt=i), B=float(P["step"])))
    g.branch(op("Less_DoubleDouble", A=t, B=op("Subtract_DoubleDouble", A=p["Now"], B=1e-9)))
    fall = pp.out(g.node_of(me + FALL_FUNCTION, T=t), "Falling")
    hour = op("Subtract_DoubleDouble", A=t, B=op("Multiply_DoubleDouble", A=op("Conv_IntToDouble", InInt=op("FFloor", A=op("Divide_DoubleDouble", A=t, B=24.0))), B=24.0))
    light = op("FClamp", Value=op("Multiply_DoubleDouble", A=op("DegSin", A=op("Multiply_DoubleDouble", A=op("Subtract_DoubleDouble", A=hour, B=6.0), B=15.0)), B=1.4),
               Min=0.0, Max=1.0)  # wetground.js dayShape: sin(((h - 6) / 12) π) × 1.4
    step = g.node_of(me + FUNCTION, Wet=g.get("Wet"), Pool=g.get("Pool"), Dh=op("FMin", A=float(P["step"]), B=op("Subtract_DoubleDouble", A=p["Now"], B=t)),
                     Falling=fall, Daylight=light, Overcast=op("SelectFloat", A=1.0, B=0.4, bPickA=op("Greater_DoubleDouble", A=fall, B=0.0)),
                     Temp=g.get("Temperature"))
    g.set("Wet", pp.out(step, "NewWet"))
    g.set("Pool", pp.out(step, "NewPool"))

    # WetClock(Dh, Overcast): GroundWetness.update on the game clock: one StepWet forward by up to `jump` h, else the catch-up
    g, p = pp.function(bp, CLOCK_FUNCTION, [("Dh", pp.REAL), ("Overcast", pp.REAL)])
    op = g.op
    date = g.node_of("KismetMathLibrary:MakeDateTime", Year=g.get("Year"), Month=g.get("Month"), Day=g.get("Day"))
    epoch = g.node_of("KismetMathLibrary:MakeDateTime", Year=2000, Month=1, Day=1)
    days = op("GetTotalDays", A=op("Subtract_DateTimeDateTime", A=pp.out(date, "ReturnValue"), B=pp.out(epoch, "ReturnValue")))
    now = op("Add_DoubleDouble", A=op("Add_DoubleDouble", A=op("Multiply_DoubleDouble", A=days, B=24.0), B=g.get("Hour")), B=p["Dh"])
    g.set("WetNow", now)  # (one value for the whole call)
    now = g.get("WetNow")
    g.set("HistWant", op("Subtract_IntInt", A=op("FFloor", A=now), B=int(P["spinUp"])))
    d = op("Subtract_DoubleDouble", A=now, B=g.get("WetT"))
    spin = g.fork(g.branch(op("BooleanAND", A=op("GreaterEqual_DoubleDouble", A=d, B=0.0), B=op("LessEqual_DoubleDouble", A=d, B=float(P["jump"])))), 700)
    step = g.node_of(me + FUNCTION, Wet=g.get("Wet"), Pool=g.get("Pool"), Dh=d, Falling=op("FMax", A=g.get("Rain"), B=0.0),
                     Daylight=op("FMax", A=g.get("Daylight"), B=0.0), Overcast=p["Overcast"], Temp=g.get("Temperature"))
    g.set("Wet", pp.out(step, "NewWet"))
    g.set("Pool", pp.out(step, "NewPool"))
    g.set("WetT", now)
    base = spin.get("HistBase")
    ready = spin.op("BooleanOR", A=spin.op("EqualEqual_IntInt", A=base, B=spin.get("HistWant")),
                    B=spin.op("BooleanOR", A=spin.op("EqualEqual_IntInt", A=base, B=NO_HISTORY), B=spin.op("GreaterEqual_IntInt", A=spin.get("WetWait"), B=2)))
    wait = spin.fork(spin.branch(ready), 1000)
    wait.set("WetWait", wait.op("Add_IntInt", A=wait.get("WetWait"), B=1))
    spin.run(me + SPIN_FUNCTION, Now=spin.get("WetNow"))
    spin.set("WetT", spin.get("WetNow"))
    spin.set("WetWait", 0)
    u.BlueprintEditorLibrary.compile_blueprint(bp)
