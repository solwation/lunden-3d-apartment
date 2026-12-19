"""#2954: the squirrels' life on top of their clips (src/squirrellife.js, src/squirrels.js pose), installed into
BP_LundenSquirrel by squirrels.py, with one small AnimBlueprint per look (ABP_LundenSquirrel_<zone>).

The clips no longer play in single-node mode. The day controller keeps every clip's own time (ClipTimes, advanced by
ClipRates each tick and wrapped at the clip's length), and PlayClip / AdvanceDay set a clip's time and rate when it
starts, so a player who joins later still sees the hour's clip time. The look's AnimBlueprint evaluates the five clips
at those times and cross-fades between them in BLEND s (squirrels.js crossFadeTo(next, 0.15)), then turns the tail,
head, forearm and paw joints by the controller's TailRot / HeadRot / ForeRot / PawRot (additive, in bone space, as
squirrels.js multiplies the bones' quaternions after the mixer). The AnimBlueprint reads the controller through the
squirrel actor's owner, which BeginPlay sets.

Motion (each tick, after Step):
  - the clip times; the flick (squirrels.js: a still squirrel flicks its tail every 2-7 s for 0.6 s, the flick clip
    over the idle one: ShowClip);
  - within LIFE_CM of the player (the far LOD: beyond it only the clips play, and update-rate optimisation thins the
    figure's animation further):
      * the head's jerks (holds of 0.25-0.95 s, eased at 18/s) with the scan's small looks up and down (#2128);
      * the tail's S-wave, hop counter-swing, sit-up curl and wind flutter (squirrellife.js tailWave);
      * eating with the front paws (eatPaws);
      * the hop's bounce and nose wobble while it runs;
      * in a crown (an idle key with no ground under it) the perch's slow yaw sway and the crown's wind sway.
Deviations: the baked day carries the clip, rate and nose-up roll but not the brain's state, so sitting up (`rise`) is
read from the roll of a still squirrel, a scan is not told from the other still moments (every still squirrel looks
about with the scan's jerks), there is no leap term, and the crown's wind sway follows MPC_LundenWeather's wind with the
squirrel's own phase, not the swaying lobe's (SQUIRREL_CLIMB.sway at a mid-limb weight, *guess*).
"""

import math

import unreal as u

import player_parts as pp

BP = u.BlueprintEditorLibrary
ASSETS = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
A = "KismetArrayLibrary:"
K = "KismetSystemLibrary:"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
IDLE, RUN, FLICK, CLIMB, EAT = 0, 1, 2, 3, 4  # export-squirrels.js SQUIRREL_CLIPS
CLIPS = 5
TAIL_BONES = ["Joint_Tail_0", "Joint_Tail_1", "Joint_Tail_2", "Joint_Tail_3", "Joint_Tail_4", "Joint_Tail_5", "Joint_Tail_Tip"]
BLEND = 0.15  # squirrels.js crossFadeTo(next, 0.15)
FLICK_FOR, FLICK_EVERY = 0.6, (2.0, 7.0)  # squirrels.js pose: flickT < 0.6, flickAt = 2 + rnd * 5
HEAD_HOLD, HEAD_EASE, HEAD_TURN = (0.25, 0.95), 18.0, 0.65  # squirrels.js pose: headT 0.25 + rnd * 0.7, dt * 18, x 0.65
LIFE_CM = 2000.0  # the far LOD: no life layer beyond 20 m of the player (*guess*; the web's detailed look ends at 15 m)
PERCH_EVERY = 0.5  # s between the ground traces that tell a perch in a crown from a still squirrel on the ground
GROUND_CM = 40.0  # squirrel_scare.py GROUND_CM
# src/config.js SQUIRREL_LIFE (#2128)
SCAN = {"pitch": 0.22}
EAT_LIFE = {"fore": -1.6, "paw": -0.6, "head": 0.18, "nibble": 6.0}
TAIL = {"wave": 0.55, "lag": 0.9, "amp": 0.09, "yawAmp": 0.06, "hopAmp": 0.2, "sitCurl": 0.1, "wind": 0.08, "max": 0.5}
RISE_ROLL = 1.05 * 180 / math.pi  # export-squirrels.js poseOf: roll = -(pitch + rise x 1.05) in degrees
HOP = {"freq": 14.0, "lift": 0.035, "wobble": 0.12}  # squirrels.js pose: |sin(hopPhase)| x 0.035 x run m, sin(t x 14) x 0.12 rad
PERCH_SWAY = (0.9, 0.5)  # squirrels.js pose: perch yaw + sin(t x 0.9 + scale x 7) x 0.5 rad
# src/config.js SITE_WIND (siteWindOffset) and SQUIRREL_CLIMB.sway; the swayK of a perch half way out a limb (*guess*)
WIND = {"freq": 0.9, "lean": 0.35, "side": 0.3, "harmonic": 0.35, "gustFreq": 0.31, "gustDepth": 0.45, "phase": (0.23, 0.31),
        "weight": 0.1 * 0.5}
