"""#2950: the ponies' curiosity, head turn and live motion on top of their baked day (paddock_ponies.py).

The web (src/paddock.js, src/ponymotion.js, #2127) runs these per frame; the export bakes only the ponies' walking and
grazing day with nobody near. Here they run live in BP_LundenPaddockPony and a generated Animation Blueprint per pony:

- Curiosity (src/paddock.js decide/stepPony): the visitor within `curious.rangeCm` sends a pony to the waypoint nearest
  the visitor (not within `apartCm` of the other pony's goal); it walks there by the web's `hop` (straight when the way
  is clear on the route grid's clear cells, else the clear waypoint within `hopCm` nearest the goal), watches for
  `watchSeconds` turning its body to the visitor, decides again, and once the visitor has gone walks back to where its
  day has got to (as from rain cover, #2660) and rejoins it.
- The head turn (animate: headYaw), the weight shift and resting hind leg, chewing, the ears, the tail's wind-blown
  spring chain and the summer flies' tail swats (src/ponymotion.js stepPonyMotion), and the slow grazing step's leg swing
  (ponyOffsets): StepMotion computes the web's numbers and Bones turns them into one rotator per bone.
- ABP_LundenPony_<name> (generated next to the pony's skeleton, /Game/Lunden/Generated/PaddockPonies) plays the four
  clips through a Blend Poses by Int with the web's 0.2 s crossfade (write(): fadeOut/fadeIn 0.2), then adds the bone
  rotators (Transform (Modify) Bone, additive in bone space: the web's local post-rotations). It reads them from its
  patrol (the patrol whose Bird is its owner) every update.

Axes: the GLB's bones all rest unrotated and Interchange maps the web's local (x left, y up, z nose) to Unreal's
(X, Z, Y) (probed on the imported skeleton): a mirror, so a web rotation by a about x / y / z is a rotation by -a about
Unreal X / Z / Y.

#3202: the mane in the wind and the flies' skin twitch (the web's `uPonyMane`/`uPonyTwitch` in src/paddock.js
patchPonyMotion): StepMotion writes ManeX/ManeZ/ManeRipple and the fly's TwitchAmp/X/Y/Z as the figure's custom primitive
data (COAT_DATA), and coat_motion gives each pony's generated M_PonyCoat the web's vertex shader as world position offset:
on the bind pose (Pre-Skinned Position, Normal), in the mesh's frame, turned into world space after skinning (the web
moves the bind pose before skinning, so on a lowered neck its offset leans with the neck; here it stays in the body's
frame: a few cm, not visible). The ripple and the shiver run on the material's game time.
"""

import ast
import math

import unreal as u

import player_parts as pp

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
R, I, B, V = pp.REAL, pp.INT, pp.BOOL, pp.VEC
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather.MPC_LundenWeather"
GENERATED = "/Game/Lunden/Generated/PaddockPonies"
LEGS = (("Front_L", 0.0), ("Back_R", math.pi / 2), ("Front_R", math.pi), ("Back_L", 3 * math.pi / 2))
BONES = ["Root", "Neck", "Head", "Ear_L", "Ear_R", "Tail_Base", "Tail_Mid", "Tail_Tip"] + [
    f"{part}_{leg}" for leg, _ in LEGS for part in ("Leg", "Knee", "Hoof")]


def bone_var(name):
    return "Bone" + name.replace("_", "")


# Inputs of the motion and of the ABP; the curiosity's own variables
VARS = {
    "Curiosity": B, "CuriousRange": R, "CuriousApart": R, "CuriousArrive": R, "WatchMin": R, "WatchMax": R,
    "WatchTurn": R, "HopCm": R, "Waypoints": pp.array(V), "ClearCells": pp.array(B), "Goal": V, "Leg": V, "WatchLeft": R,
    "HopBest": V, "HopScore": R, "HopFound": B, "WayClear": B, "WayFrom": V, "WayTo": V, "WaySteps": I, "Eye": V,
    "OtherGoal": V, "OtherHas": B, "GoalPick": V, "GoalScore": R,
    # the motion: ABP inputs
    "LastAt": V, "HasLast": B, "Here": V, "Fwd": V, "Nose": V, "MonthNow": I, "Moved": R, "WindX": R, "WindY": R,
    **{bone_var(b): pp.ROT for b in BONES},
}
# #3202: the coat's custom primitive data, in order (coat_motion's inputs)
COAT_DATA = ("ManeX", "ManeZ", "ManeRipple", "TwitchAmp", "TwitchX", "TwitchY", "TwitchZ")
COAT_LABEL = "Lunden pony mane and twitch (#3202, src/paddock.js patchPonyMotion)"
# src/paddock.js patchPonyMotion's vertex shader on the bind pose in web metres (x left, y up, z nose; Interchange's mesh
# frame is X = x, Y = z, Z = y in cm): the mane and forelock (the palette's 0.2-0.4 UV band above the withers and ahead of
# the shoulder) follow the wind with a travelling ripple; the coat (UV below 0.2) shivers along its normal round the fly.
COAT_CODE = """float3 w = float3(P.x, P.z, P.y) * 0.01;
float3 n = float3(N.x, N.z, N.y);
float hair = step(0.2, UV.x) * step(UV.x, 0.4) * step(1.15, w.y) * step(0.35, w.z);
float rip = sin(Time * 6.3 + w.z * 15.0);
float rip2 = cos(Time * 4.7 + w.z * 11.0 + w.y * 7.0);
float3 d = float3(0, 0, 0);
d.xz = hair * (float2(ManeX, ManeZ) + ManeRipple * float2(rip, rip2));
d.y = hair * 0.25 * length(float2(ManeX, ManeZ));
float3 dv = w - float3(TwitchX, TwitchY, TwitchZ);
float coat = 1.0 - step(0.2, UV.x);
d += n * (coat * TwitchAmp * exp(-dot(dv, dv) / Radius2) * sin(Time * 55.0));
return float3(d.x, d.z, d.y) * 100.0;"""
FUNCTIONS = ("ClearWay", "Hop", "ClaimGoal", "Decide", "DecideFrom", "StartHome", "CuriousCheck", "CuriousStep", "StepMotion", "Bones")
SEQ_PREFIX = "Mo"


