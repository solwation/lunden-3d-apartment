"""Use ordinary E presses to light and put out the courtyard's and L1007's patio kettle grills, restart PIE (#2873).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_grill on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.

1. Both grills found their kettle (the root by its tag, the lid's hinge group) and start out and dark.
2. The courtyard grill: E lights it (flames, glowing coals, the fire's light, the lid swung open), E puts it out (it fades).
3. The patio kettle: E lights it; with a second left of its burn time it goes out by itself (GRILL.burnSeconds).
4. The courtyard grill lit again; a restart keeps it burning with the time that was left (src/keep.js grill).
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["grills"]
ROWS = {row["id"]: row for row in spec["grills"]}
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the grills before testing them")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
# where to stand: in front of each kettle (cm from its root, Unreal axes), clear of the courtyard's side table (west) and
# the patio's hedge (south)
STAND = {"courtyard": (0, 140), "patio": (0, -130)}


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Grill2873"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Grill test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def hid(actor):
        return actor.get_editor_property("hidden")

    def gp(which, name):
        return state[which].get_editor_property(name)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                grills = {g: u.GameplayStatics.get_all_actors_with_tag(game, "grill:" + g) for g in ROWS}
                if hands and all(grills.values()) and hands[0].get_editor_property("HomeReady") \
                        and all(a[0].get_editor_property("Lid") for a in grills.values()):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), **{g: a[0] for g, a in grills.items()})
        if capture_enabled:  # an autumn evening: the fire's light shows
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 9, "Day": 20, "Hour": 20,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def root(which):
        return gp(which, "Root")

    def pick(which):
        return gp(which, "Pick").get_actor_location()

    def stand(which, target):
        pawn, pc = state["pawn"], state["pc"]
        base = root(which).get_actor_location()
        dx, dy = STAND[which]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(base.x + dx, base.y + dy, base.z + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(0.35)

    def use(which, target=None):
        target = target or pick(which)
        yield from stand(which, target)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"grill": which, "target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def toggle(which, on):
        for _ in range(2):  # (a second press when the first was lost in a hitch: the press is one frame long)
            if gp(which, "On") != on:
                yield from use(which)
        check(f"E {'lights' if on else 'puts out'} the {which} grill", gp(which, "On") == on, hit=result.get("lastAim"))

    def lid_turn(which):
        lid, kettle = gp(which, "Lid"), gp(which, "Kettle")
        now = u.MathLibrary.inverse_transform_rotation(kettle.get_actor_transform(), lid.get_actor_rotation())
        closed = gp(which, "ClosedRot")
        return u.MathLibrary.normalized_delta_rotator(now, closed)

    def picture(file, which):
        if not capture_enabled:
            return
        base = root(which).get_actor_location()
        dx, dy = STAND[which]
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(base.x + dx * 1.6 + 60, base.y + dy * 1.6, base.z + height + 2), False, True)
        yield from seconds(0.3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                    base + u.Vector(0, 0, 70)))
        yield from seconds(0.6)
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        yield from play()
        for which in ROWS:
            check(f"the {which} grill found its kettle and is out", gp(which, "Kettle") and not gp(which, "On") and gp(which, "K") == 0
                  and hid(gp(which, "Light")), kettle=str(gp(which, "Kettle")), lid=gp(which, "Lid").get_actor_label())
            hinge = u.MathLibrary.transform_location(root(which).get_actor_transform(), u.Vector(*ROWS[which]["lid"]["hinge"]))
            check(f"the {which} grill's fire follows its kettle", (gp(which, "Pick").get_actor_location()
                  - u.MathLibrary.transform_location(root(which).get_actor_transform(), u.Vector(*ROWS[which]["pick"]["centre"]))).length() < 2
                  and (gp(which, "Lid").get_actor_location() - hinge).length() < 3)
        # 2. the courtyard grill lit and put out
        yield from toggle("courtyard", True)
        yield from seconds(2.0)
        turn = lid_turn("courtyard")
        flames = [f for f in gp("courtyard", "Flames") if not hid(f)]
        check("the lit courtyard grill burns: flames, glowing coals, its light and the lid swung open",
              gp("courtyard", "K") > 0.95 and len(flames) == ROWS["courtyard"]["flames"]["count"] and not hid(gp("courtyard", "Coals"))
              and not hid(gp("courtyard", "Light")) and gp("courtyard", "LidK") > 0.99 and abs(abs(turn.roll) - 108.9) < 2,
              k=gp("courtyard", "K"), flames=len(flames), lid=[turn.roll, turn.pitch, turn.yaw],
              intensity=gp("courtyard", "Light").point_light_component.get_editor_property("intensity"), burn=gp("courtyard", "Burn"))
        yield from picture("courtyard-grill-lit", "courtyard")
        yield from toggle("courtyard", False)
        yield from seconds(0.5)
        fading = gp("courtyard", "K")
        check("put out, its fire fades (k at dt * 0.5)", 0.4 < fading < 0.9 and gp("courtyard", "Burn") == 0, k=fading)
        yield from seconds(2.0)
        check("and is gone, the lid shut", gp("courtyard", "K") == 0 and hid(gp("courtyard", "Light")) and gp("courtyard", "LidK") == 0
              and all(hid(f) for f in gp("courtyard", "Flames")), k=gp("courtyard", "K"), lid=gp("courtyard", "LidK"))
        # 3. the patio kettle lit, then out by itself
        yield from toggle("patio", True)
        check("the patio kettle burns for GRILL.burnSeconds", abs(gp("patio", "Burn") - spec["burnSeconds"]) < 2, burn=gp("patio", "Burn"))
        yield from seconds(2.0)
        check("the lit patio kettle has flames, coals, light and its lid open", gp("patio", "K") > 0.95 and abs(abs(lid_turn("patio").roll) - 108.9) < 2
              and not hid(gp("patio", "Light")), k=gp("patio", "K"), lid=lid_turn("patio").roll)
        yield from picture("patio-kettle-lit", "patio")
        state["patio"].set_editor_property("Burn", 1.0)
        yield from seconds(1.5)
        check("with its burn time spent it goes out by itself", not gp("patio", "On"), burn=gp("patio", "Burn"))
        # 4. the courtyard grill burns on after a restart
        yield from toggle("courtyard", True)
        yield from seconds(1.0)
        left = gp("courtyard", "Burn")
        check("the patio kettle is not saved (as on the web)", gp("patio", "Saved") is False)
        yield from stop()
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        saved = save.get_editor_property("KitchenValues").get("courtyard.grill.Burn")
        check("the courtyard grill's burn time was written to the profile", saved is not None and abs(saved - left) < 2, saved=saved, left=left)
        yield from play()
        yield from seconds(0.5)
        check("after a restart the courtyard grill burns on with the time that was left",
              gp("courtyard", "On") and abs(gp("courtyard", "Burn") - saved) < 2 and not gp("patio", "On"), burn=gp("courtyard", "Burn"), saved=saved)
        yield from toggle("courtyard", False)
        u.log("LUNDEN_GRILL_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            result["ok"] = all(c["ok"] for c in result["checks"])
            (out / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