WIND_POWER = {"full": 13.0, "gamma": 0.9, "knee": 0.6, "top": 0.8}  # src/config.js WIND.power (windsim.js windPower)
# glTF (Interchange: Unreal x, y, z = glTF x, z, y, a mirror) to Unreal bone space: a turn about the joint's x by a is
# Roll +a; about its y by a is Yaw -a.
ROLL_SIGN, YAW_SIGN = 1.0, -1.0
DEG = 180 / math.pi

VARS = {
    "ClipTimes": pp.array(pp.REAL), "ClipRates": pp.array(pp.REAL), "ShowClip": pp.INT, "Dt": pp.REAL, "T": pp.REAL,
    "FlickAt": pp.REAL, "FlickT": pp.REAL, "Fire": pp.BOOL, "HeadT": pp.REAL, "NewLook": pp.BOOL, "Head": pp.REAL,
    "HeadTo": pp.REAL, "HeadP": pp.REAL, "HeadPTo": pp.REAL, "Rise": pp.REAL, "RunK": pp.REAL, "WaveK": pp.REAL,
    "WaveArg": pp.REAL, "YawArg": pp.REAL, "HopArg": pp.REAL, "Wind": pp.REAL, "WindPower": pp.REAL, "WindDir": pp.VEC,
    "EatK": pp.REAL, "Life": pp.BOOL, "Perch": pp.BOOL, "PerchAt": pp.REAL, "Scale": pp.REAL, "HaunchCm": pp.REAL,
    "Phase": pp.REAL, "TailRot": pp.array(pp.ROT), "HeadRot": pp.ROT, "ForeRot": pp.ROT, "PawRot": pp.ROT,
    "Lift": pp.REAL, "Sway": pp.REAL, "Drift": pp.VEC, "RootRot": pp.ROT, "RootMove": pp.VEC,
}
FUNCTIONS = ("MotionClips", "MotionHead", "MotionTail", "MotionPlaceSet", "MotionPlace", "Motion")
ABP_VARS = {"RootRot": pp.ROT, "RootMove": pp.VEC, "T0": pp.REAL, "T1": pp.REAL, "T2": pp.REAL, "T3": pp.REAL, "T4": pp.REAL, "IsIdle": pp.BOOL, "IsRun": pp.BOOL,
            "IsFlick": pp.BOOL, "IsClimb": pp.BOOL, "HeadRot": pp.ROT, "ForeRot": pp.ROT, "PawRot": pp.ROT,
            **{f"Tail{j}": pp.ROT for j in range(len(TAIL_BONES))}}


def defaults(spec, row, index):
    """The instance values of one squirrel's motion layer."""
    seed = index * 7919 + 13  # squirrels.js: a.seed
    return {"ClipTimes": [0.0] * CLIPS, "ClipRates": [1.0] * CLIPS, "TailRot": [u.Rotator()] * len(TAIL_BONES),
            "Scale": float(row["scale"]), "HaunchCm": float(spec["haunchCm"]), "RootMove": u.Vector(0.0, float(spec["haunchCm"]), 0.0),
            "Phase": math.fmod(seed, 6.283), "FlickAt": 2.0 + (index * 0.37) % 4.0, "FlickT": 9.0}


