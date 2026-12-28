"""#3199: every squirrel climbs trunks that stand in Unreal.

The web's squirrels climb the site's trees (`treeFeet`) and, in the south home area, the south backdrop's woodland and
big trees (`southTreeFeet`); since #3199 the export puts the latter into the zone `vegetation` too. In Play In Editor on
the normal map this test takes each squirrel's baked climbs from the ground (`BP_LundenSquirrel`'s scare layer,
`squirrel-day:<name>` ClimbFrom, squirrel_scare.py `climbs`) and looks for a trunk foliage instance (`SM_Veg_trunk_*`,
build_vegetation.py) whose foot lies within REACH_CM horizontally of the climb's first key (no more than DROP_CM above
it), or, for a climb that starts on a limb (CROWN_CM or more above the foot), within CROWN_REACH_CM.
Every squirrel must have a trunk at every climb (the home-block trees of the courtyard and the green have no collision,
as on the web, so a line trace is no test there). Then the sky is set to the middle of one of Rödpälsen's climbs and,
with RHI, a picture shows it on its trunk in the south (Saved/SquirrelTrees3199/)."""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import capture_warm  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SquirrelTrees3199"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
REACH_CM = 200  # a climb starts at the bark (big trunks are ~85 cm in radius) plus the spiral's first step
DROP_CM = 150  # ... no lower than this under the trunk's foot
CROWN_CM, CROWN_REACH_CM = 300, 400  # a climb from a limb (idle in the crown, then up) starts this high, this far out
SOUTH = "Rödpälsen"

u.AutomationScheduler.set_latent_command_timeout(300)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


def trunk_feet(world):
    """Every trunk foliage instance's location (the foot: the web's trunk geometry starts at its origin)."""
    feet = []
    for ifa in u.GameplayStatics.get_all_actors_of_class(world, u.InstancedFoliageActor):
        for comp in ifa.get_components_by_class(u.InstancedStaticMeshComponent):
            mesh = comp.static_mesh
            if not mesh or not mesh.get_name().startswith("SM_Veg_trunk_"):
                continue
            for i in range(comp.get_instance_count()):
                feet.append(comp.get_instance_transform(i, True).translation)
    return feet


def picture(world, location, name, offset):
    view = one(world, "test:3199-camera")
    eye = location + offset
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, location + u.Vector(0, 0, 60)), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 55, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    yield from capture_warm.capture(component)  # #3372: a new view streams its Nanite pages first
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["squirrels"]
    south = next(r for r in spec["animals"] if r["name"] == SOUTH)
    sys.path.insert(0, str(TOOLS / "python"))
    import squirrel_scare  # noqa: E402  the same climbs BP_LundenSquirrel's scare layer holds
    loop = south["day"].get("loop") or {}
    pairs = [(a, b) for a, b in squirrel_scare.climbs(south["day"])
             if not loop or loop["start"] <= south["day"]["times"][a] < loop["start"] + loop["length"]] or squirrel_scare.climbs(south["day"])
    a, b = pairs[0]
    clock = (south["day"]["times"][a] + south["day"]["times"][b]) / 2
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not source_world:
        raise RuntimeError("Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": clock / 3600,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:3199-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "reachCm": REACH_CM, "hour": round(clock / 3600, 4), "trunks": {}}
    problems = []
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        yield from await_value(lambda: one(world, f"squirrel-day:{SOUTH}"), 30, "The squirrels did not stream")
        feet = yield from await_value(lambda: trunk_feet(world), 60, "No trunk foliage streamed")
        yield from seconds(world, 1.0)
        feet = trunk_feet(world)
        result["trunkInstances"] = len(feet)
        result["trunkFeet"] = [[round(f.x), round(f.y), round(f.z)] for f in feet]  # (#3350: for checking a climb offline)
        for row in spec["animals"]:
            day = one(world, f"squirrel-day:{row['name']}")
            if not day:
                problems.append(f"no squirrel-day:{row['name']}")
                continue
            pos = day.get_editor_property("Positions")
            starts = [pos[k] for k in day.get_editor_property("ClimbFrom")]

            def at_trunk(p):
                return any(math.hypot(p.x - f.x, p.y - f.y) <= (CROWN_REACH_CM if p.z - f.z >= CROWN_CM else REACH_CM)
                           and p.z - f.z > -DROP_CM for f in feet)

            near = [min(math.hypot(p.x - f.x, p.y - f.y) for f in feet) if feet else 1e9 for p in starts]
            ok = sum(at_trunk(p) for p in starts)
            result["trunks"][row["name"]] = {"home": row["home"], "withTrunk": ok, "climbs": len(starts),
                                             "worstCm": round(max(near), 1) if near else None}
            times = day.get_editor_property("Times")
            off = [{"cm": [round(p.x), round(p.y), round(p.z)], "season": int(times[k] // 86400), "hour": round(times[k] % 86400 / 3600, 3),
                    "nearestCm": round(n)} for k, p, n in zip(day.get_editor_property("ClimbFrom"), starts, near) if not at_trunk(p)]
            if off:
                result["trunks"][row["name"]]["off"] = off  # (#3350: the season of each one, as squirrels.py lays the days out)
            if not starts or ok < len(starts):
                problems.append(f"{row['name']} ({row['home']}): {ok}/{len(starts)} climbs at a trunk, worst {max(near, default=0):.0f} cm")
        u.log("LUNDEN_SQUIRREL_TREES " + json.dumps(result["trunks"], ensure_ascii=False))
        if RHI:
            animal = one(world, f"squirrel:{SOUTH}")
            yield from seconds(world, 1.0)
            at = animal.get_actor_location()
            result["southAt"] = [round(at.x), round(at.y), round(at.z)]
            yield from picture(world, at, "rodpalsen-on-its-trunk", u.Vector(420, -300, 60))
            yield from picture(world, at, "rodpalsen-grove", u.Vector(1500, -1100, 350))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_SQUIRREL_TREES_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_SQUIRREL_TREES_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
