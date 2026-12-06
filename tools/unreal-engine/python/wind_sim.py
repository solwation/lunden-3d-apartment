"""#2612: the web's simulated wind (src/windsim.js simWind) as pure Blueprint functions, for BP_LundenRealWeather.

build_real_weather.py calls `build(bp, me)`: it adds SimWind(Year, Month, Day, Hour, Rain, Storm) → X, Z (m/s downwind in
the web's scene axes: x east, z south) and its helpers, transcribed line by line from windsim.js:
- mulberry32 (Imul, Draw) on int64 pins kept in 0…2^32 (Blueprint has no unsigned 32-bit maths: a product is split in
  16-bit halves so it never leaves int64), `gauss` (Gauss: four draws), `regime` (Regime) and `nudge` (Nudge);
- the calendar: Date.UTC as days since 1970 (DaysFrom) and back (Civil), Howard Hinnant's civil algorithms, so any
  date gives the web's hour index, regime month and `seasonal` blend (Season, with DaysInMonth);
- SimWind: the regimes blended as vectors, the short steps' turn and strength, the season's mean, the day's swing and
  the rain / storm terms, clamped to WIND.max.
The constants are tools/unreal-engine/wind-params.json `wind` (export-wind.mjs reads src/config.js WIND). The same code
runs folded on Python numbers (`simulate`, `Ops(None)`): tests/wind_sim_check.py compares that, and the Blueprint, with
the web's own answers in wind-params.json.
"""
import calendar
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PARAMS_FILE = REPO / "tools/unreal-engine/wind-params.json"
M32 = 4294967296
RAD = math.pi / 180


def params():
    P = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
    if P.get("formatVersion") != 1 or P.get("kind") != "lunden-wind":
        raise RuntimeError(f"{PARAMS_FILE}: not a version 1 wind-params.json (run export-wind.mjs)")
    return P


class Ops:
    """Maths on Python numbers (g is None: folded, as the web computes it) or Blueprint pins of a player_parts.Graph."""

    def __init__(self, g=None, me=None, arrays=None):
        self.g, self.me, self.arrays = g, me, arrays or {}

    def fold(self, *v):
        return self.g is None or all(isinstance(x, (int, float, bool)) for x in v)

    def k(self, name, **pins):
        return self.g.op(name, **pins)

    # int64 (values kept non-negative)
    def add(self, a, b):
        return a + b if self.fold(a, b) else self.k("Add_Int64Int64", A=a, B=b)

    def mul(self, a, b):
        return a * b if self.fold(a, b) else self.k("Multiply_Int64Int64", A=a, B=b)

    def div(self, a, b):
        return a // b if self.fold(a, b) else self.k("Divide_Int64Int64", A=a, B=b)

    def mod(self, a, b):
        return (abs(a) % b) * (1 if a >= 0 else -1) if self.fold(a, b) else self.k("Percent_Int64Int64", A=a, B=b)

    def xor(self, a, b):
        return a ^ b if self.fold(a, b) else self.k("Xor_Int64Int64", A=a, B=b)

    def bor(self, a, b):
        return a | b if self.fold(a, b) else self.k("Or_Int64Int64", A=a, B=b)

    def i2d(self, a):
        return float(a) if self.fold(a) else self.k("Conv_Int64ToDouble", InInt=a)

    def floor64(self, a):
        return math.floor(a) if self.fold(a) else self.k("FFloor64", A=a)

    # doubles
    def fadd(self, a, b):
        return a + b if self.fold(a, b) else self.k("Add_DoubleDouble", A=a, B=b)

    def fsub(self, a, b):
        return a - b if self.fold(a, b) else self.k("Subtract_DoubleDouble", A=a, B=b)

    def fmul(self, a, b):
        return a * b if self.fold(a, b) else self.k("Multiply_DoubleDouble", A=a, B=b)

    def fdiv(self, a, b):
        return a / b if self.fold(a, b) else self.k("Divide_DoubleDouble", A=a, B=b)

    def floor(self, a):  # → double
        return float(math.floor(a)) if self.fold(a) else self.k("Conv_IntToDouble", InInt=self.k("FFloor", A=a))

    def lt(self, a, b):
        return a < b if self.fold(a, b) else self.k("Less_DoubleDouble", A=a, B=b)

    def le(self, a, b):
        return a <= b if self.fold(a, b) else self.k("LessEqual_DoubleDouble", A=a, B=b)

    def ge(self, a, b):
        return a >= b if self.fold(a, b) else self.k("GreaterEqual_DoubleDouble", A=a, B=b)

    def sel(self, c, a, b):
        if self.fold(c):
            return a if c else b
        return self.k("SelectFloat", A=a, B=b, bPickA=c)

    def fn(self, name, a):
        if self.fold(a):
            return {"Sin": math.sin, "Cos": math.cos, "Exp": math.exp, "Sqrt": math.sqrt, "Abs": abs}[name](a)
        return self.k(name, A=a)

    def fmin(self, a, b):
        return min(a, b) if self.fold(a, b) else self.k("FMin", A=a, B=b)

    def clamp(self, v, lo, hi):
        return min(max(v, lo), hi) if self.fold(v) else self.k("FClamp", Value=v, Min=lo, Max=hi)

    def ease(self, t):
        return self.fmul(self.fmul(t, t), self.fsub(3.0, self.fmul(2.0, t)))

    def lerp(self, a, b, f):
        return self.fadd(a, self.fmul(self.fsub(b, a), f))

    # int32 and the tables
    def toint(self, a):  # a whole double → int
        return int(a) if self.fold(a) else self.k("FFloor", A=a)

    def imod(self, a, b):
        return a % b if self.fold(a, b) else self.k("Percent_IntInt", A=a, B=b)

    def iadd(self, a, b):
        return a + b if self.fold(a, b) else self.k("Add_IntInt", A=a, B=b)

    def isel(self, c, a, b):
        if self.fold(c, a, b):
            return a if c else b
        return self.k("SelectInt", A=a, B=b, bPickA=c)

    def item(self, table, i):
        if self.g is None:
            return float(self.arrays[table][i])
        return self.g.item(self.g.get(table), i)

    def days_in_month(self, y, m):
        if self.fold(y, m):
            return float(calendar.monthrange(y, m)[1])
        return self.k("Conv_IntToDouble", InInt=self.k("DaysInMonth", Year=y, Month=m))

    def call(self, name, **args):
        if self.g is None:
            return FUNCTIONS[name][3](self, **args)
        node = self.g.node_of(self.me + name, **args)
        import player_parts as pp
        return {n: pp.out(node, n) for n, _ in FUNCTIONS[name][1]}


