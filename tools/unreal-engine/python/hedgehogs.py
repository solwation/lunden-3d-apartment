"""#3581: the web's three hedgehogs (#3572: src/hedgehogs.js, src/hedgehogbrain.js) in the derived site level.

Each animal is a skeletal actor (Realism Foundry 3D's hedgehog, export-hedgehogs.js) and a BP_LundenHedgehog that runs the
web's HedgehogBrain in cm: on April-October nights it walks its own round, a function of the UTC clock, so every player sees it
at the same place as on the web; somebody who comes walking makes it freeze, then run or curl up; near somebody who sits
still it goes on; a worm on the grass is smelt, run up to and eaten. tests/hedgehog_brain_test.py plays the graph beside the web's brain.

  Brain(Delta)   HedgehogBrain.update; the states IN ... HOME below, a function each (StRound, StFreeze ...)
  Scheduled()    its place, turn and act on the round at `Now` (outdoorcatroute.js catAt over nightRound's legs)
  Go / TurnTo / Walk / Refuge   the web's go, turn, walk, refuge; OpenAt and HeightAt read the exported grid of the lawn
  Mind / Watch   how near somebody may come (shyOf) and who is nearest in shares of it: the player and the other players
  Worms          the worms that lie on grass, as actors: whoever makes them keeps the list (Yard: build_digging.py's station); Worm is the one it is
                 after, Eaten grows with each bite's worm
  Show(Delta)    the figure on the ground, tipped as it slopes, its clip (clip_fade.py), the snuffling
Deviations: what it does at a stop (sniffs, listens, eats) is chosen by a simpler rule than the web's hash; the ten hearts of the
kiss at the web's scale instead of six; the web's faint light of its own on a hedgehog in the dark is left out (the night's own
light and the lamps light it, #2952). The worm in the mouth comes with the digging.
"""

import hashlib
import math
from pathlib import Path

import unreal as u

import clip_fade
import player_parts as pp
from build_stats import count_function

ASSETS = u.EditorAssetLibrary
V, R, I, B, ROT = pp.VEC, pp.REAL, pp.INT, pp.BOOL, pp.ROT
A, K = "KismetArrayLibrary:", "KismetSystemLibrary:"
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
PEER = pp.class_path("/Game/Lunden/Network/BP_LundenPeer")
REST = pp.class_path("/Game/Lunden/Player/BPC_LundenRest")
HEARTS = "/Game/Lunden/Network/Shared/BP_LundenKissHearts"
DIGGING = "/Game/Lunden/Generated/Digging/BP_LundenDigging"  # whoever owns the worms (build_digging.py)
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary"
AUDIO = "/Game/Lunden/Generated/HedgehogAudio"  # outside the zone (its import stamp)
TRANSCRIBED = "483ba7db246b9fb50063345aa0ce23fd0708c110ba6584481611b582c2999670"  # src/audio.js snuffle(), to its closing "},"
SNUFFLES = 3  # takes of the web's random breaths
TAG = "lunden:hedgehog"  # every hedgehog actor
NAME = "BP_LundenHedgehog"
IN, ROUND, FREEZE, FLEE, CURL, BALL, UNCURL, WAIT, FOOD, EAT, HOME = range(11)  # HedgehogBrain.st
CLIPS = ("walk", "run", "sniff", "listen", "eat", "freeze", "curl", "ball", "uncurl")  # export-hedgehogs.js HEDGEHOG_CLIPS
WALK_, RUN_, SNIFF_, LISTEN_, EAT_, FREEZE_, CURL_, BALL_, UNCURL_ = range(len(CLIPS))
FADE = 0.2  # s: src/hedgehogs.js draw fadeIn / fadeOut
NEAR_CM, TELEPORT = 6000.0, 5.0  # src/hedgehogs.js: people count within 60 m of the eye; watch(): a longer step (m) is no speed
LEVELS_CM = 1200.0  # ... and it is drawn within 12 m up or down
SLOPE_CM = 12.0  # ... `e`: the ground this far before and behind it tips it
FAR = 1e9
SEEN_MAX = 32  # the remembered players are dropped above this (new arrivals start as somebody just seen)
DEG = 180 / math.pi

VARS = {
    "Animal": ACTOR, "Sky": ACTOR, "Digging": ACTOR, "St": I, "StT": R, "Night": B, "Now": R, "P": V, "Yaw": R, "Act": I, "Rate": R, "Shown": I, "Calm": R, "Near": R, "WhoAt": V,
    "Home": V, "Size": R, "Id": I, "Mouth": R, "Period": R, "LegA": pp.array(V), "LegB": pp.array(V), "LegYaw": pp.array(R), "LegT0": pp.array(R),
    "LegWalk": pp.array(R), "Lap": I, "Leg": I, "U": R, "SchedAt": V, "SchedYaw": R, "SchedWalks": B, "SchedAct": I,
    "Trees": pp.array(V), "GridFrom": V, "GridCell": R, "GridCols": I, "GridRows": I, "GridZ": pp.array(R), "GridOpen": pp.array(B), "Col": I, "Row": I, "Fx": R, "Fy": R,
    "Next": V, "StepCm": R, "Away": V, "Best": R, "Score": R, "Ahead": R,
    "Seen": pp.array(ACTOR), "SeenAt": pp.array(V), "SeenSpeed": pp.array(R), "SeenStill": pp.array(R), "Who": I, "V": R, "Share": R,
    "Worms": pp.array(ACTOR), "Worm": ACTOR, "Shun": ACTOR, "Found": ACTOR, "Eaten": pp.array(ACTOR), "End": V, "EndD": R, "Bitten": B, "WormAt": V,
    "OnceClip": I, "Lengths": pp.array(R), "SnuffleT": R, "Snuffles": pp.array(SOUND), "Drawn": B, "Feeds": I, "FeedHearts": ACTOR, "FeedHeartScale": R,
    "Ground": R, "Front": R, **clip_fade.VARS,
}
STATES = {ROUND: "StRound", FREEZE: "StFreeze", FLEE: "StFlee", CURL: "StCurl", BALL: "StBall", UNCURL: "StUncurl", WAIT: "StWait", FOOD: "StFood",
          EAT: "StEat", HOME: "StHome"}
