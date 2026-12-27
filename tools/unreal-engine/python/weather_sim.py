"""#2772: the web's simulated fallback weather and valley mist as pure Blueprint functions, for BP_LundenRealWeather.

build_real_weather.py calls `build(bp, me)` after wind_sim.build (it reuses wind_sim's Imul, Draw, DaysFrom and Civil). The
functions are transcribed line by line from the web:
- ShowersOn(Year, Month, Day) → the date's showers (src/weather.js showersOn) as seven fixed slots in the web's push order
  (thunderstorm rain, its hail, two rain showers, spring hail, two snow showers): S<i>/E<i> start and end hour, P<i> strength,
  0 (and start = end = -1000) when the slot has no shower. mulberry32's draws are taken by index (DrawAt: the state before
  draw n is seed + n·0x6D2B79F5), so the web's short-circuited, conditional draws become selects of the draw count;
- RainAt(Hour, Early) → Rain, Kind (0 none, 1 rain, 2 snow, 3 hail, as the launcher's rows), Storm: src/weather.js rainAt over
  the cached slot arrays ShS/ShE/ShP (today's seven, then yesterday's shifted by −24 h; PlanShowers in build_real_weather.py
  fills them when the date changes), the strongest shower first-wins as the web's strict `>`;
- Anomaly / SimTemp: src/weather.js simTemp (the month's mean eased to the neighbour month's, the seeded day offset blended
  between days, the day's swing, the sun on a clear afternoon, a shower's chill, snow ≤ snowMax, rounded to 0.1 °C);
- MistHash / MistDensity: src/valleymist.js hash and mistDensity (a fog code, or a calm, cool, clear morning on a seeded day).
The constants are tools/unreal-engine/weather-sim-params.json (export-weather-sim.mjs reads src/config.js WEATHER and
VALLEY_MIST, with the web's own answers). The same code runs folded on Python numbers (`state`, `sim_temp`, `mist_density`):
tests/test_weather_sim.py compares that, and tests/weather_sim_check.py the Blueprint, with the web's answers.
"""
import json
import math
from pathlib import Path

import wind_sim

REPO = Path(__file__).resolve().parents[3]
PARAMS_FILE = REPO / "tools/unreal-engine/weather-sim-params.json"
M32 = wind_sim.M32
INC = 0x6D2B79F5
SLOTS = 7
SLOT_KIND = (1, 3, 1, 1, 3, 2, 2)          # showersOn's push order: thunder rain, thunder hail, rain ×2, hail, snow ×2
SLOT_STORM = (True, True, False, False, False, False, False)
ABSENT = -1000.0
ARRAYS = ("ShS", "ShE", "ShP")             # the 14 cached slots: start, end, strength


def params():
    P = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
    if P.get("formatVersion") != 1 or P.get("kind") != "lunden-weather-sim":
        raise RuntimeError(f"{PARAMS_FILE}: not a version 1 weather-sim-params.json (run export-weather-sim.mjs)")
    return P


class Ops(wind_sim.Ops):
    def call(self, name, **args):
        if self.g is None:
            return FUNCTIONS[name][3](self, **args)
        node = self.g.node_of(self.me + name, **args)
        import player_parts as pp
        return {n: pp.out(node, n) for n, _ in FUNCTIONS[name][1]}

    def i64(self, a):  # int → int64
        return a if self.fold(a) else self.k("Conv_IntToInt64", InInt=a)

    def gt(self, a, b):
        return a > b if self.fold(a, b) else self.k("Greater_DoubleDouble", A=a, B=b)

    def eq(self, a, b):
        return a == b if self.fold(a, b) else self.k("EqualEqual_DoubleDouble", A=a, B=b)

    def band(self, a, b):
        return (a and b) if self.fold(a, b) else self.k("BooleanAND", A=a, B=b)

    def bor_(self, a, b):
        return (a or b) if self.fold(a, b) else self.k("BooleanOR", A=a, B=b)

    def bsel(self, c, a, b):  # a select of two booleans
        if self.fold(c, a, b):
            return a if c else b
        return self.bor_(self.band(c, a), self.band(self.k("Not_PreBool", A=c), b))

    def fmax(self, a, b):
        return max(a, b) if self.fold(a, b) else self.k("FMax", A=a, B=b)

    def smooth(self, e0, e1, x):  # weather.js / valleymist.js smoothstep
        t = self.clamp(self.fdiv(self.fsub(x, e0), self.fsub(e1, e0)), 0.0, 1.0)
        return self.ease(t)

    def seed(self, value):  # rng(seed): seed >>> 0 of a whole, non-negative double
        return self.mod(self.floor64(value), M32)