class Seq:
    """Compile `name = expression` lines into KismetMathLibrary nodes, each name set to its own real/bool variable
    (`Mo<name>`) at once, in order, so a later line reads the value the web's sequential code reads (after
    build_audio.py Expr). Names of `ext` are read through their getter each time; `k` holds folded constants.
    Functions: min max clamp pow exp sin sqrt abs atan2 wrap select rand."""

    BIN = {ast.Add: "Add_DoubleDouble", ast.Sub: "Subtract_DoubleDouble", ast.Mult: "Multiply_DoubleDouble",
           ast.Div: "Divide_DoubleDouble"}
    CMP = {ast.Gt: "Greater_DoubleDouble", ast.GtE: "GreaterEqual_DoubleDouble", ast.Lt: "Less_DoubleDouble",
           ast.LtE: "LessEqual_DoubleDouble"}
    PY = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
          ast.Div: lambda a, b: a / b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
          ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b}

    def __init__(self, g, k, ext):
        self.g, self.k, self.ext = g, dict(k), dict(ext)

    @staticmethod
    def names(text):
        """{name: is_bool} of the assigned names (for the variable declarations)."""
        found = {}
        for line in Seq.lines(text):
            name, expr = (s.strip() for s in line.split("=", 1))
            node = ast.parse(expr, mode="eval").body
            boolean = isinstance(node, (ast.Compare, ast.BoolOp)) or (isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not))
            found[name] = found.get(name, boolean)
        return found

    @staticmethod
    def lines(text):
        return [l.split("#", 1)[0].strip() for l in text.strip().splitlines() if l.split("#", 1)[0].strip()]

    def run(self, text):
        for name in self.names(text):
            self.ext.setdefault(name, lambda n=name: self.g.get(SEQ_PREFIX + n))
        for line in self.lines(text):
            name, expr = (s.strip() for s in line.split("=", 1))
            v = self.ev(ast.parse(expr, mode="eval").body)
            self.g.set(SEQ_PREFIX + name, float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v)
            self.ext[name] = lambda n=name: self.g.get(SEQ_PREFIX + n)
        return self

    def op(self, name, **pins):
        return self.g.op(name, **pins)

    @staticmethod
    def const(v):
        return not isinstance(v, u.BlueprintGraphPin)

    def ev(self, n):
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, bool) else float(n.value)
        if isinstance(n, ast.Name):
            if n.id in self.k:
                return float(self.k[n.id])
            if n.id in self.ext:
                return self.ext[n.id]()
            raise RuntimeError("Seq: unknown name " + n.id)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            v = self.ev(n.operand)
            return -v if self.const(v) else self.op("Multiply_DoubleDouble", A=v, B=-1.0)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            v = self.ev(n.operand)
            return (not v) if self.const(v) else self.op("Not_PreBool", A=v)
        if isinstance(n, (ast.BinOp, ast.Compare)):
            a = self.ev(n.left)
            kind = type(n.op) if isinstance(n, ast.BinOp) else type(n.ops[0])
            b = self.ev(n.right if isinstance(n, ast.BinOp) else n.comparators[0])
            if self.const(a) and self.const(b):
                return self.PY[kind](a, b)
            return self.op((self.BIN if isinstance(n, ast.BinOp) else self.CMP)[kind], A=a, B=b)
        if isinstance(n, ast.BoolOp):
            vals = [self.ev(v) for v in n.values]
            out = vals[0]
            for v in vals[1:]:
                out = self.op("BooleanAND" if isinstance(n.op, ast.And) else "BooleanOR", A=out, B=v)
            return out
        if isinstance(n, ast.Call):
            f, args = n.func.id, [self.ev(a) for a in n.args]
            if f == "rand":
                return self.op("RandomFloat")
            if all(self.const(a) for a in args) and f not in ("select", "wrap"):
                return {"min": min, "max": max, "clamp": lambda v, lo, hi: min(max(v, lo), hi), "pow": pow,
                        "exp": math.exp, "sin": math.sin, "sqrt": math.sqrt, "abs": abs, "atan2": math.atan2}[f](*args)
            if f in ("min", "max"):
                return self.op("FMin" if f == "min" else "FMax", A=args[0], B=args[1])
            if f == "clamp":
                return self.op("FClamp", Value=args[0], Min=args[1], Max=args[2])
            if f == "pow":
                return self.op("MultiplyMultiply_FloatFloat", Base=args[0], Exp=args[1])
            if f in ("exp", "sin", "sqrt", "abs"):
                return self.op({"exp": "Exp", "sin": "Sin", "sqrt": "Sqrt", "abs": "Abs"}[f], A=args[0])
            if f == "atan2":
                return self.op("Atan2", Y=args[0], X=args[1])
            if f == "wrap":
                return self.op("FWrap", Value=args[0], Min=args[1], Max=args[2])
            if f == "select":
                c, a, b = args
                if self.const(c):
                    return a if c else b
                return self.op("SelectFloat", A=a, B=b, bPickA=c)
            raise RuntimeError("Seq: unknown function " + f)
        raise RuntimeError("Seq: unsupported syntax " + ast.dump(n))


