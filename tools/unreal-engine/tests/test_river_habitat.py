"""#2665: what grows, lies and drifts in Höje å in the ordinary map: the web's stones, ribbon weed, lily pads, lily flowers and
blue mussels as instances at the web's places (every one of the export's), the pads and flowers only in their months, and the
drift's flecks on the water carried by the shared sky clock (the same flecks at the same hour, moving as the hour moves). The
pictures: a flowering lily patch from a park path and from the bank top, and the drift from the GC bridge, each with and without
the river's habitat, and the lily patch in January."""

import json
from pathlib import Path
import re
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png
import save_isolation

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "RiverHabitat2665"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
W, H, FOV = 960, 600, 40
HOUR = 13.0
KINDS = {"stones": "stone", "weeds": "weed", "lilies": "lily", "flowers": "flower", "mussels": "mussel"}
CALENDAR = "/Game/Lunden/Seasons/MPC_LundenVegetation.MPC_LundenVegetation"
CLOCK = "/Game/Lunden/Generated/river-habitat/MPC_LundenRiverHabitat.MPC_LundenRiverHabitat"


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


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
    """`count` s of the frozen PIE world: as many real frames (the world's own clock barely moves, see run)."""
    for _ in range(max(3, int(count * 30))):
        yield


def flat(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def kind_of(mesh, nodes):
    name = flat(mesh.get_name())
    for node, kind in sorted(((flat(n), k) for k, n in nodes.items()), key=lambda p: -len(p[0])):
        if name.endswith(node):
            return kind
    return None


def instance_transform(comp, i):
    r = comp.get_instance_transform(i, True)
    if isinstance(r, tuple):
        r = r[-1] if isinstance(r[-1], u.Transform) else r[0]
    return r


def components(world, nodes):
    """{kind: [instanced component, ...]} of the river habitat's foliage in the PIE world."""
    found = {}
    for ifa in u.GameplayStatics.get_all_actors_of_class(world, u.InstancedFoliageActor):
        for comp in ifa.get_components_by_class(u.InstancedStaticMeshComponent):
            kind = kind_of(comp.static_mesh, nodes) if comp.static_mesh else None
            if kind:
                found.setdefault(kind, []).append(comp)
    return found


def set_hour(world, hour):
    sky = one(world, "lunden:sky")
    sky.set_editor_properties({"Hour": hour})
    sky.call_method("UpdateSky")


def set_month(world, month):
    u.MaterialLibrary.set_scalar_parameter_value(world, u.load_asset(CALENDAR), "Month", float(month))


IGNORE = []


def trace(world, start, end):
    hit = u.SystemLibrary.line_trace_single(world, start, end, u.TraceTypeQuery.ECC_VISIBILITY, True, IGNORE, u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    return parts[5] if parts and parts[0] else None


STREAMED = {}
STREAM_TICKS = 90  # captures over this many ticks at a new view (the fence was whole after 90 in #2970)


def capture(world, eye, look, name):
    view = one(world, "test:2665-camera")
    angle = u.MathLibrary.find_look_at_rotation(eye, look)
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": FOV,
                                     "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn] + list(pawn.get_attached_actors()), "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    if STREAMED.get("view") != (eye.x, eye.y, eye.z, look.x, look.y, look.z):
        # #2970: Nanite streams a mesh's pages for a view only while the engine ticks. Captured in one tick, a new view
        # had only the root pages: the paddock fence's thin rails across the footpath view were all but missing.
        STREAMED["view"] = (eye.x, eye.y, eye.z, look.x, look.y, look.z)
        for _ in range(STREAM_TICKS):
            component.capture_scene()
            yield
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, W, H)
    pixels = u.RenderingLibrary.read_render_target(world, target)
    sample = [(c.r, c.g, c.b) for c in list(pixels)] if pixels else []
    return {"eyeCm": [eye.x, eye.y, eye.z], "yaw": angle.yaw, "pitch": angle.pitch, "horizontalFov": FOV}, sample


def changed(a, b, at=6):
    return sum(1 for p, q in zip(a, b) if max(abs(p[c] - q[c]) for c in range(3)) > at)


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverHabitat"]
    nodes = spec["nodes"]
    want = {KINDS[k]: [r["t"] for r in rows] for k, rows in list(spec["flora"].items()) + [("mussels", spec["mussels"])]}
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": HOUR,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2665-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "counts": {}, "views": []}
    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        found = yield from await_value(lambda: (lambda c: c if len(c) == len(want) else None)(components(world, nodes)), 60,
                                       "The river habitat's foliage did not stream in")
        # every instance of the export, at its place, with its material
        for kind, rows in want.items():
            comps = found[kind]
            places = {}
            for comp in comps:
                for i in range(comp.get_instance_count()):
                    t = instance_transform(comp, i)
                    places[(round(t.translation.x), round(t.translation.y), round(t.translation.z))] = t
            missing = [r for r in rows if (round(r[0]), round(r[1]), round(r[2])) not in places]
            need(len(places) == len(rows) and not missing,
                 f"{kind}: {len(places)} instances in the map, {len(rows)} in the export, {len(missing)} export places without one")
            worst = 0.0
            for r in rows:
                t = places[(round(r[0]), round(r[1]), round(r[2]))]
                s = t.scale3d
                worst = max(worst, abs(s.x - r[5]), abs(s.y - r[6]), abs(s.z - r[7]))
                yaw = (t.rotation.rotator().yaw - r[3] + 540) % 360 - 180
                need(abs(yaw) < 0.5, f"{kind}: an instance at {r[:3]} turned {yaw:.2f} degrees off the web's")
            need(worst < 1e-3, f"{kind}: an instance's scale is {worst:.4f} off the web's")
            material = comps[0].static_mesh.get_material(0)
            result["counts"][kind] = {"instances": len(rows), "components": len(comps), "material": material.get_name() if material else None}
        u.log("LUNDEN_RIVER_HABITAT_COUNTS " + json.dumps(result["counts"]))
        drift = one(world, "river-habitat:drift")
        clock = one(world, "river-habitat:clock")
        need(drift and clock, "The drift ribbon or its clock is missing")
        need(drift.static_mesh_component.static_mesh.get_material(0).get_name() == "M_LundenRiverDrift", "The drift ribbon lost its material")
        IGNORE[:] = [pawn]
        # the water's ripples, the crowns' sway and their shadows move with the world's time: freeze it, so that a picture
        # differs from the one before only by what the test changes (the sky hour that drives the drift is set directly)
        u.GameplayStatics.set_global_time_dilation(world, 0.0001)
        mpc = u.load_asset(CLOCK)
        set_hour(world, HOUR)
        yield from seconds(world, .3)
        got = u.MaterialLibrary.get_scalar_parameter_value(world, mpc, "Seconds")
        need(abs(got - HOUR * 3600) < 1, f"The drift clock reads {got} s, the sky {HOUR * 3600} s")
        result["clockSeconds"] = got
        set_month(world, 7)

        def stand(eye, look):
            d = u.Vector(eye.x - look.x, eye.y - look.y, 0)
            pawn.set_actor_location(eye + d * (150 / max(d.length(), 1)) - u.Vector(0, 0, 60), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(world, .15)

        def show(on):
            for comps in found.values():
                for comp in comps:
                    comp.set_visibility(on, False)
            drift.static_mesh_component.set_visibility(on, False)

        for v in spec["views"]:
            look = u.Vector(*v["lookCm"])
            eyes = [u.Vector(*e) for e in v["eyes"]]
            clear = [e for e in eyes if trace(world, e, look + u.Vector(0, 0, 10)) is None]
            row = {"view": v["kind"], "eyesClear": len(clear)}
            if not clear:
                u.log(f"LUNDEN_RIVER_HABITAT_BLOCKED {v['kind']}")
                result["views"].append(row)
                continue
            eye = clear[0]
            yield from stand(eye, look)
            if RHI:
                set_hour(world, HOUR)
                yield from seconds(world, .3)
                row["camera"], shown = yield from capture(world, eye, look, f"unreal-{v['kind']}")
                show(False)
                _, bare = yield from capture(world, eye, look, f"unreal-{v['kind']}-without")
                show(True)
                row["habitatPixels"] = changed(shown, bare)
                need(not shown or row["habitatPixels"] >= 40, f"{v['kind']}: the river's habitat does not show ({row['habitatPixels']} pixels change)")
                if v["kind"] == "bank":
                    # the flora alone (the drift hidden): its pixels in July, none in January (floraSeason)
                    drift.static_mesh_component.set_visibility(False, False)
                    _, flora = yield from capture(world, eye, look, "unreal-bank-flora")
                    set_month(world, 1)
                    yield from seconds(world, .2)
                    _, winter = yield from capture(world, eye, look, "unreal-bank-january-flora")
                    show(False)
                    _, winter_bare = yield from capture(world, eye, look, "unreal-bank-january-without")
                    set_month(world, 7)
                    yield from seconds(world, .2)
                    _, summer_bare = yield from capture(world, eye, look, "unreal-bank-flora-without")
                    show(True)
                    row["lilyPixels"], row["januaryPixels"] = changed(flora, summer_bare), changed(winter, winter_bare)
                    need(not flora or row["lilyPixels"] >= 40, f"No lily pads at the bank in July ({row['lilyPixels']} pixels)")
                    need(not winter or row["januaryPixels"] <= 10, f"The lily pads still show in January ({row['januaryPixels']} pixels)")
                    set_month(world, 1)
                    yield from seconds(world, .2)
                    yield from capture(world, eye, look, "unreal-bank-january")
                    set_month(world, 7)
                    yield from seconds(world, .2)
                if v["kind"] == "bridge":
                    # the same hour gives the same flecks; three seconds of the shared clock later they have moved downstream
                    set_hour(world, HOUR + 3 / 3600)
                    yield from seconds(world, .3)
                    _, later = yield from capture(world, eye, look, "unreal-bridge-later")
                    set_hour(world, HOUR)
                    yield from seconds(world, .3)
                    _, again = yield from capture(world, eye, look, "unreal-bridge-again")
                    row["movedPixels"], row["samePixels"] = changed(shown, later), changed(shown, again)
                    need(not shown or row["movedPixels"] >= 20, f"The flecks do not move with the clock ({row['movedPixels']} pixels)")
                    need(row["samePixels"] <= max(10, row["movedPixels"] // 5), f"The same hour shows other flecks ({row['samePixels']} pixels)")
            u.log("LUNDEN_RIVER_HABITAT_VIEW " + json.dumps(row))
            result["views"].append(row)
        need(any("camera" in r for r in result["views"]) or not RHI, "No view of the river habitat is clear")
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_HABITAT_PIE_OK " + json.dumps(result["counts"]))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