FUNCTIONS = ("SetState", "OpenAt", "HeightAt", "Scheduled", "TurnTo", "Walk", "Go", "Refuge", "Mind", "Watch", "Unseen", "WormNear", "Follow", "Drop",
             "Curled", *STATES.values(), "Brain", "NightFall", "Snuffle", "Show", "CountStat", "Reward", "Yard", "Step")


class M:
    """Short names for the maths nodes of one graph."""

    def __init__(self, g): self.g = g
    def add(self, a, b): return self.g.op("Add_DoubleDouble", A=a, B=b)
    def sub(self, a, b): return self.g.op("Subtract_DoubleDouble", A=a, B=b)
    def mul(self, a, b): return self.g.op("Multiply_DoubleDouble", A=a, B=b)
    def div(self, a, b): return self.g.op("Divide_DoubleDouble", A=a, B=b)
    def lt(self, a, b): return self.g.op("Less_DoubleDouble", A=a, B=b)
    def gt(self, a, b): return self.g.op("Greater_DoubleDouble", A=a, B=b)
    def le(self, a, b): return self.g.op("LessEqual_DoubleDouble", A=a, B=b)
    def ge(self, a, b): return self.g.op("GreaterEqual_DoubleDouble", A=a, B=b)
    def both(self, a, b): return self.g.op("BooleanAND", A=a, B=b)
    def either(self, a, b): return self.g.op("BooleanOR", A=a, B=b)
    def no(self, a): return self.g.op("Not_PreBool", A=a)
    def pick(self, a, b, on): return self.g.op("SelectFloat", A=a, B=b, bPickA=on)
    def eq(self, a, b): return self.g.op("EqualEqual_IntInt", A=a, B=b)
    def iadd(self, a, b): return self.g.op("Add_IntInt", A=a, B=b)
    def isub(self, a, b): return self.g.op("Subtract_IntInt", A=a, B=b)
    def imul(self, a, b): return self.g.op("Multiply_IntInt", A=a, B=b)
    def real(self, a): return self.g.op("Conv_IntToDouble", InInt=a)
    def floor(self, a): return self.g.op("FFloor", A=a)
    def vec(self, x, y, z=0.0): return self.g.op("MakeVector", X=x, Y=y, Z=z)
    def vadd(self, a, b): return self.g.op("Add_VectorVector", A=a, B=b)
    def vsub(self, a, b): return self.g.op("Subtract_VectorVector", A=a, B=b)
    def times(self, a, k): return self.g.op("Multiply_VectorFloat", A=a, B=k)
    def flat(self, v): return self.g.op("VSizeXY", A=v)
    def apart(self, a, b): return self.flat(self.vsub(a, b))
    def x(self, v): return self.g.pure("KismetMathLibrary:BreakVector", result="X", InVec=v)
    def y(self, v): return self.g.pure("KismetMathLibrary:BreakVector", result="Y", InVec=v)
    def heading(self, v): return self.g.op("DegAtan2", Y=self.y(v), X=self.x(v))
    def count(self, name): return self.g.pure(A + "Array_Length", TargetArray=self.g.get(name))


def set_state(bp):
    g, p = pp.function(bp, "SetState", [("S", I)])
    g.set("St", p["S"])
    g.set("StT", 0.0)


def grid(bp, me):
    """OpenAt(At) -> Yes: may it walk there (the grid's nearest point; not outside it). HeightAt(At) -> Z: the drawn ground, straight between four points."""
    def cell(g, m, at, name, n):
        return m.div(m.sub(getattr(m, name)(at), getattr(m, name)(g.get("GridFrom"))), g.get("GridCell"))
    g, p = pp.function(bp, "OpenAt", [("At", V)], [("Yes", B)])
    m = M(g)
    g.set("Col", m.floor(m.add(cell(g, m, p["At"], "x", "GridCols"), 0.5)))
    g.set("Row", m.floor(m.add(cell(g, m, p["At"], "y", "GridRows"), 0.5)))
    inside = m.both(m.both(g.op("GreaterEqual_IntInt", A=g.get("Col"), B=0), g.op("Less_IntInt", A=g.get("Col"), B=g.get("GridCols"))),
                    m.both(g.op("GreaterEqual_IntInt", A=g.get("Row"), B=0), g.op("Less_IntInt", A=g.get("Row"), B=g.get("GridRows"))))
    out = g.branch(inside)
    g.ret(Yes=g.item(g.get("GridOpen"), m.iadd(m.imul(g.get("Row"), g.get("GridCols")), g.get("Col"))))
    g.fork(out, 300).ret(Yes=False)

    g, p = pp.function(bp, "HeightAt", [("At", V)], [("Z", R)])
    m = M(g)
    for axis, name, size, frac in (("x", "Col", "GridCols", "Fx"), ("y", "Row", "GridRows", "Fy")):
        g.set(name, g.op("Max", A=0, B=g.op("Min", A=m.floor(cell(g, m, p["At"], axis, size)), B=m.isub(g.get(size), 2))))
        g.set(frac, g.op("FClamp", Value=m.sub(cell(g, m, p["At"], axis, size), m.real(g.get(name))), Min=0.0, Max=1.0))

    def corner(c, r):
        return g.item(g.get("GridZ"), m.iadd(m.imul(m.iadd(g.get("Row"), r), g.get("GridCols")), m.iadd(g.get("Col"), c)))

    def along(r):
        return g.op("Lerp", A=corner(0, r), B=corner(1, r), Alpha=g.get("Fx"))
    g.ret(Z=g.op("Lerp", A=along(0), B=along(1), Alpha=g.get("Fy")))


def scheduled(bp, spec):
    g, _ = pp.function(bp, "Scheduled")
    m = M(g)
    clock = m.add(g.get("Now"), m.mul(m.real(g.get("Id")), float(spec["idSeconds"])))
    g.set("Lap", m.floor(m.div(clock, g.get("Period"))))
    g.set("U", m.sub(clock, m.mul(m.real(g.get("Lap")), g.get("Period"))))
    g.set("Leg", 0)
    t0, index, done = g.loop(g.get("LegT0"))
    g.set("Leg", g.op("SelectInt", A=index, B=g.get("Leg"), bPickA=m.ge(g.get("U"), t0)))
    g = g.fork(done, 400)
    m = M(g)
    leg = g.get("Leg")
    g.set("U", m.sub(g.get("U"), g.item(g.get("LegT0"), leg)))
    walk = g.item(g.get("LegWalk"), leg)
    g.set("SchedWalks", m.lt(g.get("U"), walk))
    way = g.op("FClamp", Value=m.div(g.get("U"), g.op("FMax", A=walk, B=0.001)), Min=0.0, Max=1.0)
    g.set("SchedAt", g.op("VLerp", A=g.item(g.get("LegA"), leg), B=g.item(g.get("LegB"), leg), Alpha=way))
    g.set("SchedYaw", g.item(g.get("LegYaw"), g.get("Leg")))
    which = g.op("Percent_IntInt", A=m.iadd(m.iadd(m.imul(g.get("Lap"), 7), m.imul(g.get("Leg"), 5)), g.get("Id")), B=3)
    g.set("SchedAct", m.iadd(SNIFF_, which))  # (sniff, listen, eat)