# The functions: name → (inputs, outputs, body); types are filled in by build() (i64 / int / real / bool).
def imul(o, A, B):
    """Math.imul for A, B in 0…2^32 → 0…2^32 (the same bits)."""
    lo, hi = o.mod(B, 65536), o.div(B, 65536)
    return {"R": o.mod(o.add(o.mul(A, lo), o.mul(o.mod(o.mul(A, hi), 65536), 65536)), M32)}


def draw(o, State):
    """mulberry32's step: the next state and a value in [0, 1)."""
    a = o.mod(o.add(State, 0x6D2B79F5), M32)
    t = o.call("Imul", A=o.xor(a, o.div(a, 32768)), B=o.bor(a, 1))["R"]
    v = o.call("Imul", A=o.xor(t, o.div(t, 128)), B=o.bor(t, 61))["R"]
    t = o.xor(t, o.mod(o.add(t, v), M32))
    return {"Next": a, "Value": o.fdiv(o.i2d(o.xor(t, o.div(t, 16384))), float(M32))}


def gauss(o, State):
    """windsim.js gauss: (r() + r() + r() + r() - 2) * 1.732."""
    s, total = State, None
    for _ in range(4):
        d = o.call("Draw", State=s)
        s, total = d["Next"], d["Value"] if total is None else o.fadd(total, d["Value"])
    return {"Next": s, "G": o.fmul(o.fsub(total, 2.0), 1.732)}


def days_from(o, Y, M, D):
    """Math.floor(Date.UTC(Y, M - 1, D) / DAY_MS): days since 1970-01-01 (Hinnant's days_from_civil)."""
    y = o.fsub(Y, o.sel(o.le(M, 2.0), 1.0, 0.0))
    era = o.floor(o.fdiv(y, 400.0))
    yoe = o.fsub(y, o.fmul(era, 400.0))
    mp = o.sel(o.le(M, 2.0), o.fadd(M, 9.0), o.fsub(M, 3.0))
    doy = o.fsub(o.fadd(o.floor(o.fdiv(o.fadd(o.fmul(153.0, mp), 2.0), 5.0)), D), 1.0)
    doe = o.fadd(o.fsub(o.fadd(o.fmul(yoe, 365.0), o.floor(o.fdiv(yoe, 4.0))), o.floor(o.fdiv(yoe, 100.0))), doy)
    return {"Days": o.fsub(o.fadd(o.fmul(era, 146097.0), doe), 719468.0)}