# The web's motion, line by line (src/ponymotion.js stepPonyMotion, src/sitewind.js siteWindOffset, src/paddock.js
# animate/ponyOffsets). Inputs: dt, T (game seconds), Standing, Walking, Grazing, Attentive, Flies, Pet, Watch, WalkClip,
# Speed (m/s over ground this frame), Bearing (rad from the nose to the visitor, + = its left), Lx/Ly (the pony's left in
# Unreal ground axes), Nx/Ny (its nose), Ax/Ay (its place in m), Wx/Wy (MPC_LundenWeather WindX/Y, downwind m/s).
MOTION = """
# weight shift
ShiftT = ShiftT - dt
ShiftFire = ShiftT <= 0
R1 = rand()
R2 = rand()
ShiftT = select(ShiftFire, shiftP0 + R1 * (shiftP1 - shiftP0), ShiftT)
Side = select(ShiftFire, select(R2 < 0.75, 0 - Side, Side), Side)
Lean = Lean + (select(Standing, Side, 0) - Lean) * min(1, dt * shiftEase)
Rest = Rest + (select(Standing, 1, 0) - Rest) * min(1, dt * shiftEase * 1.5)
# chewing with the head down
Eat = Eat + (select(Grazing, 1, 0) - Eat) * min(1, dt * 3)
ChewPh = wrap(ChewPh + dt * 6.2832 * chewHz, 0, 62.832)
Chew = max(0, sin(ChewPh)) * Eat
Grind = sin(ChewPh + 1.2) * Eat
# flies (before the ears, which read the twitch of the fly before this frame's, as the web)
TwitchT = max(0, TwitchT - dt)
TwitchA = select(TwitchT > 0, sin(TwitchT / flySecs * 3.14159265), 0)
Swat = max(0, Swat - dt)
"""
EAR = """
EarT{i} = EarT{i} - dt
EarFire{i} = EarT{i} <= 0
R1 = rand()
R2 = rand()
EarT{i} = select(EarFire{i}, earP0 + R1 * (earP1 - earP0), EarT{i})
EarTy{i} = select(EarFire{i}, select(Attentive, (R2 - 0.5) * 0.3 * earTurn, (R2 * 2 - 1) * earTurn), EarTy{i})
EarTy{i} = select(Attentive, EarTy{i} * max(0, 1 - dt * 2), EarTy{i})
EarY{i} = clamp(EarY{i} + (EarTy{i} - EarY{i}) * min(1, dt * earEase), 0 - earTurn, earTurn)
EarFlat{i} = TwitchA > 0 and {side}
EarX{i} = clamp(EarX{i} + (select(EarFlat{i}, earBack, 0) - EarX{i}) * min(1, dt * earEase), 0 - earBack, earBack)
"""
FLIES = """
FlyT = select(Flies, FlyT - dt, max(FlyT, 1))
FlyFire = Flies and FlyT <= 0
R1 = rand()
R2 = rand()
R3 = rand()
FlyT = select(FlyFire, flyP0 + R1 * (flyP1 - flyP0), FlyT)
SwatSide = select(FlyFire, select(R2 < 0.5, -1, 1), SwatSide)
TwitchT = select(FlyFire, flySecs, TwitchT)
Swat = select(FlyFire and R3 < 0.6, swatSecs, Swat)
# #3202: where the fly landed (the pony's bind space, m: x its left, y up, z its nose): the shoulder, or the rump when it swats
R4 = rand()
R5 = rand()
R6 = rand()
TwitchX = select(FlyFire, SwatSide * (0.2 + R4 * 0.06), TwitchX)
TwitchY = select(FlyFire, 0.95 + R5 * 0.2, TwitchY)
TwitchZ = select(FlyFire, select(R3 < 0.6, -0.35 - R6 * 0.25, 0.1 + R6 * 0.25), TwitchZ)
TwitchAmp = TwitchA * flyTwitch
# the site wind at the pony, in its own frame (wx: towards its left, wz: towards its nose)
WindSpeed = sqrt(Wx * Wx + Wy * Wy)
WindP = min(1, pow(max(0, WindSpeed / windFull), windGamma))
Power = select(WindP <= windKnee, WindP, windKnee + (windTop - windKnee) * (1 - exp((windKnee - WindP) / (windTop - windKnee))))
Dx = Wx / max(WindSpeed, 0.001)
Dy = Wy / max(WindSpeed, 0.001)
Ph = Ax * phase0 + Ay * phase1
Gust = 1 - gustDepth + gustDepth * sin(T * gustFreq - (Ax * Dx + Ay * Dy) * gustWave)
WindA = (windLean + sin(T * windFreq + Ph) + windHarmonic * sin(T * windFreq * 2.37 + Ph * 1.7)) * Gust
WindB = windSide * sin(T * windFreq * 0.71 + Ph + 1.3) * Gust
Ox = (Dx * WindA - Dy * WindB) * Power
Oy = (Dy * WindA + Dx * WindB) * Power
OLen = sqrt(Ox * Ox + Oy * Oy)
OScale = select(OLen > windCap, windCap / max(OLen, 0.000001), 1)
WLeft = (Ox * Lx + Oy * Ly) * OScale
WNose = (Ox * Nx + Oy * Ny) * OScale
# #3202: the mane's wind (src/ponymotion.js m.mane, for the coat material's world position offset)
ManeX = clamp(WLeft * maneWind, 0 - maneMax, maneMax)
ManeZ = clamp(WNose * maneWind, 0 - maneMax, maneMax)
ManeRipple = maneRipple * min(1, Power * 1.5)
# the tail: a damped spring chain (base, mid, tip)
SwatTerm = select(Swat > 0, sin((1 - Swat / swatSecs) * 3.14159265) * swatAmp * SwatSide, 0)
Sway = tailSway * sin(T * 0.9) * select(Standing, 1, 0.4)
TailZ = clamp(WLeft * tailWind * 0.6, 0 - tailWind, tailWind) + Sway + SwatTerm
TailX = max(0, 0 - WNose) * tailLift * 0.6 + select(Walking, tailWalk, 0)
Flutter = sin(T * 5.1 + ChewPh * 0.1) * 0.08 * Power
"""
TAIL = """
Tg{i} = {gz}
Tgx{i} = {gx}
Tvz{i} = Tvz{i} + ((Tg{i} - Tz{i}) * tailStiff - Tvz{i} * tailDamp) * dt
Tz{i} = clamp(Tz{i} + Tvz{i} * dt, 0 - tailMax, tailMax)
Tvx{i} = Tvx{i} + ((Tgx{i} - Tx{i}) * tailStiff - Tvx{i} * tailDamp) * dt
Tx{i} = clamp(Tx{i} + Tvx{i} * dt, 0 - tailMax * 0.6, tailMax * 0.6)
"""
LOOK = """
# the head turns to the visitor while it is petted or watching (src/paddock.js animate)
HeadT = select(Pet, lookPet, select(Watch, lookWatch, 0)) * clamp(Bearing, 0 - lookMax, lookMax)
HeadYaw = HeadYaw + (HeadT - HeadYaw) * min(1, dt * lookEase)
# a slow grazing step swings the legs (animate: amp, phase from the step's speed; ponyOffsets when not walking)
Stepping = Speed > 0.05 and not WalkClip
LegSpeed = select(Stepping, clamp(Speed, legMin, legTop), 0)
Amp = Amp + (select(Stepping, 0.5 * min(1, LegSpeed / legTop + 0.3), 0) - Amp) * min(1, dt * legEase)
Phase = wrap(Phase + dt * (LegSpeed / legStride) * 6.2832, 0, 6.2832)
Swing = select(Amp > 0.02 and not WalkClip, min(1, Amp * 2), 0)
RestR = max(0, Lean) * Rest
RestL = max(0, 0 - Lean) * Rest
"""


def motion_text():
    text = MOTION
    for i, side in ((0, "SwatSide > 0"), (1, "SwatSide < 0")):
        text += EAR.format(i=i, side=side)
    text += FLIES
    for i in range(3):
        gz = "TailZ" if i == 0 else f"(Tz{i - 1} - Tg{i - 1}) * tailLag + clamp(WLeft * tailWind * 0.25, 0 - tailWind, tailWind) + Flutter * {i}"
        gx = "TailX" if i == 0 else f"(Tx{i - 1} - Tgx{i - 1}) * tailLag * 0.5 + max(0, 0 - WNose) * tailLift * 0.2"
        text += TAIL.format(i=i, gz=gz, gx=gx)
    return text + LOOK


