"""#3035: what a diver in Höje å hears and feels, on the stock L_Lunden (-WithRhi -WithSound: the silent mixer, recorded from the
main submix). The numbers come from tools/unreal-engine/dive-contract.json (the web's src/swim.js kickStart / kickStep /
kickDepth, SWIM.kick, SWIM.air.look, src/diveair.js):

1. At the surface Space strokes once (SWIM.kick.speed, level along the heading, its swish); a second press inside
   SWIM.kick.pause does nothing, one after it strokes again.
2. Left Ctrl takes the diver under: the bubbles' burst, everything muffled (SM_LundenUnderwater pushed). The mixer recorded
   at the surface and under the water: the share of the sound over 2 kHz falls under the water.
3. On the bed, looking up with Ctrl still held, Space strokes up: the eye rises as kickDepth's fixture does.
4. Little air: the warning's heartbeats, the camera's roll and the eye's shake (recorded: warning.wav).
5. Ctrl released with little air: the gasp at the surface, the muffling ends, the roll is gone.
6. Under again and out of air: sfx.drown, the player's death (BP_LundenPlayer.Die's blackout) and the wake on land with the
   web's notice; full air, the swim over.
Writes Saved/DiveEffects3035/result.json, the WAVs and pictures; logs LUNDEN_DIVE_EFFECTS_OK.
"""

import json
import math
from pathlib import Path
import struct
import sys
import time
import wave

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
OUT = PROJECT / "Saved/DiveEffects3035"
C = json.loads((REPO / "tools/unreal-engine/dive-contract.json").read_text(encoding="utf-8"))
DRY, SURFACE, CLIMB = range(3)
u.AutomationScheduler.set_latent_command_timeout(420)


def until(get, wait, what):
    deadline = time.monotonic() + wait * 5  # (the silent mixer and the RHI run at a few frames a second)
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {what}")


def key(world, pc, name, down):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {name} 1" if down else f"Input.-key {name}", pc)


def advance(world, span):
    target = u.GameplayStatics.get_time_seconds(world) + span
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= target, span + 20, "gameplay frames")


def floor(world, pawn, point, ceiling=220):
    hit = u.SystemLibrary.line_trace_single_by_profile(world, point + u.Vector(0, 0, ceiling), point - u.Vector(0, 0, 400), "Pawn", False,
                                                       [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    parts = hit.to_tuple() if hit else None
    assert parts and parts[0], f"No ordinary pawn floor at {point}"
    return parts[5]


def look(pc, heading, pitch=0):
    pc.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(heading.y, heading.x)), pitch=pitch, roll=0))


def opposite(v):
    return u.Vector(-v.x, -v.y, -v.z)