def draw_at(o, Seed, N):
    """The value of mulberry32's draw N (0-based) from seed Seed."""
    state = o.mod(o.add(Seed, o.mul(o.i64(N), INC)), M32)
    return {"Value": o.call("Draw", State=state)["Value"]}


def showers_on(o, Year, Month, Day, W):
    """weather.js showersOn(year, month, date) as seven slots."""
    seed = o.seed(o.fadd(o.fadd(o.fmul(Year, 3719.0), o.fmul(Month, 131.0)), o.fadd(o.fmul(Day, 7.0), 11.0)))
    mi = o.toint(o.fsub(Month, 1.0))
    T, H, S = W["thunder"], W["hail"], W["showers"]
    n = 0
    slots = []

    def r(k):
        return o.call("DrawAt", Seed=seed, N=k)["Value"]

    def between(k, ab):
        return o.fadd(float(ab[0]), o.fmul(float(ab[1] - ab[0]), r(k)))

    def slot(present, start, end, strength):
        slots.append((o.sel(present, start, ABSENT), o.sel(present, end, ABSENT), o.sel(present, strength, 0.0)))

    # the thunderstorm (its window short-circuits the draw), and hail at its start
    md = o.fadd(o.fmul(Month, 100.0), Day)
    window = o.band(o.ge(md, float(T["from"][0] * 100 + T["from"][1])), o.le(md, float(T["to"][0] * 100 + T["to"][1])))
    thunder = o.band(window, o.lt(r(n), float(T["chance"])))
    n = o.isel(window, o.iadd(n, 1), n)
    start, length = between(n, T["hours"]), between(o.iadd(n, 1), T["len"])
    hail_d = r(o.iadd(n, 2))
    hail = o.band(thunder, o.lt(hail_d, float(H["storm"])))
    hail_len = between(o.iadd(n, 3), H["len"])
    slot(thunder, start, o.fadd(start, length), 1.0)
    slot(hail, o.fsub(start, 0.1), o.fadd(start, hail_len), 1.0)
    n = o.isel(thunder, o.iadd(n, o.isel(hail, 4, 3)), n)

    def showers(chance_table, length_range, strength_range):
        nonlocal n
        falls = o.lt(r(n), o.item(chance_table, mi))
        two = o.lt(r(o.iadd(n, 1)), float(W["second"]))
        k = o.iadd(n, 2)
        for i in range(2):
            ln = between(o.iadd(k, 3 * i), length_range)
            st = o.fmul(r(o.iadd(k, 3 * i + 1)), o.fsub(24.0, o.fmul(ln, 0.5)))
            sg = between(o.iadd(k, 3 * i + 2), strength_range)
            slot(falls if i == 0 else o.band(falls, two), st, o.fadd(st, ln), sg)
        n = o.isel(falls, o.iadd(n, o.isel(two, 8, 5)), o.iadd(n, 1))

    showers("RainChance", S["len"], S["strength"])
    # spring hail (the month short-circuits the draw)
    in_months = None
    for m in H["months"]:
        hit = o.eq(Month, float(m))
        in_months = hit if in_months is None else o.bor_(in_months, hit)
    spring = o.band(in_months, o.lt(r(n), float(H["chance"])))
    n = o.isel(in_months, o.iadd(n, 1), n)
    ln, st = between(n, H["len"]), between(o.iadd(n, 1), [8, 20])
    slot(spring, st, o.fadd(st, ln), between(o.iadd(n, 2), [0.6, 1]))
    n = o.isel(spring, o.iadd(n, 3), n)
    showers("SnowChance", W["snow"]["len"], S["strength"])
    out = {}
    for i, (s, e, p) in enumerate(slots):
        out[f"S{i}"], out[f"E{i}"], out[f"P{i}"] = s, e, p
    return out