class Ex:
    """Small maths on a pp.Graph (pure nodes)."""

    def __init__(self, g):
        self.g = g

    def add(self, a, b):
        return self.g.op("Add_DoubleDouble", A=a, B=b)

    def sub(self, a, b):
        return self.g.op("Subtract_DoubleDouble", A=a, B=b)

    def mul(self, a, b):
        return self.g.op("Multiply_DoubleDouble", A=a, B=b)

    def sin(self, a):
        return self.g.op("Sin", A=a)

    def sel(self, a, b, pick):
        return self.g.op("SelectFloat", A=a, B=b, bPickA=pick)

    def eq(self, a, b):
        return self.g.op("EqualEqual_IntInt", A=a, B=b)

    def clamp(self, v, lo, hi):
        return self.g.op("FClamp", Value=v, Min=lo, Max=hi)


def play_clip(bp):
    """PlayClip(Clip, Rate): the clip's rate, and from its start when it is a new clip (the AnimBlueprint fades to it)."""
    g, p = pp.function(bp, "PlayClip", [("Clip", pp.INT), ("Rate", pp.REAL)])
    g.branch(g.op("GreaterEqual_IntInt", A=p["Clip"], B=0))
    g.run(A + "Array_Set", TargetArray=g.get("ClipRates"), Index=p["Clip"], Item=p["Rate"])
    g.branch(g.op("NotEqual_IntInt", A=p["Clip"], B=g.get("ActiveClip")))
    g.set("ActiveClip", p["Clip"])
    g.run(A + "Array_Set", TargetArray=g.get("ClipTimes"), Index=p["Clip"], Item=0.0)


def start_at(g, clip, rate, at):
    """In AdvanceDay: the new clip at its rate and clip time."""
    g.run(A + "Array_Set", TargetArray=g.get("ClipRates"), Index=clip, Item=rate)
    g.run(A + "Array_Set", TargetArray=g.get("ClipTimes"), Index=clip, Item=at)


def motion_clips(bp):
    """MotionClips: every clip's time on by its rate (wrapped), the flick over a still squirrel's idle clip."""
    g, _ = pp.function(bp, "MotionClips")
    e = Ex(g)
    g.set("Dt", g.pure("GameplayStatics:GetWorldDeltaSeconds"))
    g.set("T", g.pure(K + "GetGameTimeInSeconds"))
    for i in range(CLIPS):
        t = e.add(g.item(g.get("ClipTimes"), i), e.mul(g.get("Dt"), g.item(g.get("ClipRates"), i)))
        length = g.op("FMax", A=g.item(g.get("Lengths"), i), B=0.001)
        whole = e.mul(length, g.op("Conv_IntToDouble", InInt=g.op("FFloor", A=g.op("Divide_DoubleDouble", A=t, B=length))))
        g.run(A + "Array_Set", TargetArray=g.get("ClipTimes"), Index=i, Item=e.sub(t, whole))
    still = e.eq(g.get("ActiveClip"), IDLE)
    g.set("FlickAt", e.sel(e.sub(g.get("FlickAt"), g.get("Dt")), g.get("FlickAt"), still))
    g.set("Fire", g.op("BooleanAND", A=e.eq(g.get("ActiveClip"), IDLE), B=g.op("LessEqual_DoubleDouble", A=g.get("FlickAt"), B=0.0)))
    g.set("FlickAt", e.sel(g.op("RandomFloatInRange", Min=FLICK_EVERY[0], Max=FLICK_EVERY[1]), g.get("FlickAt"), g.get("Fire")))
    g.set("FlickT", e.sel(0.0, e.add(g.get("FlickT"), g.get("Dt")), g.get("Fire")))
    flick = g.op("BooleanAND", A=e.eq(g.get("ActiveClip"), IDLE), B=g.op("Less_DoubleDouble", A=g.get("FlickT"), B=FLICK_FOR))
    g.set("ShowClip", g.op("Max", A=0, B=g.op("SelectInt", A=FLICK, B=g.get("ActiveClip"), bPickA=flick)))
    g.run(A + "Array_Set", TargetArray=g.get("ClipTimes"), Index=FLICK,
          Item=g.op("FMin", A=g.get("FlickT"), B=g.op("FMax", A=e.sub(g.item(g.get("Lengths"), FLICK), 0.001), B=0.0)))