def constants(spec):
    M, W, Lg = spec["pony"], spec["wind"], spec["legs"]
    sh, ch, ea, ta, fl = M["shift"], M["chew"], M["ears"], M["tail"], M["flies"]
    return {
        "shiftP0": sh["period"][0], "shiftP1": sh["period"][1], "shiftEase": sh["ease"], "chewHz": ch["hz"],
        "earP0": ea["period"][0], "earP1": ea["period"][1], "earTurn": ea["turn"], "earBack": ea["back"], "earEase": ea["ease"],
        "flyP0": fl["interval"][0], "flyP1": fl["interval"][1], "flySecs": fl["secs"], "swatSecs": fl["swatSecs"], "swatAmp": fl["swat"],
        "flyTwitch": fl["twitch"], "maneWind": M["mane"]["wind"], "maneMax": M["mane"]["max"], "maneRipple": M["mane"]["ripple"],
        "windFull": W["power"]["full"], "windGamma": W["power"]["gamma"], "windKnee": W["power"]["knee"], "windTop": W["power"]["top"],
        "phase0": W["phase"][0], "phase1": W["phase"][1], "gustDepth": W["gust"]["depth"], "gustFreq": W["gust"]["freq"],
        "gustWave": W["gust"]["wave"], "windLean": W["lean"], "windSide": W["side"], "windHarmonic": W["harmonic"],
        "windFreq": W["freq"], "windCap": W["maxDisplacement"] / W["weight"],
        "tailSway": ta["sway"], "tailWind": ta["wind"], "tailLift": ta["lift"], "tailWalk": ta["walk"], "tailStiff": ta["stiff"],
        "tailDamp": ta["damp"], "tailLag": ta["lag"], "tailMax": ta["max"],
        "lookPet": spec["look"]["pet"], "lookWatch": spec["look"]["watch"], "lookMax": math.radians(spec["look"]["maxDegrees"]),
        "lookEase": spec["look"]["ease"], "legMin": Lg["minSpeed"], "legTop": Lg["speed"], "legStride": Lg["stride"], "legEase": Lg["ease"],
    }


def defaults(spec, seed):
    """Instance values: the motion's start state (src/ponymotion.js newPonyMotion, on Python's seeded random) and the
    curiosity's settings."""
    import random
    rnd = random.Random(seed * 7919 + 2127)
    M, C = spec["pony"], spec["curious"]
    span = lambda ab: ab[0] + rnd.random() * (ab[1] - ab[0])
    values = {SEQ_PREFIX + n: (False if boolean else 0.0) for n, boolean in Seq.names("Speed = 0\n" + all_text()).items()}
    values.update({SEQ_PREFIX + "Side": -1.0 if rnd.random() < 0.5 else 1.0, SEQ_PREFIX + "ShiftT": span(M["shift"]["period"]),
                   SEQ_PREFIX + "ChewPh": rnd.random() * 6.28, SEQ_PREFIX + "EarT0": span(M["ears"]["period"]),
                   SEQ_PREFIX + "EarT1": span(M["ears"]["period"]), SEQ_PREFIX + "FlyT": span(M["flies"]["interval"]),
                   SEQ_PREFIX + "SwatSide": 1.0})
    values.update({"Curiosity": True, "CuriousRange": float(C["rangeCm"]), "CuriousApart": float(C["apartCm"]),
                   "CuriousArrive": float(C["arriveCm"]), "WatchMin": float(C["watchSeconds"][0]),
                   "WatchMax": float(C["watchSeconds"][1]), "WatchTurn": float(C["watchTurnDegrees"]), "HopCm": float(C["hopCm"]),
                   "Waypoints": [u.Vector(*w) for w in C["waypoints"]], "HasLast": False})
    return values


# Curiosity -------------------------------------------------------------------------------------------------------------

def op(g, name, **args):
    return g.op(name, **args)


def now(g):
    return g.pure("GameplayStatics:GetTimeSeconds")


def eye(g):
    return g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))


def here(g):
    return g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))


