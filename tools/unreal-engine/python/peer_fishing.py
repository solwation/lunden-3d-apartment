"""#2698: another player's rod, float and line (src/fishing.js updateRemote, src/ghostprops.js the rod proxy).

The web shares `hi: 'rod'` while a player holds the rod and `fb` [x, y, z, bite] while their float is on the water. The launcher
gives the game one "fl" row per figure (float 0 / 1, x y z in Unreal cm, bite 0 / 1, rod 0 / 1; unreal/Launcher/PlayerRoom.cs
PeerFloat). BP_LundenPeer:

  * ShowFishing(Shown, At, Bite, Rod), from the receiver's ReadFloat.
  * FishingStep(Seconds), every tick after RideStep: the rod in the figure's right hand, raised as the web's proxy (ROD_UP);
    within the web's remoteDist of the camera the float on the water at their spot, bobbing (bob cm at bob Hz) and pulled
    under on a bite (dip × (0.6 + 0.4 sin 22 t)), and the line from the rod's tip to it (without a rod from 1.6 m above the
    feet, as the web).
The meshes are the river fishing level's own rod, float and line (its hidden props, tags river-fishing:rod / float / line,
build_river_fishing.py), copied once by LoadRideMesh, so this tracked Blueprint holds no reference to generated assets. The
rod is the local rod model (its tip at the exported rodTipCm), not the web's simpler 1.8 m proxy.
"""

import json
import math
from pathlib import Path

import unreal as u

import player_parts as pp

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
MEASUREMENTS = PROJECT / "Import/measurements.json"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
COMPONENTS = {"FishRod": "river-fishing:rod", "FishFloat": "river-fishing:float", "FishLine": "river-fishing:line"}
VARIABLES = {"FishShown": pp.BOOL, "FishAt": pp.VEC, "FishBite": pp.BOOL, "FishRodHeld": pp.BOOL, "FishClock": pp.REAL,
             "FishBobCm": pp.REAL, "FishBobHz": pp.REAL, "FishDipCm": pp.REAL, "FishRodTipCm": pp.REAL}
FUNCTIONS = ("ShowFishing", "FishingStep")
REMOTE_DIST_CM = 6000.0  # src/config.js FISHING.remoteDist (60 m): other players' floats are drawn within it
ROD_UP_DEG = math.degrees(0.65)  # src/ghostprops.js ROD_UP: the rod proxy's elevation above level
HAND_CM = (30.0, 22.0, 100.0)  # the right hand in the figure's frame (forward, right, up), *guess* (the web: the avatar's carry pose)
LINE_START_CM = 160.0  # src/fishing.js updateRemote: without a rod in the hand the line starts 1.6 m above the feet


def spec():
    """measurements interaction.riverFishing's float and rod tip, or the web's values when no export is at hand."""
    try:
        data = json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["interaction"]["riverFishing"]
        bite = data["bite"]
        return {"bobCm": float(bite["bobCm"]), "bobHz": float(bite["bobHz"]), "dipCm": float(bite["dipCm"]),
                "rodTipCm": float(data["rodTipCm"])}
    except (OSError, KeyError, ValueError):
        return {"bobCm": 0.8, "bobHz": 1.7, "dipCm": 6.0, "rodTipCm": 180.0}


def components(component):
    """Rod, float and line under the figure's root: hidden, no collision, no shadow from the thin line."""
    for name in COMPONENTS:
        mesh = component(name, u.StaticMeshComponent)
        mesh.set_editor_property("visible", False)
        mesh.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mesh.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        mesh.set_editor_property("cast_shadow", name != "FishLine")


def defaults(cdo):
    data = spec()
    for key, prop in (("bobCm", "FishBobCm"), ("bobHz", "FishBobHz"), ("dipCm", "FishDipCm"), ("rodTipCm", "FishRodTipCm")):
        cdo.set_editor_property(prop, data[key])