def motion_head(bp):
    """MotionHead: squirrels.js pose's head jerks (still: a new look every 0.25-0.95 s, eased fast), the scan's looks
    up and down, sitting up (`rise`, read from the roll) damping them, the nibbling nod and the paws (eatPaws)."""
    g, _ = pp.function(bp, "MotionHead")
    e = Ex(g)
    clip = g.get("ActiveClip")
    still = e.eq(clip, IDLE)
    g.set("HeadT", e.sub(g.get("HeadT"), g.get("Dt")))
    g.set("NewLook", g.op("LessEqual_DoubleDouble", A=g.get("HeadT"), B=0.0))
    g.set("HeadT", e.sel(g.op("RandomFloatInRange", Min=HEAD_HOLD[0], Max=HEAD_HOLD[1]), g.get("HeadT"), g.get("NewLook")))
    g.set("HeadTo", e.sel(e.sel(g.op("RandomFloatInRange", Min=-1.0, Max=1.0), 0.0, e.eq(g.get("ActiveClip"), IDLE)),
                          g.get("HeadTo"), g.get("NewLook")))
    g.set("HeadPTo", e.sel(e.sel(g.op("RandomFloatInRange", Min=-SCAN["pitch"], Max=SCAN["pitch"]), 0.0, e.eq(g.get("ActiveClip"), IDLE)),
                           g.get("HeadPTo"), g.get("NewLook")))
    k = g.op("FMin", A=e.mul(g.get("Dt"), HEAD_EASE), B=1.0)
    g.set("Head", e.add(g.get("Head"), e.mul(e.sub(g.get("HeadTo"), g.get("Head")), k)))
    g.set("HeadP", e.add(g.get("HeadP"), e.mul(e.sub(g.get("HeadPTo"), g.get("HeadP")), g.op("FMin", A=e.mul(g.get("Dt"), HEAD_EASE), B=1.0))))
    roll = g.pure("KismetMathLibrary:BreakRotator", result="Roll", InRot=g.pure("Actor:K2_GetActorRotation", target=g.get("Animal")))
    sitting = g.op("BooleanOR", A=still, B=e.eq(g.get("ActiveClip"), EAT))
    g.set("Rise", e.sel(e.clamp(e.mul(roll, -1.0 / RISE_ROLL), 0.0, 1.0), 0.0, sitting))
    # (the paws fold in and out over the clips' cross-fade, not in one frame)
    toward = e.mul(e.sel(1.0, -1.0, e.eq(g.get("ActiveClip"), EAT)), e.mul(g.get("Dt"), 1.0 / BLEND))
    g.set("EatK", e.clamp(e.add(g.get("EatK"), toward), 0.0, 1.0))
    w = e.mul(g.get("T"), 2 * math.pi * EAT_LIFE["nibble"])
    hk = e.sub(1.0, e.mul(0.75, g.get("Rise")))
    nod = e.mul(g.get("EatK"), e.add(EAT_LIFE["head"], e.mul(0.06, g.op("FMax", A=e.sin(w), B=0.0))))
    g.set("HeadRot", g.op("MakeRotator", Roll=e.mul(e.add(g.get("HeadP"), nod), ROLL_SIGN * DEG), Pitch=0.0,
                          Yaw=e.mul(e.mul(g.get("Head"), hk), YAW_SIGN * DEG * HEAD_TURN)))
    fore = e.add(EAT_LIFE["fore"], e.mul(0.08, e.sin(e.mul(g.get("T"), 2 * math.pi * EAT_LIFE["nibble"]))))
    g.set("ForeRot", g.op("MakeRotator", Roll=e.mul(e.mul(fore, g.get("EatK")), ROLL_SIGN * DEG), Pitch=0.0, Yaw=0.0))
    paw = e.add(EAT_LIFE["paw"], e.mul(0.12, e.sin(e.add(e.mul(g.get("T"), 2 * math.pi * EAT_LIFE["nibble"]), 1.0))))
    g.set("PawRot", g.op("MakeRotator", Roll=e.mul(e.mul(paw, g.get("EatK")), ROLL_SIGN * DEG), Pitch=0.0, Yaw=0.0))


