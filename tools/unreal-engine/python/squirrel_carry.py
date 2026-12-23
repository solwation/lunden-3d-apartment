"""#2947: the nut a squirrel carries (src/squirrels.js `mouth`, `poseLife`, `nutInPaws`), installed into BP_LundenSquirrel
by squirrels.py.

The web gives every squirrel a small acorn (`nutGeos[0]` at SQUIRRELS.nutSize x the look's scale) that shows while its
brain `hasNut`: in the mouth, (0, 0.112, 0.15 + HAUNCH) m x scale in the group's frame (the haunch), lying along the
body; while it eats (`eat` state) between its front paws (the paws' midpoint, raised SQUIRREL_LIFE.eatNut[0] and
`[1]` forward x scale, at `[2]` x the size, turned by eatPaws' spin).

Unreal:
  ReadCarry (each tick after ReadShare, re-read when ReadShare has read the room's packet): while the squirrel follows a
    web leader (Shared), the launcher's row `sq-carry <animal> mouth|paws` (unreal/Launcher/SharedSquirrels.cs, paws in
    the web's `eat` state) gives Carry 1 (mouth) or 2 (paws); no row, 0.
  CarryNut (each tick after Motion): the mode is Carry while Shared, else 1 while a squirrel this player fed
    (FedNut, set by squirrel_feed.py FeedReward when the room committed the feed) runs up its trunk and clings
    (squirrel_scare.py phases 1-3: the web's startToTree(true) and its `carry` perch with the nut); the nut hides when
    it climbs down. The nut (EnsureNut: a scene component on the figure and the shared nuts' acorn parts,
    build_squirrel_nuts.py's spheres and materials) sits in the mouth by the rig root's turn and move (squirrel_motion.py
    RootRot / RootMove, so it rides the hop, the wobble and the sways as the web's group does), or between the paw
    joints' sockets with eatPaws' spin.
Deviations: the nut is drawn only within squirrel_motion's LIFE_CM (the life layer's 20 m; a 3 cm nut further off is
below a pixel). The local feed shows the nut from the room's confirmation, not from the take, and only until the
squirrel climbs down (the scare's calm time, not SQUIRRELS.carry 14 s). The baked day carries no nut (export-squirrels.js
samples no hasNut).
"""
import math

import unreal as u

import player_parts as pp
from build_squirrel_nuts import (ACORN_BODY_LOC, ACORN_BODY_SCALE, ACORN_CAP_LOC, ACORN_CAP_SCALE, ACORN_STEM_LOC,
                                 ACORN_STEM_SCALE)

S = "KismetStringLibrary:"
K = "KismetSystemLibrary:"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
SHARED = "/Game/Lunden/Network/Shared"
SPHERE = "/Engine/BasicShapes/Sphere.Sphere"
# src/squirrels.js: the mouth at (0, 0.112, 0.15 + HAUNCH) m x scale from the haunch; the figure's unscaled frame is the
# glTF's mirrored (x, z, y), so ahead of the body (RootMove holds HAUNCH) and up, in cm
MOUTH_CM = (0.0, 15.0, 11.2)
EAT_NUT = (1.2, 1.0, 0.7)  # src/config.js SQUIRREL_LIFE.eatNut: up 0.012 m, forward 0.01 m (x scale), 0.7 x the size
EAT_TURN, EAT_TURN_HZ = 0.4, 0.45  # SQUIRREL_LIFE.eat.turn; squirrellife.js eatPaws: turn x sin(2 pi 0.45 t + seed)
LYING = 90.0  # squirrels.js mouth.rotation.x = pi / 2: the acorn's up (Unreal +Z) along the body (+Y): Roll 90
MOUTH, PAWS = 1, 2
SCENE = pp.BP.get_object_reference_type(u.SceneComponent)
MESH = pp.BP.get_object_reference_type(u.StaticMeshComponent)
VARS = {
    "Carry": pp.INT, "CarryAt": pp.REAL, "FedNut": pp.BOOL, "NutMode": pp.INT, "NutShown": pp.BOOL, "NutRoot": SCENE,
    "NutParts": pp.array(MESH), "PawL": pp.NAME, "PawR": pp.NAME, "NutSeed": pp.REAL,
}
FUNCTIONS = ("ReadCarry", "EnsureNut", "CarryNut")