def install(bp):
    """After peer_ride.install (LoadRideMesh)."""
    pp.variables(bp, VARIABLES)
    own = pp.class_path(PEER) + ":"
    g, p = pp.function(bp, "ShowFishing", [("Shown", pp.BOOL), ("At", pp.VEC), ("Bite", pp.BOOL), ("Rod", pp.BOOL)])
    g.set("FishShown", p["Shown"])
    g.set("FishAt", p["At"])
    g.set("FishBite", p["Bite"])
    g.set("FishRodHeld", p["Rod"])
    g.branch(g.op("BooleanOR", A=p["Shown"], B=p["Rod"]))
    for name, tag in COMPONENTS.items():
        g.run(own + "LoadRideMesh", Mesh=g.get(name), Tag=tag)

    g, p = pp.function(bp, "FishingStep", [("Seconds", pp.REAL)])
    g.set("FishClock", g.op("Add_DoubleDouble", A=g.get("FishClock"), B=p["Seconds"]))
    t = g.get("FishClock")
    figure = g.get("Figure")
    turn = g.pure("SceneComponent:K2_GetComponentRotation", figure)
    yaw = g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=turn)
    raised = g.op("MakeRotator", Pitch=ROD_UP_DEG, Yaw=yaw)
    hand = g.op("TransformLocation", T=g.pure("SceneComponent:K2_GetComponentToWorld", figure), Location=g.op("MakeVector", X=HAND_CM[0], Y=HAND_CM[1], Z=HAND_CM[2]))
    rod = g.get("FishRod")
    g.run("SceneComponent:SetVisibility", rod, bNewVisibility=g.get("FishRodHeld"), bPropagateToChildren=False)
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", rod, NewLocation=hand, NewRotation=raised, bSweep=False, bTeleport=True)
    tip = g.op("Add_VectorVector", A=hand, B=g.op("Multiply_VectorFloat", A=g.op("GetForwardVector", InRot=raised), B=g.get("FishRodTipCm")))
    feet = g.pure("Actor:K2_GetActorLocation")
    start = g.op("SelectVector", A=tip, B=g.op("Add_VectorVector", A=feet, B=g.op("MakeVector", X=0, Y=0, Z=LINE_START_CM)),
                 bPickA=g.get("FishRodHeld"))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    near = g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance2D", V1=g.pure("PlayerCameraManager:GetCameraLocation", camera),
                                                  V2=g.get("FishAt")), B=REMOTE_DIST_CM)
    shown = g.op("BooleanAND", A=g.get("FishShown"), B=g.op("BooleanAND", A=near, B=g.pure("KismetSystemLibrary:IsValid", Object=camera)))
    for name in ("FishFloat", "FishLine"):
        g.run("SceneComponent:SetVisibility", g.get(name), bNewVisibility=shown, bPropagateToChildren=False)
    g.branch(shown)
    bob = g.op("Multiply_DoubleDouble", A=g.get("FishBobCm"),
               B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=2 * math.pi, B=g.get("FishBobHz")), B=t)))
    pull = g.op("Multiply_DoubleDouble", A=g.get("FishDipCm"),
                B=g.op("Add_DoubleDouble", A=0.6, B=g.op("Multiply_DoubleDouble", A=0.4, B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=22, B=t)))))
    dip = g.op("SelectFloat", A=pull, B=0, bPickA=g.get("FishBite"))
    end = g.op("Add_VectorVector", A=g.get("FishAt"), B=g.op("MakeVector", X=0, Y=0, Z=g.op("Subtract_DoubleDouble", A=bob, B=dip)))
    g.run("SceneComponent:K2_SetWorldLocation", g.get("FishFloat"), NewLocation=end, bSweep=False, bTeleport=True)
    # the line: a thin cylinder from the start to the float (river_fishing_play.py DrawLine)
    delta = g.op("Subtract_VectorVector", A=end, B=start)
    length = g.op("VSize", A=delta)
    transform = g.op("MakeTransform", Location=g.op("VLerp", A=start, B=end, Alpha=.5), Rotation=g.op("MakeRotFromZ", Z=delta),
                     Scale=g.op("MakeVector", X=.005, Y=.005, Z=g.op("Divide_DoubleDouble", A=length, B=100)))
    g.run("SceneComponent:K2_SetWorldTransform", g.get("FishLine"), NewTransform=transform, bSweep=False, bTeleport=True)