def clear_way(bp, me):
    """ClearWay(From, To) -> Clear: every 40 cm along the straight line (beyond the first 150 cm, where a pony that
    stands on a cell next to a trunk or the fence starts) lies on a clear cell of the route grid (src/paddock.js clear
    and #2660's walls)."""
    g, p = pp.function(bp, "ClearWay", [("From", V), ("To", V)], [("Clear", B)])
    g.set("WayFrom", p["From"])
    g.set("WayTo", p["To"])
    g.set("WayClear", True)
    length = op(g, "Vector_Distance2D", V1=g.get("WayFrom"), V2=g.get("WayTo"))
    g.set("WaySteps", op(g, "FCeil", A=op(g, "Divide_DoubleDouble", A=length, B=40.0)))
    index, done = g.count(1, g.get("WaySteps"))
    g.branch(g.get("WayClear"))
    t = op(g, "Divide_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=index), B=op(g, "Conv_IntToDouble", InInt=g.get("WaySteps")))
    at = op(g, "VLerp", A=g.get("WayFrom"), B=g.get("WayTo"), Alpha=t)
    g.branch(op(g, "Greater_DoubleDouble", A=op(g, "Vector_Distance2D", V1=at, V2=g.get("WayFrom")), B=150.0))
    cell = pp.out(g.node_of(me + "CellOf", At=at), "Cell")
    g.set("WayClear", g.item(g.get("ClearCells"), cell))
    d = g.fork(done, 500)
    d.ret(Clear=d.get("WayClear"))


def hop(bp, me):
    """Hop(From, Goal) -> Point: src/paddock.js hop: the goal when the way there is clear, else the clear waypoint within
    HopCm of From nearest the goal; the goal itself when there is none (it walks straight there rather than stand)."""
    g, p = pp.function(bp, "Hop", [("From", V), ("Goal", V)], [("Point", V)])
    direct = g.branch(pp.out(g.node_of(me + "ClearWay", From=p["From"], To=p["Goal"]), "Clear"))
    g.ret(Point=p["Goal"])
    s = g.fork(direct, 400)
    s.set("HopFound", False)
    s.set("HopScore", 1.0e12)
    w, _, done = s.loop(s.get("Waypoints"))
    s.branch(op(s, "Less_DoubleDouble", A=op(s, "Vector_Distance2D", V1=w, V2=p["From"]), B=s.get("HopCm")))
    s.branch(op(s, "Less_DoubleDouble", A=op(s, "Vector_Distance2D", V1=w, V2=p["Goal"]), B=s.get("HopScore")))
    s.branch(pp.out(s.node_of(me + "ClearWay", From=p["From"], To=w), "Clear"))
    s.set("HopScore", op(s, "Vector_Distance2D", V1=w, V2=p["Goal"]))
    s.set("HopBest", w)
    s.set("HopFound", True)
    d = s.fork(done, 800)
    d.ret(Point=op(d, "SelectVector", A=d.get("HopBest"), B=p["Goal"], bPickA=d.get("HopFound")))


def claim_goal(bp, mode_is):
    """ClaimGoal -> Goal, Has: the waypoint this pony walks to or watches from (asked by the other pony's Decide)."""
    g, _ = pp.function(bp, "ClaimGoal", outputs=[("Goal", V), ("Has", B)])
    g.ret(Goal=g.get("Goal"), Has=mode_is(g, "curious", "watch"))


def decide(bp, me, own_class):
    """Decide: the other pony's goal (ClaimGoal), then DecideFrom."""
    g, _ = pp.function(bp, "Decide")
    g.set("Eye", eye(g))
    g.set("OtherHas", False)
    g.set("GoalScore", 1.0e12)
    g.set("GoalPick", here(g))
    alone = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Other")))
    other = g.cast(g.get("Other"), ("CastToActor",), u.Actor.static_class(), own_class)
    claim = g.node_of(me + "ClaimGoal", target=other)
    g.set("OtherGoal", pp.out(claim, "Goal"))
    g.set("OtherHas", pp.out(claim, "Has"))
    g.run(me + "DecideFrom")
    g.fork(alone, 400).run(me + "DecideFrom")


def decide_from(bp, me, modes):
    """DecideFrom: src/paddock.js decide while the visitor is within range: the waypoint nearest the visitor that is not
    within CuriousApart of the other pony's goal; a walk there (Hop) when it is more than CuriousArrive away, else it
    watches for WatchMin..WatchMax s."""
    g, _ = pp.function(bp, "DecideFrom")
    w, _, done = g.loop(g.get("Waypoints"))
    g.branch(op(g, "Less_DoubleDouble", A=op(g, "Vector_Distance2D", V1=w, V2=g.get("Eye")), B=g.get("GoalScore")))
    free = g.branch(g.get("OtherHas"))
    g.branch(op(g, "GreaterEqual_DoubleDouble", A=op(g, "Vector_Distance2D", V1=w, V2=g.get("OtherGoal")), B=g.get("CuriousApart")))
    g.set("GoalScore", op(g, "Vector_Distance2D", V1=w, V2=g.get("Eye")))
    g.set("GoalPick", w)
    f = g.fork(free, 300)
    f.set("GoalScore", op(f, "Vector_Distance2D", V1=w, V2=f.get("Eye")))
    f.set("GoalPick", w)
    d = g.fork(done, 700)
    d.set("Goal", d.get("GoalPick"))
    watch = d.branch(op(d, "Greater_DoubleDouble", A=op(d, "Vector_Distance2D", V1=d.get("Goal"), V2=here(d)), B=d.get("CuriousArrive")))
    d.set("Leg", pp.out(d.node_of(me + "Hop", From=here(d), Goal=d.get("Goal")), "Point"))
    d.set("Mode", modes.index("curious"))
    s = d.fork(watch, 1000)
    s.set("Mode", modes.index("watch"))
    s.set("WatchLeft", op(s, "Lerp", A=s.get("WatchMin"), B=s.get("WatchMax"), Alpha=op(s, "RandomFloat")))


def start_home(bp, me, modes, sample_at):
    """StartHome: the visitor has gone: back to where its day will be by the time it gets there (as StartBack after
    rain cover, #2660), by Hop; Rejoin there."""
    g, _ = pp.function(bp, "StartHome")
    g.set("Eta", op(g, "Divide_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=op(g, "Vector_Distance2D", V1=here(g), V2=sample_at(g, g.get("Cursor"))), B=1.3),
                    B=op(g, "FMax", A=g.get("WalkCm"), B=1.0)))
    g.set("BackCursor", op(g, "Add_DoubleDouble", A=g.get("Cursor"), B=op(g, "Multiply_DoubleDouble", A=g.get("Eta"), B=g.get("Rate"))))
    g.set("Goal", sample_at(g, g.get("BackCursor")))
    g.set("Leg", pp.out(g.node_of(me + "Hop", From=here(g), Goal=g.get("Goal")), "Point"))
    g.set("Mode", modes.index("home"))


def near_visitor(g):
    return op(g, "Less_DoubleDouble", A=op(g, "Vector_Distance2D", V1=eye(g), V2=here(g)), B=g.get("CuriousRange"))


def curious_check(bp, me, mode_is):
    """CuriousCheck (with UpdateWeather): on its day (not at the hay, petted, turning back, sheltering or in winter)
    and with the visitor within CuriousRange, the pony decides (src/paddock.js decide's `curious`). Sequential
    branches: every condition is read on its own."""
    g, _ = pp.function(bp, "CuriousCheck")
    g.branch(g.get("Curiosity"))
    g.branch(g.get("Started"))
    g.branch(op(g, "Not_PreBool", A=g.get("Shared")))  # #2962: not while following a web leader (pony_share.py)
    g.branch(mode_is(g, "patrol"))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0))
    g.branch(op(g, "Not_PreBool", A=g.get("Returning")))
    g.branch(op(g, "Not_PreBool", A=g.get("Winter")))
    g.branch(op(g, "Not_PreBool", A=g.get("Wanted")))
    g.branch(op(g, "Less_IntInt", A=g.item(g.get("Feeds"), op(g, "FFloor", A=g.get("Cursor"))), B=0))
    g.branch(near_visitor(g))
    g.run(me + "Decide")