def motion_tail(bp):
    """MotionTail: squirrellife.js tailWave for the seven tail joints (no leap term: the day has no leap state)."""
    g, _ = pp.function(bp, "MotionTail")
    e = Ex(g)
    W, n = TAIL, len(TAIL_BONES)
    speed = g.op("FMax", A=g.get("Speed"), B=0.1)
    g.set("RunK", e.sel(g.op("FMin", A=g.op("Divide_DoubleDouble", A=g.item(g.get("ClipRates"), RUN), B=speed), B=1.0), 0.0,
                        e.eq(g.get("ActiveClip"), RUN)))
    g.set("WaveK", e.add(0.45, e.mul(0.55, e.sub(1.0, g.get("RunK")))))
    g.set("WaveArg", e.add(e.mul(g.get("T"), 2 * math.pi * W["wave"]), g.get("Phase")))
    g.set("YawArg", e.add(e.mul(g.get("T"), 2 * math.pi * W["wave"] * 0.63), e.mul(g.get("Phase"), 1.7)))
    g.set("HopArg", e.mul(e.add(e.mul(g.get("T"), HOP["freq"]), e.mul(g.get("Scale"), 9.0)), 2.0))
    # the cross wind on the tail: MPC_LundenWeather's downwind (m/s) through windsim.js windPower, across the body
    def wind(name):
        return g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=WEATHER + "." + WEATHER.rsplit("/", 1)[1],
                      ParameterName=name)
    g.set("WindDir", g.op("MakeVector", X=wind("WindX"), Y=wind("WindY"), Z=0.0))
    p = e.clamp(g.op("MultiplyMultiply_FloatFloat", Base=e.mul(g.op("VSize", A=g.get("WindDir")), 1.0 / WIND_POWER["full"]),
                     Exp=WIND_POWER["gamma"]), 0.0, 1.0)
    span = WIND_POWER["top"] - WIND_POWER["knee"]
    soft = e.add(WIND_POWER["knee"], e.mul(span, e.sub(1.0, g.op("Exp", A=e.mul(e.sub(p, WIND_POWER["knee"]), -1.0 / span)))))
    g.set("WindPower", e.sel(p, soft, g.op("LessEqual_DoubleDouble", A=p, B=WIND_POWER["knee"])))
    g.set("WindDir", g.op("Normal", A=g.get("WindDir"), Tolerance=0.0001))
    side = g.pure("SceneComponent:GetForwardVector", target=g.get("Figure"))  # (the rig's x: the body's side axis)
    g.set("Wind", e.mul(g.op("Dot_VectorVector", A=g.get("WindDir"), B=side), g.get("WindPower")))
    for j in range(n):
        f = j / (n - 1)
        lag = j * W["lag"]
        x = e.mul(e.mul(g.get("WaveK"), W["amp"] * (0.6 + 0.4 * f)), e.sin(e.sub(g.get("WaveArg"), lag)))
        x = e.sub(x, e.mul(g.get("RunK"), e.mul(W["hopAmp"] * (1 if j < 2 else 0.7), e.sin(e.sub(g.get("HopArg"), lag * 0.9)))))
        x = e.add(x, e.mul(g.get("Rise"), W["sitCurl"] * math.sin(math.pi * f)))
        y = e.mul(W["yawAmp"] * f, e.sin(e.sub(g.get("YawArg"), lag * 0.8)))
        flutter = e.add(1.0, e.mul(0.35, e.sin(e.add(e.mul(g.get("T"), 9.0), float(j)))))
        y = e.add(y, e.mul(e.mul(g.get("Wind"), W["wind"] * (0.3 + 0.7 * f)), flutter))
        x, y = e.clamp(x, -W["max"], W["max"]), e.clamp(y, -W["max"], W["max"])
        g.run(A + "Array_Set", TargetArray=g.get("TailRot"), Index=j,
              Item=g.op("MakeRotator", Roll=e.mul(x, ROLL_SIGN * DEG), Pitch=0.0, Yaw=e.mul(y, YAW_SIGN * DEG)))


