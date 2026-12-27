"""#2946: the squirrels follow a web leader's shared squirrels (squirrel_share.py) and return to the baked day.

The test is the launcher here: it feeds BPC_LundenSharedRoom packets with a `sq` row (unreal/Launcher/SharedSquirrels.cs
writes them; SharedSquirrelsTests drives that side through a local Worker with a web leader) and checks one squirrel:
it jumps to the leader's pose when far from it, glides to the next (squirrelsync.js tick), plays the row's clip at its
rate with the nose-up roll, an animal the row has no pose for stays on its baked day, and when the row stops following
(no leader, or out of the room) the squirrel is back on its baked day. The first squirrel tells the launcher whether
the player is near (TellNear). #2947: the launcher's `sq-carry <animal> mouth|paws` row shows the nut in that squirrel's
mouth (ahead of the body at the head) or between its paws while it eats (squirrel_carry.py), and hides it without the
row. #3350: told it leads for somebody (the row's lead 2), the first squirrel reports every squirrel's pose as it plays
here (ReportLead: place, yaw, roll, clip or -1 hidden, rate, ground, nearest player in m, in Index order); with lead 1 (alone)
it reports nothing. With RHI: pictures of the followed squirrel."""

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
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SquirrelShare2946"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
HEADER = "1\tX\t10\t10\t7\t"

u.AutomationScheduler.set_latent_command_timeout(300)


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


def row(poses, follow=1, lead=0):
    """The launcher's `sq` row: follow lead on + 10 x 7 cells (poses: index -> [x y z yaw roll clip rate])."""
    cells = ["sq", str(follow), str(lead), "1"]
    for i in range(10):
        cells += [f"{v:g}" for v in poses[i]] if i in poses else ["-"] * 7
    return "\t".join(cells)


