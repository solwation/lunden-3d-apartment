"""#2611: the wet ground of BP_LundenSky and the LundenWet materials against the web's src/wetground.js, headless in the editor.

    run-python.ps1 tools/unreal-engine/tests/wet_ground_check.py

Needs build_lighting.py (StepWet, MPC_LundenWeather.WetPool) and build_materials.py (LundenWet on M_LundenTiled and
M_LundenGravel, WetKind on the instances). In the generated lighting level (not saved):
1. steps: runs the sky's StepWet over every step of tools/unreal-engine/tests/fixtures/wet-2611.json (a downpour, light rain,
   drying at night, in the sun and in warmth, a short shower, a cold afternoon, tiny steps, seeded random weather) from a dry
   start, each from Unreal's own previous state, and compares the film and the puddles with the web's;
2. course: from soaked (film and puddles 1) dries in 0.01 h steps in the sun and at night until the film is gone and compares
   the hours with the web's (the time course of the drying);
3. publish: UpdateSky writes the sky's Wet and Pool to MPC_LundenWeather's Wet and WetPool;
4. kinds: every wet instance carries the WetKind of its web class (material-map.json), the sheltered patio paving and the
   indoor tiles none, and the two ground masters end in the current LundenWet step;
5. ripple (#2799): runs the sky's StepRipple over the fixture's `ripple` steps (src/wetground.js rippleStep: a shower eases
   in, eases out to exactly 0, hail and snow ring nothing, dry ground stops it at once, no time no change, seeded random
   steps) and checks that UpdateSky publishes Ripple and that the masters' normal is the current LundenWetRipple (with
   the Ripple, clock and camera inputs), which LundenWetSky reflects the sky in.
Writes Saved/wet-ground-result.json and logs LUNDEN_WET_GROUND_TEST_OK.
"""
import json
from pathlib import Path
import sys

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import wet_ground  # noqa: E402

FIXTURE = json.loads((REPO / "tools/unreal-engine/tests/fixtures/wet-2611.json").read_text(encoding="utf-8"))
TABLE = json.loads((REPO / "tools/unreal-engine/material-map.json").read_text(encoding="utf-8"))
LEVEL = "/Game/Lunden/Generated/Lighting/Level_lighting"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
TOL = 1e-5
COURSE_TOL = 0.0101  # one 0.01 h step (the float sum of the steps can land either side of the last one)

failures, rows = [], []


def check(ok, text):
    if not ok:
        failures.append(text)
        u.log_error("WET_GROUND_FAIL " + text)


def near(a, b, text, tol=TOL):
    check(abs(a - b) <= tol, f"{text}: {a} != {b}")


world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
sky = next(a for a in actors.get_all_level_actors() if a.actor_has_tag("lunden:sky"))
mpc = u.load_asset(MPC)
sky.set_editor_property("UseClock", False, u.PropertyAccessChangeNotifyMode.NEVER)


def step(wet, pool, s):
    got = sky.call_method(wet_ground.FUNCTION, (wet, pool, s["dh"], s["falling"], s["daylight"], s["overcast"], s["temp"]))
    return float(got[0]), float(got[1])


# 1. the steps, each from Unreal's own previous state
wet = pool = 0.0
worst = 0.0
for i, s in enumerate(FIXTURE["steps"]):
    wet, pool = step(wet, pool, s)
    near(wet, s["wet"], f"step {i} film {s}")
    near(pool, s["pool"], f"step {i} puddles {s}")
    worst = max(worst, abs(wet - s["wet"]), abs(pool - s["pool"]))
    rows.append({"i": i, "dh": s["dh"], "falling": s["falling"], "webWet": s["wet"], "webPool": s["pool"], "wet": wet, "pool": pool})
pooled = sum(r["pool"] > 0 for r in rows)
damp = sum(0 < r["wet"] < 1 for r in rows)
check(len(rows) >= 200 and pooled >= 50 and damp >= 50, f"fixture too small: {len(rows)} steps, {pooled} with puddles, {damp} damp")


# 2. the drying course from soaked
def dry_time(daylight, overcast, temp):
    w, p, t = 1.0, 1.0, 0.0
    s = {"dh": 0.01, "falling": 0.0, "daylight": daylight, "overcast": overcast, "temp": temp}
    while w > 0 and t < 48:
        w, p = step(w, p, s)
        t += 0.01
    return t


course = {"sunHours": dry_time(1.0, 0.1, 18.0), "nightHours": dry_time(0.0, 0.8, 6.0)}
near(course["sunHours"], FIXTURE["course"]["sunHours"], "drying in the sun (h)", COURSE_TOL)
near(course["nightHours"], FIXTURE["course"]["nightHours"], "drying at night (h)", COURSE_TOL)

# 3. UpdateSky publishes the film and the puddles
for name, value in (("Wet", 0.6), ("Pool", 0.35), ("Rain", 0.0), ("Snow", 0.0)):
    sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
sky.call_method("UpdateSky")
near(u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "Wet"), 0.6, "MPC Wet")
near(u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "WetPool"), 0.35, "MPC WetPool")
sky.set_editor_property("Ripple", 0.7, u.PropertyAccessChangeNotifyMode.NEVER)  # #2799
sky.call_method("UpdateSky")
near(u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "Ripple"), 0.7, "MPC Ripple")
for name in ("Wet", "Pool", "Ripple"):
    sky.set_editor_property(name, 0.0, u.PropertyAccessChangeNotifyMode.NEVER)
sky.call_method("UpdateSky")

