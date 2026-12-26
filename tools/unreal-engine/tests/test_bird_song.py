"""#2345: the songbirds of src/birdsong.js in BPC_LundenAudio (bird_song.py), in Play In Editor.

1. Assets: every baked phrase (audio-params.json birdSong.variants) as a SoundWave in SC_LundenEffects with
   ATT_LundenBirdSong, whose inverse distance is the web panner's (refDistance BIRD_SONG.ref, rolloff 1.2).
2. SongTimeFactor / SongRate against the web's own timeFactor / songPlan answers (birdSong.cases: months, days, hours
   round the sun's rise and set, dry and in rain).
3. The scheduler on a temporary level: at a May dawn phrases start at the web's Poisson rate from perches within
   BIRD_SONG.range of the eye (never from one beyond it), only species the month's mix has, through PlayRoomSound, never
   more than BIRD_SONG.maxVoices at once; at night, with SongOn off and with no perch in range none starts.

The run has no audio device (-nosound): the test checks which wave starts where, not the sound itself.
Copy to unreal/Lunden/Content/Python/ and run run-tests.ps1 [-FixedFps 20] -Filter Editor.Python.Lunden.test_bird_song.
Writes Saved/bird-song-result.json and logs LUNDEN_BIRD_SONG_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

sys.path.insert(0, str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parents[1]
                       / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
WORLD = json.loads((TOOLS / "world-levels.json").read_text(encoding="utf-8"))
A = json.loads((TOOLS / "audio-params.json").read_text(encoding="utf-8"))
B = A["birdSong"]
DIR = "/Game/Lunden/Audio"
AUDIO_CLASS = DIR + "/BPC_LundenAudio.BPC_LundenAudio_C"
TOL = 1e-4


def close(got, want, tol=TOL):
    return abs(got - want) <= tol * max(1.0, abs(want))


def load(path):
    return u.EditorAssetLibrary.load_asset(path)


# 1. Assets ------------------------------------------------------------------------------------------------------------------
effects = load(DIR + "/SC_LundenEffects")
att = load(DIR + "/ATT_LundenBirdSong")
if not isinstance(att, u.SoundAttenuation):
    raise RuntimeError("ATT_LundenBirdSong is missing")
s = att.get_editor_property("attenuation")
numerator = 100.0 * B["ref"] / B["rolloff"]
if (s.get_editor_property("distance_algorithm") != u.AttenuationDistanceModel.INVERSE
        or not close(s.get_editor_property("falloff_distance"), numerator / 0.02)
        or not close(s.get_editor_property("attenuation_shape_extents").x, 100.0 * B["ref"] - numerator)):
    raise RuntimeError("ATT_LundenBirdSong is not the web panner's inverse distance")
waves = 0
for species, variants in zip(B["species"], B["variants"]):
    for k, call in enumerate(variants):
        w = load(f"{DIR}/Birds/SW_LundenSong_{species}_{k}")
        if not isinstance(w, u.SoundWave) or w.get_editor_property("sound_class_object") != effects \
                or w.get_editor_property("attenuation_settings") != att:
            raise RuntimeError(f"SW_LundenSong_{species}_{k} is missing, not in SC_LundenEffects or without ATT_LundenBirdSong")
        if abs(w.get_editor_property("duration") - (max(n["t"] + n["d"] for n in call["notes"]) + 0.05)) > 0.01:
            raise RuntimeError(f"SW_LundenSong_{species}_{k} lasts {w.get_editor_property('duration')} s")
        waves += 1

# 2./3. A temporary level with the world's GameMode and a floor ----------------------------------------------------------------
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
world.get_world_settings().set_editor_property("default_game_mode", u.load_class(None, WORLD["gameMode"]))
floor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -10))
floor.static_mesh_component.set_static_mesh(load("/Engine/BasicShapes/Cube"))
floor.static_mesh_component.set_collision_profile_name("BlockAll")
floor.set_actor_scale3d(u.Vector(40, 40, 0.2))
actors.spawn_actor_from_class(u.PlayerStart, u.Vector(0, 0, 120))
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def put(obj, name, value):
    obj.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


def call(comp, name, *args):
    r = comp.call_method(name, tuple(args))
    return r if isinstance(r, tuple) else (r,)


@u.AutomationScheduler.add_latent_command
def bird_song_test():
    result = {"waves": waves}
    try:
        deadline = time.monotonic() + 30
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        comp = pawn.get_component_by_class(u.load_class(None, AUDIO_CLASS))
        if not comp:
            raise RuntimeError("BP_LundenPlayer has no BPC_LundenAudio")
        put(comp, "UseSky", False)

        # 2. the formulas
        bad, worst = [], 0.0
        for month, day, hour, rain, rate, factor in B["cases"]:
            got_f = call(comp, "SongTimeFactor", int(month), float(hour), float(B["sun"]["rise"][(month - 1) * 31 + day - 1]),
                         float(B["sun"]["set"][(month - 1) * 31 + day - 1]))[0]
            got = call(comp, "SongRate", int(month), int(day), float(hour), float(rain))[0]
            worst = max(worst, abs(got - rate))
            if not close(got, rate) or not close(got_f, factor):
                bad.append(f"month {month} day {day} hour {hour:.3f} rain {rain}: rate {got} / web {rate}, factor {got_f} / web {factor}")
        result["formulas"] = {"cases": len(B["cases"]), "worst": worst, "failures": bad[:10]}
        u.log(f"LUNDEN_BIRD_SONG_TEST formulas: {len(B['cases'])} cases, {len(bad)} differences, worst {worst:.2e}")
        if bad:
            raise RuntimeError(f"{len(bad)} songPlan differences, first: {bad[:3]}")

        def seconds(t):
            start = u.GameplayStatics.get_time_seconds(game)
            while u.GameplayStatics.get_time_seconds(game) - start < t:
                if time.monotonic() > deadline + 400:
                    raise RuntimeError("Bird song test timed out")
                yield

        # 3. the scheduler: three perches round the eye, the last beyond the range
        yield from seconds(0.5)
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        eye = camera.get_camera_location()
        r = 100.0 * B["range"]
        perches = [u.Vector(eye.x + 0.4 * r, eye.y, eye.z + 600), u.Vector(eye.x, eye.y - 0.8 * r, eye.z + 900),
                   u.Vector(eye.x + 1.3 * r, eye.y + 200, eye.z + 700)]
        put(comp, "SongPerches", perches)
        month, day = 5, 20
        i = (month - 1) * 31 + day - 1
        dawn = B["sun"]["rise"][i] + 0.4
        put(comp, "Month", month)
        put(comp, "Day", day)
        put(comp, "Hour", dawn)
        put(comp, "Rain", 0.0)
        rate = call(comp, "SongRate", month, day, float(dawn), 0.0)[0]
        mix = B["mix"][month - 1]
        allowed = {s for s in range(4) if mix[s] - (mix[s - 1] if s else 0.0) > 0}
        starts, places, species, most = 0, set(), set(), 0
        room0 = comp.get_editor_property("RoomSoundCount")
        last = comp.get_editor_property("SongCount") + comp.get_editor_property("SongSkipped")
        span = 60.0
        start = u.GameplayStatics.get_time_seconds(game)
        while u.GameplayStatics.get_time_seconds(game) - start < span:
            yield
            n = comp.get_editor_property("SongCount") + comp.get_editor_property("SongSkipped")
            if n != last:
                last = n
                starts += 1
                at = comp.get_editor_property("LastSongAt")
                places.add(min(range(3), key=lambda k: (perches[k] - at).length()))
                species.add(comp.get_editor_property("LastSongSpecies"))
            now = u.GameplayStatics.get_time_seconds(game)
            most = max(most, sum(1 for e in comp.get_editor_property("SongVoiceEnds") if e > now))
        played = comp.get_editor_property("SongCount")
        expected = rate * span / 60.0
        result["dawn"] = {"month": month, "day": day, "hour": dawn, "rate": rate, "expected": expected, "draws": starts,
                          "played": played, "skipped": comp.get_editor_property("SongSkipped"), "perches": sorted(places),
                          "species": sorted(species), "allowed": sorted(allowed), "mostVoices": most,
                          "roomSounds": comp.get_editor_property("RoomSoundCount") - room0}
        u.log(f"LUNDEN_BIRD_SONG_TEST dawn {result['dawn']}")
        # Poisson: with ~14 phrases a minute the count over a minute lies well inside [expected / 3, 2 x expected]
        if not (expected / 3 <= starts <= 2 * expected + 2):
            raise RuntimeError(f"{starts} phrases drawn in {span} s, the web's rate gives {expected:.1f}")
        if 2 in places:
            raise RuntimeError("A phrase came from the perch beyond BIRD_SONG.range")
        if not species <= allowed or played < 1:
            raise RuntimeError(f"Species {species} outside the month's mix {allowed}, or nothing played")
        if most > int(B["maxVoices"]):
            raise RuntimeError(f"{most} phrases at once, the web's cap is {B['maxVoices']}")
        if result["dawn"]["roomSounds"] < played:
            raise RuntimeError("A phrase was not played through PlayRoomSound")

        def none_for(label, t=20.0):
            n0 = comp.get_editor_property("SongCount") + comp.get_editor_property("SongSkipped")
            yield from seconds(t)
            n = comp.get_editor_property("SongCount") + comp.get_editor_property("SongSkipped")
            result[label] = n - n0
            if n != n0:
                raise RuntimeError(f"{n - n0} phrases {label}")

        put(comp, "Hour", 1.0)
        yield from none_for("night")
        put(comp, "Hour", dawn)
        put(comp, "SongOn", False)
        yield from none_for("off")
        put(comp, "SongOn", True)
        put(comp, "SongPerches", perches[2:])
        yield from none_for("noPerchInRange")
        (Path(u.Paths.project_saved_dir()) / "bird-song-result.json").write_text(json.dumps(result, indent=2) + "\n")
        u.log("LUNDEN_BIRD_SONG_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