def motion_place(bp, me):
    """MotionPlace: the figure on the actor: the hop's bounce and nose wobble while it runs; on a perch (an idle key with
    no ground under it, traced every PERCH_EVERY s) the slow yaw sway and the crown's wind sway (siteWindOffset)."""
    g, _ = pp.function(bp, "MotionPlace")
    e = Ex(g)
    due = g.op("BooleanAND", A=e.eq(g.get("ActiveClip"), IDLE), B=g.op("GreaterEqual_DoubleDouble", A=g.get("T"), B=g.get("PerchAt")))
    later = g.branch(due)
    g.set("PerchAt", e.add(g.get("T"), PERCH_EVERY))
    at = g.pure("Actor:K2_GetActorLocation", target=g.get("Animal"))
    g.run(me + "GroundUnder", P=at)
    z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.pure("Actor:K2_GetActorLocation", target=g.get("Animal")))
    near = g.op("Less_DoubleDouble", A=g.op("Abs", A=e.sub(z, g.get("GroundAt"))), B=GROUND_CM)
    g.set("Perch", g.op("Not_PreBool", A=g.op("BooleanAND", A=g.get("GroundHit"), B=near)))
    h = g.fork(later, g.y + 300)
    g.run(me + "MotionPlaceSet")  # (both ways meet in MotionPlaceSet)
    h.run(me + "MotionPlaceSet")


def motion_place_set(bp):
    g, _ = pp.function(bp, "MotionPlaceSet")
    e = Ex(g)
    perch = g.op("BooleanAND", A=g.get("Perch"), B=e.eq(g.get("ActiveClip"), IDLE))
    g.set("Lift", e.mul(e.mul(g.op("Abs", A=e.sin(e.mul(g.get("HopArg"), 0.5))), HOP["lift"] * 100), e.mul(g.get("RunK"), g.get("Scale"))))
    wobble = e.mul(e.sin(e.mul(g.get("T"), HOP["freq"])), HOP["wobble"] * DEG)
    roll = e.sel(wobble, 0.0, g.op("Greater_DoubleDouble", A=g.get("RunK"), B=0.05))
    g.set("Sway", e.sel(e.mul(e.sin(e.add(e.mul(g.get("T"), PERCH_SWAY[0]), e.mul(g.get("Scale"), 7.0))), PERCH_SWAY[1] * DEG), 0.0, perch))
    # siteWindOffset at the squirrel (m in, cm out): a = (lean + s) x weight x gust, b = side x c x weight x gust
    at = g.pure("Actor:K2_GetActorLocation", target=g.get("Animal"))
    br = g.node_of("KismetMathLibrary:BreakVector", InVec=at)
    ph = e.add(e.mul(pp.out(br, "X"), WIND["phase"][0] / 100), e.mul(pp.out(br, "Y"), WIND["phase"][1] / 100))
    t = g.get("T")
    gust = e.add(1 - WIND["gustDepth"], e.mul(WIND["gustDepth"], e.sin(e.mul(t, WIND["gustFreq"]))))
    s = e.add(e.sin(e.add(e.mul(t, WIND["freq"]), ph)), e.mul(WIND["harmonic"], e.sin(e.add(e.mul(t, WIND["freq"] * 2.37), e.mul(ph, 1.7)))))
    c = e.sin(e.add(e.add(e.mul(t, WIND["freq"] * 0.71), ph), 1.3))
    k = e.mul(e.mul(gust, g.get("WindPower")), WIND["weight"] * 100)
    a = e.mul(e.add(WIND["lean"], s), k)
    b = e.mul(e.mul(c, WIND["side"]), k)
    dx = g.pure("KismetMathLibrary:BreakVector", result="X", InVec=g.get("WindDir"))
    dy = g.pure("KismetMathLibrary:BreakVector", result="Y", InVec=g.get("WindDir"))
    on = e.sel(1.0, 0.0, perch)
    g.set("Drift", g.op("MakeVector", X=e.mul(e.sub(e.mul(dx, a), e.mul(dy, b)), on), Y=e.mul(e.add(e.mul(dy, a), e.mul(dx, b)), on), Z=0.0))
    # the rig's root (squirrel_motion's AnimBlueprint, in the figure's unscaled frame): turned by the sway and the wobble about
    # the actor's origin (the haunch, where the day puts it), the body HAUNCH ahead of it, lifted by the hop; the wind's drift
    # is in the world, so it is turned into the actor's frame
    g.set("RootRot", g.op("MakeRotator", Roll=roll, Pitch=0.0, Yaw=g.get("Sway")))
    ahead = g.op("GreaterGreater_VectorRotator", A=g.op("MakeVector", X=0.0, Y=g.get("HaunchCm"), Z=0.0), B=g.get("RootRot"))
    drift = g.op("LessLess_VectorRotator", A=g.get("Drift"), B=g.pure("Actor:K2_GetActorRotation", target=g.get("Animal")))
    scale = g.op("FMax", A=g.get("Scale"), B=0.01)
    lifted = e_vadd(g, g.op("MakeVector", X=0.0, Y=0.0, Z=g.get("Lift")), drift)
    g.set("RootMove", e_vadd(g, ahead, g.op("Divide_VectorFloat", A=lifted, B=scale)))


