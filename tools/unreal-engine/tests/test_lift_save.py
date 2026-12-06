"""#2599: the lifts' state over a restart, in Play In Editor on L_Lunden (src/core.js Lift saveState/loadState, keep.js).

Session 1, from an empty save: Hus A's lift is called to its top stop and arrives; Hus B's is called to its top stop and
the game stops while it is on the way. The save on disk then holds both under lift.<house>.* in KitchenValues.
Session 2 (the restart; only the file carries state): Hus A's car stands at the top stop, a call there opens its doors at
once; Hus B's car starts where it was saved, still bound for the top, and goes on to arrive there; Hus L's and C's are at
their start stop. Then BFL_LundenSave.ResetHome (#2625) and session 3: every lift at its start stop again.

Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_lift_save
Writes Saved/LiftSave2599/result.json and pictures; logs LUNDEN_LIFT_SAVE_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/LiftSave2599"
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
LIFTS = {row["house"]: row for row in M["interaction"]["lifts"]}
BUTTONS = M["interaction"]["liftButtons"]
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:lift-save-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
u.AutomationScheduler.set_latent_command_timeout(900)
saved_slot = save_isolation.isolate()


def stops(house):
    return [p["unreal"][2] for p in LIFTS[house]["stops"]]


def call_button(house, stop):
    return next(b["id"] for b in BUTTONS if b["house"] == house and b["kind"] == "call" and b["stop"] == stop)


def one(game, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
    if len(found) != 1:
        raise RuntimeError(f"{tag}: {len(found)} actors")
    return found[0]


def disk():
    save = u.GameplayStatics.load_game_from_slot("LundenSave", 0)
    values = {str(k): v for k, v in save.get_editor_property("KitchenValues").items()} if save else {}
    return {k: round(v, 2) for k, v in values.items() if k.startswith("lift.")}


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []
    state = {}
    deadline = time.monotonic() + 840

    def session():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                break
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            yield
        state.update(game=game, pawn=pawn, lifts={h: one(game, "lift-control:" + h) for h in LIFTS})

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield

    def now():
        return u.GameplayStatics.get_time_seconds(state["game"])

    def seconds(t):
        end = now() + t
        while now() < end:
            if time.monotonic() > deadline:
                raise RuntimeError("timed out")
            yield

    def until(test, limit, what):
        end = now() + limit
        while not test():
            if now() > end or time.monotonic() > deadline:
                problems.append("timed out: " + what)
                return False
            yield
        return True

    def get(house, name):
        return state["lifts"][house].get_editor_property(name)

    def lift_state(house):
        lift = state["lifts"][house]
        return {"at": get(house, "At"), "target": get(house, "Target"), "height": round(get(house, "Height"), 1),
                "carZ": round(lift.get_actor_location().z, 1), "doors": round(get(house, "DoorOpen"), 2)}

    def press(house, stop_index):
        one(state["game"], "interact:" + call_button(house, stop_index)).call_method("OpenDoor")

    def picture(house, stop_index, name):
        """From the landing of `stop_index`, 1.1 m back from the doorway, towards the car (1280x720)."""
        row, game = LIFTS[house], state["game"]
        lo, hi = row["doorway"]["min"]["unreal"], row["doorway"]["max"]["unreal"]
        door = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2]
        here = state["lifts"][house].get_actor_location()
        axis = 0 if abs(here.x - door[0]) > abs(here.y - door[1]) else 1
        sign = math.copysign(1, (here.x - door[0]) if axis == 0 else (here.y - door[1]))
        at = [door[0] - (sign * 150 if axis == 0 else 0), door[1] - (sign * 150 if axis == 1 else 0), stops(house)[stop_index] + 160]
        yaw = 0 if (axis == 0 and sign > 0) else 180 if axis == 0 else 90 if sign > 0 else -90
        actor = one(game, "test:lift-save-capture")
        actor.set_actor_location_and_rotation(u.Vector(*at), u.Rotator(roll=0, pitch=-6, yaw=yaw), False, True)
        target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        comp = actor.capture_component2d
        pawn = state["pawn"]
        for field, value in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                             "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": 80.0,
                             "always_persist_rendering_state": True}.items():
            comp.set_editor_property(field, value)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            comp.capture_scene()
        u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")

    try:
        a_top, b_top = len(stops("a")) - 1, len(stops("b")) - 1
        # Session 1
        yield from session()
        yield from seconds(1.5)
        result["fresh"] = {h: lift_state(h) for h in LIFTS}
        result["diskFresh"] = disk()
        press("a", a_top)
        yield from until(lambda: get("a", "At") == a_top and get("a", "DoorOpen") >= 0.99, 60, "A to its top stop")
        yield from seconds(0.3)
        press("b", b_top)
        b_low, b_high = stops("b")[LIFTS["b"]["start"]], stops("b")[b_top]
        yield from until(lambda: get("b", "Height") > b_low + 0.55 * (b_high - b_low), 60, "B half way up")
        yield from seconds(0.6)  # (one checkpoint later)
        result["left"] = {h: lift_state(h) for h in LIFTS}
        yield from stop()
        result["disk"] = disk()

        # Session 2: the restart
        yield from session()
        yield
        result["restart"] = {h: lift_state(h) for h in LIFTS}
        yield from seconds(0.5)
        result["restartPlaced"] = {h: lift_state(h) for h in LIFTS}
        press("a", a_top)  # standing there: a call opens the doors at once (no ride)
        yield from seconds(0.3)
        rode = get("a", "At") == a_top and get("a", "Target") < 0
        yield from until(lambda: get("a", "DoorOpen") >= 0.99, 5, "A's doors at its top stop")
        result["aCalledAtTop"] = {"noRide": rode, **lift_state("a")}
        picture("a", a_top, "hus-a-top-after-restart")
        arrived = yield from until(lambda: get("b", "At") == b_top and get("b", "DoorOpen") >= 0.99, 60, "B goes on to its top stop")
        result["bArrived"] = {"ok": arrived, "seconds": round(now(), 1), **lift_state("b")}
        picture("b", b_top, "hus-b-top-after-restart")
        yield from seconds(0.6)
        yield from stop()

        # The reset, then session 3
        result["resetOk"] = LIBRARY.call_method("ResetHome", (editor.get_editor_world(),))
        result["diskAfterReset"] = disk()
        yield from session()
        yield from seconds(0.5)
        result["afterReset"] = {h: lift_state(h) for h in LIFTS}
        yield from stop()

        # Verdicts
        d = result["disk"]
        if d.get("lift.a.at") != a_top or abs(d.get("lift.a.height", 0) - stops("a")[a_top]) > 0.5:
            problems.append(f"A on disk: {d}")
        if d.get("lift.b.at") != -1 or d.get("lift.b.target") != b_top or not (b_low < d.get("lift.b.height", 0) < b_high):
            problems.append(f"B on disk: {d}")
        if abs(d.get("lift.b.height", 0) - result["left"]["b"]["height"]) > 100 * LIFTS["b"]["speed"] * 0.6 + 1:
            problems.append(f"B saved {d.get('lift.b.height')} left at {result['left']['b']['height']}")
        r, rp = result["restart"], result["restartPlaced"]
        if r["a"]["at"] != a_top or abs(rp["a"]["carZ"] - stops("a")[a_top]) > 0.5 or abs(rp["a"]["height"] - stops("a")[a_top]) > 0.5:
            problems.append(f"A after the restart: {r['a']} / {rp['a']}")
        if not result["aCalledAtTop"]["noRide"]:
            problems.append(f"A's call at the top rode: {result['aCalledAtTop']}")
        if r["b"]["at"] != -1 or r["b"]["target"] != b_top or abs(r["b"]["height"] - d.get("lift.b.height", 0)) > 30:
            problems.append(f"B after the restart: {r['b']} (saved {d.get('lift.b.height')})")
        if not result["bArrived"]["ok"] or abs(rp["b"]["carZ"] - rp["b"]["height"]) > 0.5:
            problems.append(f"B did not go on: {result['bArrived']} / {rp['b']}")
        for h in "lc":
            if r[h]["at"] != LIFTS[h]["start"] or abs(r[h]["height"] - stops(h)[LIFTS[h]["start"]]) > 0.5:
                problems.append(f"{h} moved over the restart: {r[h]}")
        if not result["resetOk"] or result["diskAfterReset"]:
            problems.append(f"ResetHome left {result['diskAfterReset']}")
        for h, s in result["afterReset"].items():
            if s["at"] != LIFTS[h]["start"] or abs(s["height"] - stops(h)[LIFTS[h]["start"]]) > 0.5:
                problems.append(f"{h} after the reset: {s}")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_LIFT_SAVE_RESULT " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_LIFT_SAVE failed: " + "; ".join(problems[:10]))
        u.log("LUNDEN_LIFT_SAVE_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