def curious_step(bp, me, modes, mode_is, gaits):
    """CuriousStep(Delta): walking to the goal (curious) or home: WalkTo the current leg; at a leg Hop on, at the goal
    watch (curious) or Rejoin (home). Watching: it stands (the rig has no watch clip: idle, as the web's fallback) and
    turns its body to the visitor at WatchTurn; when WatchLeft has run out it decides again while the visitor is still in
    range, else it goes home."""
    g, p = pp.function(bp, "CuriousStep", [("Delta", R)])
    g.run(me + "StepHay", Delta=p["Delta"], Eating=False)
    walking = g.branch(mode_is(g, "watch"))
    g.run(me + "PlayGait", Gait=gaits.index("idle"))
    look = op(g, "FindLookAtRotation", Start=here(g), Target=eye(g))
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=look), "Yaw")
    turned = op(g, "RInterpTo_Constant", Current=g.pure("Actor:K2_GetActorRotation", target=g.get("Bird")),
                Target=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=op(g, "Subtract_DoubleDouble", A=yaw, B=90.0)),
                DeltaTime=p["Delta"], InterpSpeed=g.get("WatchTurn"))
    g.run("Actor:K2_SetActorRotation", target=g.get("Bird"), NewRotation=turned, bTeleportPhysics=True)
    g.set("WatchLeft", op(g, "Subtract_DoubleDouble", A=g.get("WatchLeft"), B=p["Delta"]))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("WatchLeft"), B=0.0))
    gone = []
    gone.append(g.branch(g.get("Curiosity")))
    gone.append(g.branch(op(g, "Not_PreBool", A=g.get("Winter"))))
    gone.append(g.branch(op(g, "Not_PreBool", A=g.get("Wanted"))))
    gone.append(g.branch(near_visitor(g)))
    g.run(me + "Decide")
    for k, pin in enumerate(gone):
        g.fork(pin, 400 + 150 * k).run(me + "StartHome")
    w = g.fork(walking, 1200)
    walk = w.node_of(me + "WalkTo", Delta=p["Delta"], Target=w.get("Leg"))
    w.branch(pp.out(walk, "Arrived"))
    leg = w.branch(op(w, "Less_DoubleDouble", A=op(w, "Vector_Distance2D", V1=w.get("Leg"), V2=w.get("Goal")), B=1.0))
    watching = w.branch(mode_is(w, "home"))
    w.run(me + "Rejoin")
    s = w.fork(watching, 1500)
    s.set("Mode", modes.index("watch"))
    s.set("WatchLeft", op(s, "Lerp", A=s.get("WatchMin"), B=s.get("WatchMax"), Alpha=op(s, "RandomFloat")))
    h = w.fork(leg, 1700)
    h.set("Leg", pp.out(h.node_of(me + "Hop", From=here(h), Goal=h.get("Goal")), "Point"))


BONE_TEXT = """
DegRoot = Lean * shiftRoll * 57.29578
DegNeck = 0 - HeadYaw * lookNeck * 57.29578
DegHeadX = 0 - Chew * chewNod * 57.29578
DegHeadY = 0 - Grind * chewGrind * 57.29578
DegHeadZ = 0 - HeadYaw * (1 - lookNeck) * 57.29578
DegEarLZ = 0 - EarY0 * 57.29578
DegEarLX = EarX0 * 57.29578
DegEarRZ = EarY1 * 57.29578
DegEarRX = EarX1 * 57.29578
"""
TAIL_NAMES = ("Tail_Base", "Tail_Mid", "Tail_Tip")


def bone_text():
    text = BONE_TEXT
    for i in range(3):
        text += f"DegTailY{i} = 0 - Tz{i} * 57.29578\nDegTailX{i} = 0 - Tx{i} * 57.29578\n"
    for leg, ph in LEGS:
        n, back = leg.replace("_", ""), leg.startswith("Back")
        a = ("RestR" if leg.endswith("R") else "RestL") if back else "0"
        text += (f"V{n} = sin(Phase + {ph!r})\n"
                 f"DegLeg{n} = (0 - V{n} * legSwing * Swing + shiftHip * {a}) * 57.29578\n"
                 f"DegKnee{n} = (0 - max(0, 0 - V{n}) * legKnee * Swing - shiftRest * {a}) * 57.29578\n"
                 f"DegHoof{n} = (V{n} * legHoof * Swing - shiftToe * {a}) * 57.29578\n")
    return text


HEAD = """
Walking = WalkClip or Speed > 0.05
Standing = not Walking and not Pet
Attentive = Pet or Watch
"""


def all_text():
    return HEAD + motion_text() + bone_text()


def seq_vars():
    """The motion's and bone angles' variables (StepMotion's Speed included)."""
    return {SEQ_PREFIX + n: (B if boolean else R) for n, boolean in Seq.names("Speed = 0\n" + all_text()).items()}


def bone_constants(spec):
    M, Lg = spec["pony"], spec["legs"]
    return {"shiftRoll": M["shift"]["roll"], "shiftHip": M["shift"]["hip"], "shiftRest": M["shift"]["rest"],
            "shiftToe": M["shift"]["toe"], "chewNod": M["chew"]["nod"], "chewGrind": M["chew"]["grind"],
            "lookNeck": spec["look"]["neck"], "legSwing": Lg["swing"], "legKnee": Lg["knee"], "legHoof": Lg["hoof"]}


def step_motion(bp, me, spec, modes, gaits):
    """StepMotion(Delta): the web's per-frame motion (src/ponymotion.js, src/paddock.js animate) from this frame's
    state, then Bones. Every frame, whatever the pony does."""
    g, p = pp.function(bp, "StepMotion", [("Delta", R)])
    bird = g.get("Bird")
    g.set("Here", g.pure("Actor:K2_GetActorLocation", target=bird))
    g.set("Fwd", g.pure("Actor:GetActorForwardVector", target=g.get("Bird")))
    g.set("Nose", g.pure("Actor:GetActorRightVector", target=g.get("Bird")))
    g.set("Eye", eye(g))
    g.set("WindX", g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=WEATHER, ParameterName="WindX"))
    g.set("WindY", g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=WEATHER, ParameterName="WindY"))
    g.set("Moved", op(g, "SelectFloat", A=op(g, "Vector_Distance2D", V1=g.get("Here"), V2=g.get("LastAt")), B=1.0e6,
                      bPickA=g.get("HasLast")))
    months = spec["pony"]["flies"]["months"]
    split = lambda name, k: (lambda: pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.get(name)), k))
    to_eye = lambda: op(g, "Subtract_VectorVector", A=g.get("Eye"), B=g.get("Here"))
    ext = {
        "dt": lambda: op(g, "FMin", A=p["Delta"], B=0.1),
        "T": lambda: now(g),
        "WalkClip": lambda: op(g, "EqualEqual_IntInt", A=g.get("ActiveGait"), B=gaits.index("walk")),
        "Grazing": lambda: op(g, "EqualEqual_IntInt", A=g.get("ActiveGait"), B=gaits.index("graze")),
        "Pet": lambda: op(g, "Greater_DoubleDouble", A=g.get("PetT"), B=0.0),
        "Watch": lambda: op(g, "EqualEqual_IntInt", A=g.get("Mode"), B=modes.index("watch")),
        "Flies": lambda: op(g, "BooleanAND", A=op(g, "BooleanAND", A=op(g, "InRange_IntInt", Value=g.get("MonthNow"), Min=min(months),
                                                                         Max=max(months), InclusiveMin=True, InclusiveMax=True),
                                                  B=op(g, "LessEqual_DoubleDouble", A=g.get("RainNow"), B=0.2)),
                             B=op(g, "BooleanAND", A=op(g, "Not_PreBool", A=g.get("Winter")),
                                  B=op(g, "NotEqual_IntInt", A=g.get("ActiveGait"), B=gaits.index("walk")))),
        "Moved": lambda: g.get("Moved"),
        "Bearing": lambda: op(g, "Atan2", Y=op(g, "Dot_VectorVector", A=to_eye(), B=g.get("Fwd")),
                              X=op(g, "Dot_VectorVector", A=to_eye(), B=g.get("Nose"))),
        "Lx": split("Fwd", "X"), "Ly": split("Fwd", "Y"), "Nx": split("Nose", "X"), "Ny": split("Nose", "Y"),
        "Ax": lambda: op(g, "Divide_DoubleDouble", A=split("Here", "X")(), B=100.0),
        "Ay": lambda: op(g, "Divide_DoubleDouble", A=split("Here", "Y")(), B=100.0),
        "Wx": lambda: g.get("WindX"), "Wy": lambda: g.get("WindY"),
    }
    seq = Seq(g, {**constants(spec), **bone_constants(spec)}, ext)
    seq.run("Speed = select(Moved < 100, Moved / 100 / max(dt, 0.001), 0)")
    seq.run(all_text())
    # #3202: the coat material's mane and twitch (coat_motion) read them as the figure's custom primitive data
    for index, name in enumerate(COAT_DATA):
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=g.get("Figure"), DataIndex=index, Value=g.get(SEQ_PREFIX + name))
    g.set("LastAt", g.get("Here"))
    g.set("HasLast", True)
    g.run(me + "Bones")