# 4. the kinds on the instances and the masters' wet step
kinds = {}
for path, spec in sorted(TABLE["materials"].items()):
    if spec.get("parent") != "/Game/Lunden/Materials/M_LundenTiled":
        continue
    mi = u.load_asset(path)
    check(mi is not None, f"{path} is not built")
    if mi is None:
        continue
    want = float(spec.get("params", {}).get("WetKind", 0))
    got = u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, "WetKind")
    near(got, want, f"{path} WetKind")
    kinds[path.rsplit("/", 1)[1]] = got
check(kinds.get("MI_LundenPatioPaving") == 0 and kinds.get("MI_LundenExposedPatioPaving") == 2,
      f"the sheltered patio paving must stay dry and the exposed one get wet: {kinds}")
check(sum(v > 0 for v in kinds.values()) >= 12, f"too few wet instances: {kinds}")
for path in ("/Game/Lunden/Materials/M_LundenTiled", "/Game/Lunden/Materials/M_LundenGravel"):
    m = u.load_asset(path)
    rgb = u.MaterialEditingLibrary.get_material_property_input_node(m, u.MaterialProperty.MP_BASE_COLOR)
    src = (u.MaterialEditingLibrary.get_inputs_for_material_expression(m, rgb) or [None])[0]
    check(isinstance(src, u.MaterialExpressionCustom) and src.get_editor_property("description") == wet_ground.DESCRIPTION
          and src.get_editor_property("code").splitlines() == wet_ground.hlsl().splitlines(), f"{path}: no current LundenWet step")

# 5. #2799: StepRipple over the fixture's steps, each from Unreal's own previous answer
ripple, ripple_worst, ripple_rows = 0.0, 0.0, []
for i, r in enumerate(FIXTURE["ripple"]):
    # the sky's Rain carries rain and hail (Hail set for hail) and is 0 while it snows or nothing falls
    rain = r["rain"] if r["kind"] in ("rain", "hail") else 0.0
    ripple = float(sky.call_method(wet_ground.RIPPLE_FUNCTION, (ripple, rain, r["kind"] == "hail", r["on"], r["dt"])))
    near(ripple, r["ripple"], f"ripple step {i} {r}")
    ripple_worst = max(ripple_worst, abs(ripple - r["ripple"]))
    ripple_rows.append({"i": i, **r, "unreal": ripple})
check(any(r["ripple"] == 0 and r["on"] and r["kind"] is None and r["dt"] > 0 for r in FIXTURE["ripple"][20:100]), "the fixture never eases out to 0")
for path in ("/Game/Lunden/Materials/M_LundenTiled", "/Game/Lunden/Materials/M_LundenGravel"):
    m = u.load_asset(path)
    mel = u.MaterialEditingLibrary
    shown = mel.get_material_property_input_node(m, u.MaterialProperty.MP_EMISSIVE_COLOR)
    sky_node = (mel.get_inputs_for_material_expression(m, shown) or [None])[0]
    check(isinstance(sky_node, u.MaterialExpressionCustom) and sky_node.get_editor_property("code").splitlines() == wet_ground.sky_hlsl().splitlines(),
          f"{path}: no current LundenWetSky")
    tangent = mel.get_material_property_input_node(m, u.MaterialProperty.MP_NORMAL)
    ring = (mel.get_inputs_for_material_expression(m, tangent) or [None])[0] if isinstance(tangent, u.MaterialExpressionTransform) else None
    ok = isinstance(ring, u.MaterialExpressionCustom) and ring.get_editor_property("code").splitlines() == wet_ground.ripple_node_hlsl().splitlines()
    check(ok, f"{path}: the normal is not the current LundenWetRipple (World -> Tangent)")
    if ok:
        pins = dict(zip(mel.get_material_expression_input_names(ring), mel.get_inputs_for_material_expression(m, ring)))
        clock = pins.get("RainTime")
        check(isinstance(pins.get("Ripple"), u.MaterialExpressionCollectionParameter)
              and str(pins["Ripple"].get_editor_property("parameter_name")) == "Ripple", f"{path}: Ripple is not the weather collection's")
        check(isinstance(clock, u.MaterialExpressionTime) and clock.get_editor_property("override_period")
              and abs(clock.get_editor_property("period") - wet_ground.RIPPLES["wrap"]) < 1e-6, f"{path}: the rings' clock does not wrap at RAIN_RIPPLES.wrap")
        check(isinstance(pins.get("EyeCm"), u.MaterialExpressionCameraPositionWS), f"{path}: EyeCm is not the camera position")
        if isinstance(sky_node, u.MaterialExpressionCustom):
            sky_pins = dict(zip(mel.get_material_expression_input_names(sky_node), mel.get_inputs_for_material_expression(m, sky_node)))
            check(sky_pins.get("Bent") == ring, f"{path}: LundenWetSky does not reflect the sky in the rings' normal")

out = PROJECT / "Saved/wet-ground-result.json"
out.write_text(json.dumps({"course": course, "webCourse": FIXTURE["course"], "kinds": kinds, "steps": rows, "ripple": ripple_rows,
                          "failures": failures},
                          indent=1), encoding="utf-8")
u.log(f"LUNDEN_WET_GROUND_TEST steps={len(rows)} pooled={pooled} damp={damp} worst={worst:.2e} "
      f"sun={course['sunHours']:.2f}h night={course['nightHours']:.2f}h ripple={len(ripple_rows)} rippleWorst={ripple_worst:.2e} "
      f"failures={len(failures)} result={out}")
if failures:
    raise RuntimeError(f"{len(failures)} wet ground checks failed: {failures[:5]}")
u.log("LUNDEN_WET_GROUND_TEST_OK")
