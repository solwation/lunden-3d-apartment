"""#2613: take, hold and put down the TV remote and the basketball in Play In Editor on L_Lunden, with injected E presses.

Takes the remote off the coffee table, checks its pose in the view (interaction.carry), that a second thing is refused, puts
it home, on another grid point of the table and on the bare floor, and takes it again from each. The basketball upstairs: taken,
home, floor, taken again. No rug is hit. #2619: while a thing is held the arm and hand (hand_arm.py) show its exported
mesh at its exported poses in the camera's frame, and hide when it is put down. Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_hand
Writes Saved/Hand2613/result.json; logs LUNDEN_HAND_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402  #2311: start without the player's save file

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Hand2613"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:hand-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def picture(game, name):
    """The player's own view to Saved/Hand2613/<name>.png (1280x720)."""
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = u.GameplayStatics.get_all_actors_with_tag(game, "test:hand-capture")[0]
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = actor.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    # #2619: the player's own figure stays out of the picture, the arm and hand (the player's components on the camera) in
    hand = [p for p in hand_parts(pawn)]
    hidden = [c for c in pawn.get_components_by_class(u.PrimitiveComponent) if c not in hand]
    for c in hidden:
        comp.hide_component(c)
    # (the player's figure for the mirror is visible in scene captures only, BP_LundenAvatar; the real view never shows it)
    avatars = list(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")))
    for field, value in {"hidden_actors": [*pawn.get_attached_actors(True, True), *avatars], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": player_view.capture_fov(camera, target),
                         "always_persist_rendering_state": True, "override_custom_near_clipping_plane": True,
                         "custom_near_clipping_plane": 10.0}.items():  # (#2619: the engine's own near plane, so the arm shows)
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")
    at, rot = camera.get_camera_location(), camera.get_camera_rotation()
    return {"unreal": [round(v, 1) for v in (at.x, at.y, at.z)], "yaw": round(rot.yaw, 2), "pitch": round(rot.pitch, 2),
            "fov": round(camera.get_fov_angle(), 2)}


def hand_parts(pawn):
    comp = next(x for x in pawn.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenHand_C")
    out = list(comp.get_editor_property("HandParts"))
    for prop in ("HandLeftParts", "HandExtraParts"):
        if hasattr(comp, "get_editor_property"):
            try:
                out.extend(list(comp.get_editor_property(prop)))
            except Exception:
                pass
    return out


def hand_check(hand, n, item, shown):
    """#2619: the three parts visible with item n's meshes at its exported poses (shown), or all hidden."""
    parts = list(hand.get_editor_property("HandParts"))
    meshes = hand.get_editor_property("HandPartMeshes")
    out = {"parts": len(parts), "visible": [p.is_visible() for p in parts]}
    if len(parts) != 3:
        return False, out
    if not shown:
        return not any(out["visible"]), out
    want = item.get("hand")
    out["curl"] = want and want["curl"]
    out["meshes"] = [p.static_mesh.get_name() if p.static_mesh else None for p in parts]
    ok = bool(want) and all(out["visible"])
    for k, name in enumerate(("hand", "cuff", "arm")):
        rel = parts[k].get_editor_property("relative_location")
        at = [round(rel.x, 2), round(rel.y, 2), round(rel.z, 2)]
        out[name] = at
        ok = ok and parts[k].static_mesh == meshes[3 * n + k] and parts[k].static_mesh is not None \
            and math.dist(at, want["parts"][name]["location"]) < 0.1
        scale = parts[k].get_editor_property("relative_scale3d")
        ok = ok and math.dist(scale.to_tuple(), want["parts"][name]["scale"]) < 1e-3
    return ok, out


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []
    try:
        deadline = time.monotonic() + 240
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("Hand test timed out")
                yield

        def key(name, value):
            command = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, command, pc)

        yield from seconds(1.5)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        hand = next(x for x in pawn.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenHand_C")
        C = M["interaction"]["carry"]
        rows = {name: next((n, i) for n, i in enumerate(C["items"]) if i["id"].startswith(prefix))
                for name, prefix in {"ball": "furn_basketball_", "remote": "furn_remote_"}.items()}
        things = {k: u.GameplayStatics.get_all_actors_with_tag(game, i["id"])[0] for k, (_, i) in rows.items()}
        result["steps"] = []

        def stand(x, y, z, target):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.5)
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
            yield from seconds(0.3)

        def press():
            key("E", 1)
            yield
            key("E", 0)
            yield from seconds(0.4)

        def say(label, ok, **more):
            row = {"step": label, "ok": bool(ok), "held": hand.get_editor_property("Held"), **more}
            result["steps"].append(row)
            if not ok:
                problems.append(f"{label}: {row}")

        def loc(actor):
            v = actor.get_actor_location()
            return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

        def why():
            a = hand.get_editor_property("HitActor")
            return {"hit": a.get_actor_label() if a else None, "hitDistance": round(hand.get_editor_property("HitDistance"), 1),
                    "spot": [round(x, 1) for x in hand.get_editor_property("Spot").to_tuple()], "spotDistance": round(hand.get_editor_property("SpotDistance"), 1)}

        def same(a, b, limit=0.3):
            return math.dist(a, b) <= limit

        TAKE = {"remote": (398, 985, 1.4), "ball": (110, 1108, 325)}
        for kind in ("remote", "ball"):
            n, item = rows[kind]
            thing = things[kind]
            home = loc(thing)
            yield from stand(*TAKE[kind], thing.get_actor_location())
            yield from press()
            say(kind + " taken", hand.get_editor_property("Held") == n, **why())
            yield from seconds(0.2)
            ok, state = hand_check(hand, n, item, True)
            say(kind + " held by the hand", ok, **state)
            if RHI:
                result["view-" + kind] = picture(game, "held-" + kind)
            rel = u.MathLibrary.make_relative_transform(thing.get_actor_transform(), pc.player_camera_manager.get_actor_transform()).translation
            off = [round(rel.x, 2), round(rel.y, 2), round(rel.z, 2)]
            say(kind + " in the view", same(off, item["held"]["location"], 0.1), offset=off, want=item["held"]["location"])
            pc.set_control_rotation(u.Rotator(roll=0, pitch=-40, yaw=200))
            yield
            yield
            cam = pc.player_camera_manager
            rel = u.MathLibrary.make_relative_transform(thing.get_actor_transform(), u.Transform(cam.get_camera_location(), cam.get_camera_rotation())).translation
            off = [round(rel.x, 2), round(rel.y, 2), round(rel.z, 2)]
            say(kind + " follows the turned view", same(off, item["held"]["location"], 0.5), offset=off)
            yield from stand(*TAKE[kind], u.Vector(*home))
            yield from press()
            say(kind + " home again", hand.get_editor_property("Held") == -1 and same(loc(thing), home), at=loc(thing), home=home, **why())
            ok, state = hand_check(hand, n, item, False)
            say(kind + " hand gone with it", ok, **state)
            yield from press()
            say(kind + " taken again", hand.get_editor_property("Held") == n)
            # the bare floor: a hall spot downstairs, the landing side of the room upstairs
            base = TAKE[kind]
            floor = 0 if kind == "remote" else 325
            point = u.Vector(base[0] + 60, base[1] - 60, floor)
            yield from stand(*base, point)
            yield from press()
            at = loc(thing)
            rug = [r for r in C["rugs"] if r["level"] == (0 if floor == 0 else 1)]
            want = floor
            for r in rug:
                cx, cy, cz = r["centre"]["unreal"]
                d = (abs(at[0] - cx), abs(at[1] - cy))
                if (math.hypot(*d) < r["half"][0]) if r["round"] else (d[0] < r["half"][0] and d[1] < r["half"][1]):
                    want = cz
            want += item["rest"]["lift"] + 0.1
            say(kind + " on the floor", hand.get_editor_property("Held") == -1 and abs(at[2] - want) < 0.3
                and abs(at[0] / 10 - round(at[0] / 10)) < 0.02 and abs(at[1] / 10 - round(at[1] / 10)) < 0.02, at=at, wantZ=round(want, 2), **why())
            yield from stand(*base, thing.get_actor_location())
            yield from press()
            say(kind + " taken from the floor", hand.get_editor_property("Held") == n, **why())
            if kind == "remote":
                # a table top: another grid point of the coffee table
                yield from stand(*TAKE[kind], u.Vector(370, 1060, 48.4))
                yield from press()
                at = loc(thing)
                if RHI:
                    result["view-table"] = picture(game, "remote-on-table")
                say("remote on the table", hand.get_editor_property("Held") == -1 and abs(at[2] - 48.5) < 0.3
                    and 310 < at[0] < 418 and 1032 < at[1] < 1080, at=at, **why())
                yield from stand(*TAKE[kind], thing.get_actor_location())
                yield from press()
                say("remote taken from the table", hand.get_editor_property("Held") == n, **why())
                # a second thing is refused while one is held
                yield from stand(*TAKE["ball"], things["ball"].get_actor_location())
                before = loc(things["ball"])
                yield from press()
                say("second thing refused", same(loc(things["ball"]), before) and hand.get_editor_property("HeldActor") == thing, **why())
                if hand.get_editor_property("Held") == n:
                    yield from stand(*TAKE["remote"], u.Vector(*home))
                    yield from press()
                say("remote home before the ball", hand.get_editor_property("Held") == -1, at=loc(thing), home=home)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_HAND_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_HAND_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_HAND_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
