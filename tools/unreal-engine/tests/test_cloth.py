"""#2901: wipe the kitchen worktop with the dishcloth, with the normal E and click, in PIE on L_Lunden.

1. A profile with a coffee value and a dirty cloth (l1007.cloth.wipes = MaxWipes); today's set includes resetKitchen.
2. Crumbs through the hook (the eating flows are not ported) on the kitchen worktop beside the sink.
3. Normal E takes the dishcloth from the sink's rim.
4. A click on the crumbs with the dirty cloth wipes nothing (src/cloth.js: rinse it first).
5. At the kitchen tap, closed: a click turns it on; a click at the running tap rinses the cloth (Wipes 0, saved).
6. A click on the crumbs wipes them off (Wiped > 0, Wipes 1) and registers resetKitchen.wipe.
7. #2900, a shared room (the Launcher's packet given to ApplySharedMess, its 0.2 s sync stopped): a click wipes the room's
   worktop crumb in reach (Wiped grows by its amount, Wipes 2), sends `shared lw token level x y z radius` and leaves the
   saved solo spots alone; the floor dust under the worktop stays. The Launcher's next packet without the crumb redraws it gone
   (the Launcher's side and the round trip to the web: SharedMessTests, docs/verification/2900/rag-smear).
8. Restart: no crumbs, the cloth's wipes and the goal kept, the coffee value kept.
Writes Saved/Cloth2901/result.json (+ PNGs with a GPU); logs LUNDEN_CLOTH_TEST_OK.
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
from png_export import export_png
import save_isolation

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SPEC = MEASURE["mess"]
CLOTH = SPEC["cloth"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Cloth2901"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
COFFEE_WATER = "l1007.coffee.Water"
WIPES = "l1007.cloth.wipes"
PICK = ["resetKitchen", "washDish", "makeBed"]
FLOOR = min(c["at"][2] for c in SPEC["candidates"])
SURFACES = MEASURE["carry"]["surfaces"]


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 60, "PIE clock stalled")


def press(world, pc, key="E"):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from seconds(world, .3)


def photo(world, where, target, name):
    view = one(world, "test:2901-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn], "fov_angle": 60.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(500)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls, tasks_cls = u.load_class(None, HAND), u.load_class(None, TASKS)
    need(hand_cls and tasks_cls, "Build the hand and the tasks first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2901-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)

    def play():
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand = pawn.get_component_by_class(hand_cls)
        need(hand, "The production character is missing the hand")
        mess = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:mess") or [None])[0],
                                deadline, "No mess actor (compose L_Lunden with Level_l1007_mess)")
        yield from until(lambda: hand.get_editor_property("HomeReady") and mess.get_editor_property("Loaded"),
                         deadline, "The hand or the mess did not initialize")
        pc = pawn.get_controller()
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")
        return world, pawn, pc, hand, mess, pc.get_component_by_class(tasks_cls)

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def top_crumbs(mess):
        return [round(a, 3) for k, a, s in zip(mess.get_editor_property("Kinds"), mess.get_editor_property("Amts"),
                                               mess.get_editor_property("Surfs")) if k == 0 and s > 0]

    def look(world, pawn, pc, pos, point):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], FLOOR + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, .3)

    def aim(world, pawn, pc, hand, target, accepts):
        for out in (80, 60, 100, 50):
            for front in (u.Vector(-1, 0, 0), u.Vector(0, -1, 0), u.Vector(0, 1, 0), u.Vector(1, 0, 0),
                          u.Vector(-.7, -.7, 0), u.Vector(-.7, .7, 0)):
                spot = target + front * out
                yield from look(world, pawn, pc, (spot.x, spot.y), target)
                hand.call_method("Look")
                if accepts(hand):
                    return
        raise RuntimeError(f"Could not aim a normal hand ray at {target} (last hit {hand.get_editor_property('HitActor')})")

    def on_top(hand, target):
        hand.call_method("FindSpot")
        spot = hand.get_editor_property("Spot")
        return hand.get_editor_property("SpotTop") >= 0 and abs(spot.z - target.z) < 2 and \
            u.Vector(spot.x - target.x, spot.y - target.y, 0).length() < CLOTH["radiusCm"] - 5

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25, WIPES: float(CLOTH["maxWipes"])})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        world, pawn, pc, hand, mess, tasks = yield from play()
        need(tasks.call_method("Choose", (PICK,)), "Choose refused today's set")
        cloth, grab = one(world, CLOTH["id"]), one(world, "carry:" + CLOTH["id"])
        check("the dishcloth is a carry thing and the mess knows it", mess.get_editor_property("Cloth") == cloth)
        check("the saved dirty cloth restores dirty", mess.get_editor_property("Wipes") == CLOTH["maxWipes"])
        # crumbs on the kitchen worktop beside the sink (as test_mess), inside a worktop box of the export
        tops = [(s["min"]["unreal"], s["max"]["unreal"]) for s in SURFACES]
        lo, hi = max((t for t in tops if abs(t[1][2] - (FLOOR + 90)) < 6), key=lambda t: (t[1][0] - t[0][0]) * (t[1][1] - t[0][1]))
        point = u.Vector((lo[0] + hi[0]) / 2, lo[1] + .2 * (hi[1] - lo[1]), hi[2])
        check("the crumbs' place is a kitchen worktop of the export", any(
            all(w["min"][k] <= v <= w["max"][k] for k, v in enumerate((point.x, point.y, point.z))) for w in CLOTH["worktops"]))
        mess.call_method("AddMess", (0, point, .5, -1, 1))
        check("crumbs lie on the worktop", top_crumbs(mess) == [.5])
        report["worktop"] = [point.x, point.y, point.z]
        if RHI:
            photo(world, point + u.Vector(-60, 50, 60), point, "crumbs-before")
        # 3. take the cloth
        yield from aim(world, pawn, pc, hand, grab.get_actor_location(), lambda h: h.get_editor_property("HitActor") == grab)
        yield from press(world, pc)
        check("normal E takes the dishcloth", hand.get_editor_property("HeldActor") == cloth)
        # 4. the dirty cloth wipes nothing
        yield from aim(world, pawn, pc, hand, point, lambda h: on_top(h, point))
        yield from press(world, pc, "LeftMouseButton")
        check("a click with the dirty cloth wipes nothing", top_crumbs(mess) == [.5] and mess.get_editor_property("WipeCount") == 0
              and hand.get_editor_property("HeldActor") == cloth)
        # 5. the kitchen tap: on, then rinse
        tap_row = next(t for t in MEASURE["taps"] if t["id"] in mess.get_editor_property("WashTaps"))
        tap = one(world, "interact:" + tap_row["id"])
        tap.call_method("CloseDoor")
        yield from seconds(world, .5)
        yield from aim(world, pawn, pc, hand, u.Vector(*tap_row["pick"]["unreal"]),
                       lambda h: (h.get_editor_property("HitActor") and h.get_editor_property("HitActor").get_attach_parent_actor() == tap))
        yield from press(world, pc, "LeftMouseButton")
        check("a click with the cloth turns the closed tap on", tap.get_editor_property("TargetOpen")
              and mess.get_editor_property("Wipes") == CLOTH["maxWipes"] and hand.get_editor_property("HeldActor") == cloth)
        yield from press(world, pc, "LeftMouseButton")
        check("a click at the running tap rinses the cloth", mess.get_editor_property("Wipes") == 0
              and mess.get_editor_property("Rinsed") == 1 and saved_values().get(WIPES) == 0)
        tap.call_method("CloseDoor")
        # 6. wipe the crumbs off
        yield from aim(world, pawn, pc, hand, point, lambda h: on_top(h, point))
        if RHI:
            photo(world, point + u.Vector(-60, 50, 60), point, "cloth-in-hand")
        yield from press(world, pc, "LeftMouseButton")
        report["wiped"] = mess.get_editor_property("Wiped")
        check("a click with the clean cloth wipes the crumbs off", top_crumbs(mess) == [] and
              mess.get_editor_property("Wiped") >= .5 and mess.get_editor_property("Wipes") == 1, crumbs=top_crumbs(mess))
        goals = [str(x) for x in tasks.call_method("LoadTasks").get_editor_property("Goals")]
        report["goals"] = goals
        wp = mess.get_editor_property("WipePoint")
        check("the wipe on the worktop registers resetKitchen.wipe", "resetKitchen.wipe" in goals, goals=goals,
              point=[wp.x, wp.y, wp.z], on=mess.get_editor_property("OnWorktop"),
              boxes=[str(v) for v in mess.get_editor_property("WorktopMin")] + [str(v) for v in mess.get_editor_property("WorktopMax")],
              selected=[str(x) for x in tasks.call_method("LoadTasks").get_editor_property("Selected")])
        check("the wipe is saved at once", saved_values().get(WIPES) == 1 and saved_values().get("l1007.mess.n", -1) == 0)
        # 7. #2900: the same wipe in a shared room
        u.SystemLibrary.clear_timer(mess, "SyncSharedMess")  # (the 0.2 s Launcher sync would clear the packet)
        token, cm = "test2900", lambda v: f"{v:.3f}"
        crumb = f"mess\t0\t{cm(point.x)}\t{cm(point.y + 4)}\t{cm(point.z)}\t30\t0.4\t1"
        dust = f"mess\t1\t{cm(point.x)}\t{cm(point.y)}\t{cm(FLOOR)}\t0\t0.35\t0"
        mess.call_method("ApplySharedMess", (f"\nmess-ready\t1\t{token}\n{crumb}\n{dust}",))
        check("the room's crumb and dust are drawn", mess.get_editor_property("SharedMessActive")
              and list(mess.get_editor_property("SharedKinds")) == [0, 1])
        if RHI:
            photo(world, point + u.Vector(-60, 50, 60), point, "shared-before")
        before = mess.get_editor_property("Wiped")
        yield from aim(world, pawn, pc, hand, point, lambda h: on_top(h, point))
        yield from press(world, pc, "LeftMouseButton")
        packet = mess.get_editor_property("SharedWipePacket")
        report["sharedWipe"] = {"wiped": mess.get_editor_property("Wiped") - before, "packet": packet}
        fields = packet.split("\t")
        check("a click in the shared room wipes the room's crumb", abs(mess.get_editor_property("Wiped") - before - .4) < 1e-6
              and mess.get_editor_property("Wipes") == 2, wiped=report["sharedWipe"])
        check("the Launcher hears where and how far the cloth wiped", fields[:4] == ["shared", "lw", token, "0"] and len(fields) == 8
              and abs(float(fields[7]) - CLOTH["radiusCm"]) < 1e-6 and abs(float(fields[6]) - point.z) < 2, packet=packet)
        check("the shared wipe leaves the solo spots and saves the cloth", top_crumbs(mess) == [] and saved_values().get(WIPES) == 2
              and saved_values().get("l1007.mess.n", -1) == 0)
        mess.call_method("ApplySharedMess", (f"\nmess-ready\t1\t{token}\n{dust}",))  # the Launcher's next view
        check("the room's next view redraws the crumb gone", list(mess.get_editor_property("SharedKinds")) == [1])
        if RHI:
            photo(world, point + u.Vector(-60, 50, 60), point, "shared-after")
        mess.call_method("ApplySharedMess", ("",))
        if RHI:
            photo(world, point + u.Vector(-60, 50, 60), point, "crumbs-after")
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, mess, tasks = yield from play()
        yield from seconds(world, .5)
        goals = [str(x) for x in tasks.call_method("LoadTasks").get_editor_property("Goals")]
        check("after a restart: no crumbs, the cloth's wipes and the goal kept", top_crumbs(mess) == []
              and mess.get_editor_property("Wipes") == 2 and "resetKitchen.wipe" in goals)
        check("the coffee value survives", abs(saved_values().get(COFFEE_WATER, 0) - .25) < .001)
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_CLOTH_TEST " + json.dumps(report))
        u.log("LUNDEN_CLOTH_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
