"""#3537: our own figure on the e-scooter while the jump's camera is behind it (src/ghosts.js showSelf with poseScooter).

BP_LundenMirror owns the figure: `JumpSeen` shows it whole (seen_from_outside, build_avatar_looks.py), and Update stands it
on the deck facing `JumpYaw`. RideJump(Seen, Yaw) also puts its hands on the grips, as another rider's (peer_gym.py row 9).
scooter_ride.py's ScooterChase calls it each frame the camera is out, and once when it is back.
"""
import json
from pathlib import Path

import unreal as u

import player_parts as pp
from ride_crash import AVATAR, GAME, LOOK, MIRROR, valid

CONTRACT = Path(__file__).resolve().parents[1] / "scooter-contract.json"
VARIABLES = {"JumpSeen": pp.BOOL, "JumpYaw": pp.REAL}
FUNCTIONS = ("RideJump",)


def spec():
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    return {"deckCm": contract["deckCm"], "hands": contract["peerHands"]}


def stamp_bytes():
    return Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec(), sort_keys=True).encode()


def install(bp):
    """Before Update, which reads the variables."""
    hands, rig, look = spec()["hands"], pp.class_path(AVATAR), pp.class_path(LOOK)
    pp.variables(bp, VARIABLES)
    pp.BP.set_blueprint_variable_instance_editable(bp, "JumpSeen", True)
    g, p = pp.function(bp, "RideJump", [("Seen", pp.BOOL), ("Yaw", pp.REAL)])
    g.set("JumpSeen", p["Seen"])
    g.set("JumpYaw", p["Yaw"])
    g.branch(valid(g, g.get("FirstPersonRest")))
    clothes = lambda: g.get("Look", rig, g.get("FirstPersonRest"))  # noqa: E731
    g.branch(valid(g, clothes()))
    g.set("GymAlpha", g.op("SelectFloat", A=1.0, B=0.0, bPickA=p["Seen"]), look, clothes())
    for name, key in (("GymHandL", "left"), ("GymHandR", "right"), ("GymPoleL", "poleL"), ("GymPoleR", "poleR")):
        x, y, z = hands[key]
        g.set(name, g.op("MakeVector", X=float(x), Y=float(y), Z=float(z)), look, clothes())


def call(g, seen, yaw):
    """From the scooter's graph: RideJump on the level's mirror, if it is there."""
    mirror_class = u.load_class(None, pp.class_path(MIRROR))
    if not mirror_class:
        raise RuntimeError("Build BP_LundenMirror (build_avatar_looks.py) before the scooters")
    found = g.pure(GAME + "GetActorOfClass", ActorClass=pp.class_path(MIRROR))
    g.branch(valid(g, found))
    g.run(pp.class_path(MIRROR) + ":RideJump", g.cast(found, ["CastToActor"], u.Actor.static_class(), mirror_class), Seen=seen, Yaw=yaw)