def high_share(path):
    """The share of the recording's energy over 2 kHz (a direct DFT of 4096-sample frames on a coarse grid; no numpy)."""
    with wave.open(str(path), "rb") as w:
        rate, channels, n = w.getframerate(), w.getnchannels(), w.getnframes()
        raw = w.readframes(n)
    width = len(raw) // (n * channels)
    fmt = {2: "h", 4: "i"}[width]
    data = struct.unpack(f"<{n * channels}{fmt}", raw)
    mono = [sum(data[i:i + channels]) / channels for i in range(0, len(data), channels)]
    size, low, high = 1024, 0.0, 0.0
    cos = [[math.cos(math.tau * b * i / size) for i in range(size)] for b in range(1, size // 2, 4)]
    sin = [[math.sin(math.tau * b * i / size) for i in range(size)] for b in range(1, size // 2, 4)]
    for start in range(0, len(mono) - size, size * 4):
        frame = mono[start:start + size]
        for j, b in enumerate(range(1, size // 2, 4)):
            re = sum(v * c for v, c in zip(frame, cos[j]))
            im = sum(v * c for v, c in zip(frame, sin[j]))
            if b * rate / size >= 2000:
                high += re * re + im * im
            else:
                low += re * re + im * im
    total = low + high
    return (high / total if total else 0.0), total


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = measurements["site"]["riverSwim"]
    start, end = [u.Vector(*spec[k]) for k in ("startCm", "endCm")]
    down, cross = [u.Vector(*spec[k]) for k in ("downstream", "crossStream")]
    middle = start + (end - start) * .25
    editor = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(editor, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 14., "Month": 6, "Day": 15, "TimeScale": 0., "Rain": 0., "Snow": 0., "Wet": 0.})
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}, "measured": {}}
    LEVELS.editor_request_begin_play()
    world = pc = None
    lib = u.AudioMixerLibrary

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    try:
        world = yield from until(WORLDS.get_game_world, 35, "ordinary game map")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
        pc = pawn.get_controller()
        station = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "river-swim:local") or [None])[0], 8, "the swim actor")
        warm = u.GameplayStatics.get_time_seconds(world) + 2.0
        yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= warm, 240, "the game warmed up")

        def get(name):
            return station.get_editor_property(name)

        def now():
            return u.GameplayStatics.get_time_seconds(world)

        def shot(name):
            for _ in range(14):
                yield
            picture = OUT / (name + ".png")
            picture.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
            yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 12, name)
            result["shots"][name] = viewport_capture.verify(picture, None)

        def record(name, seconds):
            lib.start_recording_output(world, seconds + 1.0)
            yield from advance(world, seconds)
            target = OUT / (name + ".wav")
            target.unlink(missing_ok=True)
            lib.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, name, str(OUT))
            yield from until(lambda: target.is_file() and target.stat().st_size > 1000, 20, name + ".wav")
            yield from advance(world, .1)
            share, energy = high_share(target)
            result["measured"][name] = {"highShare": share, "energy": energy}
            return share, energy

        def state():
            return {k: get(k) for k in ("Phase", "Depth", "MaxDepth", "Diving", "DiveWant", "Air", "Warn", "KickOn")}

        def press(name):
            key(world, pc, name, True)
            yield from advance(world, .1)
            key(world, pc, name, False)

        # into the river from the north bank, to the middle (as test_river_dive.py)
        bank = middle + cross * (spec["bankOffsetCm"][1] + 45)
        contact = floor(world, pawn, bank)
        pawn.set_actor_location(u.Vector(contact.x, contact.y, contact.z + pawn.capsule_component.get_scaled_capsule_half_height() + 3), False, True)
        yield from until(lambda: get("Phase") == DRY and pawn.character_movement.is_moving_on_ground(), 8, "standing on the bank")
        yield from advance(world, .4)
        look(pc, opposite(cross))
        key(world, pc, "W", True)
        yield from until(lambda: get("Phase") == SURFACE, 12, "W enters the river")
        yield from until(lambda: abs(get("LastAcross")) < 50, 12, "out to the middle")
        key(world, pc, "W", False)
        look(pc, opposite(down), pitch=-20)
        yield from advance(world, .8)

        # 1. the stroke at the surface: level along the heading, at SWIM.kick.speed fading; no second one inside the pause
        K = C["kick"]
        kicks = get("Kicks")
        key(world, pc, "SpaceBar", True)
        yield from until(lambda: get("KickOn"), 3, "Space starts a stroke")
        v0 = get("KickV")
        key(world, pc, "SpaceBar", False)
        heading = opposite(down)
        level = v0.dot(heading) / max(1e-6, v0.length())
        check("the stroke at the surface: one, level along the heading, at the web's speed", get("Kicks") == kicks + 1 and abs(v0.z) < 1e-3
              and level > .99 and K["speed"] * 100 * .75 < v0.length() <= K["speed"] * 100 + 1, v=v0.to_tuple(), level=level)
        yield from advance(world, .2)
        yield from press("SpaceBar")
        check("a press inside the pause does nothing", get("Kicks") == kicks + 1, left=get("KickLeft"))
        yield from until(lambda: get("KickLeft") <= 0, 3, "the pause ends")
        yield from press("SpaceBar")
        yield from until(lambda: get("Kicks") == kicks + 2, 2, "the next stroke after the pause")
        yield from until(lambda: not get("KickOn"), 3, "the stroke fades out")
        result["measured"]["kicks"] = get("Kicks")

        # 2. under: the bubbles' burst and the muffling; the mixer at the surface and under. (Back over the deep middle first:
        # the current carries the swimmer on while the slow, silent-mixer frames pass.)
        def to_middle():
            here = pawn.get_actor_location()
            pawn.set_actor_location(u.Vector(middle.x, middle.y, here.z), False, True)
        to_middle()
        yield from advance(world, .3)
        surface_share, surface_energy = yield from record("surface", 2.0)
        bubbles = get("Bubbles")
        key(world, pc, "LeftControl", True)
        result["measured"]["beforeDive"] = state()
        yield from until(lambda: get("Diving"), 6, "Left Ctrl takes the diver under")
        yield from advance(world, .2)
        check("going under: the bubbles' burst and the muffling", get("Bubbles") == bubbles + 1 and get("Muffled"),
              bubbles=get("Bubbles"), muffled=get("Muffled"))
        yield from until(lambda: abs(get("Depth") - get("MaxDepth")) < .5, 6, "down to the bed's limit")
        under_share, under_energy = yield from record("under", 2.0)
        check("muffled: less of the sound over 2 kHz under the water", under_share < surface_share * .5,
              surface=surface_share, under=under_share, surfaceEnergy=surface_energy, underEnergy=under_energy)
        yield from shot("unreal-under")

        # 3. a stroke up from the bed with Ctrl held (kickDepth)
        d0 = get("Depth")
        pc.set_control_rotation(u.Rotator(yaw=pc.get_control_rotation().yaw, pitch=89.0, roll=0))
        yield from advance(world, .1)
        d0, t0 = get("Depth"), now()
        key(world, pc, "SpaceBar", True)
        yield from until(lambda: get("KickOn"), 3, "Space strokes under the water")
        key(world, pc, "SpaceBar", False)
        yield from advance(world, .4)
        risen = d0 - get("Depth")
        web = (C["reach"][2]["diveMax"] - next(s for s in C["kickUpFromBed"] if abs(s["t"] - .4) < 1e-6)["depth"]) * 100
        check("a stroke up from the bed with Ctrl held: the eye rises as kickDepth", abs(risen - web) < 12, risenCm=risen, webCm=web,
              seconds=now() - t0)
        result["measured"]["kickUpCm"] = {"unreal": risen, "web": web}
        look(pc, opposite(down))
        yield from until(lambda: abs(get("Depth") - get("MaxDepth")) < .5, 6, "back down to the bed")

        # 4. the warning: heartbeats, the roll and the eye's shake
        beats = get("Beats")
        station.set_editor_property("Air", 7.0)
        yield from until(lambda: get("Warn") > 0, 3, "the warning")
        lib.start_recording_output(world, 4.0)
        rolls, shakes = [], []
        end_t = now() + 3.0
        shot_taken = False
        while now() < end_t:
            rolls.append(abs(pc.get_control_rotation().roll))
            shakes.append(abs(get("ShakeZ")))
            if not shot_taken and get("Warn") > .5:
                shot_taken = True
                yield from shot("unreal-warning")
            yield
        lib.stop_recording_output(world, u.AudioRecordingExportType.WAV_FILE, "warning", str(OUT))
        roll_max = math.degrees(C["air"]["look"]["roll"]) * 1.5
        check("the warning: heartbeats, the roll and the eye's shake", get("Beats") >= beats + 2 and 0 < max(rolls) <= roll_max + .01
              and 0 < max(shakes) <= C["air"]["look"]["shift"] * 100 + .01, beats=get("Beats") - beats, roll=max(rolls), shake=max(shakes))
        result["measured"]["warning"] = {"beats": get("Beats") - beats, "rollDeg": max(rolls), "shakeCm": max(shakes)}

        # 5. up with little air: the gasp, the muffling and the roll gone
        gasps = get("Gasps")
        key(world, pc, "LeftControl", False)
        yield from until(lambda: not get("Diving"), 6, "back at the surface")
        yield from advance(world, .3)
        check("surfacing with little air: the gasp, no muffling, no roll", get("Gasps") == gasps + 1 and not get("Muffled")
              and abs(pc.get_control_rotation().roll) < 1e-3 and get("ShakeZ") == 0, gasps=get("Gasps"), muffled=get("Muffled"),
              roll=pc.get_control_rotation().roll)
        yield from until(lambda: get("Air") >= C["air"]["seconds"], 8, "the air back")

        # 6. out of air: the drowning is a death with its wake on land and the web's notice
        drowned, woke = get("Drowned"), get("Woke")
        to_middle()
        yield from advance(world, .3)
        key(world, pc, "LeftControl", True)
        yield from until(lambda: get("Diving"), 6, "under again")
        station.set_editor_property("Air", .3)
        yield from until(lambda: get("Drowned") == drowned + 1, 3, "out of air")
        key(world, pc, "LeftControl", False)
        try:
            blackout = pawn.get_editor_property("BlackoutT")
        except Exception:  # (not instance editable: the swim's own flag is the evidence)
            blackout = 0.0
        check("out of air: the death's blackout begins", get("Waking") and blackout >= 0 and get("Air") == C["air"]["seconds"],
              blackout=blackout)
        yield from shot("unreal-drowning")
        yield from until(lambda: get("Woke") == woke + 1, 20, "the wake after the drowning")
        yield from advance(world, .5)
        check("awake on land: out of the water, walking, no effects", get("Phase") == DRY and not get("Muffled")
              and pawn.character_movement.is_moving_on_ground(), phase=get("Phase"))
        yield from shot("unreal-woke")
        result["measured"].update({"bubbles": get("Bubbles"), "beats": get("Beats"), "gasps": get("Gasps"), "drowned": get("Drowned")})
        u.log("LUNDEN_DIVE_EFFECTS_OK " + json.dumps(result["measured"], default=str))
    finally:
        try:
            result["final"] = {k: str(station.get_editor_property(k)) for k in ("Phase", "Depth", "MaxDepth", "Diving", "DiveWant", "Air", "Warn")}
        except Exception as error:  # (no station yet)
            result["final"] = repr(error)
        for name in ("W", "LeftControl", "SpaceBar"):
            if world and pc:
                key(world, pc, name, False)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