def bones(bp):
    """Bones: one rotator per bone from the angles (degrees, about Unreal's bone axes; the axes' signs: module doc)."""
    g, _ = pp.function(bp, "Bones")
    axis = {"X": u.Vector(1, 0, 0), "Y": u.Vector(0, 1, 0), "Z": u.Vector(0, 0, 1)}

    def rot(*parts):
        out = None
        for ax, name in parts:
            r = op(g, "RotatorFromAxisAndAngle", Axis=axis[ax], Angle=g.get(SEQ_PREFIX + name))
            out = r if out is None else op(g, "ComposeRotators", A=out, B=r)
        return out

    rows = {"Root": [("Y", "DegRoot")], "Neck": [("Z", "DegNeck")],
            "Head": [("X", "DegHeadX"), ("Y", "DegHeadY"), ("Z", "DegHeadZ")],
            "Ear_L": [("Z", "DegEarLZ"), ("X", "DegEarLX")], "Ear_R": [("Z", "DegEarRZ"), ("X", "DegEarRX")]}
    for i, name in enumerate(TAIL_NAMES):
        rows[name] = [("Y", f"DegTailY{i}"), ("X", f"DegTailX{i}")]
    for leg, _ in LEGS:
        for part in ("Leg", "Knee", "Hoof"):
            rows[f"{part}_{leg}"] = [("X", f"Deg{part}{leg.replace('_', '')}")]
    for name in BONES:
        g.set(bone_var(name), rot(*rows[name]))
    # the rug shares the body's roll (the web's rug shares its matrix); it hangs on the actor, the roll is the root bone's
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Rug")))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("Rug"),
          NewRelativeRotation=op(g, "ComposeRotators", A=g.get(bone_var("Root")), B=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("RugYaw"))),
          bSweep=False, bTeleport=True)


# The Animation Blueprint ----------------------------------------------------------------------------------------------

ABP_VARS = {"Patrol": BP.get_object_reference_type(u.Actor.static_class()), "IsWalk": B, "IsGraze": B, "IsPet": B,
            **{bone_var(b): pp.ROT for b in BONES}}


def anim_node(editor, name, x, y, **props):
    node = editor.create_node_from_name(name, u.Vector2D(x, y), [])
    if not node:
        raise RuntimeError("No anim graph action " + name)
    BP.set_node_pos(node, u.IntPoint(x, y))
    if props:
        data = node.get_editor_property("node")
        for key, v in props.items():
            data.set_editor_property(key, v)
        node.set_editor_property("node", data)
    return node


def bone_ref(name):
    ref = u.BoneReference()
    ref.set_editor_property("bone_name", name)
    return ref