def moving(bp, me, spec):
    """TurnTo(Want, Dt), Walk(Speed), Go(To, Speed, Dt, Within, Room) -> There, Refuge()."""
    g, p = pp.function(bp, "TurnTo", [("Want", R), ("Dt", R)])
    m = M(g)
    most = m.mul(p["Dt"], spec["turn"] * DEG)
    g.set("Yaw", g.op("NormalizeAxis", Angle=m.add(g.get("Yaw"), g.op("FClamp", Value=g.op("NormalizeAxis", Angle=m.sub(p["Want"], g.get("Yaw"))), Min=m.mul(most, -1.0), Max=most))))

    gait = spec["gait"]
    g, p = pp.function(bp, "Walk", [("Speed", R)])
    m = M(g)
    runs = m.gt(p["Speed"], float(gait["runAboveCm"]))
    g.set("Act", g.op("SelectInt", A=RUN_, B=WALK_, bPickA=runs))
    g.set("Rate", m.div(m.div(m.mul(p["Speed"], 0.01), m.pick(gait["run"], gait["walk"], m.gt(p["Speed"], float(gait["runAboveCm"])))), g.get("Size")))

    g, p = pp.function(bp, "Go", [("To", V), ("Speed", R), ("Dt", R), ("Within", R), ("Room", R)], [("There", B)])
    m = M(g)
    far = g.branch(m.le(m.apart(p["To"], g.get("P")), p["Within"]))
    g.ret(There=True)
    g = g.fork(far, 300)
    m = M(g)
    g.run(me + "TurnTo", Want=m.heading(m.vsub(p["To"], g.get("P"))), Dt=p["Dt"])
    away = m.vsub(p["To"], g.get("P"))
    g.set("StepCm", g.op("FMin", A=m.flat(away), B=m.mul(p["Speed"], p["Dt"])))
    g.set("Next", m.vadd(g.get("P"), m.times(away, m.div(g.get("StepCm"), g.op("FMax", A=m.flat(away), B=0.0001)))))
    tree, _, done = g.loop(g.get("Trees"))
    off = m.vsub(g.get("Next"), tree)
    d = m.flat(off)
    g.branch(m.both(m.lt(d, p["Room"]), m.gt(d, 0.0001)))  # round it
    side = m.div(m.mul(g.get("StepCm"), 0.7), d)
    out = m.div(p["Room"], d)
    g.set("Next", m.vadd(tree, m.vec(m.sub(m.mul(m.x(off), out), m.mul(m.y(off), side)), m.add(m.mul(m.y(off), out), m.mul(m.x(off), side)))))
    g = g.fork(done, 600)
    shut = g.branch(pp.out(g.run(me + "OpenAt", At=g.get("Next")), "Yes"))
    g.set("P", g.get("Next"))
    g.ret(There=False)
    g.fork(shut, 300).ret(There=True)  # the edge of the lawn: no further

    g, _ = pp.function(bp, "Refuge")  # the stop of its round that lies best away from WhoAt
    m = M(g)
    g.set("Best", -FAR)
    g.set("Away", g.get("Home"))
    stop, _, _ = g.loop(g.get("LegB"))
    there, mine = m.vsub(stop, g.get("P")), m.vsub(g.get("P"), g.get("WhoAt"))
    dot = m.add(m.mul(m.x(there), m.x(mine)), m.mul(m.y(there), m.y(mine)))
    # (`|| 1` of the web: a distance of exactly nothing counts as a metre)
    far = m.pick(m.flat(there), 100.0, m.gt(m.flat(there), 0.0))
    own = m.pick(m.flat(mine), 100.0, m.gt(m.flat(mine), 0.0))
    g.set("Ahead", m.div(dot, m.mul(far, own)))
    g.set("Score", m.sub(m.add(m.mul(m.apart(stop, g.get("WhoAt")), 0.01), m.mul(g.get("Ahead"), 3.0)), m.mul(m.flat(there), 0.003)))
    g.branch(m.gt(g.get("Score"), g.get("Best")))
    g.set("Best", g.get("Score"))
    g.set("Away", stop)


def people(bp, me, spec):
    """Mind(Body, Low, Dt): src/hedgehogs.js watch for one person and HedgehogBrain.update's `near`. Watch(Dt): everybody."""
    shy = spec["shyCm"]
    g, p = pp.function(bp, "Mind", [("Body", ACTOR), ("Low", B), ("Dt", R)])
    m = M(g)
    at = g.pure("Actor:K2_GetActorLocation", target=p["Body"])
    g.set("Who", g.pure(A + "Array_Find", TargetArray=g.get("Seen"), ItemToFind=p["Body"]))
    known = g.branch(g.op("Less_IntInt", A=g.get("Who"), B=0))
    g.set("Who", m.count("Seen"))
    g.run(A + "Array_Add", TargetArray=g.get("Seen"), NewItem=p["Body"])
    g.run(A + "Array_Add", TargetArray=g.get("SeenAt"), NewItem=at)
    g.run(A + "Array_Add", TargetArray=g.get("SeenSpeed"), NewItem=0.0)
    g.run(A + "Array_Add", TargetArray=g.get("SeenStill"), NewItem=0.0)
    last = g.exec
    join = g.named("Utilities|FlowControl|Sequence")
    g = g.fork(known, 300)
    g.step(join, exec_out="then_0")
    pp.link(last, pp.inp(join, "execute"))
    m = M(g)
    who = g.get("Who")
    g.set("V", m.mul(m.apart(at, g.item(g.get("SeenAt"), who)), 0.01))
    g.set("V", m.pick(0.0, m.div(g.get("V"), g.op("FMax", A=p["Dt"], B=0.0001)), m.gt(g.get("V"), TELEPORT)))
    store(g, "SeenSpeed", who, m.add(g.item(g.get("SeenSpeed"), who), m.mul(m.sub(g.get("V"), g.item(g.get("SeenSpeed"), who)), g.op("FMin", A=1.0, B=m.mul(p["Dt"], 6.0)))))
    store(g, "SeenStill", who, m.pick(m.add(g.item(g.get("SeenStill"), who), p["Dt"]), 0.0, m.lt(g.get("V"), shy["slow"] / 100)))
    store(g, "SeenAt", who, at)
    speed = g.item(g.get("SeenSpeed"), who)
    still = m.ge(g.item(g.get("SeenStill"), who), float(spec["stillAfter"]))
    reach = m.pick(m.pick(shy["low"], shy["still"], p["Low"]),
                   m.pick(shy["run"], m.pick(shy["creep"], shy["walk"], m.either(p["Low"], m.lt(speed, 1.0))), m.gt(speed, shy["fast"] / 100)), still)
    g.set("Share", m.div(m.apart(at, g.get("P")), reach))
    g.branch(m.lt(g.get("Share"), g.get("Near")))
    g.set("Near", g.get("Share"))
    g.set("WhoAt", at)


