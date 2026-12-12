"""#2707: another player swimming and diving in Höje å (src/ghosts.js swimProbe / sink, src/avatar.js swimAmt / strokeAmt / diveAmt).

The web sends nothing new for a swimmer: a figure whose feet are WALK.waterDepth or more under the river's surface where one
can swim is swimming (main.js `swim`), and its `c` (crouched) flag in the water is the dive (main.js: `c: player.crouched ||
!!player.swim?.dive`). BP_LundenPeer does the same on the rows it already gets (feet, `Crouch`):

  * SwimStep(Seconds), every tick after Advance: the local swim reach (measurements site.riverSwim, the only water a player
    swims in Unreal: river_swim.py) gives the water line at the feet and whether they are in it; the speed through the water
    is the figure's own motion less the river's current. The web's eases: SwimAmt at SWIM.avatar.ease, StrokeAmt (through
    the water faster than strokeSpeed) at 4/s, DiveAmt (Crouch in the water) at SWIM.dive.avatar.ease. They drive
    BP_LundenAvatar's SwimAmt / StrokeAmt / DiveAmt (ABP_LundenAvatar's swimming clips, swim-pose.mjs).
  * The sink (ghosts.js `sink`): the figure is lowered so the clips' water line (swim-pose.json, mixed as the clips are)
    meets the surface, a diver's head to SWIM.dive.eyeOverBed over its feet; the name tag goes with it.
  * Motion: in the water the legs do not walk and do not crouch (the web passes crouch 0 to a swimming figure).
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
POSE_FILE = REPO / "tools/unreal-engine/swim-pose.json"
MEASUREMENTS = PROJECT / "Import/measurements.json"
VARIABLES = {"Wet": pp.BOOL, "SwimAmt": pp.REAL, "StrokeAmt": pp.REAL, "DiveAmt": pp.REAL, "SwimDy": pp.REAL, "SwimWater": pp.REAL,
             "TagZ": pp.REAL, "ThroughCm": pp.REAL}
FUNCTIONS = ("SwimStep",)


def reach():
    """The local swim reach (export-river-swim.js), or None in a checkout without the imported world."""
    try:
        return json.loads(MEASUREMENTS.read_text(encoding="utf-8"))["site"]["riverSwim"]
    except (OSError, KeyError, ValueError):
        return None


def vec(g, values):
    return g.op("MakeVector", X=float(values[0]), Y=float(values[1]), Z=float(values[2]))


def ease(g, name, target, rate, seconds):
    """name += (target - name) * min(1, seconds * rate) (THREE.MathUtils.lerp with the web's frame factor)."""
    k = g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=seconds, B=float(rate)))
    g.set(name, g.op("Lerp", A=g.get(name), B=target, Alpha=k))


