"""#2652: bed care (build_bedcare.py): lying down rumples a bed, E makes it again, saved and shared as the web's `beds`.

Play In Editor on L_Lunden, every Lunden slot moved aside first (save_isolation):
1. The character has BPC_LundenBedCare with the export's six units; every duvet overlay is hidden, the originals shown.
2. Real E on the ordinary L1007 bed lies down: the double bed's unit is rumpled (its duvet nodes hidden, the rumpled
   overlays shown) and the daily task goal makeBed.rest is registered; E gets up.
3. Real E on the rumpled bed makes it (BED_CARE.seconds) instead of lying down: the overlays hide, the unit is made and
   makeBed.bed is registered through BPC_LundenTasks.CompleteGoal, which finishes "Bädda efter vilan" (+15).
4. Lying down again rumples it again; after a restart of the map the profile still has it rumpled.
5. The shared part (injected `bed` rows, Manual): the room's word replaces ours and keeps a foreign id, an unchanged word
   is not answered, a change of ours is told as the whole list, a room without a word is told ours.
Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_bedcare [-WithRhi for pictures]
Writes Saved/BedCare2652/result.json (+ bed-*.png with a GPU); logs LUNDEN_BEDCARE_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

OUT = PROJECT / "Saved/BedCare2652"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
SPOTS = M["spawn"]["rest"]["spots"]
UNITS = M["interaction"]["bedCare"]["units"]
SECONDS = M["interaction"]["bedCare"]["seconds"]
DOUBLE = next(x["id"] for x in UNITS if x["item"].startswith("furn_bed_l1_"))
DAYBED = next(x["id"] for x in UNITS if x["item"].startswith("furn_daybed_"))
LOWER = next(x["id"] for x in UNITS if x["item"].startswith("furn_bunk_") and x["berth"] == 0)
PICK = ["makeBed", "washDish", "snackClean"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


def check(label, ok, **more):
    result.setdefault("checks", []).append({"check": label, "ok": bool(ok), **more})
    if not ok:
        problems.append(f"{label}: {more}")


def export_png(world, target, name):
    u.RenderingLibrary.export_render_target(world, target, str(OUT), name + ".png")


slots = save_isolation.isolate()
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
for actor in u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky"):
    actor.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
if RHI:
    capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    capture.tags = [u.Name("test:2652-camera")]
    capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
u.AutomationScheduler.set_latent_command_timeout(900)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        deadline = time.monotonic() + 780

        def frames(n):
            for _ in range(n):
                yield

        def until(action, reason, timeout=30):
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if action():
                    return
                yield
            raise RuntimeError(reason)

        def wait(game, seconds):
            finish = u.GameplayStatics.get_time_seconds(game) + seconds
            yield from until(lambda: u.GameplayStatics.get_time_seconds(game) >= finish, "PIE stopped advancing")

        def pawn_in(old=None):
            while True:
                if time.monotonic() > deadline:
                    raise RuntimeError("no pawn")
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                pawn = pc.get_controlled_pawn() if pc else None
                if pawn and game != old:
                    yield from frames(10)
                    return game, pc
                yield

        def component(actor, name):
            return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)

        def press_e(game, pc):
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)

        def approach_bed(game, pawn, pc, rest):
            """A walkable side of the ordinary L1007 bed that sees one of its lie spots (test_tasks.py)."""
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            probed = []
            for index, spot in enumerate(SPOTS):
                if spot["kind"] != "lie" or not spot["item"].startswith("furn_bed_l1_"):
                    continue
                aim = u.Vector(*spot["aim"]["unreal"])
                for dx, dy in ((-140, 0), (0, -135), (0, 135), (-105, -70)):
                    above = aim + u.Vector(dx, dy, 0)
                    hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 130),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
                    if isinstance(hit, tuple):
                        hit = hit[-1] if hit[0] else None
                    hit = hit.to_tuple() if hit else None
                    if not hit or not hit[0] or not 310 <= hit[5].z <= 345:
                        probed.append((index, dx, dy))
                        continue
                    pawn.set_actor_location(hit[5] + u.Vector(0, 0, half + 3), False, True)
                    pawn.character_movement.stop_movement_immediately()
                    yield from wait(game, .15)
                    eye, _ = pawn.get_actor_eyes_view_point()
                    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
                    yield from wait(game, .15)
                    if rest.call_method("PickSpot") == index and not pawn.character_movement.is_falling():
                        return index, eye, aim
                    probed.append((index, dx, dy, "picked other"))
            raise RuntimeError(f"no approach to the L1007 bed: {probed}")

        def state(care):
            over = list(care.get_editor_property("OverParts"))
            orig = list(care.get_editor_property("OrigParts"))
            units = [int(x) for x in care.get_editor_property("PieceUnit")]
            ids = [str(x) for x in care.get_editor_property("UnitIds")]
            return {"rumpled": [str(x) for x in care.get_editor_property("Rumpled")],
                    "foreign": [str(x) for x in care.get_editor_property("ForeignIds")],
                    "made": int(care.get_editor_property("Made")),
                    "shown": [ids[units[j]] for j, part in enumerate(over) if part and part.is_visible()],
                    "hidden": [ids[units[j]] for j, part in enumerate(orig) if part and not part.is_visible()]}

        def shows(care, rumpled):
            """Exactly the rumpled units' duvet nodes are hidden and their overlays shown."""
            s = state(care)
            want = sorted(x for x in s["shown"])
            ids = [str(x) for x in care.get_editor_property("UnitIds")]
            units = [int(x) for x in care.get_editor_property("PieceUnit")]
            expect = sorted(ids[units[j]] for j in range(len(units)) if ids[units[j]] in rumpled)
            return want == expect and sorted(s["hidden"]) == expect

        def goals(pc):
            saved = component(pc, "BPC_LundenTasks_C").call_method("LoadTasks")
            return [str(x) for x in saved.get_editor_property("Goals")], [str(x) for x in saved.get_editor_property("Done")]

        camera = {}

        def photo(game, name):
            if not RHI:
                return
            view = next(iter(u.GameplayStatics.get_all_actors_with_tag(game, "test:2652-camera")), None)
            if not view or not camera:
                return
            view.set_actor_location_and_rotation(camera["eye"], u.MathLibrary.find_look_at_rotation(camera["eye"], camera["at"]), False, True)
            comp = view.capture_component2d
            target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
            target.set_editor_property("target_gamma", 2.2)
            pawn = u.GameplayStatics.get_player_character(game, 0)
            # (the player's own body and its attached avatar actors stay out of the picture, as the web shows no body)
            body = [a for a in u.GameplayStatics.get_all_actors_of_class(game, u.Actor)
                    if a.get_attach_parent_actor() == pawn or "avatar" in a.get_class().get_name().lower()]
            comp.set_editor_properties({"texture_target": target, "always_persist_rendering_state": True,
                                        "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                        "hidden_actors": [view, pawn] + body, "fov_angle": 48.0})
            yield from frames(20)
            for _ in range(24):
                comp.capture_scene()
                yield
            (OUT / (name + ".png")).unlink(missing_ok=True)
            export_png(game, target, name)

        def lie_and_rise(game, pc, care):
            pawn = pc.get_controlled_pawn()
            rest = component(pawn, "BPC_LundenRest_C")
            index, _, _ = yield from approach_bed(game, pawn, pc, rest)
            yield from press_e(game, pc)
            yield from until(lambda: rest.get_editor_property("Spot") == index and rest.get_editor_property("Alpha") >= 1,
                             "E did not lie down in the bed")
            yield from wait(game, .4)
            yield from press_e(game, pc)
            yield from until(lambda: rest.get_editor_property("Spot") == -1, "E did not get up")
            yield from wait(game, .3)

        # 1. the component and its parts
        game, pc = yield from pawn_in()
        pawn = pc.get_controlled_pawn()
        care = component(pawn, "BPC_LundenBedCare_C")
        check("the character has the bed care", care is not None)
        yield from until(lambda: care.get_editor_property("Ready"), "bed care never restored", 60)
        s = state(care)
        active = {i for i in care.get_editor_property("SpotUnit") if i >= 0}
        check("six active units, every duvet node made", active == set(range(len(UNITS))) and len(active) == 6
              and len(care.get_editor_property("UnitIds")) == 8
              and len(care.get_editor_property("OverParts")) == sum(len(x["rumpled"]) for x in UNITS)
              and not s["rumpled"] and not s["shown"] and not s["hidden"], state=s)
        tasks = component(pc, "BPC_LundenTasks_C")
        check("today's set fixed", tasks.call_method("Choose", (PICK,)))
        rest = component(pawn, "BPC_LundenRest_C")
        _, eye, aim = yield from approach_bed(game, pawn, pc, rest)
        bed = next(x for x in UNITS if x["id"] == DOUBLE)
        pts = [v for part in bed["rumpled"] for v in zip(*[iter(part["position"])] * 3)]
        centre = u.Vector(*[sum(p[k] for p in pts) / len(pts) for k in range(3)])
        # (where the player stood beside the bed, 30 cm higher, looking at the duvet's middle: inside the room)
        camera.update({"eye": u.Vector(eye.x, eye.y, eye.z + 30), "at": centre})
        result["camera"] = {"eye": [camera["eye"].x, camera["eye"].y, camera["eye"].z], "at": [centre.x, centre.y, centre.z],
                            "fovH": 48.0, "size": [960, 600]}
        yield from photo(game, "bed-made")

        # 2. a real rest rumples the double bed
        yield from lie_and_rise(game, pc, care)
        s = state(care)
        g, d = goals(pc)
        check("a rest in the double bed rumples it", s["rumpled"] == [DOUBLE] and shows(care, [DOUBLE]), state=s)
        check("and registers makeBed.rest", g == ["makeBed.rest"] and not d, goals=g, done=d)
        yield from photo(game, "bed-rumpled")

        # 3. E on the rumpled bed makes it instead of lying down
        index, _, _ = yield from approach_bed(game, pawn, pc, rest)
        yield from press_e(game, pc)
        yield from wait(game, .2)
        check("E starts making, no rest", rest.get_editor_property("Spot") == -1 and state(care)["rumpled"] == [DOUBLE],
              state=state(care))
        yield from until(lambda: state(care)["made"] == 1, "the bed was never made", 10)
        s = state(care)
        g, d = goals(pc)
        check("the bed is made after BED_CARE.seconds", not s["rumpled"] and shows(care, []) and rest.get_editor_property("Spot") == -1, state=s)
        check("bedMade: makeBed.bed completes makeBed", sorted(g) == ["makeBed.bed", "makeBed.rest"] and d == ["makeBed"], goals=g, done=d)
        yield from photo(game, "bed-made-again")
        yield from press_e(game, pc)
        yield from until(lambda: rest.get_editor_property("Spot") == index, "E on the made bed did not lie down")
        yield from wait(game, .4)
        yield from press_e(game, pc)
        yield from until(lambda: rest.get_editor_property("Spot") == -1, "E did not get up")
        yield from wait(game, .3)
        check("lying down again rumples it again", state(care)["rumpled"] == [DOUBLE], state=state(care))

        # 4. the profile keeps it over a restart of the map
        levels.editor_request_end_play()
        yield from until(lambda: editor.get_game_world() is None, "PIE did not stop", 60)
        levels.editor_request_begin_play()
        game, pc = yield from pawn_in(game)
        pawn = pc.get_controlled_pawn()
        care = component(pawn, "BPC_LundenBedCare_C")
        yield from until(lambda: care.get_editor_property("Ready"), "bed care never restored after the restart", 60)
        s = state(care)
        check("after a restart the double bed is still rumpled", s["rumpled"] == [DOUBLE] and shows(care, [DOUBLE]), state=s)

        # 5. the shared part
        care.call_method("SetManual", (True,))
        care.call_method("StepShared", (f"bed\t7\t1\t1\t{DAYBED}\tforeign:bed:0",))
        s = state(care)
        sent = [str(x) for x in care.get_editor_property("SentShared")]
        check("the room's word replaces ours, keeps a foreign id, is not answered",
              s["rumpled"] == [DAYBED] and s["foreign"] == ["foreign:bed:0"] and shows(care, [DAYBED]) and not sent, state=s, sent=sent)
        care.call_method("Rumple", (next(i for i, x in enumerate(UNITS) if x["id"] == LOWER),))
        yield from wait(game, .6)
        care.call_method("StepShared", (f"bed\t7\t1\t1\t{DAYBED}\tforeign:bed:0",))
        sent = [str(x) for x in care.get_editor_property("SentShared")]
        want = "\t".join(["shared", "lx", "beds"] + [x["id"] for x in UNITS if x["id"] in (LOWER, DAYBED)] + ["foreign:bed:0"])
        check("a change of ours is told as the whole list", sent == [want], sent=sent, want=want)
        care.call_method("StepShared", ("bed\t8\t2\t0",))
        yield from wait(game, .6)
        care.call_method("StepShared", ("bed\t8\t2\t0",))
        sent = [str(x) for x in care.get_editor_property("SentShared")]
        check("a room without a word is told ours", sent[-1:] == [want] and len(sent) == 2, sent=sent)
        yield from photo(game, "bed-shared")
        result["final"] = state(care)
    except Exception as e:
        problems.append("PIE part: " + repr(e))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, editor)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BEDCARE_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_BEDCARE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_BEDCARE_TEST_OK")
