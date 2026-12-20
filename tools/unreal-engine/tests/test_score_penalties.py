"""#3129: the home's deductions off the score total (main.js penalize: the fridge's and freezer's door alarm, burnt food,
a cat hit by a dart), through each feature's PenalizeScore into BPC_LundenStats.Penalize (score_total.py).

0. A score to take from: `pvpHits` + 20 (SCORE.each.pvpHits each).
1. The fridge door open and its alarm clock just short of FRIDGE_ALARM.after: when it starts ringing, penalties.fridgeOpen
   + 1 and the total down by SCORE.penalties.fridgeOpen, "−5 Kylen stod öppen" on the HUD line (a picture). Open
   AlarmAfter x 2 s: penalties.fridgeLonger + 1. Shut, nothing more. The freezer: penalties.freezerOpen + 1 at the
   fridge's points, "Frysen stod öppen".
2. The chicken on the tray in the shut oven, a moment short of burnt: penalties.burnt + 1 once (src/chicken.js onBurnt).
3. The fish finger on the tray likewise: `burnt` + 1 (the medal counter) and penalties.burnt + 1 (src/fishfingers.js).
4. A caught fish on the burning courtyard grill a moment short of `burn`: penalties.burnt + 1 and "Fisken blev bränd"
   (src/fishing.js cookTick onBurnt).
5. The indoor cat's PenalizeScore('catShot:dart'): penalties.catShot:dart + 1 at SCORE.penalties.catShot.dart.
6. #3256: a 1.5 m drop costs nothing; a 4.5 m drop where the player started hurts (FALL.hurt 3 m): `falls` + 1,
   penalties.fall + 1 and "−10 Du slog dig" (main.js Fall onHurt: bump('falls'), penalize('fall')).
Run:  copy tools\\unreal-engine\\tests\\test_score_penalties.py unreal\\Lunden\\Content\\Python\\
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_score_penalties
Writes Saved/Penalties3129/result.json and pictures; logs LUNDEN_PENALTIES_TEST_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
C = json.loads((TOOLS / "score-contract.json").read_text(encoding="utf-8"))
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
OUT = PROJECT / "Saved/Penalties3129"
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
WEATHER = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []
u.AutomationScheduler.set_latent_command_timeout(300)


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_PENALTIES_TEST {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(predicate, reason, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(f"{reason}: {json.dumps(result, default=str)[:2000]}")


def tagged(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    return found[0] if found else None


def put(actor, name, index, value):
    items = list(actor.get_editor_property(name))
    items[index] = value
    actor.set_editor_property(name, items)


@u.AutomationScheduler.add_latent_command
def run():
    if not u.EditorLoadingAndSavingUtils.load_map(MAP):
        raise RuntimeError("Could not load L_Lunden")
    saved = save_isolation.isolate()
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No ordinary pawn")
        pc = pawn.get_controller()
        if sky := tagged(game, "lunden:sky"):
            sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky.call_method("UpdateSky")
        u.MaterialLibrary.set_scalar_parameter_value(game, WEATHER, "PowerAvailable", 1)

        def stats():
            return pc.get_component_by_class(u.load_class(None, STATS))

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = now() + seconds
            yield from wait_for(lambda: now() >= end, "The PIE clock stalled", seconds + 30)

        def counters():
            return {str(k): int(v) for k, v in stats().call_method("LoadStats").get_editor_property("Counters").items()}

        def total():
            return stats().call_method("TotalScore")

        def line():
            return stats().get_editor_property("ScoreLine")

        def look_at(target, back=170.0):
            height = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(target.x + back, target.y, FLOOR + height + 2), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(0.3)
            eye = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
            yield from frames(0.2)

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            for _ in range(3):
                yield
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, f"capturing {name}", 30)
            result["shots"][name] = line()

        def taken(key, before, score, points, words=None):
            after = counters()
            got = after.get("penalties." + key, 0) - before.get("penalties." + key, 0)
            lost = score - total()
            ok = got == 1 and lost == points and (words is None or line().endswith(f"−{points} {words}"))
            return ok, f"{key} +{got}, total −{lost} (want {points}), {line()!r}"

        yield from frames(1.0)
        start = pawn.get_actor_location()
        hob = yield from wait_for(lambda: tagged(game, "lunden:hob"), "No hob")
        oven = yield from wait_for(lambda: tagged(game, "lunden:oven"), "No oven")
        yield from wait_for(lambda: len(hob.get_editor_property("FridgeDoors")) >= 2, "The hob found no fridge doors")
        stats().call_method("Bump", ("pvpHits", 20))
        yield from frames(2.6)
        result["start"] = total()

        # 1. the fridge and the freezer
        keys = list(hob.get_editor_property("FridgeKeys"))
        doors = list(hob.get_editor_property("FridgeDoors"))
        result["fridgeKeys"] = keys
        check("fridge_keys", sorted(keys) == ["freezer", "fridge"], str(keys))
        after_s = hob.get_editor_property("AlarmAfter")
        for prefix in ("fridge", "freezer"):
            if prefix not in keys:
                continue
            i = keys.index(prefix)
            door = doors[i]
            door.set_editor_property("TargetOpen", True)
            if prefix == "fridge":
                yield from look_at(door.get_actor_location())
            yield from frames(0.4)
            before, score = counters(), total()
            put(hob, "FridgeOpenFor", i, after_s - 0.2)
            yield from frames(0.5)
            ok, detail = taken(prefix + "Open", before, score, C["penalties"][prefix + "Open"], C["penaltyText"][prefix + "Open"])
            check(prefix + "_open", ok, detail)
            if prefix == "fridge":
                yield from shot("unreal-fridge-open-minus")
                before, score = counters(), total()
                put(hob, "FridgeOpenFor", i, after_s * 2 - 0.2)
                yield from frames(0.5)
                ok, detail = taken("fridgeLonger", before, score, C["penalties"]["fridgeLonger"], C["penaltyText"]["fridgeLonger"])
                check("fridge_longer", ok, detail)
            door.set_editor_property("TargetOpen", False)
            yield from frames(0.5)
            before = counters()
            yield from frames(0.5)
            check(prefix + "_shut_quiet", counters() == before, "")

        # 2. the chicken burns on the tray in the shut oven
        result["ovenCooking"] = oven.get_editor_property("IsCooking")
        before, score = counters(), total()
        oven.set_editor_properties({"ChickenOnTray": True, "ChickenCook": oven.get_editor_property("BurnSeconds") - 0.05})
        yield from frames(0.6)
        ok, detail = taken("burnt", before, score, C["penalties"]["burnt"], C["penaltyText"]["burnt"])
        check("chicken_burnt", ok, f"{detail}, cooking {result['ovenCooking']}")
        before = counters()
        yield from frames(0.6)
        check("chicken_burnt_once", counters().get("penalties.burnt") == before.get("penalties.burnt"), "")
        oven.set_editor_properties({"ChickenOnTray": False, "ChickenCook": 0.0})

        # 3. the fish finger burns on the tray
        hob.set_editor_property("FishOut", True)
        before, score = counters(), total()
        oven.set_editor_properties({"FishOnTray": True, "FishCook": oven.get_editor_property("FishBurnAt") - 0.05})
        yield from frames(0.6)
        ok, detail = taken("burnt", before, score, C["penalties"]["burnt"])
        bumped = counters().get("burnt", 0) - before.get("burnt", 0)
        check("fish_finger_burnt", ok and bumped == 1, f"{detail}, burnt counter +{bumped}")
        oven.set_editor_properties({"FishOnTray": False})
        hob.set_editor_property("FishOut", False)

        # 4. a caught fish on the burning courtyard grill
        station = yield from wait_for(lambda: (s := tagged(game, "river-fishing:station")) and s.get_editor_property("KeepLoaded") and s,
                                      "No fishing station")
        grill = tagged(game, "grill:courtyard")
        grill.call_method("SetOn", (True,))
        i = list(station.get_editor_property("KeptUsed")).index(False)
        burn = station.get_editor_property("CookBurn")
        before, score = counters(), total()
        for name, value in (("KeptCook", burn - 0.05), ("KeptGrill", 1), ("KeptPan", False), ("KeptPending", 0), ("KeptUsed", True)):
            put(station, name, i, value)
        yield from frames(0.6)
        ok, detail = taken("burnt", before, score, C["penalties"]["burnt"])
        check("caught_fish_burnt", ok and station.get_editor_property("Notice") == "Fisken blev bränd",
              f"{detail}, notice {station.get_editor_property('Notice')!r}")
        put(station, "KeptUsed", i, False)
        put(station, "KeptGrill", i, 0)
        grill.call_method("SetOn", (False,))

        # 5. the cat hit by a dart
        cats = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Cats/BP_LundenIndoorCat.BP_LundenIndoorCat_C"))
        check("indoor_cat", bool(cats), str(len(cats)))
        if cats:
            before, score = counters(), total()
            cats[0].call_method("PenalizeScore", ("catShot:dart",))
            yield from frames(0.3)
            ok, detail = taken("catShot:dart", before, score, C["penalties"]["catShot:dart"], C["penaltyText"]["catShot:dart"])
            check("cat_dart", ok, detail)
        # 6. #3256: falls where the player started
        def drop(metres):
            pawn.set_actor_location(u.Vector(start.x, start.y, start.z + metres * 100), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(0.3)
            yield from wait_for(lambda: not pawn.character_movement.is_falling(), f"the {metres} m drop", 30)
            yield from frames(0.5)
        before, score = counters(), total()
        yield from drop(1.5)
        check("fall_small_free", counters().get("penalties.fall", 0) == before.get("penalties.fall", 0) and total() == score,
              f"drop {pawn.get_editor_property('LastFallDrop'):.0f} cm, damage {pawn.get_editor_property('LastFallDamage')}")
        before, score = counters(), total()
        yield from drop(4.5)
        ok, detail = taken("fall", before, score, C["penalties"]["fall"], C["penaltyText"]["fall"])
        falls = counters().get("falls", 0) - before.get("falls", 0)
        check("fall_hurt", ok and falls == 1, f"{detail}, falls +{falls}, drop {pawn.get_editor_property('LastFallDrop'):.0f} cm, "
              f"damage {pawn.get_editor_property('LastFallDamage')}")
        yield from shot("unreal-fall-minus")
        result["end"] = total()
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if failures:
            raise RuntimeError("; ".join(failures))
        u.log("LUNDEN_PENALTIES_TEST_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, EDITOR)
