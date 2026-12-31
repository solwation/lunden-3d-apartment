"""#3476: our own death on BP_LundenMirror (src/deathscene.js): the figure collapses where it stands, the camera goes one turn
round it, and then the picture goes black (BP_LundenPlayer.UpdateBlackout, player_parts.py).

BP_LundenPlayer.Die starts the blackout's clock as before. DeathStep sees it start, holds it at 0 with `DeathLead` for as long
as the scene lasts and lets go of the picture in the dark, after Revive has moved us. `DeathPlain`: a death in the water
(river_dive.py, river_shark_bite.py) keeps the ordinary red cover. The web looks round the body once for walls; here a sphere is
swept to where the camera wants to be, now and a little ahead on its way.
"""
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
from ride_crash import (A, AVATAR, BODIES, BODY_RADIUS, BODY_UP, CALM, CHARACTER, DEG, GAME, LOOK, MIRROR, PLAYER, S, SYS, Maths, bend, place, side,
                        valid, wire)

CONTRACT = Path(__file__).resolve().parents[1] / "avatar-contract.json"
IDLE, ON, OVER = 0, 1, 2  # DeathState: no death, our scene, black (or a death without a scene) until the picture is back
AHEAD = (0.0, 10.0, 20.0)  # deg: where on the turn the way out is felt for
OUT = 120.0  # cm/s: how fast the camera slides out again after something in the way. *guess*
PROBE = 16.0  # cm: the camera's room. *guess*
VARIABLES = {"DeathOn": pp.BOOL, "DeathState": pp.INT, "DeathCalm": pp.BOOL, "DeathT": pp.REAL, "DeathAge": pp.REAL,
             "DeathFrom": pp.REAL, "DeathDrop": pp.REAL, "DeathTop": pp.REAL, "DeathFloor": pp.REAL, "DeathFree": pp.REAL, "DeathBest": pp.REAL,
             "DeathOut": pp.REAL, "DeathAngle": pp.REAL, "DeathTry": pp.REAL, "DeathLimp": pp.REAL, "DeathEye": pp.VEC, "DeathAim": pp.ROT, "DeathMiddle": pp.VEC,
             "DeathTurns": pp.array(pp.REAL), "DeathProbes": pp.array(pp.REAL), "Deaths": pp.INT}  # (Deaths: test log)
FUNCTIONS = ("DeathWay", "StartDeath", "EndDeath", "DeathPose", "DeathStep")


def spec():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    return data["death"], data["knock"]


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec(), sort_keys=True).encode()