def install(bp, rig, rig_path, child_actor):
    """Adds SwimStep to BP_LundenPeer. `rig` is BP_LundenAvatar's class (None without the avatar), `child_actor` the peers
    builder's helper that casts the Figure's actor to it."""
    pp.variables(bp, VARIABLES)
    data, pose = reach(), json.loads(POSE_FILE.read_text(encoding="utf-8"))
    clips = {c["name"]: c["line"] * 100 for c in pose["clips"]}
    g, p = pp.function(bp, "SwimStep", [("Seconds", pp.REAL)])
    dt = p["Seconds"]
    feet = g.pure("Actor:K2_GetActorLocation")
    if data:
        start, end = data["startCm"], data["endCm"]
        down, cross = vec(g, data["downstream"]), vec(g, data["crossStream"])
        offset = g.op("Subtract_VectorVector", A=feet, B=vec(g, start))
        along = g.op("Dot_VectorVector", A=offset, B=down)
        across = g.op("Dot_VectorVector", A=offset, B=cross)
        span = ((end[0] - start[0]) * data["downstream"][0] + (end[1] - start[1]) * data["downstream"][1]
                + (end[2] - start[2]) * data["downstream"][2])
        water = g.op("Lerp", A=start[2], B=end[2], Alpha=g.op("Divide_DoubleDouble", A=along, B=span))
        g.set("SwimWater", water)
        z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=feet)
        inside = g.op("BooleanAND", A=g.op("InRange_FloatFloat", Value=along, Min=0.0, Max=span),
                      B=g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=across), B=float(data["wetHalfCm"])))
        under = g.op("Less_DoubleDouble", A=z, B=g.op("Subtract_DoubleDouble", A=g.get("SwimWater"), B=pose["probe"]["waterDepth"] * 100))
        g.set("Wet", g.op("BooleanAND", A=g.op("BooleanAND", A=inside, B=under), B=g.op("EqualEqual_IntInt", A=g.get("Pose"), B=0)))
        # the speed through the water: the figure's own motion over this step less the current (ghosts.js: vx -= wet.cx)
        step = g.op("Subtract_VectorVector", A=g.get("TargetFeet"), B=g.get("StartFeet"))
        cur = data["currentCmPerSec"]

        def through_axis(axis, d):  # this axis of the last row's step (the web sends five a second) less the current
            v = g.op("Multiply_DoubleDouble", A=g.pure("KismetMathLibrary:BreakVector", result=axis, InVec=step), B=5.0)
            return g.op("Subtract_DoubleDouble", A=v, B=float(d * cur))
        tx, ty = through_axis("X", data["downstream"][0]), through_axis("Y", data["downstream"][1])
        g.set("ThroughCm", g.op("Sqrt", A=g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=tx, B=tx),
                                                    B=g.op("Multiply_DoubleDouble", A=ty, B=ty))))
        through = g.get("ThroughCm")
        stroke = g.op("Greater_DoubleDouble", A=through, B=pose["strokeSpeed"] * 100)
    else:
        g.set("Wet", False)
        stroke = False
    wet = g.get("Wet")
    one = lambda flag: g.op("SelectFloat", A=1.0, B=0.0, bPickA=flag)
    ease(g, "SwimAmt", one(wet), pose["ease"]["swim"], dt)
    ease(g, "StrokeAmt", one(g.op("BooleanAND", A=wet, B=stroke)), pose["ease"]["stroke"], dt)
    ease(g, "DiveAmt", one(g.op("BooleanAND", A=wet, B=g.get("Crouch"))), pose["ease"]["dive"], dt)
    # the sink: the clips' water line as the clips are mixed, scaled with the figure (ghosts.js `sink`)
    st, dv, sa = g.get("StrokeAmt"), g.get("DiveAmt"), g.get("SwimAmt")
    top_line = g.op("Lerp", A=clips["tread"], B=clips["stroke"], Alpha=st)
    deep_line = g.op("Lerp", A=clips["diveTread"], B=clips["diveStroke"], Alpha=st)
    line = g.op("Lerp", A=top_line, B=deep_line, Alpha=dv)
    if rig:
        height = g.get("HeightScale", pp.class_path(rig_path), child_actor(g, rig))
        line = g.op("Multiply_DoubleDouble", A=line, B=height)
    z = g.pure("KismetMathLibrary:BreakVector", result="Z", InVec=g.pure("Actor:K2_GetActorLocation"))
    top = g.op("Subtract_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("SwimWater"), B=z), B=line)
    deep = g.op("FMin", A=top, B=g.op("Subtract_DoubleDouble", A=pose["probe"]["eyeOverBed"] * 100, B=line))
    dy = g.op("Multiply_DoubleDouble", A=sa, B=g.op("Lerp", A=top, B=deep, Alpha=dv))
    g.set("SwimDy", g.op("SelectFloat", A=dy, B=0.0, bPickA=g.op("Greater_DoubleDouble", A=sa, B=1e-3)))
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("Figure"), NewLocation=g.op("MakeVector", Z=g.get("SwimDy")),
          bSweep=False, bTeleport=True)
    g.run("SceneComponent:K2_SetRelativeLocation", g.get("NameTag"),
          NewLocation=g.op("MakeVector", Z=g.op("Add_DoubleDouble", A=g.get("TagZ"), B=g.get("SwimDy"))), bSweep=False, bTeleport=True)
    if rig:
        avatar = child_actor(g, rig)
        for name in ("SwimAmt", "StrokeAmt", "DiveAmt"):
            g.set(name, g.get(name), pp.class_path(rig_path), avatar)
