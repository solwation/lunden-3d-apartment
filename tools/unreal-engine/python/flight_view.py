"""#3475: the jetpack's flight in the third person (src/flightcamera.js), on BP_LundenMirror, which owns our figure.

The web moves its camera only for the drawing. Here the player gets a second camera on a spring arm: the engine keeps it out
of walls and roofs and moves it after the walk, so the figure does not shake in the picture. FlightStep eases the arm out
and in and says which of the player's two cameras is on (the player stays the view target). `FlightShown`: far enough out to
see the whole figure, which seen_from_outside (build_avatar_looks.py) shows; jetpack_peers.py puts the pack on it.
What is aimed with the camera is aimed along the picture's cross, which the web's turn of the camera keeps on the same spot.
"""
import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp
from ride_crash import AVATAR, CALM, GAME, NETWORK, S, SYS, Maths, side, valid

CONTRACT = Path(__file__).resolve().parents[1] / "jetpack-contract.json"
ENGINE = "/Script/Engine."
CAMERA, ARM = ENGINE + "CameraComponent", ENGINE + "SpringArmComponent"
HAND = pp.HAND
AGAIN = 20.0  # cm: this much more room than `near` before the ordinary view goes back to the figure. *guess*
VARIABLES = {"FlightOn": pp.BOOL, "FlightShown": pp.BOOL, "FlightLive": pp.BOOL, "FlightCalm": pp.BOOL, "FlightK": pp.REAL, "FlightFar": pp.REAL,
             "Flights": pp.INT}  # (test log)
FUNCTIONS = ("FlightMake", "FlightFigure", "FlightStep")


def spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["view"]


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec(), sort_keys=True).encode()


def turn(V):
    """The camera's turn on the arm (yaw to the left, pitch down, deg): back on the point V.aim ahead of the eye."""
    ahead = V["aim"] + V["back"]
    return -math.degrees(math.atan2(V["side"], ahead)), -math.degrees(math.atan2(V["up"], math.hypot(ahead, V["side"])))