def store(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def watch(bp, me):
    peer_class, rest_class = u.load_class(None, PEER), u.load_class(None, REST)
    if not peer_class or not rest_class:
        raise RuntimeError("The hedgehogs need BP_LundenPeer and BPC_LundenRest: build the player and the network first")
    g, p = pp.function(bp, "Watch", [("Dt", R)])
    m = M(g)
    g.set("Near", FAR)
    size = m.count("Seen")
    few = g.branch(g.op("Greater_IntInt", A=size, B=SEEN_MAX))
    for name in ("Seen", "SeenAt", "SeenSpeed", "SeenStill"):
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    last = g.exec
    join = g.named("Utilities|FlowControl|Sequence")
    g = g.fork(few, 300)
    g.step(join, exec_out="then_0")
    pp.link(last, pp.inp(join, "execute"))
    m = M(g)
    g.branch(m.lt(m.apart(g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)), g.get("P")), NEAR_CM))
    others = g.exec
    both = g.named("Utilities|FlowControl|Sequence")
    g.step(both, exec_out="then_0")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    rest = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=REST), REST)
    crouched = g.pure("NavMovementComponent:IsCrouching", target=g.pure("Pawn:GetMovementComponent", target=pawn))
    g.run(me + "Mind", Body=pawn, Low=m.either(crouched, g.op("GreaterEqual_IntInt", A=g.get("Spot", REST, rest), B=0)), Dt=p["Dt"])
    g = g.fork(pp.out(both, "then_1"), 500)
    actors = g.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=PEER)
    item, _, _ = g.loop(actors)
    peer = g.cast(item, ("CastToActor",), u.Actor.static_class(), peer_class)
    g.branch(g.op("Not_PreBool", A=g.get("Away", PEER, peer)))
    g.run(me + "Mind", Body=item, Low=False, Dt=p["Dt"])  # (the web knows no other player's crouch here)


def unseen(bp, spec):
    """Unseen -> Yes: nobody would notice it coming or going at P (far away or behind the camera)."""
    g, _ = pp.function(bp, "Unseen", [], [("Yes", B)])
    m = M(g)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    off = m.vsub(g.get("P"), g.pure("PlayerCameraManager:GetCameraLocation", target=camera))
    d = m.flat(off)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    dot = m.add(m.mul(m.x(off), m.x(ahead)), m.mul(m.y(off), m.y(ahead)))
    g.ret(Yes=m.either(m.gt(d, float(spec["unseenCm"])), m.both(m.gt(d, 200.0), m.lt(m.div(dot, g.op("FMax", A=d, B=0.001)), 0.2))))


def worms(bp, me, spec):
    """Drop: back to its round without the worm; WormNear(Reach) -> Ok: Found, the nearest worm of the list; Follow -> Ok: the one
    it is after, where it lies now."""
    g, _ = pp.function(bp, "Drop")
    g.set("Worm", None)
    g.run(me + "SetState", S=ROUND)

    g, p = pp.function(bp, "WormNear", [("Reach", R)], [("Ok", B)])
    m = M(g)
    g.set("Found", None)
    g.set("Best", p["Reach"])
    worm, _, done = g.loop(g.get("Worms"))
    g.branch(g.pure(K + "IsValid", Object=worm))
    d = m.apart(g.pure("Actor:K2_GetActorLocation", target=worm), g.get("P"))
    g.branch(m.lt(d, g.get("Best")))
    g.set("Best", d)
    g.set("Found", worm)
    e = g.fork(done, 400)
    e.ret(Ok=e.pure(K + "IsValid", Object=e.get("Found")))

    g, _ = pp.function(bp, "Follow", [], [("Ok", B)])
    m = M(g)
    gone = g.branch(m.both(g.pure(K + "IsValid", Object=g.get("Worm")), g.pure(A + "Array_Contains", TargetArray=g.get("Worms"), ItemToFind=g.get("Worm"))))
    g.set("WormAt", g.pure("Actor:K2_GetActorLocation", target=g.get("Worm")))
    far = g.branch(m.lt(m.apart(g.get("WormAt"), g.get("P")), spec["smellCm"] + 100.0))
    g.ret(Ok=True)
    for pin, y in ((gone, 300), (far, 500)):
        e = g.fork(pin, y)
        e.run(me + "Drop")
        e.ret(Ok=False)


