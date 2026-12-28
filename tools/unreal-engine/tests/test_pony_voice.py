"""#2951: the ponies' voices and their breath in the cold (the web's #2188: src/ponysound.js, src/paddock.js voices).

PIE on L_Lunden, Zoey held at one sample of her day (no clock, no curiosity), the player 8 m from her:

1. Grazing on a mild noon (15 degC): the grass tearing comes every PONY_VOICE.every.graze.tear s (StepVoice's VoiceHeard),
   and she breathes no vapour (no puff emitted).
2. The player 60 m away (beyond PONY_VOICE.range): no sound.
3. Walking (a walk sample, held in place): hoof beats about every PONY_VOICE.stride s.
4. Her curiosity brings her over to watch the visitor (within greetRange): one greeting nicker.
Also the paddock grass (#1315): its tufts stand, and grazing crops those at her muzzle (Len and the custom data).
5. A cold morning (-5 degC): exhales of six puffs each, at her muzzle (within 40 cm of the head bone, in front of the
   eyes), with the alpha of the cold; with RHI a picture of the vapour (Saved/PonyVoice2951/)."""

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

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "PonyVoice2951"
MAP = "/Game/Lunden/Maps/L_Lunden"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
NAME = "Zoey"
GAITS = ("idle", "walk", "graze", "pet")
MODES = ("patrol", "to-cover", "in-cover", "back", "curious", "watch", "home")
KINDS = ("none", "snort", "nicker", "whinny", "step", "shuffle", "tear")
W, H = 640, 400

u.AutomationScheduler.set_latent_command_timeout(300)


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
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 90, "The PIE world clock stalled")


