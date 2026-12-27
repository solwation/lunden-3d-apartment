"""#3011: another player training at the outdoor gym (src/ghosts.js gx, src/gymbodypose.js applyGymBodyPose).

The launcher gives the game one "gx" row per shown figure: id, the exercise (1-8, 0 none) and its phase (0-1), and while it
trains the figure's ordinary row already carries the web's root (spot.gymRoot) and the apparatus heading (PlayerRoom.cs:
sit-ups and the bench press lie, the others stand). BP_LundenPeer:

  * SetGym(Kind, Phase), from the receiver's ReadGym: the hands the web's spectator body reaches for (gym-contract.json
    `hands`, collected from applyGymBodyPose itself, between phase 0 and 1) on BPC_LundenLook GymHandL/R and their elbow
    poles, with GymAlpha 1; ABP_LundenLook then takes them in place of the gestures' hand targets. Kind 0 lets go.
  * SetPump(Value), from the receiver's ReadPump (the launcher's "bp" row, the web's `bp`: src/ghosts.js setPump): the
    figure's arm pump 0 … 1 on BPC_LundenLook.Pump, so its upper arms swell as the own figures' do (gym_pump.py).

#3040: a figure standing on an e-scooter (BP_LundenPeer.RideKind 2, peer_ride.py) and not training holds the grips the same
way: SetGym (every packet, after ReadRide) takes row 9 of the hand arrays, the web's poseScooter hands (scooter-contract.json
`peerHands`); the upright figure's arms stop some 20 cm over them. #3045: a cyclist (RideKind 1) holds the handlebar the
same way through row 10 (bicycle-contract.json `peer.hands`, ghosts.js poseBike's bikeGrip on the unturned bar).

*Deviations:* the web's spectator body also places the hips and the feet and leans the torso (poseOlof); Unreal keeps the
ordinary standing or lying body at the web's root and moves only the arms, and on the lying sit-ups and bench press (5, 7)
it leaves the lying pose's arms alone (their targets are in the web's upright torso frame).
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp

CONTRACT = Path(__file__).resolve().parents[1] / "gym-contract.json"
SCOOTER = Path(__file__).resolve().parents[1] / "scooter-contract.json"
BICYCLE = Path(__file__).resolve().parents[1] / "bicycle-contract.json"
SCOOTER_ROW = 9  # #3040: the hand arrays' row for the hands on an e-scooter's grips
BIKE_ROW = 10  # #3045: the hand arrays' row for the hands on a bicycle's grips
FUNCTIONS = ("SetGym", "SetPump")
VARIABLES = {"GymKind": pp.INT, "GymPhase": pp.REAL, "GymPump": pp.REAL, "GymShown": pp.array(pp.BOOL),
             **{name: pp.array(pp.VEC) for name in ("GymLeft", "GymLeftUp", "GymRight", "GymRightUp", "GymPoleLs", "GymPoleRs")}}
LYING = (5, 7)  # (src/remote-pose.js: these two lie)


def spec():
    """The gym contract's hands by kind ("1"-"8") and, as row 9, the e-scooter rider's and, as row 10, the cyclist's
    (low and high alike: no phase)."""
    hands = json.loads(CONTRACT.read_text(encoding="utf-8"))["hands"]
    for row, grip in ((SCOOTER_ROW, json.loads(SCOOTER.read_text(encoding="utf-8"))["peerHands"]),
                      (BIKE_ROW, json.loads(BICYCLE.read_text(encoding="utf-8"))["peer"]["hands"])):
        hands[str(row)] = {"left": grip["left"], "leftUp": grip["left"], "right": grip["right"], "rightUp": grip["right"],
                           "poleL": grip["poleL"], "poleR": grip["poleR"]}
    return hands


def defaults(default):
    hands = spec()
    row = lambda key: [u.Vector(0, 0, 0)] + [u.Vector(*hands[str(k)][key]) for k in range(1, BIKE_ROW + 1)]  # noqa: E731
    for name, key in (("GymLeft", "left"), ("GymLeftUp", "leftUp"), ("GymRight", "right"), ("GymRightUp", "rightUp"),
                      ("GymPoleLs", "poleL"), ("GymPoleRs", "poleR")):
        default.set_editor_property(name, row(key))
    default.set_editor_property("GymShown", [False] + [k not in LYING for k in range(1, BIKE_ROW + 1)])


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
        # #3040: not training and on an e-scooter: the hands on its grips (row 9); #3045: on a bicycle, on its grips (row 10)
        idle = g.op("EqualEqual_IntInt", A=k, B=0)
        scooter = g.op("BooleanAND", A=idle, B=g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=2))
        bike = g.op("BooleanAND", A=idle, B=g.op("EqualEqual_IntInt", A=g.get("RideKind"), B=1))
        row = g.op("SelectInt", A=BIKE_ROW, B=g.op("SelectInt", A=SCOOTER_ROW, B=k, bPickA=scooter), bPickA=bike)
        g.set("SleepOff", g.op("Greater_IntInt", A=k, B=0), lk, clothing)  # #2348: no lying down or sleep on a bench
        g.set("GymAlpha", g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.item(g.get("GymShown"), row)), lk, clothing)
        for side, low, high, pole in (("L", "GymLeft", "GymLeftUp", "GymPoleLs"), ("R", "GymRight", "GymRightUp", "GymPoleRs")):
            g.set("GymHand" + side, g.op("VLerp", A=g.item(g.get(low), row), B=g.item(g.get(high), row), Alpha=a), lk, clothing)
            g.set("GymPole" + side, g.item(g.get(pole), row), lk, clothing)

    # #3011: the arm pump (src/ghosts.js: `bp` -> avatar.setPump), 0 when the player sends none
    g, p = pp.function(bp, "SetPump", [("Value", pp.REAL)])
    g.set("GymPump", g.op("FClamp", Value=p["Value"], Min=0, Max=1))
    if not (rig and look):
        return
    avatar = child_actor(g, rig)
    g.set("Pump", g.get("GymPump"), pp.class_path(look_path), g.get("Look", pp.class_path(rig_path), avatar))