def rain_at(o, Hour, Early, W):
    """weather.js rainAt over the cached slots: Rain, Kind, Storm."""
    R = float(W["showers"]["ramp"])
    ramp = o.fadd(R, Early)
    rain, kind, storm = 0.0, 0, False
    for i in range(2 * SLOTS):
        s, e, p = (o.item(t, i) for t in ARRAYS)
        k = o.fmul(o.smooth(o.fsub(s, ramp), o.fadd(s, R), Hour), o.fsub(1.0, o.smooth(o.fsub(e, R), o.fadd(e, ramp), Hour)))
        v = o.fmul(k, p)
        more = o.gt(v, rain)
        rain, kind = o.sel(more, v, rain), o.isel(more, SLOT_KIND[i % SLOTS], kind)
        if SLOT_STORM[i % SLOTS]:
            storm = o.bor_(storm, o.gt(k, 0.3))
    return {"Rain": rain, "Kind": kind, "Storm": storm}


def anomaly(o, Y, M, D, W):
    """weather.js anomaly: the seeded day-to-day offset (°C) of a date from its month's mean."""
    seed = o.seed(o.fadd(o.fadd(o.fmul(Y, 8191.0), o.fmul(M, 577.0)), o.fadd(o.fmul(D, 31.0), 5.0)))
    total = None
    for k in range(3):
        v = o.call("DrawAt", Seed=seed, N=k)["Value"]
        total = v if total is None else o.fadd(total, v)
    return {"A": o.fmul(o.fsub(total, 1.5), float(W["climate"]["anomaly"]) * 0.8)}


def sim_temp(o, Year, Month, Day, Hour, Kind, Rain, Overcast, Daylight, W):
    """weather.js simTemp(year, month, date, hour, { kind, rain, overcast, daylight }) → °C (0.1 steps)."""
    C = W["climate"]
    mi = o.toint(o.fsub(Month, 1.0))
    f = o.fdiv(o.fsub(Day, 15.0), 30.0)
    nb = o.item("ClimMean", o.isel(o.ge(f, 0.0), o.imod(o.toint(Month), 12), o.imod(o.iadd(mi, 11), 12)))
    mean = o.item("ClimMean", mi)
    base = o.fadd(mean, o.fmul(o.fsub(nb, mean), o.fn("Abs", f)))
    a0 = o.call("Anomaly", Y=Year, M=Month, D=Day)["A"]
    days = o.call("DaysFrom", Y=Year, M=Month, D=Day)["Days"]

    def other(delta):
        c = o.call("Civil", Days=o.fadd(days, delta))
        return o.call("Anomaly", Y=c["Year"], M=c["Month"], D=c["Date"])["A"]
    t = o.fdiv(Hour, 24.0)
    early = o.lt(t, 0.5)
    off = o.sel(early, o.fadd(a0, o.fmul(o.fsub(other(-1.0), a0), o.fsub(0.5, t))),
                o.fadd(a0, o.fmul(o.fsub(other(1.0), a0), o.fsub(t, 0.5))))
    swing = o.fmul(o.item("ClimSwing", mi), o.fn("Cos", o.fmul(o.fmul(o.fdiv(o.fsub(Hour, 15.0), 24.0), math.pi), 2.0)))
    sun = o.fmul(o.fmul(o.item("ClimSun", mi), Daylight), o.fsub(1.0, Overcast))
    v = o.fsub(o.fadd(o.fadd(o.fadd(base, off), swing), sun), o.fmul(float(C["wet"]), Rain))
    snow = Kind == 2 if o.fold(Kind) else o.k("EqualEqual_IntInt", A=Kind, B=2)
    v = o.sel(snow, o.fmin(v, float(C["snowMax"])), v)
    return {"Temp": o.fdiv(o.floor(o.fadd(o.fmul(v, 10.0), 0.5)), 10.0)}  # (Math.round: floor(x + 0.5))