def e_vadd(g, a, b):
    return g.op("Add_VectorVector", A=a, B=b)


def motion(bp, me):
    """Motion (each tick): the clips, then the life layer within LIFE_CM of the player."""
    g, _ = pp.function(bp, "Motion")
    g.run(me + "MotionClips")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    d = g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)),
             V2=g.pure("Actor:K2_GetActorLocation", target=g.get("Animal")))
    g.set("Life", g.op("Less_DoubleDouble", A=d, B=LIFE_CM))
    g.branch(g.get("Life"))
    g.run(me + "MotionHead")
    g.run(me + "MotionTail")
    g.run(me + "MotionPlace")


def install(bp, me):
    """After squirrel_scare.install (GroundUnder) and before the event graph."""
    motion_clips(bp)
    motion_head(bp)
    motion_tail(bp)
    motion_place_set(bp)
    motion_place(bp, me)
    motion(bp, me)


def begin_play(graph):
    """BeginPlay: the controller owns its squirrel, so the look's AnimBlueprint finds it (GetOwner)."""
    me = graph.pure("ActorComponent:GetOwner", target=graph.pure("Actor:K2_GetRootComponent"))
    graph.run("Actor:SetOwner", graph.get("Animal"), NewOwner=me)


# The look's AnimBlueprint ----------------------------------------------------------------------------------------------

def anim_node(g, name, **props):
    node = g.named(name)
    if props:
        data = node.get_editor_property("node")
        for key, v in props.items():
            data.set_editor_property(key, v)
        node.set_editor_property("node", data)
    return node


def bone(name):
    ref = u.BoneReference()
    ref.set_editor_property("bone_name", name)
    return ref


