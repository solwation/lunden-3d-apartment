"""#3475: python/flight_view.py run without Unreal (graph_sim.py) against the web's src/flightcamera.js. Needs node.

    python3 tools/unreal-engine/tests/flight_view_test.py

The engine's spring arm is played by `Game.arm`: the camera at its end, or as near as `room` lets it.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

WEB = """
import { flightView } from './src/flightcamera.js';
const out = [];
for (const [yaw, pitch] of [[0, 0], [1.1, 0.6], [-2.4, -0.9]]) { const v = flightView({ x: 1, y: 2, z: 3 }, yaw, pitch, 1);
  out.push([yaw, pitch, v.x - 1, v.y - 2, v.z - 3, v.yaw, v.pitch]); }
console.log(JSON.stringify(out));
"""


class Game:
    def __init__(self, module, calm=False):
        self.module, self.V = module, module.spec()
        bp = sim.Blueprint(module.MIRROR if hasattr(module, "MIRROR") else "/Game/Lunden/Avatar/Looks/BP_LundenMirror")
        module.pp.variables(bp, {"ReactCamOn": module.pp.BOOL, "CrashOn": module.pp.BOOL, "DeathOn": module.pp.BOOL, "FirstPersonRest": module.pp.VEC})
        module.install(bp, sim.class_path(bp.path) + ":")
        self.network, self.hand = sim.Obj("network", JetCode=1), sim.Obj("hand", Held=-1, HeldActor=None)
        self.eye, self.springs, self.camera = sim.Obj("eye", FieldOfView=80.0), sim.Obj("arm", TargetArmLength=0.0, SocketOffset=(0.0, 0.0, 0.0)), sim.Obj("camera")
        self.player, self.body, self.thing = sim.Obj("player", BaseEyeHeight=64.0), sim.Obj("body"), sim.Obj("thing")
        self.me = sim.Obj(bp, FirstPersonRest=self.body)
        self.air, self.height, self.room, self.active, self.hidden, self.turned, self.motion = True, 500.0, 1e9, {}, {}, None, []
        parts = {"CameraComponent": self.eye, "BPC_LundenNetwork": self.network, "BPC_LundenHand": self.hand}
        self.world = sim.World({
            "GetPlayerCharacter": lambda PlayerIndex: self.player, "GetCommandLine": lambda: "-game" + (" -LundenCalm" if calm else ""),
            "Contains": lambda SearchIn, Substring, **_: Substring in SearchIn,
            "GetComponentByClass": lambda ComponentClass: next(v for k, v in parts.items() if k in str(ComponentClass)),
            "AddComponentByClass": lambda Class, **_: self.springs if "SpringArm" in Class else self.camera,
            "GetMovementComponent": lambda: sim.Obj("walk"), "IsFlying": lambda: False, "IsFalling": lambda: self.air,
            "GetNavAgentLocation": lambda: (0.0, 0.0, self.height), "GetAttachedActors": lambda **_: {"OutActors": []},
            "LineTraceSingle": lambda End, **_: {"ReturnValue": End[2] <= 0.0},
            "K2_GetComponentLocation": lambda target, /: self.arm() if target is self.camera else (0.0, 0.0, 0.0),
            "IsCollisionFixApplied": lambda: self.reach() > self.room,
            "SetActive": lambda target, /, bNewActive, bReset: self.active.__setitem__(target.name, bNewActive),
            "SetActorHiddenInGame": lambda target, /, bNewHidden: self.hidden.__setitem__(target.name, bNewHidden),
            "K2_SetRelativeRotation": lambda NewRotation, **_: setattr(self, "turned", NewRotation),
            "K2_GetRootComponent": lambda: sim.Obj("capsule"), "K2_AttachToComponent": lambda **_: None, "SetFieldOfView": lambda **_: None,
            "K2_SetRelativeLocation": lambda **_: None,
            "SetMotion": lambda **k: self.motion.append(k)})

    def reach(self):
        return math.hypot(self.springs["TargetArmLength"], *self.springs["SocketOffset"])

    def arm(self):
        x, (_, y, z) = -self.springs["TargetArmLength"], self.springs["SocketOffset"]
        k = min(1.0, self.room / max(self.reach(), 1e-9))
        return (x * k, y * k, z * k)

    def step(self, seconds, dt=0.05):
        for _ in range(round(seconds / dt)):
            self.world.call(self.me, "FlightStep", Delta=dt)


def test_as_the_web(module):
    game = Game(module)
    game.step(1.0)
    assert game.me["FlightOn"] and game.me["FlightShown"] and game.me["FlightK"] == 1.0
    rows = json.loads(subprocess.run(["node", "--input-type=module", "-e", WEB], cwd=ENGINE.parents[1], capture_output=True, text=True, check=True).stdout)
    for yaw, pitch, x, y, z, to_yaw, to_pitch in rows:
        look = sim.Turn.make(yaw=-90 - math.degrees(yaw), pitch=math.degrees(pitch))  # the web's yaw 0 is -z: Unreal's -Y
        at = look.apply(game.arm())
        assert math.dist(at, (x * 100, z * 100, y * 100)) < 0.01, (at, x, y, z)
        ahead, want = look.apply(game.turned.axes[0]), sim.Turn.make(yaw=-90 - math.degrees(to_yaw), pitch=math.degrees(to_pitch)).axes[0]
        assert math.dist(ahead, want) < 1e-6, (ahead, want)


def test_out_and_back(module):
    game = Game(module)
    game.height = 40.0
    game.step(1.0)  # a low jump with the pack on is no flight
    assert not game.me["FlightOn"] and game.active == {}
    game.height = 500.0
    game.step(0.3)
    assert game.active == {"camera": True, "eye": False}, game.active
    game.step(0.7)
    assert game.active == {"camera": True, "eye": False} and game.body["Jetpack"] == 1 and game.body["AirMode"] == 1
    assert game.motion[-1]["InSpeed"] == 0.0
    game.height = 20.0
    game.step(0.2)
    assert game.me["FlightOn"]  # until the feet are down
    game.air = False
    game.step(1.0)
    assert game.active == {"camera": False, "eye": True} and game.body["AirMode"] == 0 and not game.me["FlightShown"]
    assert game.me["Flights"] == 1


def test_a_wall_behind(module):
    game = Game(module)
    game.step(1.0)
    game.room = 60.0
    game.step(0.1)
    assert game.active == {"camera": False, "eye": True} and not game.me["FlightShown"] and game.body["Jetpack"] == 0
    game.room = 130.0
    game.step(0.1)
    assert not game.me["FlightShown"]  # no flicker at the edge
    game.room = 200.0
    game.step(0.1)
    assert game.me["FlightShown"] and game.active["camera"]


def test_calm(module):
    game = Game(module, calm=True)
    game.step(0.05)
    assert game.me["FlightK"] == 1.0
    game.air = False
    game.step(0.05)
    assert game.me["FlightK"] == 0.0 and game.active["eye"]


def test_other_cameras_first(module):
    for name in ("ReactCamOn", "CrashOn", "DeathOn"):
        game = Game(module)
        game.step(1.0)
        game.me[name] = True
        game.step(1.0)
        assert not game.me["FlightOn"] and game.active["eye"]


def test_the_hand(module):
    game = Game(module)
    game.hand["Held"], game.hand["HeldActor"] = 3, game.thing
    game.step(1.0)
    assert game.hidden["thing"] is True
    game.air = False
    game.step(1.0)
    assert game.hidden["thing"] is False


if __name__ == "__main__":
    module = sim.load("flight_view")
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test(module)
            print("ok", name[5:].replace("_", " "))
