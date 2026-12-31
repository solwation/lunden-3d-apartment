"""#3486: ridden into a wall (#3474; src/ridecrash.js, player.js bikeCrash, main.js crashStep, ghosts.js crashed).

A bicycle or an e-scooter that is stopped by a wall at RIDE_CRASH.speed or more straight into it throws its rider off: the
rider falls beside it in the own slow motion and in third person, lies there a few seconds, gets up and has one life less.

  * the vehicle (vehicle(): BP_LundenYardBicycle and BP_LundenScooter), TryCrash(Fast, Angle) -> Crashed, from RideFrame's
    blocked step: a sweep ahead of the front wheel finds the wall, and its normal gives the speed straight into it (the web
    measures the same with a fan of open directions); CRASH_SPOTS finds free ground beside the bicycle where the whole body
    has room (ridecrash.js landing). It ends the ride, puts the rider there and starts the crash;
  * our own figures and the camera (mirror(): BP_LundenMirror, which draws the first-person body and the mirror image):
    StartOwnCrash(From, To, Yaw, Lie), CrashStep(Delta) every Update after SelfHitStep, EndOwnCrash(). CrashStep is
    ridecrash.js CrashClock (the fall at RIDE_CRASH.slow of its speed; with less motion wanted, `-LundenCalm` from the
    launcher, neither slow motion nor camera travel) and main.js crashStep. The rider stays down until the life is known,
    at most ANSWER s. The last life gives the ordinary blackout (BP_LundenPlayer.Die), here with the fallen body and its
    camera left on the screen until it is black;
  * the life (life(), BP_LundenPlayer): CrashHurt() asks the room for it ({"t":"fall","id":n,"crash":true},
    shared_room_life.py SendCrash) or, alone, takes it here. A death is held back (CrashHeld) until the fall is over;
  * the others (peer(): BP_LundenPeer): the presence frame's ride row says "c,<yaw>" while we are down (BPC_LundenNetwork
    CrashWire; the web's `cr`), and a "v" row of kind 3 makes their figure fall (ShowCrash, CrashStep) from where it was
    drawn, lie there and get up when the row is gone.

pose() is ridecrash.js crashPose and flight. Numbers: bicycle-contract.json `crash` (src/config.js RIDE_CRASH).
"""
import inspect
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
import say_hud

CONTRACT = Path(__file__).resolve().parents[1] / "bicycle-contract.json"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror"
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook"
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
MIRROR_FUNCTIONS = ("CrashView", "EndOwnCrash", "StartOwnCrash", "CrashStep", "CrashPose")
PEER_FUNCTIONS = ("ShowCrash", "CrashStep", "CrashPose")
CALM = "-LundenCalm"  # unreal/Launcher/GameProcess.cs: Windows is set to show no animations
NOTICE = "Du körde in i en vägg och förlorade ett liv"  # main.js player.onCrash
ANSWER = 8.0  # s, main.js crashStep `c.clock.real < 8`
# The wall ahead: a capsule from WALL_LOW to WALL_HIGH cm over the wheels' ground, so a kerb, a step or a slope is none. *guess*
WALL_LOW, WALL_HIGH, WALL_RADIUS = 45.0, 110.0, 15.0
BODY_RADIUS, BODY_UP = 22.0, 40.0  # cm: the lying body's room, over the ground. *guess*
DEG = 180.0 / math.pi
S, A, SYS, GAME = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:", "GameplayStatics:"
CHARACTER = "/Script/Engine.Character"
POSE = {"CrashAge": pp.REAL, "CrashUp": pp.REAL, "CrashK": pp.REAL, "CrashLift": pp.REAL, "CrashTilt": pp.REAL, "CrashSink": pp.REAL,
        "CrashLean": pp.REAL, "CrashHead": pp.REAL, "CrashOn": pp.BOOL, "CrashFrom": pp.VEC, "CrashTo": pp.VEC, "CrashYaw": pp.REAL,
        "CrashLie": pp.REAL}


def spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["crash"]


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec(), sort_keys=True).encode()


def life_stamp():
    """build_player.py: only what life() builds, so another change here does not stale the player."""
    return inspect.getsource(life).replace("\r\n", "\n") + str(int(spec()["lives"]))


def spots(C):
    """landing()'s search order: (cm back from the wall, cm to the right, the body's heading from the ride's, deg)."""
    land = C["land"]
    return [(back * 100, -side * s * 100, 180.0 - turn * s * DEG)
            for back in land["back"] for side in land["side"] for s in (1, -1) for turn in land["turn"]]