def civil(o, Days):
    """Days since 1970 → Year, Month (1…12), Date (Hinnant's civil_from_days; new Date(...).getUTC*)."""
    z = o.fadd(Days, 719468.0)
    era = o.floor(o.fdiv(z, 146097.0))
    doe = o.fsub(z, o.fmul(era, 146097.0))
    yoe = o.floor(o.fdiv(o.fsub(o.fadd(o.fsub(doe, o.floor(o.fdiv(doe, 1460.0))), o.floor(o.fdiv(doe, 36524.0))),
                                o.floor(o.fdiv(doe, 146096.0))), 365.0))
    doy = o.fsub(doe, o.fsub(o.fadd(o.fmul(365.0, yoe), o.floor(o.fdiv(yoe, 4.0))), o.floor(o.fdiv(yoe, 100.0))))
    mp = o.floor(o.fdiv(o.fadd(o.fmul(5.0, doy), 2.0), 153.0))
    date = o.fadd(o.fsub(doy, o.floor(o.fdiv(o.fadd(o.fmul(153.0, mp), 2.0), 5.0))), 1.0)
    month = o.sel(o.lt(mp, 10.0), o.fadd(mp, 3.0), o.fsub(mp, 9.0))
    year = o.fadd(o.fadd(yoe, o.fmul(era, 400.0)), o.sel(o.le(month, 2.0), 1.0, 0.0))
    return {"Year": year, "Month": month, "Date": date}


def season(o, Hours):
    """windsim.js seasonal(WIND.mean / WIND.diurnal, hours): the month's value eased towards the neighbour month's."""
    c = o.call("Civil", Days=o.floor(o.fdiv(Hours, 24.0)))
    m = o.toint(o.fsub(c["Month"], 1.0))
    length = o.days_in_month(o.toint(c["Year"]), o.toint(c["Month"]))
    f = o.fsub(o.fdiv(o.fsub(c["Date"], 0.5), length), 0.5)
    n = o.isel(o.ge(f, 0.0), o.imod(o.iadd(m, 1), 12), o.imod(o.iadd(m, 11), 12))
    out = {}
    for name, table in (("Mean", "WindMean"), ("Diurnal", "WindDiurnal")):
        a, b = o.item(table, m), o.item(table, n)
        out[name] = o.fadd(a, o.fmul(o.fsub(b, a), o.fn("Abs", f)))
    return out


def seed(o, i, mult, add):
    return o.mod(o.add(o.mod(o.add(o.mul(i, mult), add), M32), M32), M32)  # (seed >>> 0, also for a negative index)


def regime(o, I, Month0, W):
    d = o.call("Draw", State=seed(o, I, 2654435761, 977))
    g1 = o.call("Gauss", State=d["Next"])
    g2 = o.call("Gauss", State=g1["Next"])
    prevail = o.lt(d["Value"], o.item("WindPrevail", Month0))
    frm = o.sel(prevail, o.fadd(float(W["from"]), o.fmul(g1["G"], float(W["spread"]))),
                o.fadd(float(W["other"]), o.fmul(g1["G"], float(W["otherSpread"]))))
    a = o.fmul(frm, RAD)
    rs = float(W["regimeSpread"])
    return {"X": o.fmul(o.fn("Sin", a), -1.0), "Z": o.fn("Cos", a), "K": o.fn("Exp", o.fsub(o.fmul(g2["G"], rs), (rs * rs) / 2))}


def nudge(o, I, W):
    g1 = o.call("Gauss", State=seed(o, I, 1597334677, 31))
    g2 = o.call("Gauss", State=g1["Next"])
    gs = float(W["gustSpread"])
    return {"Turn": o.fmul(g1["G"], float(W["veer"])), "K": o.fn("Exp", o.fsub(o.fmul(g2["G"], gs), (gs * gs) / 2))}