def anim_blueprint(folder, zone, rig, clips, names, control_path):
    """ABP_LundenSquirrel_<zone>: the five clips at the controller's times, cross-faded, and the life turns on top."""
    name = "ABP_LundenSquirrel_" + zone.replace("-", "_")
    factory = u.AnimBlueprintFactory()
    factory.set_editor_property("target_skeleton", rig.get_editor_property("skeleton"))
    factory.set_editor_property("parent_class", u.AnimInstance)
    factory.set_editor_property("preview_skeletal_mesh", rig)
    abp = TOOLS.create_asset(name, folder, u.AnimBlueprint, factory)
    if not abp:
        raise RuntimeError("Could not create " + name)
    pp.variables(abp, ABP_VARS)
    control = pp.class_path(control_path)
    # event graph: copy the controller's clip times, the shown clip and the life turns
    ev = pp.events(abp)
    found = [str(n) for n in ev.g.list_available_nodes([]) if str(n).replace(" ", "").endswith("EventBlueprintUpdateAnimation")]
    if not found:
        raise RuntimeError("No Event Blueprint Update Animation action")
    pp.event(ev, abp, found[0], "BlueprintUpdateAnimation", 0)
    owner = ev.pure("Actor:GetOwner", target=ev.pure("AnimInstance:GetOwningActor"))
    ev.branch(ev.pure(K + "IsValid", Object=owner))
    me = ev.cast(owner, ("CastToActor",), u.Actor.static_class(), u.load_class(None, control))

    def of(var):
        return ev.get(var, control, me)
    for i in range(CLIPS):
        ev.set(f"T{i}", ev.item(of("ClipTimes"), i))
    for flag, clip in (("IsIdle", IDLE), ("IsRun", RUN), ("IsFlick", FLICK), ("IsClimb", CLIMB)):
        ev.set(flag, ev.op("EqualEqual_IntInt", A=of("ShowClip"), B=clip))
    for j in range(len(TAIL_BONES)):
        ev.set(f"Tail{j}", ev.item(of("TailRot"), j))
    for var in ("HeadRot", "ForeRot", "PawRot", "RootRot", "RootMove"):
        ev.set(var, of(var))
    # anim graph: idle | flick | run | climb | eat by four bool blends (BLEND s each way), then the joints
    ed = u.BlueprintGraphEditor.get_graph_editor_by_name(abp, "AnimGraph")
    for n in ed.list_all_nodes():
        if n.get_class().get_name() != "AnimGraphNode_Root":
            ed.remove_nodes([n])
    root = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "AnimGraphNode_Root"][0]
    ag = pp.Graph(ed, None, abp)
    poses = []
    for i, clip in enumerate(names):
        node = anim_node(ag, "Animation|Sequences|SequenceEvaluator", sequence=clips[clip])
        pp.link(ag.get(f"T{i}"), pp.inp(node, "ExplicitTime"))
        poses.append(node)
    pose = poses[EAT]
    for flag, clip in (("IsClimb", CLIMB), ("IsRun", RUN), ("IsFlick", FLICK), ("IsIdle", IDLE)):
        blend = ag.named("Animation|Blends|BlendPosesbybool")
        pp.link(pp.out(poses[clip], "Pose"), pp.inp(blend, "BlendPose_0"))
        pp.link(pp.out(pose, "Pose"), pp.inp(blend, "BlendPose_1"))
        pp.link(ag.get(flag), pp.inp(blend, "bActiveValue"))
        pp.value(blend, "BlendTime_0", BLEND)
        pp.value(blend, "BlendTime_1", BLEND)
        pose = blend
    to_cs = ag.named("Animation|ConvertSpaces|LocalToComponent")
    pp.link(pp.out(pose, "Pose"), pp.inp(to_cs, "LocalPose"))
    # the root: the haunch offset, the hop, the sway and the wobble (component space, about the actor's origin)
    root_node = anim_node(ag, "Animation|SkeletalControls|Transform(Modify)Bone", bone_to_modify=bone(f"{zone}-Joint_Root"),
                          rotation_mode=u.BoneModificationMode.BMM_ADDITIVE, rotation_space=u.BoneControlSpace.BCS_COMPONENT_SPACE,
                          translation_mode=u.BoneModificationMode.BMM_ADDITIVE,
                          translation_space=u.BoneControlSpace.BCS_COMPONENT_SPACE, scale_mode=u.BoneModificationMode.BMM_IGNORE)
    pp.link(pp.out(to_cs, "ComponentPose"), pp.inp(root_node, "ComponentPose"))
    pp.link(ag.get("RootRot"), pp.inp(root_node, "Rotation"))
    pp.link(ag.get("RootMove"), pp.inp(root_node, "Translation"))
    last, pin = root_node, "Pose"
    turns = [(b, f"Tail{j}") for j, b in enumerate(TAIL_BONES)] + [("Joint_Head", "HeadRot")]
    turns += [(f"Joint_Forearm_{s}", "ForeRot") for s in "LR"] + [(f"Joint_Paw_{s}", "PawRot") for s in "LR"]
    for joint, var in turns:
        node = anim_node(ag, "Animation|SkeletalControls|Transform(Modify)Bone", bone_to_modify=bone(f"{zone}-{joint}"),  # (the importer prefixes the zone)
                         rotation_mode=u.BoneModificationMode.BMM_ADDITIVE, rotation_space=u.BoneControlSpace.BCS_BONE_SPACE,
                         translation_mode=u.BoneModificationMode.BMM_IGNORE, scale_mode=u.BoneModificationMode.BMM_IGNORE)
        pp.link(pp.out(last, pin), pp.inp(node, "ComponentPose"))
        pp.link(ag.get(var), pp.inp(node, "Rotation"))
        last, pin = node, "Pose"
    to_ls = ag.named("Animation|ConvertSpaces|ComponentToLocal")
    pp.link(pp.out(last, pin), pp.inp(to_ls, "ComponentPose"))
    pp.link(pp.out(to_ls, "Pose"), pp.inp(root, "Result"))
    pp.compiled(abp)
    if not ASSETS.save_loaded_asset(abp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + name)
    return abp.generated_class()