class Maths:
    def __init__(self, g):
        self.g = g

    def add(self, a, b): return self.g.op("Add_DoubleDouble", A=a, B=b)
    def sub(self, a, b): return self.g.op("Subtract_DoubleDouble", A=a, B=b)
    def mul(self, a, b): return self.g.op("Multiply_DoubleDouble", A=a, B=b)
    def div(self, a, b): return self.g.op("Divide_DoubleDouble", A=a, B=b)
    def gt(self, a, b): return self.g.op("Greater_DoubleDouble", A=a, B=b)
    def ge(self, a, b): return self.g.op("GreaterEqual_DoubleDouble", A=a, B=b)
    def lt(self, a, b): return self.g.op("Less_DoubleDouble", A=a, B=b)
    def pick(self, c, a, b): return self.g.op("SelectFloat", A=a, B=b, bPickA=c)
    def either(self, a, b): return self.g.op("BooleanOR", A=a, B=b)
    def no(self, a): return self.g.op("Not_PreBool", A=a)
    def clamp(self, v, lo, hi): return self.g.op("FClamp", Value=v, Min=lo, Max=hi)
    def sin(self, a): return self.g.op("Sin", A=a)
    def yaw(self, value, pitch=0.0): return self.g.op("MakeRotator", Roll=0.0, Pitch=pitch, Yaw=value)
    def forward(self, value): return self.g.op("GetForwardVector", InRot=self.yaw(value))
    def up(self, value): return self.g.op("MakeVector", X=0.0, Y=0.0, Z=value)
    def plus(self, a, b): return self.g.op("Add_VectorVector", A=a, B=b)
    def minus(self, a, b): return self.g.op("Subtract_VectorVector", A=a, B=b)

    def both(self, *conditions):
        value = conditions[0]
        for other in conditions[1:]:
            value = self.g.op("BooleanAND", A=value, B=other)
        return value

    def scale(self, v, k):  # (a literal factor of Multiply_VectorFloat is dropped, #3208)
        return self.g.op("Multiply_VectorVector", A=v, B=self.g.op("MakeVector", X=k, Y=k, Z=k))

    def smooth(self, x):
        x = self.clamp(x, 0.0, 1.0)
        return self.mul(self.mul(x, x), self.sub(3.0, self.mul(x, 2.0)))


def valid(g, thing):
    return g.pure(SYS + "IsValid", Object=thing)


def pose(bp, C):
    """CrashPose(): crashPose() and flight() for CrashAge and CrashUp: how far along (CrashK) and over the ground (CrashLift,
    cm), the topple (CrashTilt, rad), the squat (CrashSink) and the torso's and the head's bend (CrashLean, CrashHead, rad)."""
    g, _ = pp.function(bp, "CrashPose")
    m = Maths(g)
    down = lambda: m.clamp(m.div(g.get("CrashAge"), C["fall"]), 0.0, 1.0)  # noqa: E731
    rise = lambda: m.smooth(m.div(g.get("CrashUp"), C["rise"]))  # noqa: E731  (CrashUp < 0: 0)
    left = m.sub(1.0, down())
    g.set("CrashK", m.sub(1.0, m.mul(left, left)))
    g.set("CrashTilt", m.mul(m.mul(m.smooth(down()), C["topple"]), m.sub(1.0, m.smooth(m.mul(rise(), 1.5)))))
    g.set("CrashSink", g.op("FMax", A=m.mul(m.sin(m.mul(down(), math.pi)), 0.35), B=m.mul(m.sin(m.mul(rise(), math.pi)), 0.95)))
    g.set("CrashLean", m.mul(m.sin(m.mul(rise(), math.pi)), -0.3))
    g.set("CrashHead", m.mul(m.mul(down(), 0.25), m.sub(1.0, rise())))
    hop = g.op("FMax", A=0.0, B=m.sin(m.mul(g.op("FMin", A=1.0, B=m.mul(down(), 1.15)), math.pi)))
    lying = m.sin(g.op("FMin", A=g.get("CrashTilt"), B=math.pi / 2))
    g.set("CrashLift", m.add(m.mul(hop, C["hop"] * 100), m.mul(lying, C["lift"] * 100)))


def place(m):
    """The drawn figure's location and rotation: toppled about its feet towards CrashLie (peer_knock.py KnockStep's axis)."""
    g = m.g
    at = m.plus(g.op("VLerp", A=g.get("CrashFrom"), B=g.get("CrashTo"), Alpha=g.get("CrashK")), m.up(g.get("CrashLift")))
    way = g.op("DegreesToRadians", A=m.sub(g.get("CrashLie"), g.get("CrashYaw")))
    axis = g.op("MakeVector", X=m.mul(m.sin(way), -1.0), Y=g.op("Cos", A=way), Z=0.0)
    turned = g.op("ComposeRotators", A=g.op("RotatorFromAxisAndAngle", Axis=axis, Angle=m.mul(g.get("CrashTilt"), DEG)),
                  B=m.yaw(g.get("CrashYaw")))
    return at, turned


