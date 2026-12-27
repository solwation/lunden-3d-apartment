"""#2529: stepless L1007 curtains and pleated blinds in Play In Editor on the composed L_Lunden.

1. Every covering at its exported middle sample (SetPosition 0.5): each moving mesh within 1 cm of the web's
   Blind.set / Curtain.set box, its pick box with it, the other pose hidden.
2. Real E on blind0 and curtain0 (Sovrum 1, printed): holding E for HOLD seconds moves the covering at the web's
   speed and stops on release; a tap runs to the far end in travel / speed seconds. The curtain plays its runner
   rattle every runnerSeconds; the blind is silent. Each stop writes l1007.window-covering.<web id>.
3. Pictures of both at 0, 0.5 and 1 from the paired web views (tools/unreal-engine/tests/coverings-views.json).
4. A restart (a second PIE session) puts both back where the holds left them, within 1e-4 and 1 cm.
5. #2876: real movement counts once per accepted press, even with repeated E; pose writes and restore are silent.
   The statistics window shows the sum of both saved counters.

Stage as Content/Python/test_window_coverings.py; run-tests.ps1 -Filter Editor.Python.Lunden.test_window_coverings
with a GPU and -RenderOffScreen, and -FixedFps 20 (#3367: in real time a slow offscreen frame on a busy machine breaks the
held / tapped E timing and the repeat filter). Writes Saved/Automation/window-coverings-<id>/result.json and PNGs; logs
LUNDEN_WINDOW_COVERINGS_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import viewport_capture  # noqa: E402

u.AutomationScheduler.set_latent_command_timeout(900)
MAP = "/Game/Lunden/Maps/L_Lunden"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
STATS_WIDGET = "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
ROWS = {row["id"]: row for row in M["interaction"]["windowCoverings"]}
VIEWS = json.loads((TESTS / "coverings-views.json").read_text(encoding="utf-8"))
HOLD = 1.5  # seconds of held E
OUTPUT = PROJECT / "Saved/Automation" / ("window-coverings-" + uuid.uuid4().hex)
OUTPUT.mkdir(parents=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map(MAP):
    raise RuntimeError("The composed L_Lunden is required")
template = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.CameraActor, u.Vector(0, 0, 100))
template.root_component.set_mobility(u.ComponentMobility.MOVABLE)
template.tags = [u.Name("coverings-camera")]
player_view.keep_horizontal(template.camera_component)  # hfov below is horizontal
saved_slot = save_isolation.isolate()


def xyz(v):
    return [round(v.x, 4), round(v.y, 4), round(v.z, 4)]


def reference(part):
    return "change" if part["change"]["half"][2] > 4 * part["rest"]["half"][2] else "rest"


def sample_box(row, index, t):
    samples = row["motion"]["samples"]
    s = t * (len(samples) - 1)
    i = min(int(math.floor(s)), len(samples) - 2)
    f = s - i
    a, b = samples[i]["parts"][index], samples[i + 1]["parts"][index]
    return {k: [x + (y - x) * f for x, y in zip(a[k], b[k])] for k in ("centre", "half")}


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "export": M.get("sourceCommit"), "views": {}}
    problems = []
    state = {}
    expected_counts = dict(blinds=0, curtains=0)
    result["counts"] = {}
    try:
        def session():
            levels.editor_request_begin_play()
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                motion = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:window-covering:motion") if game else []
                if pc and pc.get_controlled_pawn() and len(motion) == len(ROWS) and all(
                        m.get_editor_property("Restored") for m in motion):
                    state.update(game=game, pc=pc, motion={str(m.tags[1]): m for m in motion})
                    return
                yield
            raise RuntimeError("PIE did not start the player and the 13 covering controllers")

        def tick(seconds, minimum=2):
            game = state["game"]
            end = u.GameplayStatics.get_time_seconds(game) + seconds
            limit = time.monotonic() + 120
            while minimum > 0 or u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > limit:
                    raise RuntimeError("Timed out waiting for PIE time")
                yield
                minimum -= 1

        def panel(tag):
            found = [a for a in u.GameplayStatics.get_all_actors_with_tag(state["game"], tag) if isinstance(a, u.StaticMeshActor)]
            if len(found) != 1:
                raise RuntimeError(f"{len(found)} meshes carry {tag}")
            return found[0]

        def check_at(ident, t, label):
            row = ROWS[ident]
            out = []
            for index, part in enumerate(row["parts"]):
                key = "original" if reference(part) == "rest" else "alternate"
                mesh, other = panel(part[key]), panel(part["alternate" if key == "original" else "original"])
                want = sample_box(row, index, t)
                centre, half = mesh.get_actor_bounds(False, False)
                # #2752: a curtain's bounds are scaled up for its draught's offset (culling only); compare the cloth's own box
                half = half / mesh.static_mesh_component.get_editor_property("bounds_scale")
                error = max(math.dist(xyz(centre), want["centre"]), math.dist(xyz(half), want["half"]))
                if error > 1 or mesh.get_editor_property("hidden") or not other.get_editor_property("hidden"):
                    problems.append(f"{label} {ident} {part[key]}: off by {error:.3f} cm or wrong visibility at {t}")
                out.append({"id": part[key], "errorCm": round(error, 4), "centreCm": xyz(centre), "halfCm": xyz(half)})
            return out

        def position(ident):
            return state["motion"][ident].get_editor_property("T")

        def saved():
            library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
            slot = library.call_method("SlotName", (state["game"],))
            game_save = u.GameplayStatics.load_game_from_slot(slot, 0)
            return dict(game_save.get_editor_property("KitchenValues")) if game_save else {}

        def check_counts(label, key=None):
            if key:
                expected_counts[key] += 1
            component = state["pc"].get_component_by_class(u.load_class(None, STATS))
            stats = component.call_method("LoadStats")
            counters = dict(stats.get_editor_property("Counters"))
            actual = {name: counters.get(name, 0) for name in expected_counts}
            result["counts"][label] = actual
            if actual != expected_counts:
                problems.append(f"{label}: counted {actual}, expected {expected_counts}")

        def press(seconds):
            pc, game = state["pc"], state["game"]
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            if seconds:
                yield from tick(seconds, 0)
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)

        yield from session()
        game, pc, motion = state["game"], state["pc"], state["motion"]
        check_counts("fresh profile")
        # 1. every covering at the middle sample
        result["middle"] = {}
        for ident, row in ROWS.items():
            motion[ident].call_method("SetPosition", (0.5,))
        yield from tick(0.1)
        for ident in ROWS:
            result["middle"][ident] = check_at(ident, 0.5, "middle")
        for ident, row in ROWS.items():
            motion[ident].call_method("SetPosition", (1.0 if row["drawn"] else 0.0,))

        camera, = u.GameplayStatics.get_all_actors_with_tag(game, "coverings-camera")
        pc.set_view_target_with_blend(camera, 0)
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        for prop, val in (("UseClock", False), ("TimeScale", 0.0), ("Year", VIEWS["date"]["year"]),
                          ("Month", VIEWS["date"]["month"]), ("Day", VIEWS["date"]["day"]), ("Hour", float(VIEWS["hour"])),
                          ("Rain", 0.0), ("Snow", 0.0), ("Wet", 0.0)):
            sky.set_editor_property(prop, val, u.PropertyAccessChangeNotifyMode.NEVER)
        sky.call_method("UpdateSky")
        aspect = VIEWS["viewport"]["width"] / VIEWS["viewport"]["height"]
        hfov = math.degrees(2 * math.atan(math.tan(math.radians(VIEWS["verticalFovDeg"] / 2)) * aspect))
        camera.camera_component.set_field_of_view(hfov)
        camera.camera_component.set_editor_property("constrain_aspect_ratio", True)
        camera.camera_component.set_editor_property("aspect_ratio", aspect)

        for view in VIEWS["views"]:
            ident = view["covering"]
            row, m = ROWS[ident], motion[ident]
            eye = u.Vector(view["x"] * 100, view["z"] * 100, (view["feetY"] + VIEWS["standingEyeHeightM"]) * 100)
            rotation = u.Rotator(roll=0, pitch=view["pitchDeg"], yaw=-90 - view["yawDeg"])
            camera.set_actor_location_and_rotation(eye, rotation, False, True)
            record = {"camera": {"eyeCm": xyz(eye), "pitch": rotation.pitch, "yaw": rotation.yaw, "horizontalFov": hfov},
                      "rate": row["motion"]["rate"]}
            # pictures at 0, 0.5 and 1 (the start pose is 0 for both)
            for t in (0.0, 0.5, 1.0):
                m.call_method("SetPosition", (t,))
                yield from tick(0.6, 12)
                name = f"{view['id']}-{int(t * 100):03d}"
                size = viewport_capture.request(game, OUTPUT / (name + ".png"), pc)
                yield from tick(0.3, 6)
                record[name] = {"t": position(ident), "cover": m.get_editor_property("Cover"), "parts": check_at(ident, t, name),
                                "png": viewport_capture.verify(OUTPUT / (name + ".png"), size)}
            m.call_method("SetPosition", (0.0,))
            yield from tick(0.2)
            check_counts(ident + " after pose placement")
            counter = "curtains" if row["kind"] == "curtain" else "blinds"
            # 2. aim at the active pick and use the real controller's E
            aim = None
            for index, part in enumerate(row["parts"]):
                key = "original" if reference(part) == "rest" else "alternate"
                pick, = u.GameplayStatics.get_all_actors_with_tag(game, "window-covering-use:" + part[key])
                if row["kind"] == "curtain" or index == 1:  # the blind's top rail, the curtain's first panel
                    aim = aim or pick.get_actor_location()
            normal = u.Vector(*row["roomNormal"])
            if row["kind"] == "blind":
                # #3367 (as #3353 in test_interaction): the kitchen's smart display (#2354, nest-speaker:0) stands on the
                # counter in front of the middle of the lowered rail and rightly takes E there. Aim beside it.
                half = row["parts"][1].get("restPick", row["parts"][1]["rest"])["half"]
                aim = aim + u.Vector(0, 0, 1).cross(normal).normal() * (0.5 * max(half[0], half[1]))
            look = aim + normal * 95
            camera.set_actor_location_and_rotation(look, u.MathLibrary.find_look_at_rotation(look, aim), False, True)
            yield from tick(0.2)
            before = position(ident)
            changes, repeats = m.get_editor_property("Covering").get_editor_property("ChangeCount"), m.get_editor_property("Repeats")
            started = u.GameplayStatics.get_time_seconds(game)
            yield from press(HOLD)
            held_for = u.GameplayStatics.get_time_seconds(game) - started
            after_release = position(ident)
            yield from tick(0.5)
            stopped = position(ident)
            hold = {"from": before, "heldSeconds": held_for, "released": after_release, "half-second-later": stopped,
                    "expected": min(1.0, row["motion"]["rate"] * held_for), "moving": m.get_editor_property("Moving"),
                    "changes": m.get_editor_property("Covering").get_editor_property("ChangeCount") - changes,
                    "keyRepeats": m.get_editor_property("Repeats") - repeats,
                    "saved": saved().get("l1007.window-covering." + row["webId"])}
            if abs(after_release - hold["expected"]) > row["motion"]["rate"] * 0.15 or abs(stopped - after_release) > 1e-6 \
                    or hold["moving"] or hold["saved"] is None or abs(hold["saved"] - stopped) > 1e-6:
                problems.append(f"{ident} hold: {hold}")
            if hold["keyRepeats"] < 1:
                problems.append(f"{ident} hold never exercised the repeat filter")
            check_counts(ident + " after held E", counter)
            # a tap runs back to 0 (the press reverses), another tap runs the whole way to 1
            taps = []
            for want in (0.0, 1.0):
                sounds_before = m.get_editor_property("Sounds")
                started = u.GameplayStatics.get_time_seconds(game)
                yield from press(0)
                limit = time.monotonic() + 60
                while m.get_editor_property("Moving") or u.GameplayStatics.get_time_seconds(game) - started < 0.1:
                    if time.monotonic() > limit:
                        raise RuntimeError(ident + " tap did not stop")
                    yield
                took = u.GameplayStatics.get_time_seconds(game) - started
                done = {"to": position(ident), "seconds": took, "sounds": m.get_editor_property("Sounds") - sounds_before,
                        "saved": saved().get("l1007.window-covering." + row["webId"])}
                expected = abs(want - (taps[-1]["to"] if taps else stopped)) / row["motion"]["rate"]
                done["expectedSeconds"] = expected
                if row["kind"] == "curtain":
                    done["expectedSounds"] = math.ceil(expected / row["runnerSeconds"] - 1e-6)
                if abs(done["to"] - want) > 1e-6 or abs(took - expected) > 0.25 or done["saved"] != done["to"] \
                        or (row["kind"] == "blind" and done["sounds"]) \
                        or (row["kind"] == "curtain" and abs(done["sounds"] - done["expectedSounds"]) > 1):
                    problems.append(f"{ident} tap: {done}")
                taps.append(done)
                check_counts(f"{ident} after tap to {want:.0f}", counter)
            record.update(hold=hold, taps=taps, end=check_at(ident, 1.0, "after taps"))
            # leave it where a hold stops for the restart
            yield from press(0)  # runs back to 0
            limit = time.monotonic() + 60
            while m.get_editor_property("Moving") or position(ident) > 0:
                if time.monotonic() > limit:
                    raise RuntimeError(ident + " did not run back to 0")
                yield
            check_counts(ident + " after tap back to start", counter)
            yield from press(0.8 if row["kind"] == "blind" else 0.6)
            yield from tick(0.3)
            record["left"] = {"t": position(ident), "saved": saved().get("l1007.window-covering." + row["webId"]),
                              "targetOpen": m.get_editor_property("Covering").get_editor_property("TargetOpen")}
            check_counts(ident + " before restart", counter)
            result["views"][view["id"]] = record
        left = {view["covering"]: result["views"][view["id"]]["left"]["t"] for view in VIEWS["views"]}
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield

        # 4. the restart
        yield from session()
        result["restart"] = {}
        for ident, t in left.items():
            m = state["motion"][ident]
            back = {"left": t, "restored": position(ident),
                    "targetOpen": m.get_editor_property("Covering").get_editor_property("TargetOpen"),
                    "parts": check_at(ident, position(ident), "restart")}
            if abs(back["restored"] - t) > 1e-4 or back["targetOpen"] != (t > 0.5):
                problems.append(f"{ident} restart: {back}")
            result["restart"][ident] = back
        check_counts("after pose restore")
        world, pc = state["game"], state["pc"]
        ui = pc.get_component_by_class(u.load_class(None, UI))
        menu = ui.get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield
        menu.get_editor_property("ExtStats").get_editor_property("on_clicked").broadcast()
        widget_class = u.load_class(None, STATS_WIDGET)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            widget = next((w for w in u.ObjectIterator(widget_class) if w.get_world() == world and w.is_in_viewport()), None)
            if widget:
                break
            yield
        else:
            raise RuntimeError("The menu did not open the statistics")
        rows = str(widget.get_editor_property("Rows").get_content().get_text()).splitlines()
        label = "Gardiner dragna"
        shown = next((line for line in rows if line.startswith(label)), "")
        expected_row = f"{label}   {sum(expected_counts.values())}"
        result["statsRow"] = shown
        if shown != expected_row:
            problems.append(f"Statistics shows {shown!r}, expected {expected_row!r}")
        # Give PIE time to switch viewports and draw Slate after the restart.
        yield from tick(0, 30)
        u.SystemLibrary.execute_console_command(world, "DisableAllScreenMessages", pc)
        target = OUTPUT / "statistics.png"
        u.SystemLibrary.execute_console_command(world, f'shot showui filename="{target.as_posix()}" -nosuffix', pc)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            if target.is_file():
                result["statsPng"] = viewport_capture.verify(target, None)
                break
            yield
        else:
            raise RuntimeError("No statistics screenshot")
        result["problems"] = problems
        (OUTPUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError(f"{len(problems)} problems, see {OUTPUT / 'result.json'}: {problems[:6]}")
        u.log(f"LUNDEN_WINDOW_COVERINGS_TEST_OK {OUTPUT}")
    finally:
        if problems or "restart" not in result:
            (OUTPUT / "result.json").write_text(json.dumps({**result, "problems": problems}, indent=2, default=str) + "\n",
                                                encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
