"""#3097: another player's legs in the air without Unreal (graph_sim.py): python/avatar_turn.py beside the web's own airFeet
(src/avatar.js) flying, swinging and climbing with the speed ahead, up and across; the climber's knees. Needs node.

    python3 tools/unreal-engine/tests/air_legs_test.py
"""
import json
import subprocess
import sys
import types
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ENGINE))
import graph_sim as sim  # noqa: E402

DT = 1 / 60
SPEEDS = [(0, 0, 0), (3, 0, 0), (-4, 1, 6), (12, -3, 2), (0, 2, 9), (-1, 0.5, 0)]  # m/s: to the left, up, ahead (the web's figure frame)
WEB = """
import fs from 'node:fs';
import * as THREE from 'three';
import { AVATAR_AIR as AIR } from './src/config.js';
const text = fs.readFileSync('src/avatar.js', 'utf8').replaceAll('\\r\\n', '\\n'), a = text.indexOf('function airFeet('), body = text.slice(a, text.indexOf('\\n}\\n', a) + 2);
const { leg, hip, speeds, time, dt } = JSON.parse(process.argv[1]), airFeet = new Function('THIGH', 'SHIN', 'AIR', 'THREE', body + 'return airFeet;')(leg, 0, AIR, THREE);
const out = {};
for (const mode of [1, 2, 3]) out[mode] = speeds.map((v) => {
  const feet = [[AIR.feetX, hip - leg, 0], [-AIR.feetX, hip - leg, 0]], climbPhase = mode === 3 /* (a figure has no speed in its first frame) */ ? (time - dt) * Math.hypot(v[0], v[1]) / AIR.climb.stride * Math.PI * 2 : 0;
  airFeet({ time, climbPhase }, feet, [1, 2, 3].map((m) => +(m === mode)), v, hip, 0); return feet;
});
console.log(JSON.stringify(out));
"""


def graph(turn, contract, scale):
    """avatar_turn.sets recorded on the simulator's nodes: [the exec chain's first node, its Blueprint, the figure's]."""
    figure, anim = sim.Blueprint("/Game/Lunden/Avatar/BP_LundenAvatar"), sim.Blueprint("/Game/Lunden/Avatar/ABP_LundenAvatar")
    figure.kinds.update(AirMode="int", Jetpack="int", TakeOff="bool", JumpOn="bool", Crouch="real", DanceFootL="vector", DanceFootR="vector", HitTorso="rotator", HitHead="rotator")
    anim.kinds.update(turn.variables("real", "vector", "rotator", "bool", "int"))
    anim.kinds.update({n: "bool" for n in ("Sitting", "LieOn", "Moving", "Airborne")}, SwimAmt="real", Speed="real", PelvisOffset="vector", SpineLean="rotator", MeshFootL="vector", MeshFootR="vector", DanceSway="vector", Figure="object")

    class G:
        def call(self, path, *_): return sim.Node("op", path.split(":")[1], pure=True) if path.startswith("KismetMathLibrary:") else sim.Node("call", path, pure="SphereTrace" not in path)
        def get(self, name, owner=None, **_): return sim.Node("get", name, pure=True, owner=owner)
        def set(self, name, owner=None, **_): return sim.Node("set", name, {name: None}, owner=owner)

    def link(source, pin):
        if pin.name == "self":
            pin.node.target = source
        else:
            pin.node.args[pin.name] = source

    def value(node, pin, text):
        node.args[pin] = {"true": True, "false": False}.get(text, text)

    tools = types.SimpleNamespace(out=sim.Pin, inp=sim.Pin, link=link, value=value, knees=[(15.0, 80.0, 50.0), (-15.0, 80.0, 50.0)])
    entry = sim.Node("entry", "Update")
    owner, typed, dt = (sim.Pin(entry, n) for n in ("Owner", "Typed", "DeltaTimeX"))
    made = turn.sets(tools, G(), typed, dt, owner, contract["steps"], scale, 0, sim.class_path(figure.path))
    for a, b in zip([entry, *made], made):
        a.next["then"] = b
    anim.functions["Update"] = types.SimpleNamespace(entry=entry, inputs={"Owner": "object", "Typed": "object", "DeltaTimeX": "real"}, outputs={})
    return anim, figure