def states(bp, me, spec):
    freeze, calm = spec["freeze"], float(spec["calm"])

    def begin(name, inputs=True):
        g, p = pp.function(bp, name, [("Dt", R)])
        return g, M(g), p

    def to(g, state): g.run(me + "SetState", S=state)
    def go(g, **pins): return pp.out(g.run(me + "Go", **pins), "There")

    g, _ = pp.function(bp, "Curled", [], [("Yes", B)])  # somebody is so near that it curls up
    m = M(g)
    far = g.branch(m.lt(g.get("Near"), float(spec["curlAt"])))
    to(g, CURL)
    g.ret(Yes=True)
    g.fork(far, 300).ret(Yes=False)

    def curled(g):
        """The chain goes on only when it does not curl up."""
        g.branch(M(g).no(pp.out(g.run(me + "Curled"), "Yes")))

    g, m, p = begin("StFreeze")
    g.set("Act", FREEZE_)
    g.set("Rate", 1.0)
    curled(g)
    calmer = g.branch(m.lt(g.get("Near"), 1.0))
    g.branch(m.gt(g.get("StT"), float(freeze[1])))
    g.run(me + "Refuge")
    to(g, FLEE)
    g = g.fork(calmer, 400)
    m = M(g)
    g.branch(m.both(m.gt(g.get("StT"), float(freeze[0])), m.gt(g.get("Calm"), calm)))
    to(g, ROUND)

    g, m, p = begin("StFlee")
    curled(g)
    g.run(me + "Walk", Speed=float(spec["runCm"]))
    there = go(g, To=g.get("Away"), Speed=float(spec["runCm"]), Dt=p["Dt"], Within=10.0, Room=spec["marginCm"] * 0.8)
    g.branch(m.either(there, m.both(m.gt(g.get("Calm"), calm), m.gt(g.get("StT"), float(spec["flee"])))))
    g.run(me + "SetState", S=g.op("SelectInt", A=FREEZE, B=ROUND, bPickA=m.lt(g.get("Near"), 1.0)))

    g, m, p = begin("StCurl")
    g.set("Act", CURL_)
    g.set("Rate", 1.0)
    g.branch(m.ge(g.get("StT"), 1.25))
    to(g, BALL)

    g, m, p = begin("StBall")
    g.set("Act", BALL_)
    g.branch(m.gt(g.get("Calm"), float(spec["ballCalm"])))
    to(g, UNCURL)

    g, m, p = begin("StUncurl")
    g.set("Act", UNCURL_)
    curled(g)
    g.branch(m.ge(g.get("StT"), 1.45))
    to(g, ROUND)

    g, m, p = begin("StWait")  # it smells something: the nose up, then off it goes
    g.set("Act", LISTEN_)
    g.set("Rate", 1.4)
    g.branch(pp.out(g.run(me + "Follow"), "Ok"))
    g.run(me + "TurnTo", Want=m.heading(m.vsub(g.get("WormAt"), g.get("P"))), Dt=p["Dt"])
    g.branch(m.gt(g.get("StT"), float(spec["wait"])))
    to(g, FOOD)

    g, m, p = begin("StFood")
    g.branch(pp.out(g.run(me + "Follow"), "Ok"))
    # the nearest end of it (the model lies along the actor's Y, 10 cm long), and the place from which the mouth reaches that
    half = m.times(g.pure("Actor:GetActorRightVector", target=g.get("Worm")), 5.0)
    one, two = m.vadd(g.get("WormAt"), half), m.vsub(g.get("WormAt"), half)
    g.set("End", g.op("SelectVector", A=one, B=two, bPickA=m.lt(m.apart(one, g.get("P")), m.apart(two, g.get("P")))))
    trying = g.branch(m.gt(g.get("StT"), float(spec["stuck"])))
    g.set("Shun", g.get("Worm"))  # (behind a tree: it gives that one up)
    g.run(me + "Drop")
    g = g.fork(trying, 400)
    m = M(g)
    g.set("EndD", g.op("FMax", A=m.apart(g.get("End"), g.get("P")), B=0.0001))
    off = m.vsub(g.get("End"), g.get("P"))
    at_it = g.branch(m.gt(g.get("EndD"), m.add(g.get("Mouth"), 1.5)))
    g.run(me + "Walk", Speed=float(spec["runCm"]))
    there = go(g, To=m.vadd(g.get("P"), m.times(off, m.div(m.sub(g.get("EndD"), g.get("Mouth")), g.get("EndD")))),
               Speed=m.pick(spec["runCm"] * 0.5, float(spec["runCm"]), m.lt(g.get("EndD"), 50.0)), Dt=p["Dt"], Within=0.4, Room=spec["marginCm"] * 0.5)
    g.branch(m.both(there, m.gt(g.get("EndD"), m.add(g.get("Mouth"), 5.0))))
    g.run(me + "Drop")  # it cannot get there
    g = g.fork(at_it, 800)
    m = M(g)
    close = m.lt(g.get("EndD"), m.sub(g.get("Mouth"), 2.0))  # a step back
    g.set("P", m.vsub(g.get("P"), m.times(off, m.pick(m.div(m.mul(p["Dt"], 10.0), g.get("EndD")), 0.0, close))))
    g.run(me + "TurnTo", Want=m.heading(m.vsub(g.get("End"), g.get("P"))), Dt=p["Dt"])
    g.set("Act", SNIFF_)
    g.set("Rate", 1.0)
    g.branch(m.lt(g.op("Abs", A=g.op("NormalizeAxis", Angle=m.sub(m.heading(m.vsub(g.get("End"), g.get("P"))), g.get("Yaw")))), 0.06 * DEG))
    g.set("Bitten", False)
    to(g, EAT)

    g, m, p = begin("StEat")
    g.set("Act", EAT_)
    g.set("Rate", 1 / spec["chew"])
    share = m.div(g.get("StT"), 2.4 * spec["chew"])
    bitten = g.branch(m.both(m.no(g.get("Bitten")), m.ge(share, 0.25)))
    g.set("Bitten", True)
    g.run(A + "Array_Add", TargetArray=g.get("Eaten"), NewItem=g.get("Worm"))
    g = g.fork(bitten, 400)
    m = M(g)
    g.branch(m.ge(share, 1.0))
    g.set("Worm", None)
    to(g, ROUND)
    g.run(me + "Reward")

    g, m, p = begin("StHome")
    day = g.branch(g.get("Night"))
    to(g, ROUND)
    g = g.fork(day, 300)
    m = M(g)
    g.run(me + "Walk", Speed=float(spec["catchUpCm"]))
    gone = g.branch(m.no(pp.out(g.run(me + "Unseen"), "Yes")))
    g.branch(go(g, To=g.get("Home"), Speed=float(spec["catchUpCm"]), Dt=p["Dt"], Within=10.0, Room=spec["marginCm"] * 0.8))
    to(g, IN)
    g.fork(gone, 400).run(me + "SetState", S=IN)

    g, m, p = begin("StRound")
    day = g.branch(g.get("Night"))
    smells = g.run(me + "WormNear", Reach=float(spec["smellCm"]))
    other = g.op("NotEqual_ObjectObject", A=g.get("Found"), B=g.get("Shun"))
    none = g.branch(m.both(m.both(pp.out(smells, "Ok"), other), m.gt(g.get("Calm"), calm)))
    g.set("Worm", g.get("Found"))
    to(g, WAIT)
    g.fork(day, 900).run(me + "SetState", S=HOME)
    g = g.fork(none, 400)
    m = M(g)
    g.run(me + "Scheduled")
    off = m.apart(g.get("SchedAt"), g.get("P"))
    on = g.branch(m.gt(off, m.add(3.0, m.mul(p["Dt"], spec["paceCm"] * 1.5))))
    g.set("V", m.pick(float(spec["catchUpCm"]), spec["paceCm"] * 1.7, m.gt(off, 80.0)))
    g.set("EndD", off)
    g.run(me + "Walk", Speed=g.get("V"))
    there = go(g, To=g.get("SchedAt"), Speed=g.get("V"), Dt=p["Dt"], Within=2.0, Room=spec["marginCm"] * 0.8)
    g.branch(m.both(there, m.gt(g.get("EndD"), 50.0)))
    g.set("P", g.get("SchedAt"))
    g = g.fork(on, 800)
    g.set("P", g.get("SchedAt"))
    g.run(me + "TurnTo", Want=g.get("SchedYaw"), Dt=p["Dt"])
    stands = g.branch(g.get("SchedWalks"))
    g.run(me + "Walk", Speed=float(spec["paceCm"]))
    g = g.fork(stands, 300)
    g.set("Act", g.get("SchedAct"))
    g.set("Rate", 1.0)