def defaults(row, index):
    return {"PawL": u.Name(f"{row['zone']}-Joint_Paw_L"), "PawR": u.Name(f"{row['zone']}-Joint_Paw_R"),  # (the importer prefixes the zone)
            "NutSeed": float(index * 7919 + 13)}  # squirrels.js: a.seed


def vec(v):
    return f"{v[0]},{v[1]},{v[2]}"


def read_carry(bp):
    """ReadCarry: the launcher's `sq-carry <Index> mouth|paws` row while this squirrel follows a web leader."""
    g, _ = pp.function(bp, "ReadCarry")
    g.branch(g.op("NotEqual_DoubleDouble", A=g.get("ReadAt"), B=g.get("CarryAt")))
    g.set("CarryAt", g.get("ReadAt"))
    g.set("Carry", 0)
    g.branch(g.get("Shared"))
    g.branch(g.pure(K + "IsValid", Object=g.get("Room")))
    packet = g.get("Previous", pp.class_path(ROOM), g.get("Room"))
    key = g.pure(S + "Concat_StrStr", A="\nsq-carry\t",
                 B=g.pure(S + "Concat_StrStr", A=g.pure(S + "Conv_IntToString", InInt=g.get("Index")), B="\t"))

    def has(word):
        at = g.pure(S + "FindSubstring", SearchIn=packet, Substring=g.pure(S + "Concat_StrStr", A=key, B=word), bUseCase=True,
                    bSearchFromEnd=False, StartPosition=0)
        return g.op("GreaterEqual_IntInt", A=at, B=0)
    g.set("Carry", g.op("SelectInt", A=PAWS, B=g.op("SelectInt", A=MOUTH, B=0, bPickA=has("mouth")), bPickA=has("paws")))