def bend(m, name):
    """The web's pitch (+ forwards) is the component-space roll (peer_knock.py)."""
    return m.g.op("MakeRotator", Roll=m.mul(m.g.get(name), DEG), Pitch=0.0, Yaw=0.0)


# the vehicle ---------------------------------------------------------------------------------------------------------------

VEHICLE_VARIABLES = {"SpotBack": pp.array(pp.REAL), "SpotSide": pp.array(pp.REAL), "SpotTurn": pp.array(pp.REAL),
                     "SpotAny": pp.BOOL, "SpotDone": pp.BOOL, "LandAt": pp.VEC, "LandLie": pp.REAL, "SpotAt": pp.VEC, "SpotLie": pp.REAL,
                     "CrashFeet": pp.VEC, "CrashHeading": pp.REAL, "CrashInto": pp.REAL}


def vehicle(bp, params):
    """TryCrash(Fast, Angle) -> Crashed. After RideGround and EndRide, before RideFrame."""
    import yard_bicycle_ride as ride
    C, me = spec(), ride.ME
    mirror_class = u.load_class(None, pp.class_path(MIRROR))
    if not mirror_class:
        raise RuntimeError("Build BP_LundenMirror (build_avatar_looks.py) before the vehicles")
    mirror_path = pp.class_path(MIRROR)
    pp.variables(bp, VEHICLE_VARIABLES)
    pp.BP.set_blueprint_variable_instance_editable(bp, "CrashInto", True)  # (the tests read it)
    g, p = pp.function(bp, "TryCrash", [("Fast", pp.REAL), ("Angle", pp.REAL)], [("Crashed", pp.BOOL)])
    m = Maths(g)

    def need(condition):
        g.fork(g.branch(condition), g.y + 300).ret(Crashed=False)

    g.set("CrashInto", 0.0)
    need(m.both(m.ge(p["Fast"], C["speed"] * 100), m.no(g.get("Airborne"))))
    found = g.pure(GAME + "GetActorOfClass", ActorClass=mirror_path)
    need(valid(g, found))
    figure = g.cast(found, ["CastToActor"], u.Actor.static_class(), mirror_class)
    need(m.both(m.no(g.get("CrashOn", mirror_path, figure)), m.ge(g.pure(GAME + "GetTimeSeconds"), g.get("CrashFreeAt", mirror_path, figure))))
    # the wall ahead of the front wheel, and the speed straight into it
    middle = m.plus(g.get("Feet"), m.up((WALL_LOW + WALL_HIGH) / 2))
    sweep = g.run(SYS + "CapsuleTraceSingle", Start=middle, End=m.plus(middle, m.scale(m.forward(p["Angle"]), params["front"] + C["probe"] * 100)),
                  Radius=WALL_RADIUS, HalfHeight=(WALL_HIGH - WALL_LOW) / 2, **ride.options(g))
    need(pp.out(sweep, "ReturnValue"))
    hit = g.node_of(GAME + "BreakHitResult", Hit=pp.out(sweep, "OutHit"))
    straight = m.mul(g.op("Dot_VectorVector", A=pp.out(hit, "ImpactNormal"), B=m.forward(p["Angle"])), -1.0)
    g.set("CrashInto", m.mul(straight, p["Fast"]))
    upright = g.op("Abs", A=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=pp.out(hit, "ImpactNormal")), "Z"))
    need(m.both(m.ge(g.get("CrashInto"), C["speed"] * 100), m.lt(upright, 0.7)))
    # ridecrash.js landing: the first spot beside the bicycle that a person can stand on and get to, with room for the
    # whole body; else the first of those that can be stood on
    g.set("SpotAny", False)
    g.set("SpotDone", False)
    g.set("CrashFeet", g.get("Feet"))
    g.set("CrashHeading", p["Angle"])
    _, i, done = g.loop(g.get("SpotTurn"))
    after = g.fork(done, g.y + 1200)
    g.branch(m.no(g.get("SpotDone")))
    g.set("SpotLie", m.add(p["Angle"], g.item(g.get("SpotTurn"), i)))
    right = g.op("GetRightVector", InRot=m.yaw(p["Angle"]))
    point = m.plus(m.minus(g.get("Feet"), m.scale(m.forward(p["Angle"]), g.item(g.get("SpotBack"), i))), m.scale(right, g.item(g.get("SpotSide"), i)))
    level = C["land"]["level"] * 100
    ground = g.run(me + "RideGround", Feet=point, Up=level, Down=level)
    g.branch(pp.out(ground, "Safe"))
    g.set("SpotAt", pp.out(ground, "Ground"))
    capsule = g.get("CapsuleComponent", CHARACTER, g.get("Rider"))
    lift = level / 2
    way = g.run(SYS + "CapsuleTraceSingle", Start=m.plus(g.pure("Actor:K2_GetActorLocation", g.get("Rider")), m.up(lift)),
                End=m.plus(g.get("SpotAt"), m.up(m.add(g.get("CentreHeight"), lift))),
                Radius=g.pure("CapsuleComponent:GetScaledCapsuleRadius", capsule),
                HalfHeight=m.sub(g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", capsule), lift), **ride.options(g))
    g.branch(m.no(pp.out(way, "ReturnValue")))
    g.set("LandAt", g.op("SelectVector", A=g.get("LandAt"), B=g.get("SpotAt"), bPickA=g.get("SpotAny")))
    g.set("LandLie", m.pick(g.get("SpotAny"), g.get("LandLie"), g.get("SpotLie")))
    g.set("SpotAny", True)
    body = C["land"]["body"][-1] * 100
    head = g.run(me + "RideGround", Feet=m.plus(g.get("SpotAt"), m.scale(m.forward(g.get("SpotLie")), body)), Up=level, Down=level)
    g.branch(pp.out(head, "Safe"))
    low = m.plus(g.get("SpotAt"), m.up(BODY_UP))
    room = g.run(SYS + "SphereTraceSingle", Start=low, End=m.plus(low, m.scale(m.forward(g.get("SpotLie")), body)), Radius=BODY_RADIUS,
                 **ride.options(g))
    g.branch(m.no(pp.out(room, "ReturnValue")))
    g.set("LandAt", g.get("SpotAt"))
    g.set("LandLie", g.get("SpotLie"))
    g.set("SpotDone", True)

    g = after
    m = Maths(g)
    g.fork(g.branch(g.get("SpotAny")), g.y + 300).ret(Crashed=False)
    # (EndRide first: it gives the rider back the walk, the view and the hands that StartOwnCrash takes; a cage bike goes home)
    g.run(me + "EndRide")
    g.run("Actor:K2_SetActorLocation", g.get("Rider"), NewLocation=m.plus(g.get("LandAt"), m.up(g.get("CentreHeight"))), bSweep=False, bTeleport=True)
    g.run(mirror_path + ":StartOwnCrash", figure, From=g.get("CrashFeet"), To=g.get("LandAt"), Yaw=g.get("CrashHeading"), Lie=g.get("LandLie"))
    g.ret(Crashed=True)


def vehicle_defaults(cdo):
    rows = spots(spec())
    for name, column in (("SpotBack", 0), ("SpotSide", 1), ("SpotTurn", 2)):
        cdo.set_editor_property(name, [float(row[column]) for row in rows])


# our own figures, the camera and the clock -----------------------------------------------------------------------------------

MIRROR_VARIABLES = {**POSE, "CrashReal": pp.REAL, "CrashCalm": pp.BOOL, "CrashRising": pp.BOOL, "CrashFreeAt": pp.REAL, "CrashDeadT": pp.REAL,
                    "CrashTold": pp.BOOL, "CrashKnown": pp.BOOL, "CrashLost": pp.BOOL, "ViewFan": pp.array(pp.REAL), "ViewBest": pp.REAL, "ViewOut": pp.REAL,
                    "CrashEye": pp.VEC, "StartEye": pp.VEC, "StartAim": pp.ROT, "ViewIn": pp.REAL, "ViewBack": pp.REAL,
                    "CrashIgnore": pp.array(pp.BP.get_object_reference_type(u.Actor.static_class())),
                    "Crashes": pp.INT}  # (test log)
BODIES = ("Avatar", "FirstPersonRest")


def side(g, y=600):
    """Split the chain: the returned graph runs first (it may stop early), then `g` goes on."""
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + y)


def player(g):
    """The local BP_LundenPlayer (the chain stops without one)."""
    pawn = g.pure(GAME + "GetPlayerCharacter", PlayerIndex=0)
    g.branch(valid(g, pawn))
    return g.cast(pawn, ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(PLAYER)))


