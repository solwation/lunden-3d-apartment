"""#3486: python/ride_crash.py run without Unreal (graph_sim.py) against the web's src/ridecrash.js. Needs node.

    python3 tools/unreal-engine/tests/ride_crash_test.py
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

WEB = r"""
import { CrashClock, crashPose, flight, wallSpeed } from './src/ridecrash.js';
const rows = (calm) => { const c = new CrashClock({ calm }), out = []; for (let i = 0; i < 600 && !c.done; i++) { c.update(0.02); const p = crashPose(c.age, c.up, [0, 1]), f = flight(c.age);
  if (p) out.push([c.age, c.up, f.k, 100 * (f.up + p.lift), p.tilt, p.crouch, p.lean, p.head]); } return out; };
console.log(JSON.stringify({ rows: rows(false), calm: rows(true).length }));
"""


def near(a, b, off=1e-6):
    assert abs(a - b) <= off, (a, b)


def web():
    run = subprocess.run(["node", "--input-type=module", "-e", WEB], cwd=ENGINE.parents[1], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


class Figures:
    """BP_LundenMirror with our two figures, the player and the network component round it."""

    def __init__(self, crash, lives=2, online=False, calm=False):
        pp = crash.pp
        bp = sim.Blueprint(crash.MIRROR)
        actor = ("object", "Actor")
        pp.variables(bp, {"ReactCamOn": pp.BOOL, "Avatar": actor, "FirstPersonRest": actor})
        crash.mirror(bp)
        char = sim.Blueprint(crash.PLAYER)
        pp.variables(char, {"Lives": pp.INT, "MaxLives": pp.INT, "Deaths": pp.INT, "FallRed": pp.REAL, "FallBlack": pp.REAL, "FallHold": pp.REAL})
        crash.life(char, "/Game/Lunden/Network/BPC_LundenShared" if online else None)
        self.network, self.room = sim.Obj("network", CrashWire=""), sim.Obj("room", Joined=True)
        self.player = sim.Obj(char, Lives=lives, MaxLives=5, FallRed=0.3, FallBlack=0.7, FallHold=1.0, CharacterMovement=sim.Obj("walk"))
        self.owner = sim.Obj("controller")
        self.look = [sim.Obj("look"), sim.Obj("look")]
        self.me = sim.Obj(bp, Avatar=sim.Obj("mirror image", Look=self.look[0]), FirstPersonRest=sim.Obj("own body", Look=self.look[1]))
        crash.mirror_defaults(type("Cdo", (), {"set_editor_property": lambda _, name, value: self.me.values.__setitem__(name, value)})())
        self.now, self.input, self.walking, self.said, self.died, self.eye, self.view = 100.0, True, True, [], 0, None, "player"
        self.world = sim.World({
            "GetPlayerCharacter": lambda PlayerIndex: self.player, "GetPlayerController": lambda PlayerIndex: self.owner,
            "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("manager"), "GetTimeSeconds": lambda: self.now,
            "GetComponentByClass": lambda ComponentClass: self.room if "Shared" in ComponentClass else self.network,
            "GetCameraLocation": lambda: (0.0, 0.0, 160.0), "GetCameraRotation": lambda: sim.Turn.make(yaw=30.0), "GetFOVAngle": lambda: 90.0,
            "GetCommandLine": lambda: "Lunden.exe -LundenCalm" if calm else "Lunden.exe", "GetAttachedActors": lambda **_: {"OutActors": []},
            "SphereTraceSingle": self.trace, "BreakHitResult": lambda Hit: {"Location": Hit}, "AddComponentByClass": lambda **_: sim.Obj("camera"),
            "SetFieldOfView": lambda InFieldOfView: None, "GetOwner": lambda: self.me, "StopMovementImmediately": lambda: None,
            "K2_SetWorldLocationAndRotation": self.film, "SetViewTargetWithBlend": self.look_through, "SetMovementMode": self.walk,
            "DisableInput": self.keys(False), "EnableInput": self.keys(True), "SetControlRotation": lambda NewRotation: setattr(self, "faces", NewRotation.yaw),
            "GetActorEyesViewPoint": lambda: {"OutLocation": (-30.0, 90.0, 160.0), "OutRotation": None},
            "K2_SetActorLocationAndRotation": self.put, "SetMotion": self.motion, "Die": lambda: setattr(self, "died", self.died + 1),
            "SendCrash": lambda: {"Sent": True}})
        bp.functions.pop("Say")
        self.world.answers["Say"] = lambda Text: self.said.append(Text)

    # a wall 1 m behind the rider to the left (the first directions), nothing else
    def trace(self, Start, End, **_):
        way = [(b - a) / 360.0 for a, b in zip(Start, End)]
        return {"ReturnValue": way[1] < -0.5, "OutHit": tuple(a + 100.0 * w for a, w in zip(Start, way))}

    def film(self, target, /, NewLocation, NewRotation, **_): self.eye = (NewLocation, NewRotation)
    def look_through(self, target, /, NewViewTarget, BlendTime): self.view = "player" if NewViewTarget is self.player else "crash"
    def walk(self, target, /, NewMovementMode, NewCustomMode): self.walking = NewMovementMode == "MOVE_Walking"
    def put(self, target, /, NewLocation, NewRotation, **_): target.values.update(at=NewLocation, turn=NewRotation)
    def motion(self, target, /, **pins): target.values["crouch"] = pins["InCrouch"]

    def keys(self, on):
        def answer(target, /, PlayerController):
            target.values["keys"] = on
        return answer

    def crash(self): self.world.call(self.me, "StartOwnCrash", From=(0.0, 0.0, 0.0), To=(-30.0, 90.0, 0.0), Yaw=0.0, Lie=200.0)

    def run(self, seconds=20.0, each=None):
        steps = 0
        while self.me["CrashOn"] and steps * 0.02 < seconds:
            self.world.call(self.me, "CrashStep", Delta=0.02)
            self.now += 0.02
            steps += 1
            if each:
                each(steps)
        return steps


def test_the_fall_is_the_webs(crash):
    expected, seen = web(), []
    run = Figures(crash)
    run.crash()
    assert run.view == "crash" and not run.walking and run.player["keys"] is False and run.owner["keys"] is False
    near(math.dist(run.me["CrashEye"], (-30.0, 90.0, 155.0)), 340.0)  # (the free side, 0.2 m short of the sight)
    assert run.me["CrashEye"][1] > 90.0
    seen_wire = []

    def look(_):
        me = run.me
        seen.append([me["CrashAge"], me["CrashUp"], me["CrashK"], me["CrashLift"], me["CrashTilt"], me["CrashSink"], me["CrashLean"], me["CrashHead"]])
        seen_wire.append(run.network["CrashWire"])
        if len(seen) == 200:  # lying: head towards 200 deg, all but flat, at the landing spot; seen from the crash's camera
            up = me["Avatar"]["turn"].apply((0, 0, 1))
            near(math.degrees(math.atan2(up[1], up[0])) % 360, 200.0, 1e-3)
            near(up[2], math.cos(1.5))
            near(math.dist(me["Avatar"]["at"][:2], (-30, 90)), 0)
            near(math.dist(run.eye[0], me["CrashEye"]), 0)
            assert run.eye[1].pitch < -10 and run.look[0]["ArmsSlack"] is True

    steps = run.run(each=look)
    assert abs(steps - len(expected["rows"])) <= 1, (steps, len(expected["rows"]))
    for mine, theirs in zip(seen, expected["rows"]):
        for a, b in zip(mine, theirs):
            near(a, b, 1e-5)
    assert seen_wire[0].startswith("c,") and float(seen_wire[0][2:]) == -160.0 and run.network["CrashWire"] == "" and "" in seen_wire
    # on our feet again, one life shorter, and told so once
    assert (run.player["Lives"], run.player["Deaths"], run.died, run.said) == (1, 0, 0, [crash.NOTICE])
    assert run.view == "player" and run.walking and run.player["keys"] and run.owner["keys"] and run.look[0]["ArmsSlack"] is False
    near(run.faces, 0.0)
    assert run.me["CrashFreeAt"] > run.now + 1.9 and run.player["CrashHeld"] is False


def test_less_motion(crash):
    run = Figures(crash, calm=True)
    run.crash()
    run.world.call(run.me, "CrashStep", Delta=0.02)
    near(math.dist(run.eye[0], run.me["CrashEye"]), 0)
    assert abs(run.run() + 1 - web()["calm"]) <= 1


def test_the_last_life(crash):
    run = Figures(crash, lives=1)
    run.crash()
    steps = run.run()
    assert run.died == 1 and run.player["Deaths"] == 1 and run.player["Lives"] == 5 and run.said == []
    near(steps * 0.02, 0.9 / 0.32, 0.1)  # (down: death_scene.py goes on from here, #3476)
    assert run.me["DeathLying"] is True
    # the blackout's own wake gives the walk's keys back, not the crash
    assert run.view == "player" and run.player["keys"] is False and run.owner["keys"] is True and run.player["CrashHeld"] is False


def test_the_room_answers(crash):
    run = Figures(crash, online=True)
    run.crash()
    assert run.player["Lives"] == 2 and run.player["CrashSettled"] is False

    def answer(step):
        if step == 300:  # (6 s: later than the lying itself)
            assert run.me["CrashUp"] < 0 and run.said == []
            run.player["CrashSettled"] = True
    assert abs(run.run(each=answer) * 0.02 - 6 - 1.3) < 0.1 and run.said == [crash.NOTICE]
    silent = Figures(crash, online=True)
    silent.crash()
    near(silent.run() * 0.02, crash.ANSWER + 1.3, 0.1)
    assert silent.said == []


def test_the_vehicle(crash):
    ride = sys.modules.get("yard_bicycle_ride") or __import__("yard_bicycle_ride")
    pp, spec = crash.pp, crash.spec()
    walls = []

    def build(speed_into=1.0, heading=0.0, blocked=lambda x, y: False, wall=True):
        bp = sim.Blueprint(ride.BIKE if hasattr(ride, "BIKE") else "/Game/Lunden/Yard/BP_LundenYardBicycle")
        pp.variables(bp, {"Airborne": pp.BOOL, "Feet": pp.VEC, "CentreHeight": pp.REAL, "Rider": ("object", "Character"), "TraceIgnore": pp.array("object")})
        crash.vehicle(bp, {"front": 60.0})
        player = sim.Obj("player", CapsuleComponent=sim.Obj("capsule"), at=(0, 0, 0))
        me = sim.Obj(bp, CentreHeight=90.0, Rider=player)
        crash.vehicle_defaults(type("Cdo", (), {"set_editor_property": lambda _, name, value: me.values.__setitem__(name, value)})())
        figure, started, moved = sim.Obj("figure", CrashOn=False, CrashFreeAt=-1e6), [], []

        def capsule(Start, End, Radius, HalfHeight, **_):
            if Radius == crash.WALL_RADIUS:
                normal = (-speed_into, -math.sqrt(1 - speed_into ** 2), 0.0)
                return {"ReturnValue": wall, "OutHit": normal}
            return {"ReturnValue": blocked(End[0], End[1]), "OutHit": None}

        def body(Start, End, **_):
            return {"ReturnValue": any(blocked(Start[0] + (End[0] - Start[0]) * i / 20, Start[1] + (End[1] - Start[1]) * i / 20) for i in range(21)), "OutHit": None}

        world = sim.World({
            "GetActorOfClass": lambda ActorClass: figure, "GetTimeSeconds": lambda: 50.0, "CapsuleTraceSingle": capsule, "SphereTraceSingle": body,
            "BreakHitResult": lambda Hit: {"ImpactNormal": Hit}, "RideGround": lambda Feet, Up, Down: {"Safe": True, "Ground": Feet},
            "K2_GetActorLocation": lambda: (0.0, 0.0, 90.0), "GetScaledCapsuleRadius": lambda: 25.0, "GetScaledCapsuleHalfHeight": lambda: 90.0,
            "EndRide": lambda: None, "K2_SetActorLocation": lambda NewLocation, **_: moved.append(NewLocation), "StartOwnCrash": lambda **pins: started.append(pins)})
        return me, world, figure, started, moved

    me, world, _, started, moved = build()
    assert world.call(me, "TryCrash", Fast=399.0, Angle=0.0)["Crashed"] is False
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is True
    # the web's first spot: 0.3 m back and 0.9 m to its left, the head straight back
    near(math.dist(started[0]["To"], (-30, -90, 0)), 0)
    near(math.dist(moved[0], (-30, -90, 90)), 0)
    near(started[0]["Lie"], 180.0)
    order = [name for name, _, _ in world.calls if name in ("EndRide", "K2_SetActorLocation", "StartOwnCrash")]
    assert order == ["EndRide", "K2_SetActorLocation", "StartOwnCrash"]
    # along the wall: 5 m/s is 2.5 m/s straight into it
    me, world, *_ = build(speed_into=0.5)
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is False
    me, world, *_ = build(wall=False)  # (a kerb: nothing at the chest)
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is False
    me, world, figure, *_ = build()
    figure["CrashOn"] = True
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is False
    # a wall along the left side: the right side
    me, world, _, started, _ = build(blocked=lambda x, y: y < -60)
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is True
    near(started[0]["To"][1], 90.0)
    # room for the feet only: the first spot one can stand on; nowhere at all: no fall
    me, world, _, started, _ = build(blocked=lambda x, y: x < -60)
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is True
    near(math.dist(started[0]["To"], (-30, -90, 0)), 0, 1e-6) if abs(started[0]["Lie"] - 180.0) < 1e-6 else near(abs(math.sin(math.radians(started[0]["Lie"]))), 1.0, 0.01)
    me, world, *_ = build(blocked=lambda x, y: True)
    assert world.call(me, "TryCrash", Fast=500.0, Angle=0.0)["Crashed"] is False
    assert len(crash.spots(spec)) == 126 and walls == []


def test_another_player(crash):
    pp = crash.pp
    bp = sim.Blueprint(crash.PEER)
    pp.variables(bp, {"TargetFeet": pp.VEC, "TargetTurn": pp.ROT, "Figure": ("object", "Scene"), "NameTag": ("object", "Text"), "RigChild": ("object", "Actor")})
    pp.variables(bp, crash.PEER_VARIABLES)
    crash.peer(bp, True, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar", crash.LOOK, lambda g, rig: g.get("RigChild"))
    look, state = sim.Obj("look"), {}
    me = sim.Obj(bp, TargetFeet=(-30.0, 90.0, 0.0), TargetTurn=sim.Turn.make(yaw=10.0), Figure=sim.Obj("figure"), NameTag=sim.Obj("tag"), RigChild=sim.Obj("rig", Look=look), CrashUp=-1.0)
    world = sim.World({"K2_GetActorLocation": lambda: (0.0, 0.0, 0.0), "K2_SetWorldLocationAndRotation": lambda NewLocation, NewRotation, **_: state.update(at=NewLocation, turn=NewRotation),
                       "SetHiddenInGame": lambda NewHidden, **_: state.update(hidden=NewHidden), "K2_SetRelativeRotation": lambda **_: state.update(turn=None),
                       "K2_SetRelativeLocation": lambda **_: state.update(at=None), "Motion": lambda: None})
    world.call(me, "ShowCrash", Down=False, Lie=0.0)
    assert me["CrashOn"] is False
    world.call(me, "ShowCrash", Down=True, Lie=-160.0)
    for _ in range(100):
        world.call(me, "ShowCrash", Down=True, Lie=-160.0)  # (every presence row says it again)
        world.call(me, "CrashStep", Seconds=0.02)
    up = state["turn"].apply((0, 0, 1))
    near(math.degrees(math.atan2(up[1], up[0])) % 360, 200.0, 1e-3)
    near(math.dist(state["at"][:2], (-30, 90)), 0)
    assert state["hidden"] and look["ArmsSlack"]
    world.call(me, "ShowCrash", Down=False, Lie=0.0)
    for _ in range(66):
        world.call(me, "CrashStep", Seconds=0.02)
    assert me["CrashOn"] is False and state == {"at": None, "turn": None, "hidden": False} and look["ArmsSlack"] is False and me["CrashSink"] == 0.0
    # woken somewhere else: no body on the ground here
    world.call(me, "ShowCrash", Down=True, Lie=0.0)
    me["TargetFeet"] = (5000.0, 0.0, 0.0)
    world.call(me, "CrashStep", Seconds=0.02)
    assert me["CrashOn"] is False


if __name__ == "__main__":
    module = sim.load("ride_crash")
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test(module)
            print("ok", name[5:].replace("_", " "))
