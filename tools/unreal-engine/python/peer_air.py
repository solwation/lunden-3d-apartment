"""#2348: another player's take-off and jetpack on BP_LundenPeer (src/avatarjump.js, src/ghosts.js animate).

The web draws a remote figure 200 ms late and so sees a jump coming: it sinks before the feet leave the ground. Here a
figure follows the newest position, so on a take-off it waits on the ground for HOLD of one interval (the web's `lead`)
with BP_LundenAvatar.TakeOff set, and ABP_LundenAvatar sinks it (avatar_turn.py). The jetpack worn (the room's `jp`)
goes to the avatar's Jetpack: no jump pose with it, the flying pose in the air. #3233: the room's `am` (the launcher's "am"
rows, BPC_LundenNetworkPeers ReadAir) goes to the avatar's AirMode through ShowAir: the web's flying, swinging and climbing
poses (avatar_turn.py), and no take-off wait while it is set."""
import unreal as u

import player_parts as pp

FUNCTIONS = ("ShowJetpack", "ShowAir", "TakeOffStep")
HOLD = 0.6  # of the 0.2 s between positions: config.js AVATAR_JUMP.lead 0.12 s
RISE_CM = 36.0  # in one interval: AVATAR_JUMP.anticipateVy 1.8 m/s
LEVEL_CM = 10.0  # *guess*: the interval before did not rise (stairs rise slower than a take-off)
JUMP_REACH_CM = 200.0  # *guess*: farther along the ground in one interval is a teleport


def install(bp, rig, rig_path, child_actor):
    pp.variables(bp, {"JetWorn": pp.INT, "TakeHeld": pp.BOOL, "AirShown": pp.INT})
    avatar = lambda g: child_actor(g, rig)  # noqa: E731
    g, p = pp.function(bp, "ShowJetpack", [("Mode", pp.INT)])
    g.set("JetWorn", p["Mode"])
    if rig:
        g.set("Jetpack", p["Mode"], pp.class_path(rig_path), avatar(g))
    g, p = pp.function(bp, "ShowAir", [("Mode", pp.INT)])
    g.set("AirShown", p["Mode"])
    if rig:
        g.set("AirMode", p["Mode"], pp.class_path(rig_path), avatar(g))
    g, _ = pp.function(bp, "TakeOffStep")
    if rig:
        waiting = g.op("BooleanAND", A=g.get("TakeHeld"), B=g.op("Less_DoubleDouble", A=g.get("Progress"), B=0.0))
        g.set("TakeOff", waiting, pp.class_path(rig_path), avatar(g))


def take_off(g, feet, interval):
    """In MoveTo, before StartFeet and TargetFeet take the new position: does this one leave the ground? Then the
    figure waits (Progress starts below 0; `g` sets TakeHeld, and MoveTo's own `Progress = 0` is replaced)."""
    z = lambda v: pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=v), "Z")  # noqa: E731
    target = lambda: z(g.get("TargetFeet"))  # noqa: E731
    rise = g.op("Greater_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=z(feet), B=target()), B=RISE_CM)
    level = g.op("Less_DoubleDouble", B=LEVEL_CM, A=g.op("Subtract_DoubleDouble", A=target(), B=z(g.get("StartFeet"))))
    near = g.op("Less_DoubleDouble", A=g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=feet, B=g.get("TargetFeet"))),
                B=JUMP_REACH_CM)
    on_foot = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("JetWorn"), B=0),
                   B=g.op("EqualEqual_IntInt", A=g.get("AirShown"), B=0))  # (#3233: nor in the air)
    g.set("TakeHeld", g.op("BooleanAND", A=g.op("BooleanAND", A=rise, B=level),
                           B=g.op("BooleanAND", A=near, B=g.op("BooleanAND", A=on_foot, B=g.get("HasTarget")))))