def brain(bp, me, spec):
    g, p = pp.function(bp, "Brain", [("Dt", R)])
    m = M(g)
    g.set("StT", m.add(g.get("StT"), p["Dt"]))
    out = g.branch(m.eq(g.get("St"), IN))
    g.branch(g.get("Night"))
    g.run(me + "Scheduled")
    seen = pp.out(g.run(me + "Unseen"), "Yes")
    g.set("P", g.op("SelectVector", A=g.get("SchedAt"), B=g.get("Home"), bPickA=seen))
    g.set("Yaw", m.pick(g.get("SchedYaw"), g.get("Yaw"), seen))
    g.run(me + "SetState", S=ROUND)
    last = g.exec
    join = g.named("Utilities|FlowControl|Sequence")
    g = g.fork(out, 300)
    g.step(join, exec_out="then_0")
    pp.link(last, pp.inp(join, "execute"))
    m = M(g)
    g.run(me + "Watch", Dt=p["Dt"])
    g.set("Calm", m.pick(0.0, m.add(g.get("Calm"), p["Dt"]), m.lt(g.get("Near"), 1.0)))
    st = g.get("St")
    minds = m.eq(st, ROUND)
    for other in (HOME, FOOD, WAIT):
        minds = m.either(minds, m.eq(st, other))
    minds = m.either(minds, m.both(m.eq(st, EAT), m.lt(g.get("Near"), float(spec["curlAt"]))))
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    g.branch(m.both(m.lt(g.get("Near"), 1.0), minds))
    g.set("Worm", None)
    g.run(me + "SetState", S=g.op("SelectInt", A=CURL, B=FREEZE, bPickA=m.lt(g.get("Near"), float(spec["curlAt"]))))
    g = g.fork(pp.out(after, "then_1"), 600)
    for state, name in STATES.items():
        other = g.branch(M(g).eq(g.get("St"), state))
        g.run(me + name, Dt=p["Dt"])
        g = g.fork(other, 200)


def night_fall(bp, spec, sky_class):
    """NightFall: src/hedgehogs.js update: out in `months` when the daylight sinks under `dark`, home above `light`; Now, the UTC clock since `epoch`."""
    g, _ = pp.function(bp, "NightFall")
    m = M(g)
    start = g.op("MakeDateTime", Year=1970, Month=1, Day=1)
    utc = g.pure("KismetMathLibrary:GetTotalSeconds", A=g.op("Subtract_DateTimeDateTime", A=g.op("UtcNow"), B=start))
    g.set("Now", m.sub(utc, float(spec["epoch"])))
    g.branch(g.pure(K + "IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    month = g.get("Month", SKY, sky)
    season = m.both(g.op("GreaterEqual_IntInt", A=month, B=spec["months"][0]), g.op("LessEqual_IntInt", A=month, B=spec["months"][1]))
    light = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=WEATHER + "." + WEATHER.rsplit("/", 1)[1], ParameterName="Daylight")
    g.set("Night", m.both(season, m.lt(light, m.pick(float(spec["light"]), float(spec["dark"]), g.get("Night")))))


def show(bp, me, spec):
    """Show(Dt): src/hedgehogs.js draw."""
    g, p = pp.function(bp, "Show", [("Dt", R)])
    m = M(g)
    g.set("Ground", pp.out(g.run(me + "HeightAt", At=g.get("P")), "Z"))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    level = m.lt(g.op("Abs", A=m.sub(g.get("Ground"), g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=eye))), LEVELS_CM)
    g.set("Drawn", m.both(m.both(g.op("NotEqual_IntInt", A=g.get("St"), B=IN), m.lt(m.apart(eye, g.get("P")), float(spec["drawDistanceCm"]))), level))
    g.run("Actor:SetActorHiddenInGame", g.get("Animal"), bNewHidden=m.no(g.get("Drawn")))
    g.branch(g.get("Drawn"))
    ahead = m.times(g.op("GetForwardVector", InRot=g.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Yaw"))), SLOPE_CM)
    g.set("Front", pp.out(g.run(me + "HeightAt", At=m.vadd(g.get("P"), ahead)), "Z"))
    back = pp.out(g.run(me + "HeightAt", At=m.vsub(g.get("P"), ahead)), "Z")
    fall = m.sub(back, g.get("Front"))
    tip = m.pick(m.mul(g.op("DegAtan2", Y=fall, X=2 * SLOPE_CM), 1.0), 0.0, m.lt(g.op("Abs", A=fall), 15.0))  # (nose down positive: roll about local +Y, as squirrels.py)
    where = m.vec(m.x(g.get("P")), m.y(g.get("P")), g.get("Ground"))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Animal"), NewLocation=where,
          NewRotation=g.op("MakeRotator", Roll=tip, Pitch=0.0, Yaw=m.sub(g.get("Yaw"), 90.0)), bSweep=False, bTeleport=True)
    same = g.branch(g.op("NotEqual_IntInt", A=g.get("Act"), B=g.get("ShowClip")))
    g.set("ShowClip", g.get("Act"))
    clip_fade.start(g, g.get("Act"), g.get("Rate"), 0.0)
    once = m.eq(g.get("Act"), EAT_)
    for clip in (CURL_, UNCURL_):
        once = m.either(once, m.eq(g.get("Act"), clip))
    g.set("OnceClip", g.op("SelectInt", A=g.get("Act"), B=g.get("OnceClip"), bPickA=once))  # (held at its end while the next fades in)
    last = g.exec
    join = g.named("Utilities|FlowControl|Sequence")
    g = g.fork(same, 400)
    g.step(join, exec_out="then_0")
    pp.link(last, pp.inp(join, "execute"))
    store(g, "ClipRates", g.get("Act"), g.get("Rate"))
    clip_fade.advance(g, len(CLIPS), p["Dt"], once="OnceClip")
    g.run(me + "Snuffle", Dt=p["Dt"])


def snuffle(bp, spec):
    g, p = pp.function(bp, "Snuffle", [("Dt", R)])
    m = M(g)
    g.set("SnuffleT", m.sub(g.get("SnuffleT"), p["Dt"]))
    g.branch(m.lt(g.get("SnuffleT"), 0.0))
    g.set("SnuffleT", g.op("RandomFloatInRange", Min=float(spec["snuffle"][0]), Max=float(spec["snuffle"][1])))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    still = m.eq(g.get("St"), FREEZE)
    for state in (CURL, BALL):
        still = m.either(still, m.eq(g.get("St"), state))
    g.branch(m.both(m.lt(m.apart(eye, g.get("P")), float(spec["hearCm"])), m.no(still)))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("Snuffles"), g.op("RandomIntegerInRange", Min=0, Max=SNUFFLES - 1)),
          Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Animal")))


