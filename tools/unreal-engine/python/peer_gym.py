"""#3011: another player training at the outdoor gym (src/ghosts.js gx, src/gymbodypose.js applyGymBodyPose).

The launcher gives the game one "gx" row per shown figure: id, the exercise (1-8, 0 none) and its phase (0-1), and while it
trains the figure's ordinary row already carries the web's root (spot.gymRoot) and the apparatus heading (PlayerRoom.cs:
sit-ups and the bench press lie, the others stand). BP_LundenPeer:

  * SetGym(Kind, Phase), from the receiver's ReadGym: the hands the web's spectator body reaches for (gym-contract.json
    `hands`, collected from applyGymBodyPose itself, between phase 0 and 1) on BPC_LundenLook GymHandL/R and their elbow
    poles, with GymAlpha 1; ABP_LundenLook then takes them in place of the gestures' hand targets. Kind 0 lets go.
  * SetPump(Value), from the receiver's ReadPump (the launcher's "bp" row, the web's `bp`: src/ghosts.js setPump): the
    figure's arm pump 0 … 1 on BPC_LundenLook.Pump, so its upper arms swell as the own figures' do (gym_pump.py).

*Deviations:* the web's spectator body also places the hips and the feet and leans the torso (poseOlof); Unreal keeps the
ordinary standing or lying body at the web's root and moves only the arms, and on the lying sit-ups and bench press (5, 7)
it leaves the lying pose's arms alone (their targets are in the web's upright torso frame).
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "gym-contract.json"
FUNCTIONS = ("SetGym", "SetPump")
VARIABLES = {"GymKind": pp.INT, "GymPhase": pp.REAL, "GymPump": pp.REAL, "GymShown": pp.array(pp.BOOL),
             **{name: pp.array(pp.VEC) for name in ("GymLeft", "GymLeftUp", "GymRight", "GymRightUp", "GymPoleLs", "GymPoleRs")}}
LYING = (5, 7)  # (src/remote-pose.js: these two lie)


def spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["hands"]


def defaults(default):
    hands = spec()
    row = lambda key: [u.Vector(0, 0, 0)] + [u.Vector(*hands[str(k)][key]) for k in range(1, 9)]  # noqa: E731
    for name, key in (("GymLeft", "left"), ("GymLeftUp", "leftUp"), ("GymRight", "right"), ("GymRightUp", "rightUp"),
                      ("GymPoleLs", "poleL"), ("GymPoleRs", "poleR")):
        default.set_editor_property(name, row(key))
    default.set_editor_property("GymShown", [False] + [k not in LYING for k in range(1, 9)])


def build(bp, rig, look, child_actor, rig_path, look_path):
    """SetGym(Kind, Phase) and SetPump(Value) on BP_LundenPeer (`child_actor` is build_network_peers' cast of the drawn
    BP_LundenAvatar)."""
    pp.variables(bp, VARIABLES)
    for name in ("GymKind", "GymPhase", "GymPump"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (test_gym_pose reads them)
    g, p = pp.function(bp, "SetGym", [("Kind", pp.INT), ("Phase", pp.REAL)])
    valid = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=p["Kind"], B=1), B=g.op("LessEqual_IntInt", A=p["Kind"], B=8))
    g.set("GymKind", g.op("SelectInt", A=p["Kind"], B=0, bPickA=valid))
    g.set("GymPhase", g.op("FClamp", Value=p["Phase"], Min=0, Max=1))
    if rig and look:
        avatar = child_actor(g, rig)
        clothing = g.get("Look", pp.class_path(rig_path), avatar)
        lk = pp.class_path(look_path)
        k, a = g.get("GymKind"), g.get("GymPhase")
        g.set("SleepOff", g.op("Greater_IntInt", A=k, B=0), lk, clothing)  # #2348: no lying down or sleep on a bench
        g.set("GymAlpha", g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.item(g.get("GymShown"), k)), lk, clothing)
        for side, low, high, pole in (("L", "GymLeft", "GymLeftUp", "GymPoleLs"), ("R", "GymRight", "GymRightUp", "GymPoleRs")):
            g.set("GymHand" + side, g.op("VLerp", A=g.item(g.get(low), k), B=g.item(g.get(high), k), Alpha=a), lk, clothing)
            g.set("GymPole" + side, g.item(g.get(pole), k), lk, clothing)

    # #3011: the arm pump (src/ghosts.js: `bp` -> avatar.setPump), 0 when the player sends none
    g, p = pp.function(bp, "SetPump", [("Value", pp.REAL)])
    g.set("GymPump", g.op("FClamp", Value=p["Value"], Min=0, Max=1))
    if not (rig and look):
        return
    avatar = child_actor(g, rig)
    g.set("Pump", g.get("GymPump"), pp.class_path(look_path), g.get("Look", pp.class_path(rig_path), avatar))