def install(bp):
    """After ride_crash.mirror (whose pose variables, camera and ignore list it uses) and before Update, which calls DeathStep."""
    D, K = spec()
    me, look, rig, person = pp.class_path(MIRROR) + ":", pp.class_path(LOOK), pp.class_path(AVATAR), pp.class_path(PLAYER)
    pp.variables(bp, VARIABLES)
    for name in ("DeathOn", "DeathState", "DeathT", "DeathFree", "Deaths", "DeathTurns", "DeathProbes"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    controller = lambda g: g.pure(GAME + "GetPlayerController", PlayerIndex=0)  # noqa: E731
    pawn = lambda g: g.pure(GAME + "GetPlayerCharacter", PlayerIndex=0)  # noqa: E731
    walk = lambda g: g.get("CharacterMovement", CHARACTER, pawn(g))  # noqa: E731
    lying_at = K["sink"] + K["fall"]
    trace = lambda g: dict(TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=g.get("CrashIgnore"), DrawDebugType="None",  # noqa: E731
                           bIgnoreSelf=True)

    def who(g):
        g.branch(valid(g, pawn(g)))
        return g.cast(pawn(g), ["CastToActor"], u.Actor.static_class(), u.load_class(None, person))

    # DeathWay(): fallHeading: the body's heading CrashLie or the smallest turn from it with free ground for the whole body
    g, _ = pp.function(bp, "DeathWay")
    m = Maths(g)
    body = D["body"][-1] * 100
    g.set("DeathAngle", g.get("CrashLie"))
    g.set("DeathBest", -1.0)
    turn, _, _ = g.loop(g.get("DeathTurns"))
    g.branch(m.lt(g.get("DeathBest"), body))
    g.set("DeathTry", m.add(g.get("DeathAngle"), turn))
    low = m.plus(g.get("CrashTo"), m.up(BODY_UP))
    head = m.plus(low, m.scale(m.forward(g.get("DeathTry")), body))
    seen = g.run(SYS + "SphereTraceSingle", Start=low, End=head, Radius=BODY_RADIUS, **trace(g))
    hit = g.node_of(GAME + "BreakHitResult", Hit=pp.out(seen, "OutHit"))
    ground = g.run(SYS + "LineTraceSingle", Start=head, End=m.minus(head, m.up(BODY_UP * 2)), **trace(g))
    room = m.pick(pp.out(seen, "ReturnValue"), g.op("Vector_Distance", V1=low, V2=pp.out(hit, "Location")), m.pick(pp.out(ground, "ReturnValue"), body, 0.0))
    g.set("DeathOut", room)
    g.branch(m.gt(g.get("DeathOut"), g.get("DeathBest")))
    g.set("DeathBest", g.get("DeathOut"))
    g.set("CrashLie", g.get("DeathTry"))

    # StartDeath(): the picture as it is, the ground under us, the way down
    g, _ = pp.function(bp, "StartDeath")
    m = Maths(g)
    manager = lambda: g.pure(GAME + "GetPlayerCameraManager", PlayerIndex=0)  # noqa: E731
    player = who(g)
    g.set("DeathState", OVER)
    g.branch(m.no(g.get("DeathPlain", person, player)))
    g.set("DeathState", ON)
    g.set("DeathOn", True)
    g.set("ReactCamOn", False)
    g.set("Deaths", g.op("Add_IntInt", A=g.get("Deaths"), B=1))
    g.set("DeathCalm", g.pure(S + "Contains", SearchIn=g.pure(SYS + "GetCommandLine"), Substring=CALM, bUseCase=False, bSearchFromEnd=False))
    g.set("DeathT", 0.0)
    g.set("DeathFree", D["back"] * 100)
    g.set("DeathEye", g.pure("PlayerCameraManager:GetCameraLocation", manager()))
    g.set("DeathAim", g.pure("PlayerCameraManager:GetCameraRotation", manager()))
    aim = lambda: pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.get("DeathAim")), "Yaw")  # noqa: E731
    g.run(A + "Array_Clear", TargetArray=g.get("CrashIgnore"))
    g.run(A + "Array_Append", TargetArray=g.get("CrashIgnore"), SourceArray=g.pure(
        "Actor:GetAttachedActors", pawn(g), result="OutActors", bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    g.run(A + "Array_Add", TargetArray=g.get("CrashIgnore"), NewItem=pawn(g))
    for name in BODIES:
        g.run(A + "Array_Add", TargetArray=g.get("CrashIgnore"), NewItem=g.get(name))
    # in the air (the jetpack, the suit): down to the ground first, at most `drop` s
    g.set("CrashTo", g.pure("Pawn:GetNavAgentLocation", pawn(g)))
    under = g.run(SYS + "LineTraceSingle", Start=m.plus(g.get("CrashTo"), m.up(20.0)), End=m.minus(g.get("CrashTo"), m.up(50000.0)), **trace(g))
    floor = g.node_of(GAME + "BreakHitResult", Hit=pp.out(under, "OutHit"))
    z = lambda v: pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=v), "Z")  # noqa: E731
    g.set("DeathTop", z(g.get("CrashTo")))
    g.set("DeathFloor", g.op("FMin", A=g.get("DeathTop"), B=m.pick(pp.out(under, "ReturnValue"), z(pp.out(floor, "Location")), g.get("DeathTop"))))
    fall = lambda: g.op("Sqrt", A=m.div(m.mul(m.sub(g.get("DeathTop"), g.get("DeathFloor")), 2.0), 980.0))  # noqa: E731
    g.set("DeathDrop", m.pick(m.lt(m.sub(g.get("DeathTop"), g.get("DeathFloor")), 5.0), 0.0, g.op("FMin", A=D["drop"], B=fall())))
    g.set("CrashTo", m.plus(g.get("CrashTo"), m.up(m.sub(g.get("DeathFloor"), g.get("DeathTop")))))
    # the way the shot went (self_hit.py StartOwnFlinch, this very hit), else the way we look; thrown off a bicycle we lie there already
    shot = m.lt(m.sub(g.pure(GAME + "GetTimeSeconds"), g.get("OwnHitAt")), 0.5)
    away = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.op("MakeRotFromX", X=g.get("OwnWay"))), "Yaw")
    fresh = side(g)
    fresh.branch(Maths(fresh).no(fresh.get("DeathLying")))
    fresh.set("CrashYaw", aim())
    fresh.set("CrashLie", m.pick(shot, away, aim()))
    fresh.run(me + "DeathWay")
    g.set("DeathAge", m.pick(g.get("DeathLying"), lying_at, m.mul(g.get("DeathDrop"), -1.0)))
    middle = m.plus(g.get("CrashTo"), m.scale(m.forward(g.get("CrashLie")), D["middle"] * 100))
    g.set("DeathMiddle", middle)
    back = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.op("FindLookAtRotation", Start=g.get("DeathMiddle"), Target=g.get("DeathEye"))), "Yaw")
    g.set("DeathFrom", m.pick(g.get("DeathLying"), back, m.add(aim(), 180.0)))
    g.set("DeathLying", False)
    # the blackout waits, without the red
    lead = m.pick(g.get("DeathCalm"), D["still"], D["wait"] + D["turn"])
    for name, value in (("DeathLead", m.add(g.get("DeathDrop"), lead)), ("DeathDark", True), ("DeathFade", D["fade"]), ("BlackoutT", 0.0), ("BlackoutAlpha", 0.0)):
        g.set(name, value, person, player)
    # the camera, once: as the crash's (ride_crash.py), whichever comes first
    once = side(g)
    once.branch(Maths(once).no(valid(once, once.get("CrashCamera"))))
    made = once.pure("Actor:AddComponentByClass", Class="/Script/Engine.CameraComponent", bManualAttachment=True,
                     RelativeTransform=once.op("MakeTransform", Scale="1,1,1"))
    once.set("CrashCamera", once.cast(made, ["CastToActor"], u.Actor.static_class(), u.CameraComponent.static_class()))
    g.run("CameraComponent:SetFieldOfView", g.get("CrashCamera"), InFieldOfView=g.pure("PlayerCameraManager:GetFOVAngle", manager()))
    g.run("PlayerController:SetViewTargetWithBlend", controller(g), NewViewTarget=g.pure("ActorComponent:GetOwner", g.get("CrashCamera")), BlendTime=0.0)
    g.run("MovementComponent:StopMovementImmediately", walk(g))
    g.run("CharacterMovementComponent:SetMovementMode", walk(g), NewMovementMode="MOVE_None", NewCustomMode=0)
    g.run("Actor:DisableInput", controller(g), PlayerController=controller(g))

    # EndDeath(): in the dark, Revive has moved us: the figures, the view and the walk are ours again
    g, _ = pp.function(bp, "EndDeath")
    g.set("DeathOn", False)
    g.set("DeathState", OVER)
    wire(side(g), "")
    for name in BODIES:
        b = side(g)
        b.branch(valid(b, b.get(name)))
        b.set("ArmsSlack", False, look, b.get("Look", rig, b.get(name)))
    g.run("PlayerController:SetViewTargetWithBlend", controller(g), NewViewTarget=pawn(g), BlendTime=0.0)
    g.run("CharacterMovementComponent:SetMovementMode", walk(g), NewMovementMode="MOVE_Walking", NewCustomMode=0)
    g.run("Actor:EnableInput", controller(g), PlayerController=controller(g))

    # DeathPose(): deadPose: avatarknock.js knockPose, held once down, the knees letting go on the way (the crash's own variables)
    g, _ = pp.function(bp, "DeathPose")
    m = Maths(g)
    age = lambda: m.clamp(g.get("DeathAge"), 0.0, lying_at)  # noqa: E731
    over = lambda: m.clamp(m.div(m.sub(age(), K["sink"]), K["fall"]), 0.0, 1.0)  # noqa: E731
    g.set("DeathLimp", m.mul(m.smooth(m.div(age(), K["sink"])), m.sub(1.0, m.mul(m.smooth(over()), D["limp"]))))
    g.set("CrashSink", g.get("DeathLimp"))
    g.set("CrashLean", m.mul(g.get("DeathLimp"), -K["lean"]))
    g.set("CrashHead", m.mul(g.get("DeathLimp"), -K["head"]))
    g.set("CrashTilt", m.mul(m.mul(m.smooth(over()), K["topple"]), m.add(0.4, m.mul(over(), 0.6))))
    g.set("CrashLift", m.mul(m.sin(g.op("FMin", A=g.get("CrashTilt"), B=math.pi / 2)), K["lift"] * 100))
    g.set("CrashK", 1.0)
    fell = lambda: m.pick(m.gt(g.get("DeathDrop"), 0.0), m.clamp(m.div(g.get("DeathT"), g.op("FMax", A=g.get("DeathDrop"), B=0.01)), 0.0, 1.0), 1.0)  # noqa: E731
    g.set("CrashLift", m.add(g.get("CrashLift"), m.mul(m.sub(g.get("DeathTop"), g.get("DeathFloor")), m.sub(1.0, m.mul(fell(), fell())))))

    # DeathStep(Delta): after CrashStep and SelfHitStep, whose bend it replaces
    g, p = pp.function(bp, "DeathStep", [("Delta", pp.REAL)])
    m = Maths(g)
    player = who(g)
    clock = lambda c: c.get("BlackoutT", person, player)  # noqa: E731
    dark = lambda c: Maths(c).add(Maths(c).add(c.get("FallRed", person, player), c.get("FallBlack", person, player)), c.get("FallHold", person, player))  # noqa: E731
    state = lambda c, n: c.op("EqualEqual_IntInt", A=c.get("DeathState"), B=n)  # noqa: E731
    dying = lambda c: Maths(c).both(Maths(c).ge(clock(c), 0.0), Maths(c).lt(clock(c), dark(c)))  # noqa: E731
    end = side(g)
    end.branch(Maths(end).both(state(end, ON), Maths(end).no(dying(end))))
    end.run(me + "EndDeath")
    done = side(g)
    done.branch(Maths(done).both(state(done, OVER), Maths(done).lt(clock(done), 0.0)))
    done.set("DeathState", IDLE)
    new = side(g)
    new.branch(Maths(new).both(state(new, IDLE), dying(new)))
    new.run(me + "StartDeath")
    g.branch(g.get("DeathOn"))
    dt = lambda: m.clamp(p["Delta"], 0.0, 0.1)  # noqa: E731
    g.set("DeathT", m.add(g.get("DeathT"), dt()))
    g.set("DeathAge", m.add(g.get("DeathAge"), dt()))
    g.run(me + "DeathPose")
    g.set("CrashFrom", g.get("CrashTo"))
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
    # the others see us down until we are gone from the place (main.js `cr`)
    w = side(g)
    lie = w.pure(S + "Concat_StrStr", A="c,", B=w.pure(S + "Conv_DoubleToString", InDouble=w.op("NormalizeAxis", Angle=w.get("CrashLie"))))
    wire(w, lie)
    # the camera: one turn round the body's middle, nearer where something is in the way, there more from above
    g.set("DeathAngle", m.add(g.get("DeathFrom"), m.mul(m.smooth(m.div(m.sub(m.sub(g.get("DeathT"), g.get("DeathDrop")), D["wait"]), D["turn"])),
                                                        m.pick(g.get("DeathCalm"), 0.0, -360.0))))
    drop = lambda c: Maths(c).up(Maths(c).sub(c.get("CrashLift"), Maths(c).mul(c.op("Sin", A=c.op("FMin", A=c.get("CrashTilt"), B=math.pi / 2)), K["lift"] * 100)))  # noqa: E731
    centre = lambda c: Maths(c).plus(Maths(c).plus(c.get("DeathMiddle"), drop(c)), Maths(c).up(D["look"] * 100))  # noqa: E731
    g.set("DeathBest", D["back"] * 100)
    felt = side(g)
    fm = Maths(felt)
    ahead, _, _ = felt.loop(felt.get("DeathProbes"))
    goal = fm.plus(fm.plus(centre(felt), fm.scale(fm.forward(fm.sub(felt.get("DeathAngle"), ahead)), D["back"] * 100)), fm.up((D["up"] - D["look"]) * 100))
    seen = felt.run(SYS + "SphereTraceSingle", Start=centre(felt), End=goal, Radius=PROBE, **trace(felt))
    hit = felt.node_of(GAME + "BreakHitResult", Hit=pp.out(seen, "OutHit"))
    whole = math.hypot(D["back"], D["up"] - D["look"]) * 100
    share = fm.pick(pp.out(seen, "ReturnValue"), fm.div(felt.op("Vector_Distance", V1=centre(felt), V2=pp.out(hit, "Location")), whole), 1.0)
    felt.set("DeathBest", felt.op("FMin", A=felt.get("DeathBest"), B=fm.mul(share, D["back"] * 100)))
    slid = m.add(g.get("DeathFree"), m.mul(dt(), OUT))
    g.set("DeathFree", g.op("FMax", A=D["near"] * 100, B=g.op("FMin", A=g.get("DeathBest"), B=slid)))
    r = lambda: g.get("DeathFree")  # noqa: E731
    high = m.add(m.mul(m.div(r(), D["back"] * 100), (D["up"] - D["look"]) * 100), m.mul(m.sub(D["back"] * 100, r()), D["over"]))
    eye = m.plus(m.plus(centre(g), m.scale(m.forward(g.get("DeathAngle")), r())), m.up(high))
    k = m.pick(g.get("DeathCalm"), 1.0, m.smooth(m.div(g.get("DeathT"), D["ease"])))
    v = side(g)
    v.branch(valid(v, v.get("CrashCamera")))
    v.run("SceneComponent:K2_SetWorldLocationAndRotation", v.get("CrashCamera"), NewLocation=g.op("VLerp", A=g.get("DeathEye"), B=eye, Alpha=k),
          NewRotation=g.op("RLerp", A=g.get("DeathAim"), B=g.op("FindLookAtRotation", Start=eye, Target=centre(g)), Alpha=k, bShortestPath=True),
          bSweep=False, bTeleport=True)


def defaults(cdo):
    D, _ = spec()
    cdo.set_editor_property("DeathTurns", [float(a) * DEG for a in D["turns"]])
    cdo.set_editor_property("DeathProbes", [float(a) for a in AHEAD])
