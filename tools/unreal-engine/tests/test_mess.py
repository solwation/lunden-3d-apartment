"""#2900: crumbs, dust and the stick vacuum with the normal E and click, in PIE on L_Lunden.

1. A profile with a coffee value: no mess at the start.
2. Dust over time: with the dust interval shortened to 1 s the real Tick throws dust at the candidates; spots appear and
   their amount grows (a room with dust.perRoom spots grows one of them).
3. Crumbs through the hook (the eating flows are not ported): two on the kitchen worktop close together merge into one
   fuller spot; one on the floor in front of the player.
4. The vacuum: the Klk door opened, the vacuum taken with E from its dock, a click starts it, its head rests on the floor,
   W walks it over the floor crumbs, which are sucked up (Vacuumed > 0); the worktop crumbs stay. A click stops it.
   #2900: the dock's charging LED is lit while it stands there and out once taken; every suck-up bursts the slurp bits;
   a crumb added without a room gets the nearest candidate's room; sucking up a room's last spot says "Rent i …!".
   #2900: what it took is in its dust bin and the HUD meter shows the bin while it is in the hand; a nearly full bin takes
   only its room from a fuller crumb, which stays smaller, and says "Dammbehållaren är full" once; a crumb across a wall
   from the head is left (Crosses, TakeAt with Walls). At the sink, E at Matavfall refuses the dust ("Damm ska slängas i
   restavfall"), E at Restavfall empties the bin into it (+1, "Dammsugaren tömd") and E again finds it empty.
   The visible cat meows and flees from the running nozzle within 3.2 m horizontally and 1.5 m vertically on the same
   side of a wall. It stays with the motor off, out of range or across a wall.
5. Vacuum statistics: swept area (including with a full bin), one count per completed room, the swept area's
   speed cap and three-dimensional movement, and the decimal m² row in the menu.
6. Restart: the spots as they were (count, kinds, amounts), with the coffee value and vacuum statistics kept.
Writes Saved/Mess2900/result.json (+ PNGs with a GPU); logs LUNDEN_MESS_TEST_OK.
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
from build_mess import clean_room_name, LED_LOCAL_CM  # #2900
from mess_audio import MOTOR

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SPEC = MEASURE["mess"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Mess2900"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
STATS_WIDGET = "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
VACUUM = SPEC["vacuum"]["id"]
COFFEE_WATER = "l1007.coffee.Water"
FLOOR = min(c["at"][2] for c in SPEC["candidates"])  # the entry level's floor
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


def motor_audio(world, pc, mess, check):
    """Record click-driven transitions and check that each voice owns its release tail."""
    mixer = u.AudioMixerLibrary
    events = []

    def playing(voice):
        return voice is not None and u.SystemLibrary.is_valid(voice) and voice.is_playing()

    def listen(duration):
        end = time.monotonic() + duration
        yield from until(lambda: time.monotonic() >= end, end + 5, "PIE stalled during audio recording")

    def record(name, source):
        events.append({"event": name, "source": source, "seconds": round(time.monotonic() - started, 4)})

    def switch(name, running):
        record(name, "left click")
        u.SystemLibrary.execute_console_command(world, "Input.+key LeftMouseButton 1", pc)
        yield
        u.SystemLibrary.execute_console_command(world, "Input.-key LeftMouseButton", pc)
        yield from until(lambda: mess.get_editor_property("Humming") == running, time.monotonic() + 2,
                         f"{name} did not reach the audio controller")
        return mess.get_editor_property("RunPlaying")

    def controller(name, running):
        record(name, "audio controller")
        mess.set_editor_property("Running", running)
        mess.call_method("VacuumSound")
        return mess.get_editor_property("RunPlaying")

    path = OUT / "vacuum-motor.wav"
    path.unlink(missing_ok=True)
    mixer.start_recording_output(world, 12.0)
    started = time.monotonic()
    try:
        yield from listen(.35)
        first = yield from switch("start", True)
        check("#2900: the motor voice starts through ordinary input", playing(first))
        yield from listen(.8)
        check("#2900: the motor keeps playing before an ordinary stop", playing(first))
        yield from switch("stop", False)
        yield  # let Enhanced Input see the button release before the next press
        second = yield from switch("restart", True)
        ordinary_restart = {"betweenClicksSeconds": round(events[-1]["seconds"] - events[-2]["seconds"], 4),
                            "oldVoiceStillPlaying": playing(first)}
        check("#2900: an ordinary restart starts a new playing voice", second != first and playing(second),
              **ordinary_restart)
        yield from listen(.8)
        check("#2900: the old tail ends while the restarted motor keeps running", not playing(first) and playing(second))
        yield from switch("second stop", False)
        yield from listen(.6)
        check("#2900: the restarted voice also finishes", not playing(second))

        # Prove overlap on the production graph without depending on two input ticks fitting in the release time.
        previous = controller("overlap start", True)
        yield from listen(.6)
        controller("overlap stop", False)
        concurrent = controller("overlap restart", True)
        check("#2900: immediate stop and restart through VacuumSound keep both voices playing",
              concurrent != previous and playing(previous) and playing(concurrent))
        yield from listen(.6)
        check("#2900: the old overlapping voice finishes while the new voice keeps playing",
              not playing(previous) and playing(concurrent))
        controller("overlap finish", False)
        yield from listen(.6)
        check("#2900: the overlapping voice also finishes", not playing(concurrent))

        short_run = controller("short start", True)
        yield from listen(.07)
        controller("early stop", False)
        check("#2900: the short-run motor starts to release on stop", playing(short_run))
        yield from listen(.65)
        check("#2900: the short-run voice finishes", not playing(short_run))
    finally:
        mixer.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, "vacuum-motor", str(OUT))
        (OUT / "vacuum-motor-events.json").write_text(json.dumps(events, indent=2) + "\n", encoding="utf-8")
    yield from until(lambda: path.is_file() and path.stat().st_size > 44, time.monotonic() + 8, "Missing vacuum audio")
    return {"events": events, "ordinaryRestart": ordinary_restart}


def photo(world, where, target, name, hide=()):
    view = one(world, "test:2900-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn, *hide], "fov_angle": 60.0})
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
    hand_cls = u.load_class(None, HAND)
    need(hand_cls, "Build the hand first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2900-camera")]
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
        return world, pawn, pc, hand, mess

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def stats_for(pc):
        stats = pc.get_component_by_class(u.load_class(None, STATS))
        need(stats, "The production controller is missing statistics")
        return stats

    def vacuum_stats(stats):
        save = stats.call_method("LoadStats")
        counters = dict(save.get_editor_property("Counters"))
        return counters.get("vacuumed", 0), save.get_editor_property("VacuumRemainder"), counters.get("cleanRoom", 0)

    def swept_area(stats):
        whole, fraction, _ = vacuum_stats(stats)
        return whole + fraction + stats.get_editor_property("PendingVacuum")

    def spots(mess):
        locs = list(mess.get_editor_property("Locs"))
        return [{"k": k, "a": round(a, 3), "s": s, "at": [round(v.x, 1), round(v.y, 1), round(v.z, 1)]}
                for k, a, s, v in zip(mess.get_editor_property("Kinds"), mess.get_editor_property("Amts"),
                                      mess.get_editor_property("Surfs"), locs)]

    def look(world, pawn, pc, pos, floor, point):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], floor + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, .3)

    def aim(world, pawn, pc, hand, target, floor, accepts):
        for out in (90, 70, 110, 60):
            for front in (u.Vector(0, -1, 0), u.Vector(-1, 0, 0), u.Vector(1, 0, 0), u.Vector(0, 1, 0),
                          u.Vector(-.7, -.7, 0), u.Vector(.7, -.7, 0)):
                spot = target + front * out
                yield from look(world, pawn, pc, (spot.x, spot.y), floor, target)
                hand.call_method("Look")
                if accepts(hand.get_editor_property("HitActor")):
                    return
        raise RuntimeError(f"Could not aim a normal hand ray at {target} (last hit {hand.get_editor_property('HitActor')})")

    def open_doors(world, centre, reach):
        opened = 0
        for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
            if any(str(t).startswith("interact:") for t in actor.tags) and actor.get_actor_location().distance(centre) < reach:
                try:
                    actor.call_method("OpenDoor")
                    opened += 1
                except Exception:  # (not a door)
                    pass
        return opened

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        world, pawn, pc, hand, mess = yield from play()
        stats = stats_for(pc)
        check("no mess at the start", spots(mess) == [])
        check("no vacuum statistics at the start", vacuum_stats(stats) == (0, 0, 0)
              and "Dammsugit" not in stats.call_method("Describe")[0])
        # #2900: the charging LED in the dock (LedTick runs on the Tick after Setup)
        yield from seconds(world, .3)
        led, vacuum = mess.get_editor_property("Led"), one(world, VACUUM)
        dock = vacuum.get_actor_location()
        led_at = led.get_actor_location()
        report["led"] = [led_at.x, led_at.y, led_at.z]
        check("#2900: the docked vacuum's charging LED is lit at its dock",
              mess.get_editor_property("LedOn") and not led.get_editor_property("hidden") and
              (led_at - (dock + u.Vector(*LED_LOCAL_CM))).length() < 1, led=report["led"], dock=str(dock))
        # 2. dust over time, by the real Tick
        mess.set_editor_property("DustEvery", 1.0)
        yield from seconds(world, 2.5)
        early = spots(mess)
        yield from seconds(world, 6.0)
        late = spots(mess)
        mess.set_editor_property("DustEvery", 100000.0)
        report["dust"] = {"early": early, "late": late}
        check("dust appears over time", len(early) >= 1 and all(s["k"] == 1 and s["s"] == 0 for s in late), early=early)
        check("the dust grows: more spots or fuller ones", sum(s["a"] for s in late) > sum(s["a"] for s in early) + .3,
              early=early, late=late)
        d = [s["at"] for s in late if s["at"][2] < FLOOR + 100][-1]
        try:  # (diagnostic: the imported floor's top under the spot, cm)
            hit = u.SystemLibrary.line_trace_single(world, u.Vector(d[0], d[1], d[2] + 60), u.Vector(d[0], d[1], d[2] - 20),
                                                    u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [pawn], u.DrawDebugTrace.NONE, True)
            report["floorUnderDust"] = [str(v) for v in hit.to_tuple()[:6]] if hit else None
        except Exception as error:  # noqa: BLE001
            report["floorUnderDust"] = repr(error)
        if RHI:
            d = [s["at"] for s in late if s["at"][2] < FLOOR + 100][-1]  # (the entry level: no rug over it)
            photo(world, u.Vector(d[0] + 5, d[1] + 5, d[2] + 120), u.Vector(*d), "dust-floor")
        check("dust lies on a floor", all(abs(s["at"][2] - FLOOR) < 1 or s["at"][2] > FLOOR + 200 for s in late), late=late)
        # 3. crumbs through the hook: on the kitchen worktop (the surface nearest the sink's area) and on the floor
        tops = [(s["min"]["unreal"], s["max"]["unreal"]) for s in SURFACES]
        lo, hi = max((t for t in tops if abs(t[1][2] - (FLOOR + 90)) < 6),
                     key=lambda t: (t[1][0] - t[0][0]) * (t[1][1] - t[0][1]))  # the largest worktop-high top
        cx, cy, cz = (lo[0] + hi[0]) / 2, lo[1] + .2 * (hi[1] - lo[1]), hi[2]  # (beside the sink, not over it)
        a = mess.call_method("AddMess", (0, u.Vector(cx, cy, cz), .25, -1, 1))
        b = mess.call_method("AddMess", (0, u.Vector(cx + 8, cy, cz), .25, -1, 1))
        crumbs = [s for s in spots(mess) if s["k"] == 0]
        check("two crumbs close together on the worktop merge into one fuller spot",
              a == b and len(crumbs) == 1 and abs(crumbs[0]["a"] - .5) < .01, crumbs=crumbs)
        check("the crumbs are saved at once", saved_values().get("l1007.mess.n", 0) == len(spots(mess)))
        report["worktop"] = [cx, cy, cz]
        if RHI:
            photo(world, u.Vector(cx - 60, cy + 60, cz + 70), u.Vector(cx, cy, cz), "crumbs-worktop")
        # 4. the vacuum: open the Klk under the stair, take it with E
        grab = one(world, "carry:" + VACUUM)
        vacuum = one(world, VACUUM)
        report["doors"] = open_doors(world, grab.get_actor_location(), 180)
        yield from seconds(world, 1.5)
        if RHI:
            photo(world, led_at + u.Vector(-35, -55, 10), led_at + u.Vector(0, 0, -15), "led-dock")
        yield from aim(world, pawn, pc, hand, grab.get_actor_location(), FLOOR, lambda hit: hit == grab)
        yield from press(world, pc)
        check("normal E takes the vacuum", hand.get_editor_property("HeldActor") == vacuum)
        check("#2900: taken, its LED goes out", not mess.get_editor_property("LedOn") and led.get_editor_property("hidden"))
        # walk out to an open floor in the hall / kitchen: the first dust candidate on the entry level far from walls
        open_floor = max((c for c in SPEC["candidates"] if abs(c["at"][2] - FLOOR) < 1),
                         key=lambda c: -abs(c["at"][0] - 300) - abs(c["at"][1] - 900))["at"]
        # Exercise the cat on the open kitchen floor, then return to the hall for the crumbs.
        yield from look(world, pawn, pc, (300, 410), FLOOR, u.Vector(300, 10, FLOOR + 160))
        # Place a real cat figure on the open floor. The motor and response still use the normal input and Tick.
        cat = one(world, "indoor-cat")
        cat.call_method("HideCat")
        cat.set_editor_properties({"Figure": 0, "Visible": True, "On": 0, "NextMeow": 100.0})
        figure = cat.get_editor_property("FigureActors")[0]
        figure.set_actor_hidden_in_game(False)
        cat.call_method("PlayClip", (2,))
        voice = cat.get_editor_property("FigureVoice")[0]
        wave = cat.get_editor_property("Meows")[voice]
        pitch = cat.get_editor_property("FigurePitch")[0]
        check("#2900: the cat has a meow sound for its voice and a positive coat pitch", wave is not None and pitch > 0)
        nozzle = vacuum.get_actor_transform().transform_location(mess.get_editor_property("HeadLocal"))
        forward = u.Vector(nozzle.x - pawn.get_actor_location().x, nozzle.y - pawn.get_actor_location().y, 0).normal()
        side = u.Vector(-forward.y, forward.x, 0)
        near_cat = u.Vector(nozzle.x, nozzle.y, FLOOR) + side * 85 - forward * 8
        figure.set_actor_location(near_cat, False, True)
        leaves = cat.get_editor_property("Leaves")
        yield from seconds(world, .15)
        check("#2900: the nearby cat stays while the vacuum is switched off",
              not cat.get_editor_property("Leaving") and cat.get_editor_property("Leaves") == leaves)
        figure.set_actor_location(nozzle + u.Vector(340, 0, 0), False, True)
        yield from press(world, pc, "LeftMouseButton")
        check("a click starts the vacuum", mess.get_editor_property("Running"))
        check("#2900: the running vacuum leaves a cat over 3.2 m away alone",
              not cat.get_editor_property("Leaving") and cat.get_editor_property("Leaves") == leaves)
        head = mess.get_editor_property("Head")
        figure.set_actor_location(head + u.Vector(10, 0, 151), False, True)
        yield from seconds(world, .12)
        check("#2900: the running vacuum leaves a cat 1.51 m above its nozzle alone",
              not cat.get_editor_property("Leaving") and cat.get_editor_property("Leaves") == leaves)
        across_wall = next((p for direction in (forward, side, forward * -1, side * -1)
                            for gap in (175, 230, 290)
                            if mess.call_method("Crosses", (head, p := head + direction * gap))), None)
        need(across_wall is not None, f"No wall near the vacuum nozzle at {head}")
        figure.set_actor_location(across_wall, False, True)
        yield from seconds(world, .12)
        check("#2900: the running vacuum leaves the cat alone across a wall",
              not cat.get_editor_property("Leaving") and cat.get_editor_property("Leaves") == leaves)
        need(not mess.call_method("Crosses", (head, near_cat)), f"A wall crosses from {head} to {near_cat}")
        meows, hurts = (cat.get_editor_property(k) for k in ("MeowCount", "Hurts"))
        figure.set_actor_location(near_cat, False, True)
        yield from until(lambda: cat.get_editor_property("Leaving"), time.monotonic() + 6,
                         "The running vacuum did not startle the nearby cat")
        speed = cat.get_editor_property("Speed")
        check("#2900: the running vacuum startles a cat on the same side of the walls once, with a meow",
              cat.get_editor_property("Leaves") == leaves + 1 and cat.get_editor_property("MeowCount") == meows + 1)
        check("#2900: the cat leaves at 1.5 times its ordinary speed without entering the injury state",
              abs(speed - 1.5 * cat.get_editor_property("LeaveSpeedCm")) < 1e-6
              and cat.get_editor_property("Hurts") == hurts
              and not cat.get_editor_property("HurtFlight") and not cat.get_editor_property("AwayFor"))
        yield from seconds(world, .55)
        moved = figure.get_actor_location() - near_cat
        check("#2900: the cat flees away from the nozzle and does not meow again on every tick",
              moved.dot(near_cat - head) > 0 and cat.get_editor_property("MeowCount") == meows + 1,
              moved=str(moved), head=str(head), cat=str(near_cat))
        report["vacuumCat"] = {"speedCmPerSecond": speed, "meows": 1, "travelCm": round(moved.length(), 2),
                               "nozzleToCatCm": round((near_cat - head).length(), 2), "wave": wave.get_name(), "pitch": pitch,
                               "nozzleToCatBehindWallCm": round((across_wall - head).length(), 2)}
        if RHI:
            middle = (head + figure.get_actor_location()) * .5
            photo(world, middle - forward * 135 + u.Vector(0, 0, 83), middle + u.Vector(0, 0, 18), "vacuum-cat")
        cat.call_method("HideCat")
        yield from look(world, pawn, pc, (open_floor[0], open_floor[1]), FLOOR,
                        u.Vector(open_floor[0], open_floor[1] - 400, FLOOR + 160))
        yield from seconds(world, .1)
        motor = mess.get_editor_property("RunSound")
        check("#2900: the click starts the generated vacuum motor",
              mess.get_editor_property("Clicks") == 1 and mess.get_editor_property("Humming")
              and isinstance(motor, u.MetaSoundSource) and motor.get_path_name().startswith(MOTOR + "."),
              clicks=mess.get_editor_property("Clicks"), humming=mess.get_editor_property("Humming"), motor=str(motor))
        yield from seconds(world, .3)
        head = mess.get_editor_property("Head")
        report["head"] = [head.x, head.y, head.z]
        check("the head rests on the floor in front", abs(head.z - FLOOR) < 15 and
              u.Vector(head.x - pawn.get_actor_location().x, head.y - pawn.get_actor_location().y, 0).length() > 50,
              head=report["head"], pawn=str(pawn.get_actor_location()))
        idle_area = swept_area(stats)
        yield from seconds(world, .3)
        check("#2900: the running vacuum with a stationary head adds no area",
              abs(swept_area(stats) - idle_area) < 1e-5)
        # crumbs on the floor ahead of the head, then walk over them with W
        forward = u.Vector(head.x - pawn.get_actor_location().x, head.y - pawn.get_actor_location().y, 0).normal()
        ahead = u.Vector(head.x, head.y, FLOOR) + forward * 70
        mess.call_method("AddMess", (0, ahead, .5, -1, 0))
        floor_crumbs = lambda: [s for s in spots(mess) if s["k"] == 0 and s["s"] == 0]  # noqa: E731
        check("the floor crumbs lie ahead", len(floor_crumbs()) == 1, spots=spots(mess))
        rooms = list(mess.get_editor_property("Rooms"))
        crumb_room = rooms[[s["k"] == 0 and s["s"] == 0 for s in spots(mess)].index(True)]
        report["crumbRoom"] = SPEC["rooms"][crumb_room] if crumb_room >= 0 else crumb_room
        check("#2900: a crumb without a room takes the nearest candidate's room", crumb_room >= 0, room=crumb_room)
        if RHI:
            side = u.Vector(-forward.y, forward.x, 0)
            middle = (u.Vector(head.x, head.y, FLOOR) + ahead) * .5
            photo(world, middle + side * 110 + u.Vector(0, 0, 90), middle, "vacuum-before")
        before = mess.get_editor_property("Vacuumed")
        u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
        try:
            yield from until(lambda: not floor_crumbs(), time.monotonic() + 8, "Walking with the running vacuum did not suck up the crumbs")
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
        yield from seconds(world, .3)
        check("walking over the floor crumbs sucks them up", mess.get_editor_property("Vacuumed") >= before + .5,
              vacuumed=mess.get_editor_property("Vacuumed"))
        check("#2900: walking with the running vacuum records swept area", swept_area(stats) > idle_area + .05)
        check("#2900: sucking something up slurps", mess.get_editor_property("Slurps") >= 1, slurps=mess.get_editor_property("Slurps"))
        check("the worktop crumbs stay", len([s for s in spots(mess) if s["k"] == 0 and s["s"] == 1]) == 1)
        check("#2900: the suck-up bursts the slurp bits", mess.get_editor_property("Bursts") >= 1,
              bursts=mess.get_editor_property("Bursts"))
        if RHI:
            photo(world, middle + side * 110 + u.Vector(0, 0, 90), middle, "vacuum-after")
            here = mess.get_editor_property("Head")
            mess.call_method("Burst", (here,))
            mess.set_editor_property("BitLife", [1.5] * 8)  # (the picture only: the bits live 0.2-0.32 s, held a moment here)
            mess.set_editor_property("BitMax", [3.0] * 8)
            yield
            yield
            photo(world, here - forward * 8 + u.Vector(0, 0, 65), here, "slurp-bits", hide=[vacuum])  # (from above, the vacuum hidden)
        # #2900: the last spot of a room the vacuum took spots from: "Rent i …!" on the badge line
        taken = set(mess.get_editor_property("Rooms"))
        room = next(r for r, name in enumerate(SPEC["rooms"]) if r not in taken and abs(next(
            c["at"][2] for c in SPEC["candidates"] if c["room"] == r) - FLOOR) < 1)
        cleaned = mess.get_editor_property("Cleaned")
        rooms_cleaned = vacuum_stats(stats)[2]
        head = mess.get_editor_property("Head")
        forward = u.Vector(head.x - pawn.get_actor_location().x, head.y - pawn.get_actor_location().y, 0).normal()
        mess.call_method("AddMess", (0, u.Vector(head.x, head.y, FLOOR) + forward * 70, .3, room, 0))
        u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
        try:
            yield from until(lambda: mess.get_editor_property("Cleaned") > cleaned, time.monotonic() + 8,
                             "Sucking up a room's last spot did not announce it")
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
        report["clean"] = {"room": SPEC["rooms"][room], "said": mess.get_editor_property("LastClean")}
        check("#2900: a room's last spot vacuumed up says the web's text", mess.get_editor_property("LastClean")
              == clean_room_name(SPEC["rooms"][room]) and room not in list(mess.get_editor_property("HadMess")), **report["clean"])
        yield from seconds(world, .3)
        check("#2900: the last spot counts a room exactly once", vacuum_stats(stats)[2] == rooms_cleaned + 1,
              before=rooms_cleaned, after=vacuum_stats(stats)[2])
        yield from press(world, pc, "LeftMouseButton")
        check("a click stops it", not mess.get_editor_property("Running") and hand.get_editor_property("HeldActor") == vacuum)
        yield from seconds(world, .1)
        check("#2900: and its sound, with a second click", not mess.get_editor_property("Humming")
              and mess.get_editor_property("Clicks") == 2, clicks=mess.get_editor_property("Clicks"))
        if "-nosound" not in u.SystemLibrary.get_command_line().lower():
            report["motorAudio"] = yield from motor_audio(world, pc, mess, check)
        # #2900: the dust bin and its meter
        dust, cap = mess.get_editor_property("DustBin"), mess.get_editor_property("DustCapacity")
        report["dustBin"] = dust
        check("#2900: the dust bin holds what the vacuum took", cap == SPEC["vacuum"]["capacity"] and dust > .5
              and abs(dust - mess.get_editor_property("Vacuumed")) < 1e-3, dust=dust, vacuumed=mess.get_editor_property("Vacuumed"))
        check("#2900: the meter shows the bin while the vacuum is in the hand", mess.get_editor_property("MeterShown")
              and abs(mess.get_editor_property("MeterPercent") - dust / cap) < 1e-3 and mess.get_editor_property("Meter") is not None,
              percent=mess.get_editor_property("MeterPercent"))
        off_area = swept_area(stats)
        mess.set_editor_property("DustBin", cap - .2)
        # (back on the open floor: the walks above went on towards a wall)
        yield from look(world, pawn, pc, (open_floor[0], open_floor[1]), FLOOR, u.Vector(open_floor[0], open_floor[1] - 400, FLOOR + 160))
        check("#2900: moving with the motor off adds no area and clears the previous head position",
              abs(swept_area(stats) - off_area) < 1e-5 and not mess.get_editor_property("HadHead"))
        yield from press(world, pc, "LeftMouseButton")
        yield from seconds(world, .3)
        head = mess.get_editor_property("Head")
        forward = u.Vector(head.x - pawn.get_actor_location().x, head.y - pawn.get_actor_location().y, 0).normal()
        mess.call_method("AddMess", (0, u.Vector(head.x, head.y, FLOOR) + forward * 70, .5, -1, 0))
        u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
        try:
            yield from until(lambda: mess.get_editor_property("DustBin") >= cap - 1e-6, time.monotonic() + 8,
                             f"The nearly full bin did not fill (spots {spots(mess)}, head {mess.get_editor_property('Head')}, "
                             f"running {mess.get_editor_property('Running')}, skips {mess.get_editor_property('WallSkips')})")
            full_area = swept_area(stats)
            yield from seconds(world, .4)
        finally:
            u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
        rest = [s for s in floor_crumbs() if abs(s["a"] - .3) < .02]
        check("#2900: a nearly full bin takes only its room; the rest of the crumb stays; full is said once",
              len(rest) == 1 and mess.get_editor_property("FullSays") == 1 and mess.get_editor_property("FullSaid"),
              crumbs=floor_crumbs(), says=mess.get_editor_property("FullSays"))
        check("#2900: the running vacuum records area even with the bin full", swept_area(stats) > full_area + .01)
        yield from press(world, pc, "LeftMouseButton")
        check("#2900: the meter turns full", abs(mess.get_editor_property("MeterPercent") - 1) < 1e-6)
        # #2900: walls (src/vacuum.js crosses): a long wall of the entry level, a crumb on its far side
        wall = max(MEASURE["drawings"]["walls"][0], key=lambda w: (w[2] - w[0]) ** 2 + (w[3] - w[1]) ** 2)
        mid = u.Vector((wall[0] + wall[2]) / 2, (wall[1] + wall[3]) / 2, FLOOR + 3.5)
        along = u.Vector(wall[2] - wall[0], wall[3] - wall[1], 0).normal()
        normal = u.Vector(-along.y, along.x, 0)
        near, far = mid + normal * 15, mid - normal * 15
        check("#2900: Crosses sees the wall between its sides, not along one side",
              mess.call_method("Crosses", (near, far)) and not mess.call_method("Crosses", (near, near + along * 25)))
        mess.set_editor_property("DustBin", 0.0)
        mess.set_editor_property("FullSaid", False)
        mess.call_method("AddMess", (0, u.Vector(far.x, far.y, FLOOR), .4, -1, 0))
        count, skips = len(spots(mess)), mess.get_editor_property("WallSkips")
        got = mess.call_method("TakeAt", (near, 35.0, False, 6.0, True))
        check("#2900: a crumb across a wall is left", got == 0 and len(spots(mess)) == count
              and mess.get_editor_property("WallSkips") > skips, got=got)
        check("without the wall rule it would be taken (the cloth's take)", mess.call_method("TakeAt", (near, 35.0, False, 6.0, False)) > .3)
        # #2900: emptying the dust bin into the bins under the sink (src/waste.js emptyVacuum)
        mess.set_editor_property("DustBin", 2.0)
        waste = one(world, "lunden:waste")
        bins = MEASURE["waste"]["bins"]
        boxes = list(waste.get_editor_property("BinBoxes"))
        bin_floor = bins[0]["base"][2] - 12
        report["sinkDoors"] = open_doors(world, u.Vector(*bins[1]["base"]), 70)
        yield from seconds(world, 1.2)
        yield from aim(world, pawn, pc, hand, boxes[0].get_actor_location(), bin_floor, lambda hit: hit == boxes[0])
        yield from press(world, pc)
        check("#2900: Matavfall refuses the dust", waste.get_editor_property("LastRefusal") == "Damm ska slängas i restavfall"
              and abs(mess.get_editor_property("DustBin") - 2) < 1e-6 and hand.get_editor_property("HeldActor") == vacuum,
              refusal=waste.get_editor_property("LastRefusal"))
        before = list(waste.get_editor_property("Amount"))
        yield from aim(world, pawn, pc, hand, boxes[2].get_actor_location(), bin_floor, lambda hit: hit == boxes[2])
        yield from press(world, pc)
        after = list(waste.get_editor_property("Amount"))
        check("#2900: Restavfall takes it: the bin +1, the dust bin empty, the vacuum still in the hand",
              after[2] == before[2] + 1 and mess.get_editor_property("DustBin") == 0 and waste.get_editor_property("Emptied") == 1
              and waste.get_editor_property("LastRefusal") == "Dammsugaren tömd" and hand.get_editor_property("HeldActor") == vacuum,
              before=before, after=after, said=waste.get_editor_property("LastRefusal"))
        yield from press(world, pc)
        check("#2900: an empty vacuum is not emptied again", waste.get_editor_property("LastRefusal") == "Dammsugaren är redan tom"
              and waste.get_editor_property("Emptied") == 1)
        # Exercise the exact conversion and cap independently of frame rate and player movement.
        area = swept_area(stats)
        mess.set_editor_properties({"HadHead": True, "LastHead": u.Vector(), "Head": u.Vector(0, 0, 50)})
        mess.call_method("Sweep", (1.0,))
        check("#2900: 50 cm of vertical head movement sweeps .125 m²", abs(swept_area(stats) - area - .125) < 1e-6)
        area = swept_area(stats)
        mess.set_editor_property("Head", u.Vector(600, 0, 0))
        mess.call_method("Sweep", (1.0,))
        check("#2900: a 6 m move in 1 s caps at .75 m²", abs(swept_area(stats) - area - .75) < 1e-6)
        expected_area, expected_rooms = swept_area(stats), vacuum_stats(stats)[2]
        kept = spots(mess)
        report["kept"] = kept
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, pawn, pc, hand, mess = yield from play()
        yield from seconds(world, .5)
        again = spots(mess)
        check("after a restart the spots are as they were", [(s["k"], s["a"], s["s"]) for s in again]
              == [(s["k"], s["a"], s["s"]) for s in kept], kept=kept, again=again)
        check("the coffee value survives the mess's writes", abs(saved_values().get(COFFEE_WATER, 0) - .25) < .001)
        whole, fraction, rooms = vacuum_stats(stats_for(pc))
        report["vacuumStats"] = {"wholeM2": whole, "remainderM2": fraction, "cleanRoom": rooms}
        check("#2900: whole m², fraction and clean-room counter survive the restart",
              whole > 0 and 0 < fraction < 1 and abs(whole + fraction - expected_area) < 1e-6 and rooms == expected_rooms,
              **report["vacuumStats"])
        ui = pc.get_component_by_class(u.load_class(None, UI))
        menu = ui.get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield
        menu.get_editor_property("ExtStats").get_editor_property("on_clicked").broadcast()
        widget_class = u.load_class(None, STATS_WIDGET)

        def stats_window():
            return next((w for w in u.ObjectIterator(widget_class) if w.get_world() == world and w.is_in_viewport()), None)

        shown = yield from until(stats_window, time.monotonic() + 15, "The menu did not open the statistics")
        rows = str(shown.get_editor_property("Rows").get_content().get_text())
        expected_row = f"Dammsugit   {whole + fraction:.1f} m²"
        check("#2900: the menu shows the vacuumed area to one decimal", expected_row in rows, rows=rows)
        report["vacuumStats"]["row"] = expected_row
        if RHI:
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = set(shots.glob("*.png"))
            u.SystemLibrary.execute_console_command(world, "shot showui")
            shot = yield from until(lambda: next(iter(set(shots.glob("*.png")) - before), None),
                                    time.monotonic() + 45, "No statistics screenshot")
            (OUT / "vacuum-statistics.png").write_bytes(shot.read_bytes())
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_MESS_TEST " + json.dumps(report))
        u.log("LUNDEN_MESS_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