def reward(bp, me):
    """Reward: it has eaten a worm (src/hedgehogs.js fed, main.js onFed): the count, hearts over it and the book's `feed`."""
    g, _ = pp.function(bp, "Reward")
    g.set("Feeds", g.op("Add_IntInt", A=g.get("Feeds"), B=1))
    g.run(me + "CountStat", Key="hedgehogFeeds", Amount=1)
    g.branch(g.get("Drawn"))
    spawned = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("FeedHearts"))))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))  # (as squirrel_feed.py)
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(HEARTS))
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("FeedHearts", pp.out(spawn, "ReturnValue"))
    last = g.exec
    h = g.fork(spawned, 300)
    join = h.named("Utilities|FlowControl|Sequence")
    h.step(join, exec_out="then_0")
    pp.link(last, pp.inp(join, "execute"))
    h.branch(h.pure(K + "IsValid", Object=h.get("FeedHearts")))
    hearts = h.cast(h.get("FeedHearts"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(HEARTS)))
    h.set("HeartScale", h.get("FeedHeartScale"), pp.class_path(HEARTS), hearts)
    h.run(pp.class_path(HEARTS) + ":Burst", hearts, At=h.op("Add_VectorVector", A=h.pure("Actor:K2_GetActorLocation", target=h.get("Animal")),
                                                          B=h.op("MakeVector", X=0.0, Y=0.0, Z=14.0)))
    pc = h.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)  # (the book lives on the player controller)
    h.branch(h.pure(K + "IsValid", Object=pc))
    book = pp.cast_component(h, h.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(BESTIARY)), BESTIARY)
    h.run(pp.class_path(BESTIARY) + ":Record", book, Id="hedgehog", Action="feed", Times=1)


def step(bp, me):
    """Step(Dt), each tick: nothing but the clock while it is day and it is at home."""
    g, p = pp.function(bp, "Step", [("Dt", R)])
    m = M(g)
    g.run(me + "NightFall")
    g.branch(m.either(g.get("Night"), g.op("NotEqual_IntInt", A=g.get("St"), B=IN)))
    g.run(me + "Yard")
    g.run(me + "Brain", Dt=p["Dt"])
    g.run(me + "Show", Dt=p["Dt"])


def yard(bp, digging):
    """Yard: what lies on the grass (BP_LundenDigging `Lying`) is what it smells; the worm it is after stays up, and a bitten one is taken away.
    `digging`: that Blueprint's class, or None when it is not built (then there are no worms)."""
    g, _ = pp.function(bp, "Yard")
    if not digging:
        return
    cls = pp.class_path(DIGGING)
    there = g.branch(M(g).no(g.pure(K + "IsValid", Object=g.get("Digging"))))
    g.set("Digging", g.pure("GameplayStatics:GetActorOfClass", ActorClass=cls))
    onward = g.named("Utilities|FlowControl|Sequence")
    g.step(onward, exec_out="then_0")
    pp.link(there, pp.inp(onward, "execute"))
    g.branch(g.pure(K + "IsValid", Object=g.get("Digging")))
    typed = g.cast(g.get("Digging"), ("CastToActor",), u.Actor.static_class(), digging)
    eaten, _, done = g.loop(g.get("Eaten"))
    g.run(cls + ":EatWorm", target=typed, Thing=eaten)
    g = g.fork(done, 500)
    g.run(A + "Array_Clear", TargetArray=g.get("Eaten"))
    g.set("Worms", g.get("Lying", cls, typed))
    g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("Worms"), ItemToFind=g.get("Worm")))
    g.run(cls + ":ClaimWorm", target=typed, Thing=g.get("Worm"))


def install_brain(bp, me, spec, reward):
    """Everything up to Brain; `reward(bp, me)` makes Reward (tests/hedgehog_brain_test.py has one of its own)."""
    set_state(bp)
    grid(bp, me)
    scheduled(bp, spec)
    moving(bp, me, spec)
    people(bp, me, spec)
    watch(bp, me)
    unseen(bp, spec)
    worms(bp, me, spec)
    reward(bp, me)
    states(bp, me, spec)
    brain(bp, me, spec)


def rewards(bp, me):
    count_function(bp)
    reward(bp, me)


