"""#3581: python/hedgehogs.py's brain without Unreal (graph_sim.py) beside the web's HedgehogBrain over seven scripted nights
(hedgehog-web.mjs): its round, somebody walking up, curling up, a worm, somebody running past, fleeing, and dawn. Needs node.

    python3 tools/unreal-engine/tests/hedgehog_brain_test.py
"""
import json
import math
import subprocess
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

STATES = ["in", "round", "freeze", "flee", "curl", "ball", "uncurl", "wait", "food", "eat", "home"]


def play(hedgehogs, rows, run, dt):
    pp = hedgehogs.pp
    bp = sim.Blueprint("/Game/Lunden/Generated/SiteWorld/BP_LundenHedgehog")
    pp.variables(bp, hedgehogs.VARS)
    fed = []

    def reward(bp, me):
        g, _ = pp.function(bp, "Reward")
        g.run("KismetSystemLibrary:TestFed")
    hedgehogs.install_brain(bp, sim.class_path(bp.path) + ":", rows, reward)
    hedgehogs.u.Vector = lambda x, y, z: (x, y, z)
    me = sim.Obj(bp, **hedgehogs.defaults(rows, rows["animals"][run["animal"]]))
    player, rest, peer = sim.Obj("player"), sim.Obj("rest", Spot=-1), sim.Obj("peer", Away=True)
    worm = sim.Obj("worm")
    low, here = [False], [(0.0, 0.0, 0.0)]
    worm_at = (run["worm"][0] * 100, run["worm"][1] * 100, 0.0) if run["worm"] else None
    if worm_at:
        me["Worms"] = [worm]
    spot = lambda target, /: {id(player): here[0], id(worm): worm_at, id(peer): (0.0, 0.0, 0.0)}[id(target)]  # noqa: E731
    yaw = run["worm"][2] if run["worm"] else 0
    world = sim.World({
        "GetPlayerCharacter": lambda PlayerIndex: player, "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("camera"), "GetCameraLocation": lambda: here[0],
        "GetCameraRotation": lambda: sim.Turn.make(yaw=-90.0), "K2_GetActorLocation": spot, "GetComponentByClass": lambda ComponentClass: rest,
        "GetMovementComponent": lambda: sim.Obj("walk"), "IsCrouching": lambda: low[0], "GetAllActorsOfClass": lambda ActorClass: {"OutActors": [peer]},
        # (the web's yaw: the worm lies along (sin, cos); Unreal's X is the web's x, its Y the web's z)
        "GetActorRightVector": lambda: (math.sin(yaw), math.cos(yaw), 0.0), "TestFed": lambda: fed.append(True)})
    steps, people = [], run["people"]
    for i in range(len(run["steps"])):
        t, k = i * dt, 0
        while k < len(people) - 1 and people[k + 1][0] <= t:
            k += 1
        a, b = people[k], people[min(k + 1, len(people) - 1)]
        f = (t - a[0]) / (b[0] - a[0]) if b is not a else 0
        here[0], low[0] = (100 * (a[1] + (b[1] - a[1]) * f), 100 * (a[2] + (b[2] - a[2]) * f), 0.0), bool(a[3])
        me["Now"], me["Night"] = run["start"] + t, not (run.get("dawn") and t >= run["dawn"])
        world.call(me, "Brain", Dt=dt)
        if me["Eaten"]:
            me["Worms"] = []  # (the digging takes it away)
        steps.append((me["St"], *me["P"][:2], me["Yaw"], me["Act"], me["Rate"]))
    return me, steps, fed