def mist_hash(o, Y, M, D):
    """valleymist.js hash(y, m, d) → 0…1 (Math.imul on the unsigned bits)."""
    h = o.mod(o.floor64(o.fadd(o.fadd(o.fmul(Y, 372.0), o.fmul(M, 31.0)), o.fadd(D, 1.0))), M32)
    h = o.call("Imul", A=h, B=0x9E3779B1)["R"]
    h = o.xor(h, o.div(h, 32768))
    h = o.call("Imul", A=h, B=0x2C1B3C6D)["R"]
    h = o.xor(h, o.div(h, 8192))
    return {"U": o.fdiv(o.i2d(h), float(M32))}


def mist_density(o, Fog, Temp, Wind, Rain, Overcast, SunY, Morning, Year, Month, Day, VM):
    """valleymist.js mistDensity → the mist's target density 0…1."""
    dry = o.fsub(1.0, o.smooth(0.1, 0.4, Rain))
    code = o.fmul(Fog, o.fsub(1.0, o.fmul(0.5, o.smooth(float(VM["windFog"][0]), float(VM["windFog"][1]), Wind))))
    u = o.call("MistHash", Y=Year, M=Month, D=Day)["U"]
    p = o.item("MistChance", o.toint(o.fsub(Month, 1.0)))
    day = o.clamp(o.fdiv(o.fsub(p, u), 0.25), 0.0, 1.0)
    calm = o.fsub(1.0, o.smooth(float(VM["calm"][0]), float(VM["calm"][1]), Wind))
    cool = o.fsub(1.0, o.smooth(float(VM["warm"][0]), float(VM["warm"][1]), Temp))
    clear = o.fsub(1.0, o.smooth(0.55, 0.95, Overcast))
    burn = o.sel(Morning, o.fsub(1.0, o.smooth(float(VM["sun"][0]), float(VM["sun"][1]), SunY)), 0.0)
    morn = o.fmul(o.fmul(o.fmul(o.fmul(o.fmul(float(VM["max"]), day), calm), cool), clear), burn)
    return {"D": o.clamp(o.fmul(o.fmax(code, morn), dry), 0.0, 1.0)}


# The callers' entry points are impure (an exec node): Blueprint evaluates a pure call again for every impure node that reads
# one of its outputs, so a pure RainAt read by three setters would run three times; the helpers inside stay pure.
IMPURE = "impure"


def _functions():
    P = params()
    W, VM = P["weather"], P["mist"]
    slot_out = [(f"{c}{i}", "real") for i in range(SLOTS) for c in "SEP"]
    mine = {  # name: (inputs, outputs, kinds, body)
        "DrawAt": ([("Seed", "i64"), ("N", "int")], [("Value", "real")], None, draw_at),
        "ShowersOn": ([("Year", "real"), ("Month", "real"), ("Day", "real")], slot_out, IMPURE,
                      lambda o, **a: showers_on(o, W=W, **a)),
        "RainAt": ([("Hour", "real"), ("Early", "real")], [("Rain", "real"), ("Kind", "int"), ("Storm", "bool")], IMPURE,
                   lambda o, **a: rain_at(o, W=W, **a)),
        "Anomaly": ([("Y", "real"), ("M", "real"), ("D", "real")], [("A", "real")], None, lambda o, **a: anomaly(o, W=W, **a)),
        "SimTemp": ([("Year", "real"), ("Month", "real"), ("Day", "real"), ("Hour", "real"), ("Kind", "int"), ("Rain", "real"),
                     ("Overcast", "real"), ("Daylight", "real")], [("Temp", "real")], IMPURE, lambda o, **a: sim_temp(o, W=W, **a)),
        "MistHash": ([("Y", "real"), ("M", "real"), ("D", "real")], [("U", "real")], None, mist_hash),
        "MistDensity": ([("Fog", "real"), ("Temp", "real"), ("Wind", "real"), ("Rain", "real"), ("Overcast", "real"), ("SunY", "real"),
                         ("Morning", "bool"), ("Year", "real"), ("Month", "real"), ("Day", "real")], [("D", "real")], IMPURE,
                        lambda o, **a: mist_density(o, VM=VM, **a)),
    }
    return {**wind_sim.FUNCTIONS, **mine}, tuple(mine)