# assets ----------------------------------------------------------------------------------------------------------------

def zones(spec):
    return [spec["zone"]] if spec else []


def import_model(glb, folder, model, overrides):
    """As a squirrel: the glTF vertex colours (spines, fur, face) on a zone-local master, `squirrels.COAT`."""
    import squirrels
    squirrels.import_model(glb, folder, model, overrides)


def fingerprint(folder, spec):
    import squirrels
    from river_ducks import clips_in
    rig, _ = clips_in(folder, [row["name"] for row in spec["clips"]])
    slots = len(rig.get_editor_property("materials"))
    if slots != 2:  # the coat and the nose
        raise RuntimeError(f"Expected the hedgehog's coat and nose, got {slots} material slots")
    return squirrels.fingerprint(folder, spec)


def sounds(project):
    """SW_LundenHedgehogSnuffle<n>: sfx.snuffle's 3-6 short breaths through out(pos, 0.5), three takes."""
    import baked_sound
    from lift_audio import Mix
    text = (project.parents[1] / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("  snuffle(pos) {")
    if hashlib.sha256(text[start:text.index("\n  },", start)].encode()).hexdigest() != TRANSCRIBED:
        raise RuntimeError("src/audio.js sfx.snuffle changed: transcribe it again in hedgehogs.py (#3581)")
    takes = {}
    for k in range(SNUFFLES):
        breaths = 3 + k
        mix = Mix(breaths * 0.16 + 0.15, 3581 + k)
        for i in range(breaths):
            mix.noise(i * 0.16 + mix.rng.random() * 0.03, 0.09, "bandpass", (900 if i % 2 else 1300) + mix.rng.random() * 200, 1.6, 0.12, 0.03)
        takes[f"SW_LundenHedgehogSnuffle{k}"] = [v * 0.5 for v in mix.out]
    return baked_sound.place(project, AUDIO, takes, hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest())


def control_class(folder, spec):
    path = folder + "/" + NAME
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor.static_class())
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(NAME, folder, u.Blueprint, factory)
    sky_class = u.load_class(None, SKY)
    if not bp or not sky_class:
        raise RuntimeError("Could not create the hedgehogs' controller (it needs BP_LundenSky)")
    me = pp.class_path(path) + ":"
    pp.variables(bp, VARS)
    for prop in VARS:
        pp.BP.set_blueprint_variable_instance_editable(bp, prop, True)
    install_brain(bp, me, spec, rewards)
    night_fall(bp, spec, sky_class)
    snuffle(bp, spec)
    show(bp, me, spec)
    yard(bp, u.load_class(None, pp.class_path(DIGGING)) if ASSETS.does_asset_exist(DIGGING) else None)
    step(bp, me)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    clip_fade.own(graph, graph.get("Animal"))
    pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(me + "Step", Dt=graph.pure("GameplayStatics:GetWorldDeltaSeconds"))
    pp.compiled(bp)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return bp.generated_class()


def flat(points):
    return [u.Vector(float(x), float(y), 0.0) for x, y in points]


def defaults(spec, row):
    """One animal's round, lawn and trees."""
    grid_ = row["grid"]
    if len(grid_["z"]) != grid_["cols"] * grid_["rows"] or len(grid_["open"]) != len(grid_["z"]):
        raise RuntimeError(f"The hedgehog {row['name']}'s lawn is not a whole grid: export again")
    legs = row["legs"]
    return {"Id": row["id"], "Size": float(row["size"]), "Mouth": float(row["mouthCm"]), "Period": float(row["period"]), "Home": flat([row["home"]])[0], "P": flat([row["home"]])[0],
            "LegA": flat(g["a"] for g in legs), "LegB": flat(g["b"] for g in legs), "LegYaw": [float(g["yaw"]) for g in legs],
            "LegT0": [float(g["t0"]) for g in legs], "LegWalk": [float(g["walk"]) for g in legs], "Trees": flat(row["trees"]),
            "GridFrom": flat([grid_["fromCm"]])[0], "GridCell": float(grid_["cellCm"]), "GridCols": grid_["cols"], "GridRows": grid_["rows"],
            "GridZ": [float(z) for z in grid_["z"]], "GridOpen": [c == "1" for c in grid_["open"]], "SnuffleT": 3.0 + 2.0 * row["id"],
            "FeedHeartScale": float(spec["heartScale"]), "ShowClip": -1, "OnceClip": -1}


def build(spec, folder, spawner):
    from river_ducks import clips_in
    if not spec:
        return
    if spec.get("version") != 1 or tuple(spec["clipNames"]) != CLIPS:
        raise RuntimeError("measurements.json site.hedgehogs does not fit hedgehogs.py: export again")
    control = control_class(folder, spec)
    rig, clips = clips_in("/Game/Lunden/Generated/" + spec["zone"], CLIPS)
    look = clip_fade.anim_blueprint(folder + "/ABP_LundenHedgehog", rig, [clips[c] for c in CLIPS], folder + "/" + NAME, FADE)
    snuffles = sounds(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())))
    for row in spec["animals"]:
        at = flat([row["home"]])[0]
        animal = spawner.spawn_actor_from_class(u.SkeletalMeshActor, at, u.Rotator())
        animal.set_actor_label(f"Hedgehog {row['name']}")
        animal.tags = [u.Name(f"hedgehog:{row['name']}"), u.Name(TAG)]
        animal.set_actor_hidden_in_game(True)
        figure = animal.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        figure.set_anim_instance_class(look)
        figure.set_editor_property("enable_update_rate_optimizations", True)
        figure.set_editor_property("relative_scale3d", u.Vector(row["size"], row["size"], row["size"]))
        brain_actor = spawner.spawn_actor_from_class(control, at, u.Rotator())
        brain_actor.set_actor_label(f"Hedgehog brain {row['name']}")
        brain_actor.tags = [u.Name(f"hedgehog-brain:{row['name']}")]
        brain_actor.set_editor_properties({"Animal": animal, "Lengths": [clips[c].get_play_length() for c in CLIPS], "ClipTimes": [0.0] * len(CLIPS),
                                           "ClipRates": [1.0] * len(CLIPS), "Snuffles": snuffles, **defaults(spec, row)})
    u.log(f"LUNDEN_HEDGEHOGS_OK {len(spec['animals'])} hedgehogs, {len(CLIPS)} clips")