def capture(world, eye, at, name, hide):
    view = one(world, "test:2951-camera")
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, at), False, True)
    target = u.RenderingLibrary.create_render_target2d(world, W, H, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    component = view.capture_component2d
    component.set_editor_properties({"texture_target": target, "fov_angle": 45, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                     "hidden_actors": [view] + hide, "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(4):
        component.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, W, H)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["paddockPonies"]
    voice = spec["voice"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not source_world:
        raise RuntimeError("Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2951-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"engine": u.SystemLibrary.get_engine_version(), "pony": NAME, "checks": []}
    problems = []

    def say(check, ok, **extra):
        result["checks"].append({"check": check, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_PONY_VOICE {'ok' if ok else 'FAIL'} {check} {json.dumps(extra)}")
        if not ok:
            problems.append(check)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        pony = yield from await_value(lambda: one(world, f"paddock-pony:{NAME}"), 40, f"Pony {NAME} did not stream")
        patrol = one(world, f"paddock-pony-patrol:{NAME}")
        game_sky = one(world, "lunden:sky")
        gaits = list(patrol.get_editor_property("Gaits"))
        feeds = list(patrol.get_editor_property("Feeds"))

        def hold(gait):
            index = next(i for i, g in enumerate(gaits) if g == GAITS.index(gait) and feeds[i] < 0)  # (not at the hay)
            patrol.set_editor_properties({"ClockDriven": False, "Curiosity": False, "Rate": 0.0, "Cursor": float(index),
                                          "Mode": MODES.index("patrol")})
            return index

        def heard():
            return list(patrol.get_editor_property("VoiceHeard"))

        def near(metres):
            at = pony.get_actor_location()
            pawn.set_actor_location(at + u.Vector(0, -metres * 100, 150), False, True)

        game_sky.set_editor_property("Temperature", 15.0)
        hold("graze")
        near(8)
        yield from seconds(world, 1.0)

        # 1. grazing, mild
        field = one(world, "paddock-grass")
        say("the paddock grass stands in the field", field is not None and len(field.get_editor_property("Len")) == spec["grass"]["count"],
            tufts=len(field.get_editor_property("Len")) if field else None)
        grass = field.get_component_by_class(u.HierarchicalInstancedStaticMeshComponent)
        mouth = pony.get_actor_location() + pony.get_actor_right_vector() * spec["grass"]["reach"] * 100
        bitten = list(grass.get_instances_overlapping_sphere(mouth, spec["grass"]["bite"] * 100, True))
        lens = list(field.get_editor_property("Len"))
        for i in bitten:  # (a known start: long grass at her muzzle)
            lens[i] = 1.0
            grass.set_custom_data_value(i, 0, 1.0, True)
        field.set_editor_property("Len", lens)
        lens0 = [field.get_editor_property("Len")[i] for i in bitten]
        if RHI:
            side = pony.get_actor_forward_vector()
            capture(world, pony.get_actor_location() + side * 650 + u.Vector(0, 0, 160), pony.get_actor_location() + u.Vector(0, 0, 60),
                    "zoey-grass-before", [pawn])
        before, puffs0 = heard(), patrol.get_editor_property("BreathPuffs")
        yield from seconds(world, 8.0)
        after = heard()
        lens1 = [field.get_editor_property("Len")[i] for i in bitten]
        say("grazing crops the tufts at her muzzle", bitten and sum(lens1) < sum(lens0) - 0.5 and all(b <= a for a, b in zip(lens0, lens1)),
            tufts=len(bitten), before=round(sum(lens0), 3), after=round(sum(lens1), 3))
        if RHI:
            capture(world, pony.get_actor_location() + side * 650 + u.Vector(0, 0, 160), pony.get_actor_location() + u.Vector(0, 0, 60),
                    "zoey-grass-after", [pawn])
        tears = after[6] - before[6]
        lo, hi = voice["every"]["graze"]["tear"]
        say("grazing tears the grass now and then", 8.0 / hi - 1 <= tears <= 8.0 / lo + 1, tears=tears, heard=after)
        say("no vapour on a mild day", patrol.get_editor_property("BreathPuffs") == puffs0, puffs=patrol.get_editor_property("BreathPuffs"))

        # 2. far away
        near(60)
        yield from seconds(world, 0.5)
        before = heard()
        yield from seconds(world, 5.0)
        say("silent beyond the range", heard() == before, heard=heard())

        # 3. walking: hoof beats
        hold("walk")
        near(8)
        yield from seconds(world, 1.0)
        before = heard()
        yield from seconds(world, 4.0)
        steps = heard()[4] - before[4]
        say("hoof beats while walking", 4.0 / (voice["stride"] * 1.1) - 1 <= steps <= 4.0 / (voice["stride"] * 0.9) + 1, steps=steps)

        # 4. a greeting when she looks up at the visitor (her curiosity: she walks over, then watches)
        hold("idle")
        yield from seconds(world, 1.0)
        before = heard()
        patrol.set_editor_property("Curiosity", True)
        watched = yield from await_value(lambda: patrol.get_editor_property("Mode") == MODES.index("watch") and heard()[2] > before[2],
                                         60, "No greeting nicker when she came to watch")
        nickers = heard()[2] - before[2]
        say("a greeting nicker when she looks up", watched and nickers == 1, nickers=nickers, greet=round(patrol.get_editor_property("MoVVGreet"), 2))
        patrol.set_editor_property("Curiosity", False)
        patrol.set_editor_property("Mode", MODES.index("patrol"))

        # 5. cold: breath
        hold("idle")
        game_sky.set_editor_property("Temperature", -5.0)
        game_sky.set_editor_property("Month", 1)
        near(5)
        yield from seconds(world, 1.0)
        puffs0 = patrol.get_editor_property("BreathPuffs")
        figure = pony.skeletal_mesh_component
        head = figure.get_socket_location(patrol.get_editor_property("HeadBone"))
        yield from await_value(lambda: patrol.get_editor_property("BreathPuffs") > puffs0, 20, "No exhale in the cold")
        emitted = patrol.get_editor_property("BreathPuffs") - puffs0
        breath = patrol.get_editor_property("Breath")
        last = patrol.get_editor_property("BreathI")
        spot = breath.get_instance_transform(last, True).translation
        head = figure.get_socket_location(patrol.get_editor_property("HeadBone"))
        alpha = breath.get_editor_property("per_instance_sm_custom_data")[last * 8 + 6]
        ahead = (spot - pony.get_actor_location()).dot(pony.get_actor_right_vector())  # (the rig's nose is its local +Y)
        say("an exhale is six puffs at the muzzle", emitted % 6 == 0 and spot.distance(head) < 60 and alpha > 0.5,
            emitted=emitted, cmFromHeadBone=round(spot.distance(head), 1), cmAheadOfBody=round(ahead, 1), alpha=round(alpha, 3))
        yield from seconds(world, 8.0)
        exhales = (patrol.get_editor_property("BreathPuffs") - puffs0) // 6
        say("she breathes out every few seconds", exhales >= 2, exhales=exhales)
        if RHI:
            yield from await_value(lambda: patrol.get_editor_property("BreathPuffs") > puffs0 + exhales * 6, 10, "No further exhale")
            yield from seconds(world, 0.35)
            muzzle = breath.get_instance_transform(patrol.get_editor_property("BreathI"), True).translation
            nose, side = pony.get_actor_right_vector(), pony.get_actor_forward_vector()  # (the rig's nose is its local +Y)
            others = [a for a in u.GameplayStatics.get_all_actors_of_class(world, u.SkeletalMeshActor) if a != pony]
            capture(world, muzzle + nose * 230 + side * 120 + u.Vector(0, 0, 25), muzzle - nose * 40, "zoey-breath-cold", [pawn] + others)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        if problems:
            raise RuntimeError("LUNDEN_PONY_VOICE_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_PONY_VOICE_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
