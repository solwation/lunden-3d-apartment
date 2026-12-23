"""#2965: the weekly shark in Höje å (river_shark.py, the web's #1769) on the sky's civil clock.

1. In the first daytime window on winter time, twice (300 s and 700 s into it), and in the first on summer time: the fin
   where the web's sharkAt has it (site.riverFish.shark.checks, from src/sharkswim.js; within TOL_CM), its base under the
   water line and its tip above it, the water surface over the bed there, the body under the water, the wake and a ring
   showing; pictures of the fin in the river (winter and summer).
2. Three hours before that window: no shark.
3. The launcher's rows (unreal/Launcher/SharedRiverFish.cs) say it was caught in this window: `rf-landed ... body` lays the
   carcass on the bank at the landing pose and the swimming shark is gone; the same row in the bones phase (the launcher's
   clock past SHARK.body s) shows the skeleton instead; picture of the skeleton; without the row it swims again.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "RiverShark2965"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
W, H, FOV = 640, 400, 40
TOL_CM = 5.0  # the fin against the web's sharkAt (the export's numbers are rounded to 1e-4; the node test finds < 0.5 cm)
HEADER = "1\tX\t10\t10\t7\t"
ZEROS = "\t".join(["0"] * 18)  # an `rfg` row: every fish in the river
EPOCH_MS = 1793491200000  # RIVER_FISH.epoch (s) in ms: the room's clock for the injected rows

u.AutomationScheduler.set_latent_command_timeout(600)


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
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 30, "The PIE world clock stalled")


IGNORE = []  # the player: the ground traces look past it


def ground(world, x, y, top):
    hit = u.SystemLibrary.line_trace_single(world, u.Vector(x, y, top), u.Vector(x, y, top - 5000), u.TraceTypeQuery.ECC_VISIBILITY,
                                            True, IGNORE, u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    return parts[5].z if parts and parts[0] else None


def capture(world, eye, look, name, hidden):
    view = one(world, "test:2965-camera")
    angle = u.MathLibrary.find_look_at_rotation(eye, look)
    view.set_actor_location_and_rotation(eye, angle, False, True)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    component.set_editor_properties({"texture_target": target, "fov_angle": FOV, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view] + hidden, "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, W, H)
    return {"eyeCm": [eye.x, eye.y, eye.z], "lookCm": [look.x, look.y, look.z], "fov": FOV}


@u.AutomationScheduler.add_latent_command
def run():
    fish = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["riverFish"]
    spec = fish.get("shark")
    need(spec and spec.get("version") == 1, "Export site.riverFish.shark first (#2965)")
    first = spec["checks"][0]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    need(sky, "The sky is missing from the normal player map")
    sky.set_editor_properties({"UseClock": False, "Year": first["year"], "Month": first["month"], "Day": first["day"],
                               "Hour": first["hour"], "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2965-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "toleranceCm": TOL_CM, "checks": [], "pictures": {}}
    problems = []

    def say(name, ok, **extra):
        result["checks"].append({"check": name, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_RIVER_SHARK {'ok' if ok else 'FAIL'} {name} {json.dumps(extra)}")
        if not ok:
            problems.append(name)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        shark = yield from await_value(lambda: one(world, "river-shark:controller"), 40, "The shark's controller did not stream")
        sky = one(world, "lunden:sky")
        parts = {k: shark.get_editor_property(k) for k in ("Fin", "Body", "Wake", "CarcassLeft", "CarcassRight", "Bones")}
        need(all(parts.values()), f"The shark lacks parts: {[k for k, v in parts.items() if not v]}")
        need(len(shark.get_editor_property("Starts")) == len(spec["windows"]["start"]), "The shark lost windows")
        for key, want in (("Fin", "M_LundenRiverShark"), ("Body", "M_LundenRiverFish"), ("Wake", "M_LundenRiverSharkWake"),
                          ("Bones", "M_LundenRiverShark")):
            material = parts[key].static_mesh.get_material(0)
            need(material and material.get_name() == want, f"The shark's {key} carries {material and material.get_name()}")

        def set_sky(c):
            sky.set_editor_properties({"Year": c["year"], "Month": c["month"], "Day": c["day"], "Hour": c["hour"]})
            sky.call_method("UpdateSky")

        def stand(at):
            pawn.set_actor_location(at, False, True)
            pawn.character_movement.stop_movement_immediately()

        hidden = [pawn] + list(pawn.get_attached_actors())  # (the player's figure out of the pictures)
        IGNORE[:] = hidden
        comps = list(pawn.get_components_by_class(u.ActorComponent))
        room = next(c for c in comps if c.get_class().get_name() == "BPC_LundenSharedRoom_C")
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now

        def packet(text):
            room.call_method("ReceiveShared", (HEADER + "\n" + text,))
            need(room.get_editor_property("Joined"), "The room component did not take the packet")

        # 1. the fin where the web has it
        for c in spec["checks"]:
            centre = u.Vector(*c["centreCm"])
            stand(u.Vector(centre.x, centre.y, centre.z + 900))
            set_sky(c)
            yield from seconds(world, .4)
            fin = parts["Fin"]
            at = fin.get_world_location()
            off = (at - u.Vector(*c["cm"])).length()
            water = shark.get_editor_property("Water")
            top = at.z + spec["finTopCm"]
            say(f"window {c['k']} at {c['u']} s: the fin at the web's place", shark.get_editor_property("Window") == c["k"]
                and shark.get_editor_property("Swimming") and fin.is_visible() and off < TOL_CM, offCm=round(off, 2),
                window=shark.get_editor_property("Window"), civil=shark.get_editor_property("Civil"))
            say(f"window {c['k']} at {c['u']} s: base under and tip over the water", abs(water - c["waterCm"]) < 1 and at.z < water < top - 30,
                baseCm=round(at.z, 1), waterCm=round(water, 1), tipCm=round(top, 1))
            body = parts["Body"]
            say(f"window {c['k']} at {c['u']} s: the body under the water", body.is_visible()
                and body.get_world_location().z + spec["bodyTopCm"] <= water, bodyCm=round(body.get_world_location().z, 1))
            yaw = fin.get_world_rotation().yaw + 90
            turn = abs(((yaw - c["headingDeg"]) % 360 + 540) % 360 - 180)
            say(f"window {c['k']} at {c['u']} s: heading as the web's (within its sway)", turn < 5, turnDeg=round(turn, 2))
            surface, bed = ground(world, at.x, at.y, water + 300), ground(world, at.x, at.y, water - 2)
            say(f"window {c['k']} at {c['u']} s: open water at the fin (the water surface over it, the bed under it)", surface is not None
                and abs(surface - water) < 3 and bed is not None and bed < water - 20, surfaceCm=surface and round(surface, 1), bedCm=bed and round(bed, 1))
            rings = [r for r in shark.get_editor_property("Rings") if r.is_visible()]
            say(f"window {c['k']} at {c['u']} s: the wake and a ring", parts["Wake"].is_visible() and len(rings) >= 1, rings=len(rings))
            if RHI and c is not first:  # (the second winter instant and the summer one, from the water ahead of the shark)
                look = u.Vector(at.x, at.y, water)
                heading = u.MathLibrary.get_forward_vector(u.Rotator(0, 0, c["headingDeg"]))
                eye = look + heading * 700 + u.Vector(0, 0, 160) + u.Vector(-heading.y, heading.x, 0) * 250
                stand(u.Vector(at.x - heading.x * 3000, at.y - heading.y * 3000, water + 900))  # (the player out of the picture)
                yield from seconds(world, .3)
                name = "shark-fin-summer" if c["month"] in (5, 6, 7, 8) else "shark-fin-winter"
                result["pictures"][name] = capture(world, eye, look, name, hidden)
        # 2. outside every window
        o = spec["outside"]
        set_sky(o)
        yield from seconds(world, .3)
        say("three hours before the window: no shark", shark.get_editor_property("Window") == -1 and not parts["Fin"].is_visible()
            and not parts["Body"].is_visible(), window=shark.get_editor_property("Window"))
        # 3. caught in this window: the carcass, then the skeleton, on the bank
        set_sky(first)
        centre, n, hw = u.Vector(*first["centreCm"]), first["normal"], first["halfWidthM"]
        x, y = centre.x + n[0] * (hw + 4.0) * 100, centre.y + n[1] * (hw + 4.0) * 100
        z = ground(world, x, y, centre.z + 1500)
        need(z is not None, "No ground on the bank for the landing")
        yaw = 35.0
        stand(u.Vector(x, y, z + 900))
        caught_ms = EPOCH_MS + 1000 * (7 * 24 * 3600 * first["k"])  # (only the window number and the phase matter to the game)
        landing = f"{x:.2f}\t{y:.2f}\t{z:.2f}\t{yaw:.2f}"
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{caught_ms + 60000}\t1\tok\nrf-landed\t{first['k']}\t{caught_ms}\tbody\t{landing}")
        yield from seconds(world, .8)
        left, right = parts["CarcassLeft"], parts["CarcassRight"]
        carcass = right if right.is_visible() else left
        off = (carcass.get_world_location() - u.Vector(x, y, z)).length()
        say("caught: the carcass on the bank", carcass.is_visible() and not (left.is_visible() and right.is_visible())
            and not parts["Bones"].is_visible() and off < 1 and abs(carcass.get_world_rotation().yaw - yaw) < 0.5,
            offCm=round(off, 2), side="right" if carcass is right else "left", away=shark.get_editor_property("Away"))
        say("caught: the swimming shark is gone for the window", not shark.get_editor_property("Swimming") and not parts["Fin"].is_visible()
            and not parts["Body"].is_visible() and shark.get_editor_property("Window") == first["k"])
        bones_ms = caught_ms + (spec["bodyS"] + 60) * 1000
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{bones_ms}\t1\tok\nrf-landed\t{first['k']}\t{caught_ms}\tbones\t{landing}")
        yield from seconds(world, .8)
        bones = parts["Bones"]
        off = (bones.get_world_location() - u.Vector(x, y, z)).length()
        say("past the body phase: the skeleton instead", bones.is_visible() and not left.is_visible() and not right.is_visible() and off < 1,
            offCm=round(off, 2))
        if RHI:
            look = u.Vector(x, y, z + 20)
            stand(u.Vector(x + 3000, y, z + 900))
            yield from seconds(world, .3)
            result["pictures"]["bones"] = capture(world, look + u.Vector(-260, -180, 230), look, "shark-skeleton", hidden)
        packet(f"rfg\t{ZEROS}\nrf-shark\t1754\t0\t{bones_ms}\t1\tok")
        yield from seconds(world, .8)
        say("without the row: nothing on the bank, the shark swims again", not bones.is_visible() and not left.is_visible()
            and not right.is_visible() and shark.get_editor_property("Swimming") and parts["Fin"].is_visible())
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIVER_SHARK_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_RIVER_SHARK_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_RIVER_SHARK_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
