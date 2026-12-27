"""#3348: hugging Pingping on L_Lunden (BPC_LundenPingping / BP_LundenPingpingHearts, build_pingping.py; src/pingping.js,
main.js pingping.onHug), with Pingping taken into the production hand and hugged with the real right mouse button.

1. Pingping is the export's carry item furn_pingping, at home between the pillows; nothing is shown while the hand is
   empty and the right mouse button hugs nothing.
2. Into the hand: the plush sound (onTake), the prompt "Högerklick: krama", both arms round him (hand mode 8).
3. The right mouse button hugs him: `pingpingHugs` +1, a squeak, the hearts rise; half way he is pulled in, flatter
   front to back and wider; after the hug he is back at his held place and size.
4. A press within the cooldown hugs nothing; after it the next press hugs again (+1).
5. Put down: the plush sound, his own size, no prompt, the right mouse button hugs nothing.

Copy to Content/Python and run with run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_pingping.
Pictures (shot showui) and pingping-report.json go to Saved/Pingping3348. The save profile is temporary.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

CONTRACT = json.loads((TOOLS / "pingping-contract.json").read_text(encoding="utf-8"))
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Pingping3348"
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("Compose L_Lunden first")
    isolated = save_isolation.isolate()
    state, report = {}, {"checks": [], "pictures": [], "samples": {}}
    deadline = time.monotonic() + 420
    OUT.mkdir(parents=True, exist_ok=True)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The Pingping test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 4:
            frames += 1
            yield from wait()

    def check(label, ok, **details):
        report["checks"].append({"label": label, "ok": bool(ok), **{k: str(v) for k, v in details.items()}})
        if not ok:
            raise RuntimeError(f"{label}: {details}")
        u.log("LUNDEN_PINGPING_CHECK " + label)

    def cv(name):
        return state["comp"].get_editor_property(name)

    def counters():
        saved = state["stats"].call_method("LoadStats")
        return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}

    def in_view(actor):
        """The actor's place in the camera's frame (cm: X ahead, Y right, Z up)."""
        cam = state["pc"].player_camera_manager
        return cam.get_actor_transform().inverse_transform_location(actor.get_actor_location())

    def press(name, after=0.0):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", pc)
        yield
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", pc)
        if after:
            yield from seconds(after)

    def picture(name):
        if not RHI:
            return
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(state["game"], f'shot showui filename="{target.as_posix()}" -nosuffix', state["pc"])
        while not (target.is_file() and target.stat().st_size > 32):
            yield from wait()
        viewport_capture.verify(target, None)
        cam = state["pc"].player_camera_manager
        loc, rot = cam.get_camera_location(), cam.get_camera_rotation()
        report["pictures"].append({"name": name, "file": str(target), "camera": {"location": [loc.x, loc.y, loc.z],
                                   "rotation": [rot.pitch, rot.yaw, rot.roll]}})

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                comps = pawn.get_components_by_class(u.ActorComponent)
                hands = [c for c in comps if c.get_class().get_name() == "BPC_LundenHand_C"]
                pings = [c for c in comps if c.get_class().get_name() == "BPC_LundenPingping_C"]
                if hands and pings and pings[0].get_editor_property("Ready"):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pc, comp=pings[0],
                     stats=pc.get_component_by_class(u.load_class(None, STATS)))
        hand = hands[0]
        yield from seconds(1.0)
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                          "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky[0].call_method("UpdateSky")
        before = counters()

        # 1. at home, nothing while the hand is empty
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        check("furn_pingping is a carry item, after #3352's owl and cactus", CONTRACT["id"] in tags
              and "furn_secretary_owl" in tags and "furn_secretary_cactus" in tags, items=len(tags))
        found = u.GameplayStatics.get_all_actors_with_tag(game, CONTRACT["id"])
        check("Pingping is in the level", len(found) >= 1, found=len(found))
        ping = found[0]
        box = next((a for a in ping.get_attached_actors() if isinstance(a, u.TriggerBox)), ping)
        home, home_rot, home_scale = ping.get_actor_location(), ping.get_actor_rotation(), ping.get_actor_scale3d()
        report["samples"]["home"] = [home.x, home.y, home.z]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        # a standing place 1.3 m off him with a clear view (the bed's foot end)
        spots = []
        for dx, dy in ((130, 0), (-130, 0), (0, 130), (0, -130)):
            eye = u.Vector(home.x + dx, home.y + dy, home.z + 100)
            hit = u.SystemLibrary.line_trace_single(game, eye, home, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True)
            data = hit.to_tuple() if hit else None
            spots.append((0 if not data or not data[0] or data[9] == ping or (data[9] and data[9].get_attach_parent_actor() == ping) else 1, dx, dy))
        _, dx, dy = sorted(spots)[0]
        pawn.set_actor_location(u.Vector(home.x + dx, home.y + dy, home.z + half + 10), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.6)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), home))
        yield from seconds(0.4)
        yield from picture("home")
        yield from press("RightMouseButton", 0.4)
        check("empty hand: no prompt, the right mouse button hugs nothing", cv("Hugs") == 0 and str(cv("Shown")) == "", hugs=cv("Hugs"))

        # 2. into the hand
        plush = cv("Plushes")
        hand.call_method("Take", (tags.index(CONTRACT["id"]), ping, box))
        yield from seconds(0.4)
        mode = hand.get_editor_property("ActiveHandMode")
        check("taken: the plush, the prompt and both arms round him", cv("Plushes") == plush + 1
              and str(cv("Shown")) == CONTRACT["texts"]["prompt"] and mode == 8, plushes=cv("Plushes"), shown=cv("Shown"), mode=mode)
        actor = cv("Actor")
        report["samples"]["actors"] = [[a.get_name(), str(a.get_attach_parent_actor().get_name() if a.get_attach_parent_actor() else None)] for a in found]
        report["samples"]["held_actor"] = actor.get_name() if actor else None
        held_loc, held_scale = in_view(actor), actor.get_actor_scale3d()
        yield from picture("held")

        # 3. a hug
        yield from press("RightMouseButton")
        yield from seconds(CONTRACT["hug"]["time"] * 0.45)
        mid_loc, mid_scale = in_view(actor), actor.get_actor_scale3d()
        report["samples"]["mid"] = {"location": [mid_loc.x, mid_loc.y, mid_loc.z], "scale": [mid_scale.x, mid_scale.y, mid_scale.z]}
        hearts = cv("Hearts")
        check("the right mouse button hugs him: pulled in and squashed, hearts rise", cv("Hugs") == 1
              and mid_loc.x < held_loc.x - 5 and mid_scale.y < held_scale.y * 0.85 and mid_scale.x > held_scale.x * 1.03
              and hearts is not None and hearts.get_editor_property("HeartsLive"),
              hugs=cv("Hugs"), mid=report["samples"]["mid"], held=[held_loc.x, held_scale.x, held_scale.y])
        yield from picture("hug")
        yield from seconds(CONTRACT["hug"]["time"])
        c = counters()
        end_loc, end_scale = in_view(actor), actor.get_actor_scale3d()
        check("after the hug: back in place, counted once, one squeak", abs(end_loc.x - held_loc.x) < 0.5 and abs(end_scale.y - held_scale.y) < 0.01
              and c.get("pingpingHugs", 0) == before.get("pingpingHugs", 0) + 1 and cv("Squeaks") == 1,
              hugs=c.get("pingpingHugs"), end=[end_loc.x, end_scale.y])

        # 4. the cooldown
        yield from press("RightMouseButton")
        yield from press("RightMouseButton", 0.1)
        check("a press within the cooldown hugs nothing", cv("Hugs") == 2, hugs=cv("Hugs"))
        yield from seconds(CONTRACT["hug"]["cooldown"] + 0.3)
        yield from press("RightMouseButton", CONTRACT["hug"]["time"] + 0.3)
        c = counters()
        check("after the cooldown the next press hugs again", cv("Hugs") == 3 and c.get("pingpingHugs", 0) == before.get("pingpingHugs", 0) + 3,
              hugs=cv("Hugs"), counted=c.get("pingpingHugs"))

        # 5. put down at home
        hand.call_method("Release", (home, home_rot, True))
        yield from seconds(0.4)
        yield from press("RightMouseButton", 0.3)
        scale = actor.get_actor_scale3d()
        check("put down: the plush, his own size, no prompt, no hug", cv("Plushes") == plush + 2 and cv("Hugs") == 3
              and str(cv("Shown")) == "" and abs(scale.x - home_scale.x) < 0.01 and abs(scale.y - home_scale.y) < 0.01,
              plushes=cv("Plushes"), hugs=cv("Hugs"), scale=[scale.x, scale.y])
        report["counters"] = {k: v for k, v in counters().items() if k == "pingpingHugs"}
        u.log("LUNDEN_PINGPING_OK")
    finally:
        (OUT / "pingping-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
