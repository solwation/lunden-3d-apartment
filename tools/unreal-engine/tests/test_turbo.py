"""#2835: Kaffeturbo in Play In Editor on L_Lunden — rules, real coffee drinking, speeds, FOV, duration, HUD and music.

Run with the silent mixer (the mixer runs, nothing reaches loudspeakers) and offscreen RHI for HUD screenshots:
    run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_turbo

1. Contract rules (ClockOverride): verifies BP_LundenTurbo against every fixture in tools/unreal-engine/turbo-contract.json
   (15 sips = 3 cups threshold, 300 s window expiry, 120 s duration, extension up to 240 s, ease-in/out k & speed,
   last 5 s ending flag & 1.25x music rate, restart requiring fresh cups).
2. Real PIE play on L_Lunden:
   - Baseline walk, indoor sprint, crouch, outdoor sprint speeds (actual movement cm/s and MaxWalkSpeed), FOV and
     silent SM_LundenTurbo submix recording.
   - Real input (E + LeftMouseButton) drinking 3 full cups of coffee (15 sips of 0.2): stays inactive + silent after
     1 cup, 2 cups, and 14 sips; triggers Kaffeturbo on the 15th sip.
   - Captures HUD screenshots (before cup, pop "Kaffeturbo!", active bar + rainbow edge), verifies SC_LundenMusic class
     and audible SM_LundenTurbo recording, measures boosted walk / indoor sprint / crouch / outdoor sprint speeds and
     widened FOV against the web contract.
   - Measures the full unmodified 120 s duration in real PIE time, checks 1.25x pitch rate during the last 5 s,
     confirms natural stop (silent recording, restored speeds & FOV), and proves a second round requires 3 fresh cups.

Writes Saved/Turbo2835/result.json, WAV recordings and PNG screenshots; logs LUNDEN_TURBO_TEST_OK.
"""
import array
import json
import math
from pathlib import Path
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
TESTS = REPO / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
SUBMIX = "/Game/Lunden/Generated/Turbo/SM_LundenTurbo"
MUSIC_WAVE = "/Game/Lunden/Generated/Turbo/SW_LundenTurboMusic"
MUSIC_CLASS = "/Game/Lunden/Audio/SC_LundenMusic"
OUT = PROJECT / "Saved/Turbo2835"
C = json.loads((REPO / "tools/unreal-engine/turbo-contract.json").read_text(encoding="utf-8"))
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
COFFEE_SPEC = MEASUREMENTS["interaction"]["coffee"]

u.AutomationScheduler.set_latent_command_timeout(420)
result, problems = {"engine": u.SystemLibrary.get_engine_version(), "source": MEASUREMENTS.get("sourceCommit", "")}, []


def check(ok, what, **details):
    result.setdefault("checks", []).append({"check": what, "ok": bool(ok), **details})
    if not ok:
        problems.append(f"{what}: {details}" if details else what)
        u.log_error("LUNDEN_TURBO_PROBLEM " + (f"{what}: {details}" if details else what))
    return bool(ok)


def until(get, wait, name):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        val = get()
        if val:
            return val
        yield
    raise RuntimeError(f"Timed out: {name}")


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 40, f"game time +{seconds}s")


def key_obj(name):
    k = u.Key()
    k.import_text(name)
    return k


def press(world, pc, key_name):
    bound = key_obj(key_name)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key_name} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 2, key_name + " down")
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key_name}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 2, key_name + " up")
    yield
    yield


def shot(world, pc, name):
    if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
        return
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 1000, 20, name + ".png")
    result.setdefault("pictures", []).append(picture.name)


def rms_db(path):
    with wave.open(str(path), "rb") as w:
        width, frames = w.getsampwidth(), w.readframes(w.getnframes())
    if width != 2:
        raise RuntimeError(f"{path.name}: {8 * width}-bit, expected 16-bit")
    samples = array.array("h", frames)
    if not samples:
        return -200.0
    mean = sum(s * s for s in samples) / len(samples)
    return 10 * math.log10(max(mean, 1e-12) / (32768.0 ** 2))