def wire(g, value):
    """BPC_LundenNetwork.CrashWire: what our presence frame says (build_network.py RideState). Ends the chain."""
    transport = g.pure("Actor:GetComponentByClass", target=g.pure(GAME + "GetPlayerCharacter", PlayerIndex=0), ComponentClass=pp.class_path(NETWORK))
    g.branch(valid(g, transport))
    g.set("CrashWire", value, pp.class_path(NETWORK), pp.cast_component(g, transport, NETWORK))


def mirror(bp):
    """After self_hit.install and before Update, which calls CrashStep."""
    C, me = spec(), pp.class_path(MIRROR) + ":"
    V = C["view"]
    look, rig, person = pp.class_path(LOOK), pp.class_path(AVATAR), pp.class_path(PLAYER)
    camera = pp.BP.get_object_reference_type(u.CameraComponent.static_class())
    pp.variables(bp, {**MIRROR_VARIABLES, "CrashCamera": camera})
    pp.BP.set_blueprint_variable_instance_editable(bp, "Crashes", True)
    say_hud.build(bp)
    pose(bp, C)
    controller = lambda g: g.pure(GAME + "GetPlayerController", PlayerIndex=0)  # noqa: E731
    pawn = lambda g: g.pure(GAME + "GetPlayerCharacter", PlayerIndex=0)  # noqa: E731

    # CrashView(): ridecrash.js crashView: the first direction round the rider with the longest free sight -> CrashEye
    g, _ = pp.function(bp, "CrashView")
    m = Maths(g)
    g.run(A + "Array_Clear", TargetArray=g.get("CrashIgnore"))
    g.run(A + "Array_Append", TargetArray=g.get("CrashIgnore"), SourceArray=g.pure(
        "Actor:GetAttachedActors", pawn(g), result="OutActors", bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    g.run(A + "Array_Add", TargetArray=g.get("CrashIgnore"), NewItem=pawn(g))
    for name in BODIES:
        g.run(A + "Array_Add", TargetArray=g.get("CrashIgnore"), NewItem=g.get(name))
    g.set("ViewBest", -100.0)
    turn, _, _ = g.loop(g.get("ViewFan"))
    start = m.plus(g.get("CrashTo"), m.up(V["up"] * 100))
    way = lambda: m.forward(m.sub(g.get("CrashYaw"), m.mul(turn, DEG)))  # noqa: E731  (the web's angles grow to the left)
    seen = g.run(SYS + "SphereTraceSingle", Start=start, End=m.plus(start, m.scale(way(), V["back"] * 100)), Radius=20.0, TraceChannel="TraceTypeQuery1",
                 bTraceComplex=False, ActorsToIgnore=g.get("CrashIgnore"), DrawDebugType="None", bIgnoreSelf=True)
    hit = g.node_of(GAME + "BreakHitResult", Hit=pp.out(seen, "OutHit"))
    g.set("ViewOut", m.pick(pp.out(seen, "ReturnValue"), g.op("Vector_Distance", V1=start, V2=pp.out(hit, "Location")), V["back"] * 100))
    g.branch(m.gt(g.get("ViewOut"), m.add(g.get("ViewBest"), 25.0)))
    g.set("ViewBest", g.get("ViewOut"))
    g.set("CrashEye", m.plus(start, m.scale(way(), g.op("FMax", A=60.0, B=m.sub(g.get("ViewOut"), 20.0)))))

    # EndOwnCrash(): main.js endCrash: on our feet again, looking the way we rode
    g, _ = pp.function(bp, "EndOwnCrash")
    m = Maths(g)
    g.branch(g.get("CrashOn"))
    g.set("CrashOn", False)
    g.set("CrashFreeAt", m.add(g.pure(GAME + "GetTimeSeconds"), C["rest"]))
    wire(side(g), "")
    for name in BODIES:
        b = side(g)
        b.branch(valid(b, b.get(name)))
        b.set("ArmsSlack", False, look, b.get("Look", rig, b.get(name)))
    g.run("PlayerController:SetViewTargetWithBlend", controller(g), NewViewTarget=pawn(g), BlendTime=0.0)
    g.run("Controller:SetControlRotation", controller(g), NewRotation=m.yaw(g.get("CrashYaw")))
    g.run("CharacterMovementComponent:SetMovementMode", g.get("CharacterMovement", CHARACTER, pawn(g)), NewMovementMode="MOVE_Walking", NewCustomMode=0)
    g.run("Actor:EnableInput", controller(g), PlayerController=controller(g))
    # (a death's own wake gives the walk back: player_parts.py UpdateBlackout)
    g.branch(m.no(g.get("CrashLost")))
    g.run("Actor:EnableInput", pawn(g), PlayerController=controller(g))
    who = player(g)
    g.set("CrashHeld", False, person, who)

    # StartOwnCrash(From, To, Yaw, Lie): main.js player.onCrash. The rider already stands at To
    g, p = pp.function(bp, "StartOwnCrash", [("From", pp.VEC), ("To", pp.VEC), ("Yaw", pp.REAL), ("Lie", pp.REAL)])
    m = Maths(g)
    g.branch(m.both(m.no(g.get("CrashOn")), valid(g, pawn(g)), valid(g, controller(g))))
    for name, value in (("CrashOn", True), ("CrashAge", 0.0), ("CrashUp", -1.0), ("CrashReal", 0.0), ("CrashDeadT", -1.0), ("CrashTold", False),
                        ("CrashKnown", False), ("CrashLost", False), ("ReactCamOn", False)):
        g.set(name, value)
    for name in ("From", "To", "Yaw", "Lie"):
        g.set("Crash" + name, p[name])
    g.set("Crashes", g.op("Add_IntInt", A=g.get("Crashes"), B=1))
    g.set("CrashCalm", g.pure(S + "Contains", SearchIn=g.pure(SYS + "GetCommandLine"), Substring=CALM, bUseCase=False, bSearchFromEnd=False))
    manager = lambda: g.pure(GAME + "GetPlayerCameraManager", PlayerIndex=0)  # noqa: E731
    g.set("StartEye", g.pure("PlayerCameraManager:GetCameraLocation", manager()))
    g.set("StartAim", g.pure("PlayerCameraManager:GetCameraRotation", manager()))
    g.run(me + "CrashView")
    # the camera, once: a component of this actor, which is the view target meanwhile (as scooter_ride.py's chase camera)
    once = side(g)
    once.branch(Maths(once).no(valid(once, once.get("CrashCamera"))))
    made = once.pure("Actor:AddComponentByClass", Class="/Script/Engine.CameraComponent", bManualAttachment=True,
                     RelativeTransform=once.op("MakeTransform", Scale="1,1,1"))
    once.set("CrashCamera", once.cast(made, ["CastToActor"], u.Actor.static_class(), u.CameraComponent.static_class()))
    g.run("CameraComponent:SetFieldOfView", g.get("CrashCamera"), InFieldOfView=g.pure("PlayerCameraManager:GetFOVAngle", manager()))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("CrashCamera"), NewLocation=g.get("StartEye"), NewRotation=g.get("StartAim"),
          bSweep=False, bTeleport=True)
    g.run("PlayerController:SetViewTargetWithBlend", controller(g), NewViewTarget=g.pure("ActorComponent:GetOwner", g.get("CrashCamera")), BlendTime=0.0)
    # no walking, looking or using anything until we stand again
    walk = lambda: g.get("CharacterMovement", CHARACTER, pawn(g))  # noqa: E731
    g.run("MovementComponent:StopMovementImmediately", walk())
    g.run("CharacterMovementComponent:SetMovementMode", walk(), NewMovementMode="MOVE_None", NewCustomMode=0)
    g.run("Actor:DisableInput", pawn(g), PlayerController=controller(g))
    g.run("Actor:DisableInput", controller(g), PlayerController=controller(g))
    who = player(g)
    g.run(person + ":CrashHurt", who)

    # CrashStep(Delta): CrashClock.update and main.js crashStep
    g, p = pp.function(bp, "CrashStep", [("Delta", pp.REAL)])
    m = Maths(g)
    g.branch(g.get("CrashOn"))
    dt = lambda: m.clamp(p["Delta"], 0.0, 0.1)  # noqa: E731
    g.set("CrashReal", m.add(g.get("CrashReal"), dt()))
    life = side(g)
    who = player(life)
    life.set("CrashKnown", life.get("CrashSettled", person, who))
    life.set("CrashLost", life.op("BooleanAND", A=life.get("CrashKnown"), B=life.get("CrashDead", person, who)))
    g.set("CrashRising", m.ge(g.get("CrashUp"), 0.0))
    slow = m.both(m.no(g.get("CrashCalm")), m.lt(g.get("CrashAge"), C["fall"]))
    g.set("CrashAge", m.pick(g.get("CrashRising"), g.get("CrashAge"), m.add(g.get("CrashAge"), m.mul(dt(), m.pick(slow, C["slow"], 1.0)))))
    g.set("CrashUp", m.pick(g.get("CrashRising"), m.add(g.get("CrashUp"), dt()), g.get("CrashUp")))
    lain = lambda: m.ge(g.get("CrashAge"), C["fall"] + C["lie"])  # noqa: E731
    hold = m.either(g.get("CrashLost"), m.both(m.no(g.get("CrashKnown")), m.lt(g.get("CrashReal"), ANSWER)))
    g.set("CrashUp", m.pick(m.both(m.no(g.get("CrashRising")), m.no(hold), lain()), 0.0, g.get("CrashUp")))
    g.run(me + "CrashPose")
    at, turned = place(m)
    for name in BODIES:
        b = side(g)
        b.branch(valid(b, b.get(name)))
        b.run("Actor:K2_SetActorLocationAndRotation", b.get(name), NewLocation=at, NewRotation=turned, bSweep=False, bTeleport=True)
        bm = Maths(b)
        b.set("HitTorso", bend(bm, "CrashLean"), rig, b.get(name))
        b.set("HitHead", bend(bm, "CrashHead"), rig, b.get(name))
        b.run(rig + ":SetMotion", b.get(name), InSpeed=0.0, InCrouch=b.get("CrashSink"), InAirborne=False, InPose=0)
        b.set("ArmsSlack", True, look, b.get("Look", rig, b.get(name)))
    # the others see us down until we begin to rise (main.js `cr`)
    w = side(g)
    lying = w.pure(S + "Concat_StrStr", A="c,", B=w.pure(S + "Conv_DoubleToString", InDouble=w.op("NormalizeAxis", Angle=w.get("CrashLie"))))
    wire(w, w.op("SelectString", A="", B=lying, bPickA=Maths(w).ge(w.get("CrashUp"), 0.0)))
    # the camera: from the eye to CrashEye, and back to the eye over the rise's last RIDE_CRASH.view.out s
    out_from = C["rise"] - V["out"]
    g.set("ViewIn", m.pick(g.get("CrashCalm"), 1.0, m.smooth(m.div(g.get("CrashReal"), V["ease"]))))
    g.set("ViewBack", m.pick(g.get("CrashCalm"), m.pick(m.gt(g.get("CrashUp"), C["rise"] - 0.05), 1.0, 0.0),
                             m.smooth(m.div(m.sub(g.get("CrashUp"), out_from), V["out"]))))
    aim = g.op("FindLookAtRotation", Start=g.get("CrashEye"), Target=m.plus(g.get("CrashTo"), m.up(V["look"] * 100)))
    eye = g.op("VLerp", A=g.op("VLerp", A=g.get("StartEye"), B=g.get("CrashEye"), Alpha=g.get("ViewIn")),
               B=pp.out(g.node_of("Actor:GetActorEyesViewPoint", target=pawn(g)), "OutLocation"), Alpha=g.get("ViewBack"))
    facing = g.op("RLerp", A=g.op("RLerp", A=g.get("StartAim"), B=aim, Alpha=g.get("ViewIn"), bShortestPath=True), B=m.yaw(g.get("CrashYaw")),
                  Alpha=g.get("ViewBack"), bShortestPath=True)
    v = side(g)
    v.branch(valid(v, v.get("CrashCamera")))
    v.run("SceneComponent:K2_SetWorldLocationAndRotation", v.get("CrashCamera"), NewLocation=eye, NewRotation=facing, bSweep=False, bTeleport=True)
    told = side(g)
    tm = Maths(told)
    told.branch(tm.both(told.get("CrashKnown"), tm.no(told.get("CrashLost")), tm.no(told.get("CrashTold"))))
    told.set("CrashTold", True)
    told.run(me + "Say", Text=NOTICE)
    # the last life: the ordinary blackout, over the picture of the fallen rider until it is black
    last = side(g, 900)
    last.branch(m.both(last.get("CrashLost"), lain()))
    waiting = last.branch(Maths(last).lt(last.get("CrashDeadT"), 0.0))
    last.set("CrashDeadT", 0.0)
    who = player(last)
    last.set("CrashHeld", False, person, who)
    last.run(person + ":Die", who)
    dark = g.fork(waiting, g.y + 1500)
    dm = Maths(dark)
    dark.set("CrashDeadT", dm.add(dark.get("CrashDeadT"), dm.clamp(p["Delta"], 0.0, 0.1)))
    who = player(dark)
    black = dm.add(dm.add(dark.get("FallRed", person, who), dark.get("FallBlack", person, who)), dm.mul(dark.get("FallHold", person, who), 0.5))
    dark.branch(dm.ge(dark.get("CrashDeadT"), black))
    dark.run(me + "EndOwnCrash")
    g.branch(m.ge(g.get("CrashUp"), C["rise"]))
    g.run(me + "EndOwnCrash")


def mirror_defaults(cdo):
    cdo.set_editor_property("ViewFan", [float(a) for a in spec()["view"]["fan"]])
    cdo.set_editor_property("CrashFreeAt", -1.0e6)


# the life ------------------------------------------------------------------------------------------------------------------

LIFE_VARIABLES = {"CrashHeld": pp.BOOL, "CrashDead": pp.BOOL, "CrashSettled": pp.BOOL}


def life(char, shared=None):
    """BP_LundenPlayer.CrashHurt(): one life, from the room (`shared`: BPC_LundenShared's path) or, alone, here."""
    lives = int(spec()["lives"])
    pp.variables(char, LIFE_VARIABLES)
    g, _ = pp.function(char, "CrashHurt")
    g.set("CrashHeld", True)
    g.set("CrashDead", False)
    g.set("CrashSettled", False)
    if shared:
        path = pp.class_path(shared)
        room = pp.component_of(g, shared)
        alone = [g.branch(g.get("Joined", path, room))]
        alone.append(g.branch(g.pure(path + ":SendCrash", room, result="Sent")))
        g.ret()
        merge = g.g.add_branch_node()
        g = g.fork(None, 900)
        pp.feed(merge, "Condition", True)
        g.step(merge)
        for pin in alone:
            pp.link(pin, pp.inp(merge, "execute"))
    g.set("CrashDead", g.op("LessEqual_IntInt", A=g.get("Lives"), B=lives))
    g.set("Lives", g.op("SelectInt", A=g.get("MaxLives"), B=g.op("Subtract_IntInt", A=g.get("Lives"), B=lives), bPickA=g.get("CrashDead")))
    g.set("Deaths", g.op("Add_IntInt", A=g.get("Deaths"), B=g.op("SelectInt", A=1, B=0, bPickA=g.get("CrashDead"))))
    g.set("CrashSettled", True)


# another player --------------------------------------------------------------------------------------------------------------

PEER_VARIABLES = {**POSE, "CrashDown": pp.BOOL}
FAR = 600.0  # cm: a figure whose network place is this far from where it fell has woken up somewhere else


def peer(bp, rig, rig_path, look_path, child_actor):
    """After peer_knock.install and Motion (which reads CrashOn and CrashSink)."""
    C, own = spec(), pp.class_path(PEER) + ":"
    pose(bp, C)
    # ShowCrash(Down, Lie): ghosts.js crashed, from the receiver's ReadRide before ShowRide (a "v" row of kind 3 or not)
    g, p = pp.function(bp, "ShowCrash", [("Down", pp.BOOL), ("Lie", pp.REAL)])
    m = Maths(g)
    g.branch(g.op("NotEqual_BoolBool", A=p["Down"], B=g.get("CrashDown")))
    g.set("CrashDown", p["Down"])
    up = g.fork(g.branch(p["Down"]), 500)
    here = lambda: g.pure("Actor:K2_GetActorLocation")  # noqa: E731
    g.set("CrashTo", g.get("TargetFeet"))
    near = m.lt(g.op("Vector_Distance", V1=here(), V2=g.get("CrashTo")), FAR)
    g.set("CrashFrom", g.op("SelectVector", A=here(), B=g.get("CrashTo"), bPickA=near))
    g.set("CrashYaw", pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("TargetTurn")), "Yaw"))
    g.set("CrashLie", p["Lie"])
    g.set("CrashAge", 0.0)
    g.set("CrashUp", -1.0)
    g.set("CrashOn", True)
    up.set("CrashUp", 0.0)

    # CrashStep(Seconds), every tick after KnockStep: only the drawing falls; the actor is at its network place
    g, p = pp.function(bp, "CrashStep", [("Seconds", pp.REAL)])
    m = Maths(g)
    g.branch(g.get("CrashOn"))
    g.set("CrashAge", m.add(g.get("CrashAge"), p["Seconds"]))
    g.set("CrashUp", m.pick(m.ge(g.get("CrashUp"), 0.0), m.add(g.get("CrashUp"), p["Seconds"]), g.get("CrashUp")))
    gone = m.gt(g.op("Vector_Distance", V1=g.get("TargetFeet"), V2=g.get("CrashTo")), FAR)
    g.set("CrashOn", m.no(m.either(m.ge(g.get("CrashUp"), C["rise"]), gone)))
    ended = g.branch(g.get("CrashOn"))
    g.run(own + "CrashPose")
    at, turned = place(m)
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("Figure"), NewLocation=at, NewRotation=turned, bSweep=False, bTeleport=True)
    g.run("SceneComponent:SetHiddenInGame", g.get("NameTag"), NewHidden=True, bPropagateToChildren=True)
    slack = lambda c, on: c.set("ArmsSlack", on, pp.class_path(look_path), c.get("Look", pp.class_path(rig_path), child_actor(c, rig)))  # noqa: E731
    if rig:
        g.set("HitTorso", bend(m, "CrashLean"), pp.class_path(rig_path), child_actor(g, rig))
        g.set("HitHead", bend(m, "CrashHead"), pp.class_path(rig_path), child_actor(g, rig))
        if look_path:
            slack(g, True)
    g.run(own + "Motion")
    done = g.fork(ended, 1300)
    done.set("CrashSink", 0.0)
    done.run("SceneComponent:K2_SetRelativeRotation", done.get("Figure"), NewRotation=done.op("MakeRotator"), bSweep=False, bTeleport=True)
    done.run("SceneComponent:K2_SetRelativeLocation", done.get("Figure"), NewLocation=done.op("MakeVector"), bSweep=False, bTeleport=True)
    done.run("SceneComponent:SetHiddenInGame", done.get("NameTag"), NewHidden=False, bPropagateToChildren=True)
    if rig and look_path:
        slack(done, False)
    done.run(own + "Motion")


def peer_defaults(cdo):
    cdo.set_editor_property("CrashUp", -1.0)
