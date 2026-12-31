"""#3476: python/death_scene.py run without Unreal (graph_sim.py) against the web's src/deathscene.js. Needs node.

    python3 tools/unreal-engine/tests/death_scene_test.py
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

DT = 0.02
WEB = """
import { DeathScene, deadPose } from './src/deathscene.js';
const run = (o) => { const s = new DeathScene({ at: { x: 0, y: o.y ?? 0, z: 0 }, ground: 0, lie: Math.PI / 2, eye: { x: 0, y: (o.y ?? 0) + 1.6, z: 0, yaw: 0, pitch: 0 }, open: () => true, calm: !!o.calm });
  const rows = []; for (let i = 0; i < 400; i++) { s.update(0.02); const p = deadPose(s.pose, [0, 1]), c = s.cam; rows.push([p.crouch, p.lean, p.head, p.tilt, p.lift, s.y, c.x, c.y, c.z]); } return { lead: s.lead, rows }; };
console.log(JSON.stringify({ stand: run({}), air: run({ y: 8 }), calm: run({ calm: true }) }));
"""


def web():
    run = subprocess.run(["node", "--input-type=module", "-e", WEB], cwd=ENGINE.parents[1], capture_output=True, text=True, check=True)
    return json.loads(run.stdout)


def near(a, b, tolerance=1e-4):
    assert abs(a - b) <= tolerance, (a, b)


class Game:
    """BP_LundenMirror with ride_crash.py's variables, the player with its real Die and UpdateBlackout."""

    def __init__(self, death, height=0.0, calm=False, wall=None):
        import ride_crash as crash
        pp, actor = death.pp, ("object", "Actor")
        self.death = death
        bp = sim.Blueprint(crash.MIRROR)
        pp.variables(bp, {"ReactCamOn": pp.BOOL, "Avatar": actor, "FirstPersonRest": actor, "OwnWay": pp.VEC, "OwnHitAt": pp.REAL})
        crash.mirror(bp)
        death.install(bp)
        self.network, self.owner, self.walk = sim.Obj("network", CrashWire=""), sim.Obj("controller"), "MOVE_Walking"
        self.player = sim.Obj("player", CharacterMovement=sim.Obj("walk"), BlackoutT=-1.0, BlackoutAlpha=0.0, FallRed=0.3, FallBlack=1.0, FallHold=0.8, DeathPlain=False,
                              DeathLead=0.0, DeathDark=False, DeathFade=0.0)
        self.look = [sim.Obj("look"), sim.Obj("look")]
        self.me = sim.Obj(bp, Avatar=sim.Obj("mirror image", Look=self.look[0]), FirstPersonRest=sim.Obj("own body", Look=self.look[1]))
        cdo = type("Cdo", (), {"set_editor_property": lambda _, name, value: self.me.values.__setitem__(name, value)})()
        crash.mirror_defaults(cdo)
        death.defaults(cdo)
        self.me["OwnHitAt"] = -1e6
        self.height, self.wall, self.view, self.eye, self.owner_keys, self.now = height, wall, "player", None, True, 50.0
        look = sim.Turn.make(yaw=-90.0)  # the web's yaw 0
        self.world = sim.World({
            "GetPlayerCharacter": lambda PlayerIndex: self.player, "GetPlayerController": lambda PlayerIndex: self.owner,
            "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("manager"), "GetTimeSeconds": lambda: self.now,
            "GetComponentByClass": lambda ComponentClass: self.network, "GetCameraLocation": lambda: (0.0, 0.0, self.height + 160.0),
            "GetCameraRotation": lambda: look, "GetFOVAngle": lambda: 90.0, "GetNavAgentLocation": lambda: (0.0, 0.0, self.height),
            "GetCommandLine": lambda: "Lunden.exe -LundenCalm" if calm else "Lunden.exe", "GetAttachedActors": lambda **_: {"OutActors": []},
            "SphereTraceSingle": self.sweep, "LineTraceSingle": self.line, "BreakHitResult": lambda Hit: {"Location": Hit},
            "AddComponentByClass": lambda **_: sim.Obj("camera"), "SetFieldOfView": lambda InFieldOfView: None, "GetOwner": lambda: self.me,
            "StopMovementImmediately": lambda: None, "K2_SetWorldLocationAndRotation": self.film, "SetViewTargetWithBlend": self.look_through,
            "SetMovementMode": lambda NewMovementMode, NewCustomMode: setattr(self, "walk", NewMovementMode),
            "DisableInput": lambda PlayerController: setattr(self, "owner_keys", False), "EnableInput": lambda PlayerController: setattr(self, "owner_keys", True),
            "K2_SetActorLocationAndRotation": self.put, "SetMotion": lambda **_: None})

    def line(self, Start, End, **_):
        return {"ReturnValue": End[2] <= 0.0 <= Start[2], "OutHit": (Start[0], Start[1], 0.0)}

    def sweep(self, Start, End, **_):
        if self.wall is None or End[0] <= self.wall:
            return {"ReturnValue": False, "OutHit": End}
        k = max(0.0, (self.wall - Start[0]) / (End[0] - Start[0]))
        return {"ReturnValue": True, "OutHit": tuple(a + (b - a) * k for a, b in zip(Start, End))}

    def film(self, NewLocation, NewRotation, **_): self.eye = (NewLocation, NewRotation)
    def look_through(self, NewViewTarget, BlendTime): self.view = "player" if NewViewTarget is self.player else "scene"
    def put(self, target, /, NewLocation, NewRotation, **_): target.values.update(at=NewLocation, turn=NewRotation)

    def die(self): self.player["BlackoutT"] = 0.0

    def step(self, seconds=DT, each=None):
        """The player's tick (UpdateBlackout's clock), then the mirror's."""
        for _ in range(round(seconds / DT)):
            p = self.player
            if p["DeathLead"] > 0:
                p["DeathLead"] -= DT
            elif p["BlackoutT"] >= 0:
                p["BlackoutT"] += DT
            self.world.call(self.me, "DeathStep", Delta=DT)
            self.now += DT
            if each:
                each()


