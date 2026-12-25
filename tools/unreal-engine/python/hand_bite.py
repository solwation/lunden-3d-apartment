"""#2341: our own bite on BPC_LundenHand: the food goes to the mouth and back, the arm with it.

The web moves the held model (camera frame, m: x right, y up, z back) by sin(pi k):
  src/cooking.js `eat`            (-0.12, +0.13, +0.20) over LIFE.eat.seconds 0.5: sausage, bun, frozen meals, sandwich
  src/fries.js, src/fishfingers.js (-0.12, +0.10, +0.18), bite falls 2.5/s = 0.4 s
In Unreal's camera frame (cm: X forward, Y right, Z up). The egg, the fruit and the chicken pieces animate in their own
Blueprints. The count is taken at the click (the web's comes off half-way), so a last bite has nothing left to move.

StartBite(Thing, Reach, Seconds) moves anything attached to the camera (the hand's held item or the sandwich, which its
own Blueprint holds); TickBite runs before PoseHand, which adds BiteOffset to the arm while the held item bites.
"""
import math

import unreal as u

import player_parts as pp

ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
MEAL = ((-20.0, -12.0, 13.0), 0.5)
STICK = ((-18.0, -12.0, 10.0), 0.4)
VARIABLES = {"BiteThing": ACTOR, "BiteParent": ACTOR, "BiteBase": pp.VEC, "BiteReach": pp.VEC, "BiteOffset": pp.VEC,
             "BiteStart": pp.REAL, "BiteSeconds": pp.REAL, "BiteCount": pp.INT}
FUNCTIONS = ("StartBite", "TickBite")


def _valid(g, pin):
    return g.pure("KismetSystemLibrary:IsValid", Object=pin)


def build(bp, me):
    g, p = pp.function(bp, "StartBite", [("Thing", ACTOR), ("Reach", pp.VEC), ("Seconds", pp.REAL)])
    g.branch(_valid(g, p["Thing"]))
    # a bite still under way goes back first, so its base is not taken for the next one's
    running = g.branch(_valid(g, g.get("BiteThing")))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("BiteThing"), NewRelativeLocation=g.get("BiteBase"),
          bSweep=False, bTeleport=True)
    _join(g, g.exec, running)
    g.set("BiteThing", p["Thing"])
    g.set("BiteParent", g.pure("Actor:GetAttachParentActor", target=p["Thing"]))
    root = g.pure("Actor:K2_GetRootComponent", target=p["Thing"])
    g.set("BiteBase", g.get("RelativeLocation", "/Script/Engine.SceneComponent", root))
    g.set("BiteReach", p["Reach"])
    g.set("BiteSeconds", p["Seconds"])
    g.set("BiteStart", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("BiteCount", g.op("Add_IntInt", A=g.get("BiteCount"), B=1))

    g, _ = pp.function(bp, "TickBite")
    g.set("BiteOffset", g.op("MakeVector", X=0, Y=0, Z=0))
    g.branch(_valid(g, g.get("BiteThing")))
    # put down (or eaten up) on the way: leave it where it went
    gone = g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("BiteThing")),
                         B=g.get("BiteParent")))
    k = g.op("FClamp", Value=g.op("Divide_DoubleDouble",
                                  A=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("BiteStart")),
                                  B=g.op("FMax", A=g.get("BiteSeconds"), B=0.01)), Min=0, Max=1)
    offset = g.op("Multiply_VectorFloat", A=g.get("BiteReach"),
                  B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=k, B=math.pi)))
    g.run("Actor:K2_SetActorRelativeLocation", target=g.get("BiteThing"),
          NewRelativeLocation=g.op("Add_VectorVector", A=g.get("BiteBase"), B=offset), bSweep=False, bTeleport=True)
    other = g.branch(g.op("EqualEqual_ObjectObject", A=g.get("BiteThing"), B=g.get("HeldActor")))
    g.set("BiteOffset", offset)
    _join(g, g.exec, other)
    g.branch(g.op("GreaterEqual_DoubleDouble", A=k, B=1.0))
    g.set("BiteThing", None)
    g.fork(gone, g.y + 300).set("BiteThing", None)


def _join(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def after(h, me, bit, thing, kind):
    """In chain `h`: when the food's own function says it bit (`bit`), move `thing` to the mouth; the chain goes on."""
    reach, seconds = kind
    skip = h.branch(bit)
    h.run(me + ":StartBite", Thing=thing, Reach=h.op("MakeVector", X=reach[0], Y=reach[1], Z=reach[2]), Seconds=seconds)
    _join(h, h.exec, skip)
    return h