def picture(world, location, yaw, name, near=False):
    view = one(world, "test:2946-camera")
    heading = math.radians(yaw)
    forward = u.Vector(math.cos(heading), math.sin(heading), 0)
    side = u.Vector(-forward.y, forward.x, 0)
    eye = location + (forward * 75 + side * 120 + u.Vector(0, 0, 35) if near else forward * 40 + side * 160 + u.Vector(0, 0, 45))
    aim = location + (side * 15 + u.Vector(0, 0, 14) if near else u.Vector(0, 0, 8))
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, aim), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    pawn = u.GameplayStatics.get_player_character(world, 0)
    component.set_editor_properties({"texture_target": target, "fov_angle": 40, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view, pawn], "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)
    return {"eyeCm": [eye.x, eye.y, eye.z]}


def on_segment(p, a, b):
    ab, ap = b - a, p - a
    k = 0 if ab.length() < 1e-6 else max(0, min(1, ap.dot(ab) / ab.dot(ab)))
    return (a + ab * k - p).length()


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["squirrels"]
    names = spec["clipNames"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2946-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": []}
    problems = []

    def say(name, ok, **extra):
        result["checks"].append({"check": name, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_SQUIRREL_SHARE {'ok' if ok else 'FAIL'} {name} {json.dumps(extra)}")
        if not ok:
            problems.append(name)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        days = []
        for i, r in enumerate(spec["animals"]):
            animal = yield from await_value(lambda: one(world, f"squirrel:{r['name']}"), 30, f"Squirrel {r['name']} did not stream")
            day = one(world, f"squirrel-day:{r['name']}")
            need(day and day.get_editor_property("Index") == i, f"Squirrel {r['name']} lacks its index {i}")
            animal.skeletal_mesh_component.set_editor_property(
                "visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            days.append((day, animal))
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        room = comps["BPC_LundenSharedRoom_C"]
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now
        control = u.GameplayStatics.get_player_controller(world, 0)

        def packet(text, joined=True):
            room.call_method("ReceiveShared", (text if joined else "1\t\t-1\t-1\t7\t",))
            need(room.get_editor_property("Joined") == joined, "The room component did not take the packet")

        # the player stands on open ground (the squirrel 0's baked place at 13:00 may be up a tree: stand at the player start)
        feet = pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())
        day0, animal0 = days[0]
        day1, animal1 = days[1]
        here = feet + u.Vector(300, 0, 0)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_location(), here))
        # 1. The web leader's squirrel 0 runs on the ground in front of the player; squirrel 1 has no pose (nobody near it).
        run_pose = [here.x, here.y, here.z, 90, 0, names.index("run"), 1.5]
        packet(HEADER + "\n" + row({0: run_pose}))
        yield from seconds(world, .5)
        at = animal0.get_actor_location()
        say("jumps to the leader's pose", (at - here).length() < 3 and day0.get_editor_property("Shared"), offCm=(at - here).length())
        figure = animal0.skeletal_mesh_component
        rates = day0.get_editor_property("ClipRates")  # (#2954: the controller's clip rate for the look's AnimBlueprint)
        say("plays the row's clip at its rate", day0.get_editor_property("ActiveClip") == names.index("run")
            and day0.get_editor_property("ShowClip") == names.index("run") and abs(rates[names.index("run")] - 1.5) < 1e-3,
            rate=rates[names.index("run")])
        say("turns to the row's yaw", abs(((animal0.get_actor_rotation().yaw - 90) + 180) % 360 - 180) < 1, yaw=animal0.get_actor_rotation().yaw)
        say("an animal without a pose keeps its day", not day1.get_editor_property("Shared"))
        say("not hidden while followed", not animal0.get_editor_property("hidden"))
        if RHI:
            result["runPicture"] = picture(world, at, 90, "1-followed-run")
        # 2. The next pose 1 m on: it glides there (squirrelsync.js tick), not in one step.
        on = here + u.Vector(0, 100, 0)
        packet(HEADER + "\n" + row({0: [on.x, on.y, on.z, 90, 0, names.index("run"), 1.5]}))
        before = animal0.get_actor_location()
        yield from await_value(lambda: (animal0.get_actor_location() - before).length() > .5, 10, "The followed squirrel did not move on")
        mid = (animal0.get_actor_location() - on).length()  # (its first step: part of the way, as long as the frame was)
        yield from seconds(world, 1.0)
        end = (animal0.get_actor_location() - on).length()
        say("glides to the next pose", .5 < mid < 99 and end < 2, midCm=mid, endCm=end, frameS=u.GameplayStatics.get_world_delta_seconds(world))
        # 2b. #2947: the leader's squirrel 0 carries a nut: in its mouth while it runs, between its paws while it eats.
        zone = spec["animals"][0]["zone"]
        scale = spec["animals"][0]["scale"]

        def nut_local():
            root = day0.get_editor_property("NutRoot")
            if not root:
                return None, None
            return root, figure.get_world_transform().inverse_transform_location(root.get_world_location())

        def socket_local(bone):
            return figure.get_world_transform().inverse_transform_location(figure.get_socket_location(bone))

        def nut_visible():
            root = day0.get_editor_property("NutRoot")
            parts = day0.get_editor_property("NutParts")
            return bool(root) and root.is_visible() and len(parts) == 3 and all(p.is_visible() for p in parts)

        packet(HEADER + "\n" + row({0: [on.x, on.y, on.z, 90, 0, names.index("run"), 1.5]}) + "\nsq-carry\t0\tmouth")
        yield from seconds(world, .5)
        root, local = nut_local()
        head = socket_local(f"{zone}-Joint_Head")
        rest = day0.get_editor_property("RootMove")
        say("the carry row shows the nut in the mouth", day0.get_editor_property("Carry") == 1 and nut_visible() and local is not None
            and abs(local.x) < 3 and 15 < local.y - rest.y + day0.get_editor_property("HaunchCm") < 28 and 6 < local.z - rest.z < 16,
            carry=day0.get_editor_property("Carry"), local=[local.x, local.y, local.z] if local else None,
            rootMove=[rest.x, rest.y, rest.z], head=[head.x, head.y, head.z],
            headGapCm=(local - head).length() * scale if local else None)
        say("the nut is at the head", local is not None and (local - head).length() * scale < 12 and local.y > head.y,
            headGapCm=(local - head).length() * scale if local else None)
        say("another squirrel carries nothing", day1.get_editor_property("Carry") == 0 and not day1.get_editor_property("NutShown"))
        if RHI:
            result["mouthPicture"] = picture(world, animal0.get_actor_location(), 90, "3-nut-in-the-mouth", near=True)
        packet(HEADER + "\n" + row({0: [on.x, on.y, on.z, 90, -30.1, names.index("eat"), 1]}) + "\nsq-carry\t0\tpaws")
        yield from seconds(world, 1.0)
        root, local = nut_local()
        mid = (socket_local(f"{zone}-Joint_Paw_L") + socket_local(f"{zone}-Joint_Paw_R")) * 0.5
        lift = local - mid if local else None
        size = root.get_editor_property("relative_scale3d").x if root else 0
        say("eating, the nut is between the paws", day0.get_editor_property("Carry") == 2 and nut_visible() and lift is not None
            and abs(lift.x) < .5 and abs(lift.y - 1.0) < .5 and abs(lift.z - 1.2) < .5 and abs(size - .7) < 1e-3,
            lift=[lift.x, lift.y, lift.z] if lift else None, size=size)
        if RHI:
            result["pawsPicture"] = picture(world, animal0.get_actor_location(), 90, "4-nut-in-the-paws", near=True)
        packet(HEADER + "\n" + row({0: [on.x, on.y, on.z, 90, 0, names.index("idle"), 1]}))
        yield from seconds(world, .5)
        say("without the row the nut is gone", day0.get_editor_property("Carry") == 0 and not day0.get_editor_property("NutShown")
            and not day0.get_editor_property("NutRoot").is_visible())
        # 3. Sitting up in the leader's scan (rise): the nose-up roll, the idle clip.
        packet(HEADER + "\n" + row({0: [on.x, on.y, on.z, 30, -30.1, names.index("idle"), 1]}))
        yield from seconds(world, 1.0)
        rot = animal0.get_actor_rotation()
        say("sits up with the row's roll", abs(rot.roll + 30.1) < 1 and day0.get_editor_property("ActiveClip") == names.index("idle")
            and abs(((rot.yaw - 30) + 180) % 360 - 180) < 2, roll=rot.roll, yaw=rot.yaw)
        if RHI:
            result["sitPicture"] = picture(world, animal0.get_actor_location(), 30, "2-followed-sitting-up")
        # 4. TellNear: the first squirrel measures the nearest squirrel to the player (it is 3 m off now)
        yield from seconds(world, 1.2)
        near_cm = day0.get_editor_property("NearCm")
        nearest = min(u.Vector(a.get_actor_location().x - pawn.get_actor_location().x, a.get_actor_location().y - pawn.get_actor_location().y, 0).length()
                      for _, a in days)
        say("the first squirrel says the player is near", day0.get_editor_property("Near") and abs(near_cm - nearest) < 60,
            nearCm=near_cm, nearestCm=nearest)
        # #3350: it also offers the launcher the places of the player's own nuts (site.squirrels.nuts), out of snow
        text = str(day0.get_editor_property("NutsText"))
        cells = text.split("\t") if text else []
        nuts = spec.get("nuts") or {}
        say("the first squirrel offers its own nuts' places", len(cells) == 1 + 3 * (len(nuts.get("preferred", [])) + len(nuts.get("spots", [])))
            and cells[0] == str(len(nuts.get("preferred", []))) and day0.get_editor_property("NutsSent") >= 1
            and day0.get_editor_property("NutsActive"), places=(len(cells) - 1) // 3, sent=day0.get_editor_property("NutsSent"))
        # 5. The leader is gone (follow 0): the baked day again, at the hour's place and clip.
        packet(HEADER + "\n" + row({0: run_pose}, follow=0))
        yield from seconds(world, .5)
        key = day0.get_editor_property("Key")
        positions = day0.get_editor_property("Positions")
        back = on_segment(animal0.get_actor_location(), positions[key], positions[min(key + 1, len(positions) - 1)])
        say("back on the baked day", not day0.get_editor_property("Shared") and back < 2, offBakedCm=back, key=key)
        # 5b. #3350: alone the silent leader reports nothing; leading for somebody it reports all its squirrels.
        packet(HEADER + "\n" + row({}, follow=0, lead=1))
        before = day0.get_editor_property("Reports")
        yield from seconds(world, 1.2)
        say("a silent solo leader reports nothing", day0.get_editor_property("Reports") == before)
        packet(HEADER + "\n" + row({}, follow=0, lead=2))
        yield from seconds(world, 1.2)
        cells = [str(c) for c in day0.get_editor_property("Report")]
        reports = day0.get_editor_property("Reports") - before
        bad = []
        for i, (d, a) in enumerate(days):
            c = cells[i * 9:(i + 1) * 9]
            at, turn = a.get_actor_location(), a.get_actor_rotation()
            hidden = d.get_editor_property("Snow") or (not d.get_editor_property("Off") and not d.get_editor_property("Out"))
            clip = -1 if hidden else d.get_editor_property("ActiveClip")
            near = min(math.hypot(at.x - pawn.get_actor_location().x, at.y - pawn.get_actor_location().y) / 100, 1e9)
            ok = (len(c) == 9 and all(c) and math.dist([float(v) for v in c[:3]], [at.x, at.y, at.z]) < 60
                  and abs(((float(c[3]) - turn.yaw) + 180) % 360 - 180) < 20 and int(c[5]) == clip and c[7] in ("0", "1")
                  and abs(float(c[8]) - near) < 2)
            if not ok:
                bad.append({"i": i, "cells": c, "at": [at.x, at.y, at.z], "yaw": turn.yaw, "clip": clip, "nearM": near})
        say("leading for somebody it reports every squirrel as it plays", reports >= 1 and len(cells) == 90 and not bad,
            reports=reports, bad=bad[:3], first=cells[:9])
        result["report"] = cells
        # 6. Following again, then out of the room: the baked day too.
        packet(HEADER + "\n" + row({0: run_pose}))
        yield from seconds(world, .5)
        say("follows again", day0.get_editor_property("Shared") and (animal0.get_actor_location() - here).length() < 3)
        packet("", joined=False)
        yield from seconds(world, .5)
        say("out of the room: the baked day", not day0.get_editor_property("Shared"))
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_SQUIRREL_SHARE_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_SQUIRREL_SHARE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_SQUIRREL_SHARE_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