def record(world, submix, name, duration):
    target = OUT / (name + ".wav")
    target.unlink(missing_ok=True)
    u.AudioMixerLibrary.start_recording_output(world, duration, submix)
    yield from at_time(world, duration)
    u.AudioMixerLibrary.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, name, str(OUT), submix)
    yield from until(lambda: target.is_file() and target.stat().st_size > 44, 15, name + ".wav")
    yield from at_time(world, 0.1)
    level = round(rms_db(target), 2)
    result.setdefault("recordings", {})[name] = level
    return level


def place_pawn(world, pawn, pc, loc, yaw_deg, pitch_deg=0.0):
    pawn.set_actor_location(loc, False, True)
    pawn.character_movement.stop_movement_immediately()
    pc.set_control_rotation(u.Rotator(roll=0.0, pitch=pitch_deg, yaw=yaw_deg))
    yield from at_time(world, 0.25)


def measure_speed(world, pawn, pc, start_loc, yaw_deg, sprint=False, crouch=False, warmup_sec=0.35, hold_sec=0.50):
    """Hold W (and optional Shift / Ctrl) on a clear straight path and measure actual horizontal speed (cm/s)."""
    yield from place_pawn(world, pawn, pc, start_loc, yaw_deg, 0.0)
    mod = "LeftShift" if sprint else ("LeftControl" if crouch else None)
    if mod:
        u.SystemLibrary.execute_console_command(world, f"Input.+key {mod} 1", pc)
        yield from at_time(world, 0.12)
    u.SystemLibrary.execute_console_command(world, "Input.+key W 1", pc)
    # Wait to reach steady-state CharacterMovement speed before sampling
    yield from at_time(world, warmup_sec)
    t0 = u.GameplayStatics.get_time_seconds(world)
    p0 = pawn.get_actor_location()
    vel_samples = []
    max_walk = float(pawn.character_movement.get_editor_property("max_walk_speed"))
    max_crouch = float(pawn.character_movement.get_editor_property("max_walk_speed_crouched"))
    end_t = t0 + hold_sec
    while u.GameplayStatics.get_time_seconds(world) < end_t:
        v = pawn.get_velocity()
        vel_samples.append(math.hypot(v.x, v.y))
        yield
    t1 = u.GameplayStatics.get_time_seconds(world)
    p1 = pawn.get_actor_location()
    u.SystemLibrary.execute_console_command(world, "Input.-key W", pc)
    if mod:
        u.SystemLibrary.execute_console_command(world, f"Input.-key {mod}", pc)
    yield from at_time(world, 0.18)
    pawn.character_movement.stop_movement_immediately()
    dt = max(1e-6, t1 - t0)
    dist = math.hypot(p1.x - p0.x, p1.y - p0.y)
    avg_cm_s = dist / dt
    peak_cm_s = max(vel_samples) if vel_samples else 0.0
    return {
        "avgCmS": round(avg_cm_s, 2),
        "avgMS": round(avg_cm_s / 100.0, 4),
        "peakCmS": round(peak_cm_s, 2),
        "maxWalkSpeed": round(max_walk, 2),
        "maxWalkSpeedCrouched": round(max_crouch, 2),
        "distanceCm": round(dist, 2),
        "dt": round(dt, 4),
    }


def reset_turbo(turbo):
    turbo.call_method("StopTurbo")
    turbo.set_editor_properties({
        "ClockOverride": -1.0, "UntilTime": -1.0, "StartedAt": -1.0,
        "K": 0.0, "SpeedFactor": 1.0, "LeftSeconds": 0.0,
        "Active": False, "Ending": False, "WasActive": False, "WasBoosted": False,
        "Count": 0, "MusicStarts": 0, "MusicStops": 0, "MusicRate": 1.0,
        "SipTimes": [], "SipAmounts": [], "SipTotalInWindow": 0.0,
    })