def install(bp, me):
    """After ride_crash.mirror and before Update, which calls FlightStep."""
    V = spec()
    ref = pp.BP.get_object_reference_type
    pp.variables(bp, {**VARIABLES, "FlightArm": ref(u.SpringArmComponent.static_class()), "FlightCam": ref(u.CameraComponent.static_class()),
                      "FlightEye": ref(u.CameraComponent.static_class()), "FlightHeld": ref(u.Actor.static_class())})
    for name in ("FlightOn", "FlightShown", "Flights", "FlightFar"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    pawn = lambda g: g.pure(GAME + "GetPlayerCharacter", PlayerIndex=0)  # noqa: E731

    # FlightMake(): once, at the first flight: the arm on the player's capsule and the camera at its end
    g, _ = pp.function(bp, "FlightMake")
    g.branch(Maths(g).both(Maths(g).no(valid(g, g.get("FlightCam"))), valid(g, pawn(g))))
    eye = g.pure("Actor:GetComponentByClass", target=pawn(g), ComponentClass=CAMERA)
    g.branch(valid(g, eye))
    g.set("FlightEye", g.cast(eye, ["CastToActor"], u.Actor.static_class(), u.CameraComponent.static_class()))
    g.set("FlightCalm", g.pure(S + "Contains", SearchIn=g.pure(SYS + "GetCommandLine"), Substring=CALM, bUseCase=False, bSearchFromEnd=False))
    for name, path, cls in (("FlightArm", ARM, u.SpringArmComponent), ("FlightCam", CAMERA, u.CameraComponent)):
        made = g.run("Actor:AddComponentByClass", pawn(g), Class=path, bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        g.set(name, g.cast(pp.out(made, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), cls.static_class()))
    g.run("ActorComponent:SetActive", g.get("FlightCam"), bNewActive=False, bReset=False)
    snap = {"LocationRule": "SnapToTarget", "RotationRule": "SnapToTarget", "ScaleRule": "KeepRelative", "bWeldSimulatedBodies": False}
    g.run("SceneComponent:K2_AttachToComponent", g.get("FlightArm"), Parent=g.pure("Actor:K2_GetRootComponent", pawn(g)), SocketName="None", **snap)
    g.run("SceneComponent:K2_AttachToComponent", g.get("FlightCam"), Parent=g.get("FlightArm"), SocketName="SpringEndpoint", **snap)
    for name, value in (("bUsePawnControlRotation", True), ("bDoCollisionTest", True), ("ProbeSize", V["clear"]), ("TargetArmLength", 0.0)):
        g.set(name, value, ARM, g.get("FlightArm"))

    # FlightFigure(Jet): our own body flies as the others see it (peer_air.py), and what the hand holds in front of the eye goes
    g, p = pp.function(bp, "FlightFigure", [("Jet", pp.INT)])
    held = side(g)
    held.branch(valid(held, pawn(held)))
    hand = held.pure("Actor:GetComponentByClass", target=pawn(held), ComponentClass=pp.class_path(HAND))
    held.branch(valid(held, hand))
    hand = pp.cast_component(held, hand, HAND)
    back = side(held)  # (the thing hidden last time, first: it may have left the hand)
    back.branch(valid(back, back.get("FlightHeld")))
    back.run("Actor:SetActorHiddenInGame", back.get("FlightHeld"), bNewHidden=False)
    back.set("FlightHeld", None)
    held.branch(Maths(held).both(held.get("FlightShown"), held.op("GreaterEqual_IntInt", A=held.get("Held", pp.class_path(HAND), hand), B=0)))
    held.set("FlightHeld", held.get("HeldActor", pp.class_path(HAND), hand))
    held.branch(valid(held, held.get("FlightHeld")))
    held.run("Actor:SetActorHiddenInGame", held.get("FlightHeld"), bNewHidden=True)
    rig = pp.class_path(AVATAR)
    g.branch(valid(g, g.get("FirstPersonRest")))
    for name, value in (("AirMode", 1), ("Jetpack", p["Jet"])):
        g.set(name, g.op("SelectInt", A=value, B=0, bPickA=g.get("FlightShown")), rig, g.get("FirstPersonRest"))
    g.branch(g.get("FlightShown"))
    g.run(rig + ":SetMotion", g.get("FirstPersonRest"), InSpeed=0.0, InCrouch=0.0, InAirborne=False, InPose=0)

    # FlightStep(Delta): FlightCamera.update and apply
    g, p = pp.function(bp, "FlightStep", [("Delta", pp.REAL)])
    m = Maths(g)
    g.branch(valid(g, pawn(g)))
    network = g.pure("Actor:GetComponentByClass", target=pawn(g), ComponentClass=pp.class_path(NETWORK))
    g.branch(valid(g, network))
    jet = lambda: g.get("JetCode", pp.class_path(NETWORK), pp.cast_component(g, network, NETWORK))  # noqa: E731
    move = lambda: g.pure("Pawn:GetMovementComponent", pawn(g))  # noqa: E731
    aloft = m.either(g.pure("NavMovementComponent:IsFlying", move()), g.pure("NavMovementComponent:IsFalling", move()))
    feet = lambda: g.pure("Pawn:GetNavAgentLocation", pawn(g))  # noqa: E731
    below = g.run(SYS + "LineTraceSingle", Start=m.plus(feet(), m.up(10.0)), End=m.minus(feet(), m.up(V["from"])), TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, ActorsToIgnore=g.pure("Actor:GetAttachedActors", pawn(g), result="OutActors", bResetArray=True,
                                                            bRecursivelyIncludeAttachedActors=True), DrawDebugType="None", bIgnoreSelf=True)
    g.set("FlightOn", m.both(g.op("Greater_IntInt", A=jet(), B=0), aloft, m.no(g.get("ReactCamOn")), m.no(g.get("CrashOn")), m.no(g.get("DeathOn")),
                             m.either(g.get("FlightOn"), m.no(pp.out(below, "ReturnValue")))))
    make = side(g)
    make.branch(make.get("FlightOn"))
    make.run(me + "FlightMake")
    g.branch(m.both(valid(g, g.get("FlightArm")), valid(g, g.get("FlightCam")), valid(g, g.get("FlightEye"))))
    g.branch(m.either(g.get("FlightOn"), m.either(g.get("FlightLive"), m.gt(g.get("FlightK"), 0.0))))  # (nearly always: nothing to do)
    step = m.div(p["Delta"], V["ease"])
    eased = m.clamp(m.add(g.get("FlightK"), m.pick(g.get("FlightOn"), step, m.mul(step, -1.0))), 0.0, 1.0)
    g.set("FlightK", m.pick(g.get("FlightCalm"), m.pick(g.get("FlightOn"), 1.0, 0.0), eased))
    out = lambda: m.smooth(g.get("FlightK"))  # noqa: E731
    g.set("TargetArmLength", m.mul(out(), V["back"]), ARM, g.get("FlightArm"))
    g.set("SocketOffset", g.op("MakeVector", X=0.0, Y=m.mul(out(), V["side"]), Z=m.mul(out(), V["up"])), ARM, g.get("FlightArm"))
    yaw, pitch = turn(V)
    g.run("SceneComponent:K2_SetRelativeRotation", g.get("FlightCam"), NewRotation=m.yaw(m.mul(out(), yaw), m.mul(out(), pitch)), bSweep=False, bTeleport=True)
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("FlightArm"), NewLocation=m.up(g.get("BaseEyeHeight", ENGINE + "Pawn", pawn(g))),
          bSweep=False, bTeleport=True)
    # how far out the engine let the camera go: too tight for a picture of oneself is the ordinary view
    g.set("FlightFar", g.op("Vector_Distance", V1=g.pure("SceneComponent:K2_GetComponentLocation", g.get("FlightCam")),
                            V2=g.pure("SceneComponent:K2_GetComponentLocation", g.get("FlightArm"))))
    g.set("FlightShown", m.both(m.gt(g.get("FlightK"), 0.0), m.ge(g.get("FlightFar"), m.pick(g.get("FlightShown"), V["near"], V["near"] + AGAIN))))
    tight = g.pure("SpringArmComponent:IsCollisionFixApplied", g.get("FlightArm"))
    live = m.both(m.gt(g.get("FlightK"), 0.0), m.either(g.get("FlightShown"), m.no(tight)))
    change = side(g)
    change.branch(change.op("NotEqual_BoolBool", A=live, B=change.get("FlightLive")))
    change.set("FlightLive", live)
    change.set("Flights", change.op("Add_IntInt", A=change.get("Flights"), B=change.op("SelectInt", A=1, B=0, bPickA=change.get("FlightLive"))))
    change.run("CameraComponent:SetFieldOfView", change.get("FlightCam"), InFieldOfView=change.get("FieldOfView", CAMERA, change.get("FlightEye")))
    change.run("ActorComponent:SetActive", change.get("FlightCam"), bNewActive=change.get("FlightLive"), bReset=False)
    change.run("ActorComponent:SetActive", change.get("FlightEye"), bNewActive=Maths(change).no(change.get("FlightLive")), bReset=False)
    g.run(me + "FlightFigure", Jet=jet())