def figure(hedgehogs, rows):
    """Step: out at dusk in its months only, at the ground's height, tipped along the slope, drawn only when near."""
    pp = hedgehogs.pp
    bp = sim.Blueprint("/Game/Lunden/Generated/SiteWorld/BP_LundenHedgehog")
    pp.variables(bp, hedgehogs.VARS)
    path = sim.class_path(bp.path) + ":"
    hedgehogs.install_brain(bp, path, rows, lambda bp, me: pp.function(bp, "Reward"))
    hedgehogs.night_fall(bp, rows, object())
    hedgehogs.snuffle(bp, rows)
    hedgehogs.show(bp, path, rows)
    hedgehogs.yard(bp, None)
    hedgehogs.step(bp, path)
    assert set(hedgehogs.FUNCTIONS) - {"CountStat"} == set(bp.functions), set(hedgehogs.FUNCTIONS) ^ set(bp.functions)
    row, n = rows["animals"][2], len(hedgehogs.CLIPS)
    animal, sky = sim.Obj("animal"), sim.Obj("sky", Month=7)
    me = sim.Obj(bp, **hedgehogs.defaults(rows, row), Sky=sky, Animal=animal, Lengths=[1.0] * n, ClipTimes=[0.0] * n, ClipRates=[1.0] * n, Snuffles=["a", "b", "c"])
    eye, light, hidden, pose = [(-7000.0, 10600.0, 0.0)], [0.35], [None], {}
    world = sim.World({
        "UtcNow": lambda: 1.8e9, "MakeDateTime": lambda **_: 0, "Subtract_DateTimeDateTime": lambda A, B: A - B, "GetTotalSeconds": lambda A: A,
        "GetScalarParameterValue": lambda **_: light[0], "GetPlayerCharacter": lambda PlayerIndex: None, "GetPlayerCameraManager": lambda PlayerIndex: sim.Obj("camera"),
        "GetCameraLocation": lambda: eye[0], "GetCameraRotation": lambda: sim.Turn.make(yaw=180.0), "GetAllActorsOfClass": lambda ActorClass: {"OutActors": []},
        "SetActorHiddenInGame": lambda bNewHidden: hidden.__setitem__(0, bNewHidden), "K2_SetActorLocationAndRotation": lambda NewLocation, NewRotation, **_: pose.update(at=NewLocation, turn=NewRotation),
        "K2_GetActorLocation": lambda: pose["at"], "PlaySoundAtLocation": lambda **_: None, "RandomIntegerInRange": lambda Min, Max: Min})
    world.call(me, "Step", Dt=1 / 30)
    assert me["St"] == hedgehogs.IN and hidden[0] is None, "it is light: still at home"
    light[0] = 0.2
    sky["Month"] = 12
    world.call(me, "Step", Dt=1 / 30)
    assert me["St"] == hedgehogs.IN, "asleep in December"
    sky["Month"] = 7
    for _ in range(90):
        world.call(me, "Step", Dt=1 / 30)
    light[0] = 0.4  # between `dark` and `light`: still night to it
    world.call(me, "Step", Dt=1 / 30)
    assert me["St"] == hedgehogs.ROUND and hidden[0] is False, (me["St"], hidden)
    x, y, z = pose["at"]
    ground = lambda px, py: 5 * px / 100 - 8 * max(0, py / 100 - 60)  # (hedgehog-web.mjs; cm)  # noqa: E731
    assert abs(z - ground(x, y)) < 0.1, (z, ground(x, y))
    nose, tail = (pose["turn"].apply((0.0, s, 0.0)) for s in (1.0, -1.0))  # (the model's +Y after the import is its nose)
    want = math.degrees(math.atan2(ground(x + 12 * nose[0], y + 12 * nose[1]) - ground(x + 12 * tail[0], y + 12 * tail[1]), 24))
    assert abs(math.degrees(math.asin(nose[2])) - want) < 0.3, (nose, want)
    assert abs(math.degrees(math.atan2(nose[1], nose[0])) - me["Yaw"]) % 360 < 0.5
    eye[0] = (0.0, 0.0, 0.0)
    world.call(me, "Step", Dt=1 / 30)
    assert hidden[0] is True, "too far away to be drawn"


def main():
    made = subprocess.run(["node", str(Path(__file__).with_name("hedgehog-web.mjs"))], capture_output=True, text=True, check=True, cwd=ENGINE.parents[1])
    web = json.loads(made.stdout.splitlines()[-1])
    hedgehogs, seen, worst = sim.load("hedgehogs"), set(), 0.0
    for n, run in enumerate(web["runs"]):
        me, steps, fed = play(hedgehogs, web["rows"], run, web["dt"])
        for i, ((st, x, z, yaw, act, rate), mine) in enumerate(zip(run["steps"], steps)):
            seen.add(st)
            where = f"night {n}, {i * web['dt']:.2f} s: web {st} {act} {x * 100:.1f} {z * 100:.1f}, here {STATES[mine[0]]} {mine}"
            assert STATES[mine[0]] == st, where
            off = math.hypot(mine[1] - x * 100, mine[2] - z * 100)
            worst = max(worst, off)
            assert off < 0.5, where
            turned = (90 - math.degrees(yaw) - mine[3] + 180) % 360 - 180
            assert st == "in" or i < 2 or abs(turned) < 0.5, where + f" turned {turned}"
            if not (st == "round" and act in ("sniff", "listen", "eat")) and st != "in":  # (at a stop of the round: a simpler choice)
                assert hedgehogs.CLIPS[mine[4]] == act and abs(mine[5] - rate) < 1e-6, where
        assert len(fed) == sum(e[0] == "fed" for e in run["events"]) and len(me["Eaten"] or []) == sum(e[0] == "bite" for e in run["events"]), n
    assert seen == set(STATES), f"not every state was played: {set(STATES) - seen}"
    figure(hedgehogs, web["rows"])
    print(f"HEDGEHOG_BRAIN_OK {sum(len(r['steps']) for r in web['runs'])} steps of {len(web['runs'])} nights, every state, at most {worst:.3f} cm from the web")


if __name__ == "__main__":
    main()