def sim_wind(o, Year, Month, Day, Hour, Rain, Storm, W):
    """windsim.js simWind(y, m, d, hour, { rain, storm }) → { X, Z } m/s downwind."""
    h = o.fadd(o.fmul(o.call("DaysFrom", Y=Year, M=Month, D=Day)["Days"], 24.0), Hour)
    reg, step = float(W["regime"]), float(W["step"])
    ri = o.floor64(o.fdiv(h, reg))
    rf = o.ease(o.fsub(o.fdiv(h, reg), o.i2d(ri)))

    def mo(i):  # new Date(i * W.regime * 3600000).getUTCMonth()
        return o.toint(o.fsub(o.call("Civil", Days=o.floor(o.fdiv(o.fmul(o.i2d(i), reg), 24.0)))["Month"], 1.0))
    ri1 = o.add(ri, 1)
    A, B = o.call("Regime", I=ri, Month0=mo(ri)), o.call("Regime", I=ri1, Month0=mo(ri1))
    x, z = o.lerp(A["X"], B["X"], rf), o.lerp(A["Z"], B["Z"], rf)
    length = o.fn("Sqrt", o.fadd(o.fmul(x, x), o.fmul(z, z)))
    length = o.sel(o.lt(0.0, length), length, 1.0)
    x, z = o.fdiv(x, length), o.fdiv(z, length)
    k = o.lerp(A["K"], B["K"], rf)
    si = o.floor64(o.fdiv(h, step))
    sf = o.ease(o.fsub(o.fdiv(h, step), o.i2d(si)))
    P, Q = o.call("Nudge", I=si), o.call("Nudge", I=o.add(si, 1))
    turn = o.fmul(o.lerp(P["Turn"], Q["Turn"], sf), RAD)
    c, s = o.fn("Cos", turn), o.fn("Sin", turn)
    x, z = o.fsub(o.fmul(x, c), o.fmul(z, s)), o.fadd(o.fmul(x, s), o.fmul(z, c))
    k = o.fmul(k, o.lerp(P["K"], Q["K"], sf))
    se = o.call("Season", Hours=h)
    day = o.fadd(1.0, o.fmul(se["Diurnal"], o.fn("Cos", o.fmul(o.fmul(o.fdiv(o.fsub(Hour, float(W["peak"])), 24.0), math.pi), 2.0))))
    speed = o.fadd(o.fadd(o.fmul(o.fmul(se["Mean"], k), day), o.fmul(float(W["rain"]), o.clamp(Rain, 0.0, 1.0))),
                   o.sel(Storm, float(W["storm"]), 0.0))
    speed = o.fmin(float(W["max"]), speed)
    return {"X": o.fmul(x, speed), "Z": o.fmul(z, speed)}


def _functions():
    W = params()["wind"]
    return {  # name: (inputs, outputs, kinds, body)
        "Imul": ([("A", "i64"), ("B", "i64")], [("R", "i64")], None, imul),
        "Draw": ([("State", "i64")], [("Next", "i64"), ("Value", "real")], None, draw),
        "Gauss": ([("State", "i64")], [("Next", "i64"), ("G", "real")], None, gauss),
        "DaysFrom": ([("Y", "real"), ("M", "real"), ("D", "real")], [("Days", "real")], None, days_from),
        "Civil": ([("Days", "real")], [("Year", "real"), ("Month", "real"), ("Date", "real")], None, civil),
        "Season": ([("Hours", "real")], [("Mean", "real"), ("Diurnal", "real")], None, season),
        "Regime": ([("I", "i64"), ("Month0", "int")], [("X", "real"), ("Z", "real"), ("K", "real")], None,
                   lambda o, I, Month0: regime(o, I, Month0, W)),
        "Nudge": ([("I", "i64")], [("Turn", "real"), ("K", "real")], None, lambda o, I: nudge(o, I, W)),
        "SimWind": ([("Year", "real"), ("Month", "real"), ("Day", "real"), ("Hour", "real"), ("Rain", "real"),
                     ("Storm", "bool")], [("X", "real"), ("Z", "real")], None,
                    lambda o, **a: sim_wind(o, W=W, **a)),
    }


FUNCTIONS = _functions()
NAMES = tuple(FUNCTIONS)
TABLES = {"WindPrevail": "prevail", "WindMean": "mean", "WindDiurnal": "diurnal"}


def simulate(year, month, day, hour, rain=0.0, storm=False):
    """The transcription folded on Python numbers (no Blueprint): what SimWind computes."""
    W = params()["wind"]
    o = Ops(None, arrays={t: W[k] for t, k in TABLES.items()})
    r = FUNCTIONS["SimWind"][3](o, Year=float(year), Month=float(month), Day=float(day), Hour=float(hour),
                                Rain=float(rain), Storm=bool(storm))
    return r["X"], r["Z"]


def build(bp, me):
    """Adds the table variables and the pure functions (in dependency order) to `bp`; `me` is its class path + ':'.
    The caller sets the defaults with `defaults()` after compiling."""
    import unreal as u
    import player_parts as pp
    kinds = {"i64": u.BlueprintEditorLibrary.get_basic_type_by_name("int64"), "int": pp.INT, "real": pp.REAL, "bool": pp.BOOL}
    pp.variables(bp, {t: pp.array(pp.REAL) for t in TABLES})
    for name, (inputs, outputs, _, body) in FUNCTIONS.items():
        g, p = pp.function(bp, name, [(n, kinds[k]) for n, k in inputs], [(n, kinds[k]) for n, k in outputs], pure=True)
        g.ret(**body(Ops(g, me), **p))


def defaults():
    W = params()["wind"]
    return {t: [float(v) for v in W[k]] for t, k in TABLES.items()}