def play(turn, contract, scale, mode, speed, seconds):
    anim, figure = graph(turn, contract, scale)
    me, body = sim.Obj(anim), sim.Obj(figure, AirMode=mode)
    at = [0.0, 0.0, 500.0]
    place = lambda: sim.Place(tuple(at), sim.Turn.make())  # noqa: E731
    bones = {"ik_foot_l": (10.0, 0.0, 0.0), "ik_foot_r": (-10.0, 0.0, 0.0), "pelvis": (0.0, 0.0, 90.0)}
    world = sim.World({
        "K2_GetActorLocation": lambda: tuple(at), "K2_GetActorRotation": lambda: sim.Turn.make(), "GetActorForwardVector": lambda: (1.0, 0.0, 0.0),
        "GetActorRightVector": lambda: (0.0, 1.0, 0.0), "GetOwningComponent": lambda: body, "K2_GetComponentToWorld": place,
        "SphereTraceSingle": lambda **_: {"ReturnValue": False, "OutHit": None}, "BreakHitResult": lambda Hit: {"ImpactPoint": (0.0, 0.0, 0.0)},
        "GetSocketTransform": lambda InSocketName, TransformSpace: sim.Place(bones[InSocketName], sim.Turn.make())})
    left, up, ahead = speed
    for _ in range(round(seconds / DT)):
        for i, v in enumerate((ahead, -left, up)):
            at[i] += v * 100 * DT
        me["MeshFootL"] = me["MeshFootR"] = me["PelvisOffset"] = (0.0, 0.0, 0.0)  # (the stair and foot sets write them first, every frame)
        world.call(me, "Update", Owner=body, Typed=body, DeltaTimeX=DT)
    return me


def main():
    turn, contract = sim.load("avatar_turn"), json.loads((ENGINE / "avatar-contract.json").read_text(encoding="utf-8"))
    leg, hip, scale, seconds, worst = contract["steps"]["fly"]["leg"], 0.9, 1.0, 4.0, 0.0
    asked = json.dumps({"leg": leg, "hip": hip, "speeds": SPEEDS, "time": seconds, "dt": DT})
    run = subprocess.run(["node", "--input-type=module", "-e", WEB, asked], cwd=ENGINE.parents[1], capture_output=True, text=True, check=True)
    web = json.loads(run.stdout.splitlines()[-1])
    for mode in (1, 2, 3):
        for speed, feet in zip(SPEEDS, web[str(mode)]):
            me = play(turn, contract, scale, mode, speed, seconds)
            for side, sx, foot in zip("LR", (1, -1), feet):  # the offset from a straight leg under the hip, cm: +X left, +Y ahead, +Z up
                want = [100 * (foot[0] - sx * 0.1), 100 * foot[2], 100 * (foot[1] - (0 if mode == 3 else hip - leg))]
                off = max(abs(a - b) for a, b in zip(me["MeshFoot" + side], want))
                worst = max(worst, off)
                assert off < 0.6, (mode, speed, side, me["MeshFoot" + side], want)
            (lx, ly, lz), (rx, ry, rz) = me["KneePoleL"], me["KneePoleR"]
            assert abs(lx + rx) < 1e-6 and abs(ly - ry) < 1e-6 and abs(lz - rz) < 1e-6
            assert (lx > 70 and lx > ly) if mode == 3 else (lx, ly, lz) == (15.0, 80.0, 50.0), (mode, me["KneePoleL"])
    print(f"AIR_LEGS_OK {3 * len(SPEEDS)} flights, at most {worst:.2f} cm from the web")


if __name__ == "__main__":
    main()