def anim_blueprint(path, skeleton, mesh, clips, control_class, prefix, fade, gaits):
    """ABP_LundenPony_<name>: the four clips crossfaded (Blend Poses by bool, `fade` s, each clip restarted as it comes in,
    as the web's reset().fadeIn), then the patrol's bone rotators added in bone space."""
    if ASSETS.does_asset_exist(path):  # rebuilt in place: the site level's ponies hold its class
        abp = ASSETS.load_asset(path)
    else:
        factory = u.AnimBlueprintFactory()
        factory.set_editor_property("target_skeleton", skeleton)
        factory.set_editor_property("parent_class", u.AnimInstance)
        factory.set_editor_property("preview_skeletal_mesh", mesh)
        folder, name = path.rsplit("/", 1)
        abp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.AnimBlueprint, factory)
    if not abp:
        raise RuntimeError("Could not create " + path)
    pp.variables(abp, ABP_VARS)
    BP.compile_blueprint(abp)
    # Event graph: find the patrol whose Bird is the owner once, then read its gait and bone rotators every update
    ed = GRAPH.get_graph_editor_by_name(abp, "EventGraph")
    ed.remove_nodes(list(ed.list_all_nodes()))
    g = pp.Graph(ed, None, abp)
    found = [str(n) for n in ed.list_available_nodes([]) if str(n).replace(" ", "").endswith("EventBlueprintUpdateAnimation")]
    if not found:
        raise RuntimeError("No Event Blueprint Update Animation action")
    event = ed.create_node_from_name(found[0], u.Vector2D(0, 0), [])
    g.exec = pp.out(event, "then")
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Patrol")))
    patrol = g.cast(g.get("Patrol"), ("CastToActor",), u.Actor.static_class(), control_class)
    gait = g.get("ActiveGait", control_class.get_path_name(), patrol)
    g.set("IsWalk", g.op("EqualEqual_IntInt", A=gait, B=gaits.index("walk")))
    g.set("IsGraze", g.op("EqualEqual_IntInt", A=g.get("ActiveGait", control_class.get_path_name(), patrol), B=gaits.index("graze")))
    g.set("IsPet", g.op("EqualEqual_IntInt", A=g.get("ActiveGait", control_class.get_path_name(), patrol), B=gaits.index("pet")))
    for b in BONES:
        g.set(bone_var(b), g.get(bone_var(b), control_class.get_path_name(), patrol))
    f = g.fork(missing, 600)
    actors = pp.out(f.run("GameplayStatics:GetAllActorsOfClass", ActorClass=control_class.get_path_name()), "OutActors")
    actor, _, _ = f.loop(actors)
    typed = f.cast(actor, ("CastToActor",), u.Actor.static_class(), control_class)
    f.branch(f.op("EqualEqual_ObjectObject", A=f.get("Bird", control_class.get_path_name(), typed), B=f.pure("AnimInstance:GetOwningActor")))
    f.set("Patrol", actor)
    # Anim graph
    ed = GRAPH.get_graph_editor_by_name(abp, "AnimGraph")
    for n in ed.list_all_nodes():
        if n.get_class().get_name() != "AnimGraphNode_Root":
            ed.remove_nodes([n])
    root = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "AnimGraphNode_Root"][0]
    ag = pp.Graph(ed, None, abp)

    def var(name, x, y):
        node = ed.add_get_member_variable_node(name)
        BP.set_node_pos(node, u.IntPoint(x, y))
        return pp.out(node, name)

    players = {k: anim_node(ed, "Animation|Sequences|SequencePlayer", -3000, 300 * i, sequence=clips[k], loop_animation=True)
               for i, k in enumerate(gaits)}

    def choose(on, a, b, flag, x, y):
        node = anim_node(ed, "Animation|Blends|BlendPosesbybool", x, y)
        pp.link(pp.out(a, "Pose"), pp.inp(node, "BlendPose_0"))  # BlendPose_0: the pose while bActiveValue is true
        pp.link(pp.out(b, "Pose"), pp.inp(node, "BlendPose_1"))
        pp.link(var(flag, x - 300, y + 200), pp.inp(node, "bActiveValue"))
        pp.value(node, "BlendTime_0", fade)
        pp.value(node, "BlendTime_1", fade)
        data = node.get_editor_property("node")
        data.set_editor_property("child_upate_mode", u.BlendListChildUpdateMode.RESET_CHILD_ON_ACTIVATE)
        node.set_editor_property("node", data)
        return node

    pet = choose(True, players["pet"], players["idle"], "IsPet", -2600, 600)
    graze = choose(True, players["graze"], pet, "IsGraze", -2300, 400)
    walk = choose(True, players["walk"], graze, "IsWalk", -2000, 200)
    to_cs = anim_node(ed, "Animation|ConvertSpaces|LocalToComponent", -1800, 200)
    pp.link(pp.out(walk, "Pose"), pp.inp(to_cs, "LocalPose"))
    last, pin = to_cs, "ComponentPose"
    for i, b in enumerate(BONES):
        node = anim_node(ed, "Animation|SkeletalControls|Transform(Modify)Bone", -1600 + 200 * i, 200,
                         bone_to_modify=bone_ref(f"{prefix}Joint_{b}"),
                         rotation_mode=u.BoneModificationMode.BMM_ADDITIVE, rotation_space=u.BoneControlSpace.BCS_BONE_SPACE,
                         translation_mode=u.BoneModificationMode.BMM_IGNORE, scale_mode=u.BoneModificationMode.BMM_IGNORE)
        pp.link(pp.out(last, "Pose" if last is not to_cs else "ComponentPose"), pp.inp(node, "ComponentPose"))
        pp.link(var(bone_var(b), -1600 + 200 * i, 500), pp.inp(node, "Rotation"))
        last = node
    to_ls = anim_node(ed, "Animation|ConvertSpaces|ComponentToLocal", 3000, 200)
    pp.link(pp.out(last, "Pose"), pp.inp(to_ls, "ComponentPose"))
    pp.link(pp.out(to_ls, "Pose"), pp.inp(root, "Result"))
    del ag, pin
    pp.compiled(abp)
    if not ASSETS.save_loaded_asset(abp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return abp


# The coat's motion (#3202) ---------------------------------------------------------------------------------------------

def coat_motion(master, spec):
    """Give a pony's generated coat master (paddock_ponies.py M_PonyCoat, a copy of M_LundenGltfVertexColor) the web's
    mane and twitch as world position offset, reading COAT_DATA from the figure's custom primitive data. Kept when the
    node is already there with this code and radius; returns whether the material changed."""
    mel = u.MaterialEditingLibrary
    radius2 = float(spec["pony"]["flies"]["radius"]) ** 2
    code = COAT_CODE.replace("Radius2", f"{radius2:.6f}")
    current = mel.get_material_property_input_node(master, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    if current is not None:
        node = current
        if isinstance(node, u.MaterialExpressionTransform):
            ins = [e for e in mel.get_inputs_for_material_expression(master, node) if e]
            node = ins[0] if ins else None
        if isinstance(node, u.MaterialExpressionCustom) and node.get_editor_property("description") == COAT_LABEL:
            if node.get_editor_property("code") == code:
                return False
            node.set_editor_property("code", code)
            mel.recompile_material(master)
            return True
        raise RuntimeError(f"{master.get_path_name()} already has another world position offset")

    def expr(kind, x, y, **props):
        e = mel.create_material_expression(master, kind, x, y)
        for key, value in props.items():
            e.set_editor_property(key, value)
        return e

    sources = {"P": expr(u.MaterialExpressionPreSkinnedPosition, -1400, 900),
               "N": expr(u.MaterialExpressionPreSkinnedNormal, -1400, 1000),
               "UV": expr(u.MaterialExpressionTextureCoordinate, -1400, 1100, coordinate_index=0),
               "Time": expr(u.MaterialExpressionTime, -1400, 1200)}
    for i, name in enumerate(COAT_DATA):
        sources[name] = expr(u.MaterialExpressionScalarParameter, -1400, 1300 + 100 * i, parameter_name="Pony" + name,
                             use_custom_primitive_data=True, primitive_data_index=i, default_value=0.0)
    node = expr(u.MaterialExpressionCustom, -900, 1100, description=COAT_LABEL, code=code,
                output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for name in sources:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    for name, source in sources.items():
        if not mel.connect_material_expressions(source, "", node, name):
            raise RuntimeError(f"Pony coat: cannot connect {name}")
    world = expr(u.MaterialExpressionTransform, -600, 1100,
                 transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                 transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    if not mel.connect_material_expressions(node, "", world, ""):
        raise RuntimeError("Pony coat: cannot turn the offset into world space")
    if not mel.connect_material_property(world, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Pony coat: cannot wire the world position offset")
    mel.recompile_material(master)
    return True