def verify_contract_rules(turbo):
    """Run every fixture from turbo-contract.json directly against BP_LundenTurbo using ClockOverride."""
    f = C["fixtures"]
    reset_turbo(turbo)

    # 1. Threshold: 14 sips inactive, 15th sip active (120 s)
    th = f["threshold"]
    for i in range(1, 16):
        turbo.set_editor_property("ClockOverride", float(i))
        turbo.call_method("Drink", (float(th["sipAmount"]),))
        if i == 14:
            check(not turbo.get_editor_property("Active") and turbo.get_editor_property("Count") == 0,
                  "rule: 14 sips (2.8 cups) do not trigger turbo",
                  active=turbo.get_editor_property("Active"), total=turbo.get_editor_property("SipTotalInWindow"))
        if i == 15:
            check(turbo.get_editor_property("Active") and turbo.get_editor_property("Count") == 1
                  and abs(turbo.get_editor_property("LeftSeconds") - th["after15"]["left"]) < 1e-4,
                  "rule: 15th sip (3.0 cups) starts turbo for 120 s",
                  active=turbo.get_editor_property("Active"), left=turbo.get_editor_property("LeftSeconds"))

    # 2. Window expiry (300 s)
    reset_turbo(turbo)
    turbo.set_editor_property("ClockOverride", 0.0)
    turbo.call_method("Drink", (1.0,))
    turbo.set_editor_property("ClockOverride", 10.0)
    turbo.call_method("Drink", (1.0,))
    turbo.set_editor_property("ClockOverride", 311.0)
    turbo.call_method("Drink", (1.0,))
    turbo.set_editor_property("ClockOverride", 312.0)
    turbo.call_method("Drink", (1.0,))
    check(not turbo.get_editor_property("Active") and len(turbo.get_editor_property("SipTimes")) == 2,
          "rule: sips older than 300 s window are pruned and do not trigger turbo",
          active=turbo.get_editor_property("Active"), kept=len(turbo.get_editor_property("SipTimes")))
    turbo.set_editor_property("ClockOverride", 313.0)
    turbo.call_method("Drink", (1.0,))
    check(turbo.get_editor_property("Active") and turbo.get_editor_property("Count") == 1,
          "rule: 3rd fresh cup within 300 s triggers turbo",
          active=turbo.get_editor_property("Active"), left=turbo.get_editor_property("LeftSeconds"))

    # 3. Extension & 240 s cap
    reset_turbo(turbo)
    turbo.set_editor_property("ClockOverride", 0.0)
    turbo.call_method("Drink", (float(C["turbo"]["cups"]),))
    turbo.set_editor_property("ClockOverride", 10.0)
    turbo.call_method("Drink", (1.0,))
    left_ext = float(turbo.get_editor_property("LeftSeconds"))
    turbo.set_editor_property("ClockOverride", 20.0)
    turbo.call_method("Drink", (float(C["turbo"]["cups"]),))
    left_cap = float(turbo.get_editor_property("LeftSeconds"))
    check(abs(left_ext - f["extendAndCap"]["afterOneMore"]["left"]) < 1e-4
          and abs(left_cap - f["extendAndCap"]["capped"]["left"]) < 1e-4,
          "rule: drinking while active extends duration and caps at 240 s",
          extended=left_ext, capped=left_cap)

    # 4. Ease-in and ease-out (StepTurbo)
    reset_turbo(turbo)
    t_now = 0.0
    turbo.set_editor_property("ClockOverride", t_now)
    turbo.call_method("Drink", (float(C["turbo"]["cups"]),))
    ease_in_by_step = {row["step"]: row for row in f["ease"]["easeIn"]}
    worst_in = 0.0
    for step in range(1, 16):
        t_now = round(t_now + 0.1, 6)
        turbo.set_editor_property("ClockOverride", t_now)
        turbo.call_method("StepTurbo", (0.1,))
        if step in ease_in_by_step:
            row = ease_in_by_step[step]
            worst_in = max(worst_in, abs(turbo.get_editor_property("K") - row["k"]),
                           abs(turbo.get_editor_property("SpeedFactor") - row["speed"]))
    t_now = float(C["turbo"]["seconds"]) + 0.1
    ease_out_by_step = {row["step"]: row for row in f["ease"]["easeOut"]}
    worst_out = 0.0
    for step in range(1, 51):
        t_now = round(t_now + 0.1, 6)
        turbo.set_editor_property("ClockOverride", t_now)
        turbo.call_method("StepTurbo", (0.1,))
        if step in ease_out_by_step:
            row = ease_out_by_step[step]
            worst_out = max(worst_out, abs(turbo.get_editor_property("K") - row["k"]),
                            abs(turbo.get_editor_property("SpeedFactor") - row["speed"]))
    check(worst_in < 1e-4 and worst_out < 1e-4,
          "rule: ease-in and ease-out match src/turbo.js", worstIn=round(worst_in, 6), worstOut=round(worst_out, 6))

    # 5. Ending flag (last 5 s), 1.25x music rate, expiry and fresh cups for round 2
    reset_turbo(turbo)
    turbo.set_editor_property("ClockOverride", 0.0)
    turbo.call_method("Drink", (float(C["turbo"]["cups"]),))
    turbo.set_editor_property("ClockOverride", 114.0)
    turbo.call_method("StepTurbo", (0.016,))
    end_before = bool(turbo.get_editor_property("Ending"))
    rate_before = float(turbo.get_editor_property("MusicRate"))
    turbo.set_editor_property("ClockOverride", 116.0)
    turbo.call_method("StepTurbo", (0.016,))
    end_during = bool(turbo.get_editor_property("Ending"))
    rate_during = float(turbo.get_editor_property("MusicRate"))
    turbo.set_editor_property("ClockOverride", 120.1)
    turbo.call_method("StepTurbo", (0.1,))
    ended_active = bool(turbo.get_editor_property("Active"))
    turbo.set_editor_property("ClockOverride", 125.0)
    turbo.call_method("Drink", (1.0,))
    after_one = bool(turbo.get_editor_property("Active"))
    turbo.set_editor_property("ClockOverride", 126.0)
    turbo.call_method("Drink", (2.0,))
    restarted = bool(turbo.get_editor_property("Active")) and int(turbo.get_editor_property("Count")) == 2
    check((not end_before) and abs(rate_before - 1.0) < 1e-4 and end_during and abs(rate_during - 1.25) < 1e-4
          and (not ended_active) and (not after_one) and restarted,
          "rule: ending flag, 1.25x rate, expiry and fresh round",
          endBefore=end_before, rateBefore=rate_before, endDuring=end_during, rateDuring=rate_during,
          endedActive=ended_active, afterOne=after_one, restarted=restarted)
    reset_turbo(turbo)


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    worlds = u.get_editor_subsystem(u.UnrealEditorSubsystem)

    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not map_world:
        raise RuntimeError(f"Could not load {MAP}")
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})

    levels.editor_request_begin_play()
    try:
        world = yield from until(worlds.get_game_world, 45, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()
        hand = yield from until(
            lambda: next((c for c in pawn.get_components_by_class(u.ActorComponent)
                          if c.get_class().get_name() == "BPC_LundenHand_C" and c.get_editor_property("HomeReady")), None),
            25, "BPC_LundenHand HomeReady")
        kitchen = yield from until(
            lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:coffee") or [None])[0],
            20, "BP_LundenCoffee")
        turbo = yield from until(
            lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:turbo") or [None])[0],
            20, "BP_LundenTurbo")

        submix = u.load_asset(SUBMIX)
        music_wave = u.load_asset(MUSIC_WAVE)
        music_class = u.load_asset(MUSIC_CLASS)
        check(music_wave is not None and music_wave.get_editor_property("sound_class_object") == music_class
              and music_wave.get_editor_property("sound_submix_object") == submix
              and bool(music_wave.get_editor_property("looping")),
              "audio routing: SW_LundenTurboMusic uses SC_LundenMusic, SM_LundenTurbo and loops")

        u.SystemLibrary.execute_console_command(world, "au.NeverDisableSubmixes 1", pc)
        u.SystemLibrary.execute_console_command(world, "DisableAllScreenMessages", pc)
        final_gain = u.SystemLibrary.get_console_variable_float_value("au.LinearGainScalarForFinalOutut")
        result["finalOutputGain"] = final_gain
        if final_gain != 0.0:
            raise RuntimeError("Run with run-tests.ps1 -WithSound: au.LinearGainScalarForFinalOutut must be 0")

        yield from at_time(world, 0.5)

        # 1. Deterministic contract rules check
        verify_contract_rules(turbo)
        yield from at_time(world, 0.25)

        # 2. Baseline speeds, FOV and silent audio before turbo
        half_h = pawn.capsule_component.get_scaled_capsule_half_height()
        # Clear indoor straightaway in L1007 passage -> living room (x = 250 cm, y = 600 -> 1120 cm, yaw +90 = south)
        indoor_start = u.Vector(250.0, 600.0, 1.4 + half_h + 2.0)
        # Clear outdoor straightaway on courtyard south of Hus L (x = -1500 -> -2500 cm, y = 2000 cm, yaw 180 = west)
        outdoor_start = u.Vector(-1500.0, 2000.0, half_h + 2.0)

        before = {}
        before["walk"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0)
        before["runIndoor"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0, sprint=True, warmup_sec=0.35, hold_sec=0.45)
        before["crouch"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0, crouch=True)
        before["runOutdoor"] = yield from measure_speed(world, pawn, pc, outdoor_start, 180.0, sprint=True, warmup_sec=0.50, hold_sec=0.50)
        before["fovHorizontal"] = round(float(pc.player_camera_manager.get_fov_angle()), 4)
        before["musicDb"] = yield from record(world, submix, "before_turbo", 1.2)
        result["before"] = before
        check(before["musicDb"] < -60.0, "SM_LundenTurbo is silent before turbo", db=before["musicDb"])

        # 3. Real coffee drinking in L1007 kitchen via E + LeftMouseButton
        def actor_by_tag(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
            if len(found) != 1:
                raise RuntimeError(f"Expected 1 actor tagged {tag}, got {len(found)}")
            return found[0]

        def aim_and_use(target_vec):
            stand_loc = u.Vector(430.0, target_vec.y, 1.4 + half_h + 2.0)
            pawn.set_actor_location(stand_loc, False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from at_time(world, 0.25)
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target_vec))
            yield from at_time(world, 0.2)
            yield from press(world, pc, "E")
            yield from at_time(world, 0.3)

        # Open cup cabinet with E and fill all 3 mugs (brew/pour already tested by test_coffee.py)
        yield from aim_and_use(actor_by_tag("coffee:cabinet").get_actor_location())
        check(bool(kitchen.get_editor_property("CabinetOpen")), "cup cabinet opened with E")
        kitchen.set_editor_property("CupAmounts", [1.0, 1.0, 1.0])
        kitchen.call_method("RestoreCupVisuals")
        yield from at_time(world, 0.2)

        cup_ids = [row["id"] for row in COFFEE_SPEC["cups"]]
        counter_vec = u.Vector(*COFFEE_SPEC["counter"])
        sip_wait = C["cup"]["sipCooldown"] + 0.08

        # Cup 1 (5 sips)
        yield from aim_and_use(actor_by_tag("carry:" + cup_ids[0]).get_actor_location())
        check(hand.get_editor_property("Held") >= 0, "cup 1 taken with E")
        # Look slightly toward kitchen window/counter for a clear baseline picture holding the mug
        pc.set_control_rotation(u.Rotator(roll=0.0, pitch=-8.0, yaw=-25.0))
        yield from at_time(world, 0.3)
        yield from shot(world, pc, "01-before-turbo-holding-cup")
        for _ in range(5):
            yield from press(world, pc, "LeftMouseButton")
            yield from at_time(world, sip_wait)
        check(int(kitchen.get_editor_property("CoffeeSips")) == 5
              and abs(float(list(kitchen.get_editor_property("CupAmounts"))[0])) < 0.01
              and not bool(turbo.get_editor_property("Active")),
              "cup 1 drunk (5 sips = 1 cup): empty, turbo still inactive",
              sips=kitchen.get_editor_property("CoffeeSips"), active=turbo.get_editor_property("Active"))
        yield from aim_and_use(counter_vec)

        # Cup 2 (5 sips -> 2 cups total)
        yield from aim_and_use(actor_by_tag("carry:" + cup_ids[1]).get_actor_location())
        for _ in range(5):
            yield from press(world, pc, "LeftMouseButton")
            yield from at_time(world, sip_wait)
        two_cup_db = yield from record(world, submix, "after_two_cups", 1.0)
        check(int(kitchen.get_editor_property("CoffeeSips")) == 10
              and not bool(turbo.get_editor_property("Active")) and two_cup_db < -60.0,
              "cup 2 drunk (10 sips = 2 cups): turbo still inactive and music silent",
              sips=kitchen.get_editor_property("CoffeeSips"), db=two_cup_db)
        yield from aim_and_use(counter_vec + u.Vector(0.0, 22.0, 0.0))

        # Cup 3: first 4 sips (14 total = 2.8 cups -> still inactive), then 15th sip triggers Kaffeturbo!
        yield from aim_and_use(actor_by_tag("carry:" + cup_ids[2]).get_actor_location())
        for _ in range(4):
            yield from press(world, pc, "LeftMouseButton")
            yield from at_time(world, sip_wait)
        check(int(kitchen.get_editor_property("CoffeeSips")) == 14
              and not bool(turbo.get_editor_property("Active")),
              "14 sips (2.8 cups) still inactive before final sip")

        # 15th sip -> Kaffeturbo!
        yield from press(world, pc, "LeftMouseButton")
        yield from until(lambda: bool(turbo.get_editor_property("Active")), 3.0, "Kaffeturbo start on 15th sip")
        t_start = float(turbo.get_editor_property("StartedAt"))
        check(int(turbo.get_editor_property("Count")) == 1
              and bool(turbo.get_editor_property("MusicPlaying"))
              and int(turbo.get_editor_property("MusicStarts")) == 1,
              "15th sip (3 cups) starts Kaffeturbo and music",
              startedAt=round(t_start, 3), count=turbo.get_editor_property("Count"))

        # Capture big pop HUD ("Kaffeturbo!" + rainbow edge while holding cup in kitchen)
        pc.set_control_rotation(u.Rotator(roll=0.0, pitch=-8.0, yaw=-25.0))
        yield from at_time(world, 0.45)
        yield from shot(world, pc, "02-turbo-pop-hud")
        # Wait past 1.8 s pop so compact banner + progress bar + full k (~1.0) show
        yield from at_time(world, 2.0)
        yield from shot(world, pc, "03-turbo-active-hud")

        # Record audible music on SM_LundenTurbo
        active_db = yield from record(world, submix, "during_turbo", 2.0)
        check(active_db > -45.0, "SM_LundenTurbo plays audible Kaffeturbo music", db=active_db)

        # Measure live speeds & FOV during full Kaffeturbo (k ≈ 1.0)
        during = {"musicDb": active_db, "k": round(float(turbo.get_editor_property("K")), 5),
                  "speedFactor": round(float(turbo.get_editor_property("SpeedFactor")), 5)}
        during["fovHorizontal"] = round(float(pc.player_camera_manager.get_fov_angle()), 4)
        during["walk"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0)
        during["runIndoor"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0, sprint=True, warmup_sec=0.35, hold_sec=0.45)
        during["crouch"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0, crouch=True)
        during["runOutdoor"] = yield from measure_speed(world, pawn, pc, outdoor_start, 180.0, sprint=True, warmup_sec=0.50, hold_sec=0.50)
        result["during"] = during

        # Compare measured speeds & FOV against web contract (within 5% movement tolerance, 0.2 deg FOV)
        want_cm = C["player"]["speedsCm"]["turbo"]
        check(abs(during["walk"]["avgCmS"] - want_cm["walk"]) / want_cm["walk"] < 0.05,
              "turbo walk speed matches web (288 cm/s = 1.8x)", got=during["walk"]["avgCmS"], want=want_cm["walk"])
        check(abs(during["runIndoor"]["avgCmS"] - want_cm["run"]) / want_cm["run"] < 0.05,
              "turbo indoor sprint matches web (576 cm/s = 1.8x)", got=during["runIndoor"]["avgCmS"], want=want_cm["run"])
        check(abs(during["crouch"]["avgCmS"] - want_cm["crouch"]) / want_cm["crouch"] < 0.05,
              "turbo crouch speed matches web (144 cm/s = 1.8x)", got=during["crouch"]["avgCmS"], want=want_cm["crouch"])
        check(abs(during["runOutdoor"]["avgCmS"] - want_cm["runOutdoor"]) / want_cm["runOutdoor"] < 0.06,
              "turbo outdoor sprint matches web (864 cm/s = 1.8x)", got=during["runOutdoor"]["avgCmS"], want=want_cm["runOutdoor"])
        check(abs(during["fovHorizontal"] - C["player"]["fovDeg"]["turboHorizontal"]) < 0.25,
              "turbo FOV widens as web (+6 deg vertical)", got=during["fovHorizontal"], want=C["player"]["fovDeg"]["turboHorizontal"])

        # Wait naturally for the real 120 s duration: verify ending speed-up in the last 5 s and natural expiry
        ending_seen = False
        ending_rate_seen = 1.0
        deadline = time.monotonic() + 180.0
        while bool(turbo.get_editor_property("Active")):
            if time.monotonic() > deadline:
                raise RuntimeError("Timed out waiting for 120 s Kaffeturbo to expire")
            if bool(turbo.get_editor_property("Ending")):
                ending_seen = True
                ending_rate_seen = float(turbo.get_editor_property("MusicRate"))
            yield
        t_end = u.GameplayStatics.get_time_seconds(world)
        measured_duration = round(t_end - t_start, 3)
        result["duration"] = {
            "startedAt": round(t_start, 3),
            "endedAt": round(t_end, 3),
            "measuredSeconds": measured_duration,
            "webSeconds": C["turbo"]["seconds"],
            "endingSeen": ending_seen,
            "endingMusicRate": round(ending_rate_seen, 4),
        }
        check(abs(measured_duration - C["turbo"]["seconds"]) < 1.5,
              "real PIE turbo duration matches web 120 s", measured=measured_duration, want=C["turbo"]["seconds"])
        check(ending_seen and abs(ending_rate_seen - C["turbo"]["endingRate"]) < 0.01,
              "ending phase speeds music up to 1.25x in final 5 s",
              endingSeen=ending_seen, rate=ending_rate_seen)
        check(not bool(turbo.get_editor_property("MusicPlaying")) and int(turbo.get_editor_property("MusicStops")) == 1,
              "music stops automatically when turbo ends")

        # Wait for k to ease out to 0, then verify restored speeds, FOV and silent submix
        yield from until(lambda: float(turbo.get_editor_property("K")) <= 0.0 and not bool(turbo.get_editor_property("WasBoosted")),
                         10.0, "turbo ease-out to 0")
        after = {}
        after["walk"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0)
        after["runIndoor"] = yield from measure_speed(world, pawn, pc, indoor_start, 90.0, sprint=True)
        after["fovHorizontal"] = round(float(pc.player_camera_manager.get_fov_angle()), 4)
        after["musicDb"] = yield from record(world, submix, "after_turbo", 1.2)
        result["after"] = after
        want_norm = C["player"]["speedsCm"]["normal"]
        check(abs(after["walk"]["avgCmS"] - want_norm["walk"]) / want_norm["walk"] < 0.05,
              "post-turbo walk speed returns to normal (160 cm/s)", got=after["walk"]["avgCmS"], want=want_norm["walk"])
        check(abs(after["runIndoor"]["avgCmS"] - want_norm["run"]) / want_norm["run"] < 0.05,
              "post-turbo sprint speed returns to normal (320 cm/s)", got=after["runIndoor"]["avgCmS"], want=want_norm["run"])
        check(abs(after["fovHorizontal"] - C["player"]["fovDeg"]["normalHorizontal"]) < 0.25,
              "post-turbo FOV returns to normal", got=after["fovHorizontal"], want=C["player"]["fovDeg"]["normalHorizontal"])
        check(after["musicDb"] < -60.0, "SM_LundenTurbo is silent again after turbo ends", db=after["musicDb"])

        # 4. New round requires fresh cups (still holding cup 3 in hand)
        kitchen.set_editor_property("CupAmounts", [0.0, 0.0, 1.0])
        kitchen.call_method("RestoreCupVisuals")
        for _ in range(5):
            yield from press(world, pc, "LeftMouseButton")
            yield from at_time(world, sip_wait)
        check(not bool(turbo.get_editor_property("Active")) and int(turbo.get_editor_property("Count")) == 1,
              "new round: 1 fresh cup after expiry is not enough")
        # 2 more fresh cups (total 3 fresh cups) start round 2
        for _ in range(2):
            kitchen.set_editor_property("CupAmounts", [0.0, 0.0, 1.0])
            kitchen.call_method("RestoreCupVisuals")
            for _ in range(5):
                yield from press(world, pc, "LeftMouseButton")
                yield from at_time(world, sip_wait)
        check(bool(turbo.get_editor_property("Active")) and int(turbo.get_editor_property("Count")) == 2,
              "new round: 3 fresh cups start round 2", count=turbo.get_editor_property("Count"))
        turbo.call_method("StopTurbo")

        result["ok"] = not problems
        result["problems"] = problems
        if problems:
            raise RuntimeError("Kaffeturbo PIE problems: " + "; ".join(problems))
        u.log("LUNDEN_TURBO_TEST_OK")
    finally:
        try:
            levels.editor_request_end_play()
            deadline = time.monotonic() + 20.0
            while worlds.get_game_world() and time.monotonic() < deadline:
                yield
        finally:
            slots.restore()
            (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
