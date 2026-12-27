"""#2345: the gulls' and corvids' calls and a flushed gull's alarm (bird_calls.py BP_LundenBirdCalls, bird_song.py CallRates /
PlayCall on BPC_LundenAudio), in Play In Editor.

1. Assets: every baked call (audio-params.json birdCalls.variants: gull call, laugh and alarm, jackdaw, crow and magpie) as a
   SoundWave in SC_LundenEffects with ATT_LundenBirdSong, as long as the web's call.
2. CallRates against the web's own gullRate / corvidRate (birdCalls.cases: hours round the sun's times, rain).
3. The scheduler on a temporary level with three gulls (BP_LundenGull) and three corvids (BP_LundenSmallBird loops with their
   mesh actors), their own ticks off and placed by the test: at a June noon the corvids call at corvidRate x min(3, shown)
   and the gulls at gullRate, only birds within corvidRange / gullRange, each corvid with its own species' calls; a flushed
   gull within gullRange gives the alarm at its place, one beyond it none; at night, with SongOn off and with no bird shown
   none (the rain's share is checked by the formula).

The run has no audio device (-nosound): the test checks which wave starts where, not the sound itself.
Copy to unreal/Lunden/Content/Python/ and run run-tests.ps1 [-FixedFps 20] -Filter Editor.Python.Lunden.test_bird_calls.
Writes Saved/bird-calls-result.json and logs LUNDEN_BIRD_CALLS_TEST_OK.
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
C = A["birdCalls"]
DIR = "/Game/Lunden/Audio"
SITE = "/Game/Lunden/Generated/SiteWorld"
AUDIO_CLASS = DIR + "/BPC_LundenAudio.BPC_LundenAudio_C"
TOL = 1e-4


def close(got, want, tol=TOL):
    return abs(got - want) <= tol * max(1.0, abs(want))


def load(path):
    return u.EditorAssetLibrary.load_asset(path)


def cls(name):
    found = u.load_class(None, f"{SITE}/{name}.{name}_C")
    if not found:
        raise RuntimeError(f"{name} is missing: build the site (build_site.py) first")
    return found


# 1. Assets ------------------------------------------------------------------------------------------------------------------
effects = load(DIR + "/SC_LundenEffects")
att = load(DIR + "/ATT_LundenBirdSong")
waves = 0
for kind, variants in zip(C["kinds"], C["variants"]):
    for k, call in enumerate(variants):
        w = load(f"{DIR}/Birds/SW_LundenCall_{kind}_{k}")
        if not isinstance(w, u.SoundWave) or w.get_editor_property("sound_class_object") != effects \
                or w.get_editor_property("attenuation_settings") != att:
            raise RuntimeError(f"SW_LundenCall_{kind}_{k} is missing, not in SC_LundenEffects or without ATT_LundenBirdSong")
        if abs(w.get_editor_property("duration") - (max(n["t"] + n["d"] for n in call["notes"]) + 0.05)) > 0.01:
            raise RuntimeError(f"SW_LundenCall_{kind}_{k} lasts {w.get_editor_property('duration')} s")
        waves += 1

# 3. A temporary level: the world's GameMode, a floor, the birds and the scheduler -------------------------------------------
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
GULL, BIRD, CALLS = cls("BP_LundenGull"), cls("BP_LundenSmallBird"), cls("BP_LundenBirdCalls")
gulls = []
for i in range(3):
    day = actors.spawn_actor_from_class(GULL, u.Vector(0, 0, 0))
    day.tags = [u.Name(f"test-gull:{i}")]
    gulls.append(day)
kinds = ["crow", "magpie", "jackdaw"]  # the jackdaw beyond corvidRange
loops = []
for i, kind in enumerate(kinds):
    body = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0))
    body.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)  # (the test moves it in PIE)
    body.tags = [u.Name("small-birds:bird"), u.Name(f"small-birds:{kind}")]
    loop = actors.spawn_actor_from_class(BIRD, u.Vector(0, 0, 0))
    loop.set_editor_property("Bird", body)
    loop.tags = [u.Name(f"test-corvid:{i}")]
    loops.append(loop)
calls = actors.spawn_actor_from_class(CALLS, u.Vector(0, 0, 0))
calls.set_editor_properties({"Gulls": gulls, "GullSeen": [-1] * 3, "Corvids": loops,
                             "CorvidKinds": [C["kinds"].index(k) for k in kinds], "Every": float(A["birdSong"]["every"]),
                             "GullRangeCm": 100.0 * C["gullRange"], "CorvidRangeCm": 100.0 * C["corvidRange"],
                             "Laugh": float(C["laugh"]), "CorvidCap": int(C["corvidCap"])})
calls.tags = [u.Name("test-calls")]
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def put(obj, name, value):
    obj.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)


def call(comp, name, *args):
    r = comp.call_method(name, tuple(args))
    return r if isinstance(r, tuple) else (r,)


@u.AutomationScheduler.add_latent_command
def bird_calls_test():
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
        put(comp, "SongPerches", [])  # no songbird takes a voice

        # 2. the formulas
        bad, worst = [], 0.0
        for month, day, hour, rain, gull, corvid in C["cases"]:
            got = call(comp, "CallRates", int(month), int(day), float(hour), float(rain))
            worst = max(worst, abs(got[0] - gull), abs(got[1] - corvid))
            if not close(got[0], gull) or not close(got[1], corvid):
                bad.append(f"month {month} day {day} hour {hour:.3f} rain {rain}: {got} / web {gull}, {corvid}")
        result["formulas"] = {"cases": len(C["cases"]), "worst": worst, "failures": bad[:10]}
        u.log(f"LUNDEN_BIRD_CALLS_TEST formulas: {len(C['cases'])} cases, {len(bad)} differences, worst {worst:.2e}")
        if bad:
            raise RuntimeError(f"{len(bad)} gullRate / corvidRate differences, first: {bad[:3]}")

        def seconds(t):
            start = u.GameplayStatics.get_time_seconds(game)
            while u.GameplayStatics.get_time_seconds(game) - start < t:
                if time.monotonic() > deadline + 900:
                    raise RuntimeError("Bird calls test timed out")
                yield

        def tagged(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            if len(found) != 1:
                raise RuntimeError(f"{len(found)} actors tagged {tag} in PIE")
            return found[0]

        # 3. the birds, placed by the test round the eye
        yield from seconds(0.5)
        g_actors = [tagged(f"test-gull:{i}") for i in range(3)]
        c_actors = [tagged(f"test-corvid:{i}") for i in range(3)]
        sched = tagged("test-calls")
        for a in g_actors + c_actors:
            a.set_actor_tick_enabled(False)
        eye = u.GameplayStatics.get_player_camera_manager(game, 0).get_camera_location()
        gr, cr = 100.0 * C["gullRange"], 100.0 * C["corvidRange"]
        gull_at = [u.Vector(eye.x + 0.5 * gr, eye.y, eye.z + 1500), u.Vector(eye.x, eye.y + 0.7 * gr, eye.z + 900),
                   u.Vector(eye.x - 1.2 * gr, eye.y, eye.z + 1000)]
        corvid_at = [u.Vector(eye.x + 0.3 * cr, eye.y + 300, eye.z + 400), u.Vector(eye.x - 0.6 * cr, eye.y, eye.z + 200),
                     u.Vector(eye.x, eye.y - 1.3 * cr, eye.z + 500)]
        for a, at in zip(g_actors, gull_at):
            put(a, "Visible", True)
            put(a, "Pos", at)
        for a, at in zip(c_actors, corvid_at):
            put(a, "Visible", True)
            a.get_editor_property("Bird").set_actor_location(at, False, True)
        put(comp, "Month", 6)
        put(comp, "Day", 21)
        put(comp, "Hour", 12.0)
        put(comp, "Rain", 0.0)
        rates = call(comp, "CallRates", 6, 21, 12.0, 0.0)

        def nearest(at, places):
            return min(range(len(places)), key=lambda k: (places[k] - at).length())

        def listen(span):
            """Every call PlayCall starts over `span` s: (kind, index of the nearest bird of that group)."""
            heard, last = [], comp.get_editor_property("CallCount")
            start = u.GameplayStatics.get_time_seconds(game)
            while u.GameplayStatics.get_time_seconds(game) - start < span:
                yield
                n = comp.get_editor_property("CallCount")
                if n != last:
                    last = n
                    kind, at = comp.get_editor_property("LastCallKind"), comp.get_editor_property("LastCallAt")
                    heard.append((kind, nearest(at, gull_at if kind < 3 else corvid_at)))
            return heard

        span = 240.0
        g0, c0 = sched.get_editor_property("GullCalls"), sched.get_editor_property("CorvidCalls")
        heard = yield from listen(span)
        gull_draws = sched.get_editor_property("GullCalls") - g0
        corvid_draws = sched.get_editor_property("CorvidCalls") - c0
        want_g, want_c = rates[0] * span / 60.0, rates[1] * min(3, 3) * span / 60.0
        gull_heard = [h for h in heard if h[0] < 3]
        corvid_heard = [h for h in heard if h[0] >= 3]
        result["noon"] = {"rates": rates, "span": span, "gullDraws": gull_draws, "expectedGull": want_g,
                          "corvidDraws": corvid_draws, "expectedCorvid": want_c, "heard": heard,
                          "skipped": comp.get_editor_property("CallSkipped"), "ticks": sched.get_editor_property("Ticks")}
        u.log(f"LUNDEN_BIRD_CALLS_TEST noon {result['noon']}")
        # Poisson: 12 gull and 30 corvid draws expected; the counts lie well inside [expected / 3, 2 x expected + 3]
        if not (want_g / 3 <= gull_draws <= 2 * want_g + 3) or not (want_c / 3 <= corvid_draws <= 2 * want_c + 3):
            raise RuntimeError(f"{gull_draws} gull / {corvid_draws} corvid calls in {span} s, the web's rates give {want_g:.1f} / {want_c:.1f}")
        if any(i == 2 for _, i in heard):
            raise RuntimeError("A call came from a bird beyond its range")
        if any(k not in (0, 1) for k, _ in gull_heard) or {k for k, _ in gull_heard} != {0, 1}:
            raise RuntimeError(f"The gulls' calls are not calls and laughs: {gull_heard}")
        if any(C["kinds"][k] != kinds[i] for k, i in corvid_heard) or {i for _, i in corvid_heard} != {0, 1}:
            raise RuntimeError(f"A corvid called with another species' call, or one in range never called: {corvid_heard}")

        # the alarm: a flushed gull within range, then one beyond it
        def flush(i, at):
            a = g_actors[i]
            put(a, "FlushFrom", at)
            put(a, "Flushes", a.get_editor_property("Flushes") + 1)

        alarms = sched.get_editor_property("Alarms")
        n0 = comp.get_editor_property("CallCount")
        near_at = u.Vector(eye.x + 800, eye.y + 300, eye.z - 50)
        flush(0, near_at)
        yield from seconds(1.0)
        got_alarm = sched.get_editor_property("Alarms") - alarms
        played = [comp.get_editor_property("LastCallKind"), (comp.get_editor_property("LastCallAt") - near_at).length()] \
            if comp.get_editor_property("CallCount") > n0 else None
        alarms = sched.get_editor_property("Alarms")
        flush(2, u.Vector(eye.x - 1.2 * gr, eye.y, eye.z))
        yield from seconds(1.0)
        far_alarm = sched.get_editor_property("Alarms") - alarms
        result["alarm"] = {"near": got_alarm, "played": played, "far": far_alarm}
        u.log(f"LUNDEN_BIRD_CALLS_TEST alarm {result['alarm']}")
        if got_alarm != 1 or far_alarm != 0:
            raise RuntimeError(f"The alarm: {got_alarm} for a flush within range, {far_alarm} for one beyond it")
        if played is not None and (played[0] != 2 and comp.get_editor_property("CallSkipped") == 0):
            raise RuntimeError(f"The flush did not play the alarm call: {played}")

        def none_for(label, t=60.0):
            g1, c1 = sched.get_editor_property("GullCalls"), sched.get_editor_property("CorvidCalls")
            yield from seconds(t)
            n = sched.get_editor_property("GullCalls") - g1 + sched.get_editor_property("CorvidCalls") - c1
            result[label] = n
            if n:
                raise RuntimeError(f"{n} calls {label}")

        put(comp, "Hour", 1.0)
        yield from none_for("night")
        put(comp, "Hour", 12.0)
        put(comp, "SongOn", False)
        yield from none_for("off")
        put(comp, "SongOn", True)
        for a in g_actors + c_actors:
            put(a, "Visible", False)
        yield from none_for("noneShown")
        (Path(u.Paths.project_saved_dir()) / "bird-calls-result.json").write_text(json.dumps(result, indent=2) + "\n")
        u.log("LUNDEN_BIRD_CALLS_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