FUNCTIONS, NAMES = _functions()
TABLES = {"RainChance": ("weather", "rain"), "SnowChance": ("weather", "snow", "chance"), "ClimMean": ("weather", "climate", "mean"),
          "ClimSwing": ("weather", "climate", "swing"), "ClimSun": ("weather", "climate", "sun"), "MistChance": ("mist", "chance")}


def _table(P, path):
    v = P
    for k in path:
        v = v[k]
    return [float(x) for x in v]


def defaults():
    P = params()
    return {t: _table(P, path) for t, path in TABLES.items()}


def _folded(arrays=None):
    P = params()
    tables = {**{t: P2 for t, P2 in wind_sim.defaults().items()}, **defaults(), **(arrays or {})}
    return Ops(None, arrays=tables)


def plan(year, month, day):
    """PlanShowers folded: the 14 cached slots of a date (today's seven, then yesterday's shifted by −24 h)."""
    o = _folded()
    today = FUNCTIONS["ShowersOn"][3](o, Year=float(year), Month=float(month), Day=float(day))
    c = FUNCTIONS["Civil"][3](o, Days=FUNCTIONS["DaysFrom"][3](o, Y=float(year), M=float(month), D=float(day))["Days"] - 1.0)
    prev = FUNCTIONS["ShowersOn"][3](o, Year=c["Year"], Month=c["Month"], Day=c["Date"])
    arrays = {t: [] for t in ARRAYS}
    for src, shift in ((today, 0.0), (prev, -24.0)):
        for i in range(SLOTS):
            s, e, p = src[f"S{i}"], src[f"E{i}"], src[f"P{i}"]
            arrays["ShS"].append(s + shift if p > 0 else ABSENT)
            arrays["ShE"].append(e + shift if p > 0 else ABSENT)
            arrays["ShP"].append(p)
    return arrays


def state(year, month, day, hour, arrays=None):
    """Weather.state() without real data: Rain, Kind, Storm (now) and Overcast (min(1, 1.3 × rainAt with 0.5 h early))."""
    o = _folded(arrays or plan(year, month, day))
    now = FUNCTIONS["RainAt"][3](o, Hour=float(hour), Early=0.0)
    sky = FUNCTIONS["RainAt"][3](o, Hour=float(hour), Early=0.5)
    return {**now, "Overcast": min(1.0, sky["Rain"] * 1.3)}


def sim_temp_folded(year, month, day, hour, kind, rain, overcast, daylight):
    o = _folded()
    return FUNCTIONS["SimTemp"][3](o, Year=float(year), Month=float(month), Day=float(day), Hour=float(hour), Kind=int(kind),
                                   Rain=float(rain), Overcast=float(overcast), Daylight=float(daylight))["Temp"]


def mist_density_folded(fog, temp, wind, rain, overcast, sun_y, morning, year, month, day):
    o = _folded()
    return FUNCTIONS["MistDensity"][3](o, Fog=float(fog), Temp=float(temp), Wind=float(wind), Rain=float(rain), Overcast=float(overcast),
                                       SunY=float(sun_y), Morning=bool(morning), Year=float(year), Month=float(month), Day=float(day))["D"]


def build(bp, me):
    """Adds the table and slot variables and the pure functions to `bp` (after wind_sim.build, whose helpers they call)."""
    import unreal as u
    import player_parts as pp
    kinds = {"i64": u.BlueprintEditorLibrary.get_basic_type_by_name("int64"), "int": pp.INT, "real": pp.REAL, "bool": pp.BOOL}
    pp.variables(bp, {t: pp.array(pp.REAL) for t in (*TABLES, *ARRAYS)})
    for name in NAMES:
        inputs, outputs, flag, body = FUNCTIONS[name]
        g, p = pp.function(bp, name, [(n, kinds[k]) for n, k in inputs], [(n, kinds[k]) for n, k in outputs], pure=flag != IMPURE)
        g.ret(**body(Ops(g, me), **p))