def ensure_nut(bp):
    """EnsureNut: once, a scene component on the squirrel's figure with the shared nuts' acorn (body, cap, stem)."""
    g, _ = pp.function(bp, "EnsureNut")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("NutRoot"))))
    g.branch(g.pure(K + "IsValid", Object=g.get("Animal")))
    add = g.node_of("Actor:AddComponentByClass", target=g.get("Animal"), Class="/Script/Engine.SceneComponent",
                    bManualAttachment=False, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    root = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.SceneComponent.static_class())
    g.set("NutRoot", root)
    g.run("SceneComponent:SetMobility", target=g.get("NutRoot"), NewMobility="Movable")
    for name, loc, scale in (("Body", ACORN_BODY_LOC, ACORN_BODY_SCALE), ("Cap", ACORN_CAP_LOC, ACORN_CAP_SCALE),
                             ("Stem", ACORN_STEM_LOC, ACORN_STEM_SCALE)):
        node = g.node_of("Actor:AddComponentByClass", target=g.get("Animal"), Class="/Script/Engine.StaticMeshComponent",
                         bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        part = g.cast(pp.out(node, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("NutParts"), NewItem=part)
        g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
        g.run("SceneComponent:K2_AttachToComponent", target=part, Parent=g.get("NutRoot"), SocketName="None",
              LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
        g.run("SceneComponent:K2_SetRelativeLocation", target=part, NewLocation=vec(loc), bSweep=False, bTeleport=True)
        g.run("SceneComponent:SetRelativeScale3D", target=part, NewScale3D=vec(scale))
        g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=SPHERE)
        g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0,
              Material=f"{SHARED}/M_LundenNutAcorn{name}.M_LundenNutAcorn{name}")
        g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
        g.run("PrimitiveComponent:SetCastShadow", target=part, NewCastShadow=False)  # (squirrels.js: no shadow caster)
    g.run("SceneComponent:SetVisibility", target=g.get("NutRoot"), bNewVisibility=False, bPropagateToChildren=True)
    g.set("NutShown", False)


def carry_nut(bp, me):
    """CarryNut (each tick after Motion): show, place or hide the carried nut."""
    g, _ = pp.function(bp, "CarryNut")
    phase = g.get("Phase")
    flying = g.op("BooleanAND", A=g.get("Off"), B=g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=phase, B=1),
                                                         B=g.op("LessEqual_IntInt", A=g.get("Phase"), B=3)))
    g.set("FedNut", g.op("BooleanAND", A=g.get("FedNut"), B=flying))
    mode = g.op("SelectInt", A=g.get("Carry"), B=g.op("SelectInt", A=MOUTH, B=0, bPickA=g.get("FedNut")), bPickA=g.get("Shared"))
    g.set("NutMode", g.op("SelectInt", A=mode, B=0, bPickA=g.get("Life")))
    hide = g.branch(g.op("Greater_IntInt", A=g.get("NutMode"), B=0))
    g.run(me + "EnsureNut")
    g.branch(g.pure(K + "IsValid", Object=g.get("NutRoot")))
    shown = g.branch(g.op("Not_PreBool", A=g.get("NutShown")))
    g.run("SceneComponent:SetVisibility", target=g.get("NutRoot"), bNewVisibility=True, bPropagateToChildren=True)
    g.set("NutShown", True)
    s = g.fork(shown, g.y + 300)
    join = s.named("Utilities|FlowControl|Sequence")
    s.step(join, exec_out="then_0")
    pp.link(g.exec, pp.inp(join, "execute"))
    # mouth: the body's frame (RootRot about the haunch, RootMove ahead and lifted), the acorn lying along the body
    paws = s.branch(s.op("EqualEqual_IntInt", A=s.get("NutMode"), B=MOUTH))
    at = s.op("Add_VectorVector", A=s.op("GreaterGreater_VectorRotator", A=vec(MOUTH_CM), B=s.get("RootRot")), B=s.get("RootMove"))
    turn = s.op("ComposeRotators", A=s.op("MakeRotator", Roll=LYING, Pitch=0.0, Yaw=0.0), B=s.get("RootRot"))
    s.run("SceneComponent:K2_SetRelativeLocationAndRotation", target=s.get("NutRoot"), NewLocation=at, NewRotation=turn,
          bSweep=False, bTeleport=True)
    s.run("SceneComponent:SetRelativeScale3D", target=s.get("NutRoot"), NewScale3D="1,1,1")
    # paws: the paw joints' midpoint in the figure's frame, raised and ahead, smaller, turned by the nibble's spin
    p = s.fork(paws, s.y + 300)
    figure = p.get("Figure")
    # (VLerp half way: a literal factor on Multiply_VectorFloat's promotable pin multiplied by zero)
    mid = p.op("VLerp", A=p.pure("SceneComponent:GetSocketLocation", target=figure, InSocketName=p.get("PawL")),
               B=p.pure("SceneComponent:GetSocketLocation", target=figure, InSocketName=p.get("PawR")), Alpha=0.5)
    local = p.op("InverseTransformLocation", T=p.pure("SceneComponent:K2_GetComponentToWorld", target=figure), Location=mid)
    spin = p.op("Multiply_DoubleDouble", A=EAT_TURN * 180 / math.pi, B=p.op("Sin", A=p.op("Add_DoubleDouble", A=p.get("NutSeed"), B=p.op(
        "Multiply_DoubleDouble", A=2 * math.pi * EAT_TURN_HZ, B=p.pure(K + "GetGameTimeInSeconds")))))
    turn = p.op("ComposeRotators", A=p.op("MakeRotator", Roll=0.0, Pitch=spin, Yaw=0.0), B=p.op("MakeRotator", Roll=LYING, Pitch=0.0, Yaw=0.0))
    p.run("SceneComponent:K2_SetRelativeLocationAndRotation", target=p.get("NutRoot"),
          NewLocation=p.op("Add_VectorVector", A=local, B=vec((0.0, EAT_NUT[1], EAT_NUT[0]))), NewRotation=turn, bSweep=False, bTeleport=True)
    p.run("SceneComponent:SetRelativeScale3D", target=p.get("NutRoot"), NewScale3D=vec((EAT_NUT[2],) * 3))
    # none: hidden
    h = g.fork(hide, g.y + 900)
    h.branch(h.get("NutShown"))
    h.branch(h.pure(K + "IsValid", Object=h.get("NutRoot")))
    h.run("SceneComponent:SetVisibility", target=h.get("NutRoot"), bNewVisibility=False, bPropagateToChildren=True)
    h.set("NutShown", False)


def install(bp, me):
    """After squirrel_motion.install (RootRot, RootMove, Life) and squirrel_share.install (ReadAt, Room, Shared)."""
    read_carry(bp)
    ensure_nut(bp)
    carry_nut(bp, me)