def test_as_the_web(death):
    want = web()
    for name, game in (("stand", Game(death)), ("air", Game(death, height=800.0)), ("calm", Game(death, calm=True))):
        game.die()
        rows = iter(want[name]["rows"])

        def look():
            crouch, lean, head, tilt, lift, y, cx, cy, cz = next(rows)
            me = game.me
            for mine, theirs in ((me["CrashSink"], crouch), (me["CrashLean"], lean), (me["CrashHead"], head), (me["CrashTilt"], tilt)):
                near(mine, theirs)
            near(me["Avatar"]["at"][2], (y + lift) * 100, 0.02)
            assert math.dist(game.eye[0], (cx * 100, cz * 100, cy * 100)) < 0.5, (name, me["DeathT"], game.eye[0], (cx, cz, cy))
        game.step(want[name]["lead"], each=look)
        near(want[name]["lead"], game.me["DeathT"] + max(0.0, game.player["DeathLead"]), 0.03)
        up = game.me["Avatar"]["turn"].apply((0, 0, 1))  # the head away from us: -Y
        assert up[1] < -0.95 and game.player["BlackoutT"] == 0.0 and game.player["DeathDark"] is True


def test_begin_and_end(death):
    game = Game(death)
    game.step(0.1)
    assert game.view == "player" and game.walk == "MOVE_Walking" and not game.me["DeathOn"]
    game.die()
    game.step()
    assert game.view == "scene" and game.walk == "MOVE_None" and not game.owner_keys and game.me["DeathOn"] and game.look[1]["ArmsSlack"] is True
    assert game.network["CrashWire"].startswith("c,") and abs(float(game.network["CrashWire"][2:]) + 90.0) < 1e-6
    game.step(6.0 + 1.9)
    assert game.view == "scene" and game.me["DeathOn"]  # (still ours while it goes black)
    game.step(0.3)
    assert game.view == "player" and game.walk == "MOVE_Walking" and game.owner_keys and game.network["CrashWire"] == "" and game.look[1]["ArmsSlack"] is False
    game.step(1.0)
    game.player["BlackoutT"] = -1.0
    game.step()
    game.die()
    game.step()
    assert game.me["Deaths"] == 2  # and again


def test_in_the_water(death):
    game = Game(death)
    game.die()
    game.player["DeathPlain"] = True
    game.step(0.5)
    assert not game.me["DeathOn"] and game.view == "player" and game.player["DeathLead"] == 0.0 and game.player["BlackoutT"] > 0.4


def test_the_shot_and_the_wall(death):
    game = Game(death)
    game.me["OwnWay"], game.me["OwnHitAt"] = (1.0, 0.0, 0.0), game.now - 0.1
    game.die()
    game.step()
    near(game.me["CrashLie"], 0.0)
    tight = Game(death, wall=60.0)
    tight.me["OwnWay"], tight.me["OwnHitAt"] = (1.0, 0.0, 0.0), tight.now - 0.1
    tight.die()
    tight.step()
    assert abs(tight.me["CrashLie"]) > 60.0  # turned away from the wall
    last = []

    def look():
        if tight.me["DeathT"] > 1.0:
            assert tight.eye[0][0] <= 60.0 + 1e-6, tight.eye[0]
        last.append(tight.me["DeathFree"])
    tight.step(6.0, each=look)
    assert min(last) < 200.0 and all(b - a <= 120.0 * DT + 1e-6 for a, b in zip(last, last[1:]))


def test_after_a_crash(death):
    game = Game(death)
    game.me["DeathLying"], game.me["CrashLie"], game.me["CrashYaw"] = True, 200.0, 30.0
    game.die()
    game.step()
    near(game.me["CrashLie"], 200.0)
    near(game.me["CrashTilt"], 1.45, 1e-3)
    assert game.me["DeathLying"] is False


if __name__ == "__main__":
    module = sim.load("death_scene")
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test(module)
            print("ok", name[5:].replace("_", " "))
