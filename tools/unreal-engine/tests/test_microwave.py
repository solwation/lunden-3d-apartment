"""Use ordinary E presses to put a plate in L1007's microwave, run it, pause it, finish it and restart PIE (#2640).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_microwave on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure.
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
spec = measurements["interaction"]["microwave"]
carry = measurements["interaction"]["carry"]
PLATE_FRONT = next(i["store"]["front"] for i in carry["items"] if i["id"] == spec["plates"][0])
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the microwave before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
T = spec["texts"]


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Microwave2640"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Microwave test timed out")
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

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def mw(name):
        return state["mw"].get_editor_property(name)

    def lamp():
        """#2934: the cavity lamp's state, its glow shown and its real light's candela."""
        light = mw("LampLight").point_light_component
        return {"on": mw("LampOn"), "glow": not mw("Lamp").get_editor_property("hidden"),
                "light": not mw("LampLight").get_editor_property("hidden"), "cd": light.get_editor_property("intensity")}

    def lit(want):
        now = lamp()
        return now["on"] == want and now["glow"] == want and now["light"] == want and (now["cd"] > 1 if want else now["cd"] == 0)

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", 1 if on else 0)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:microwave")
                if hands and ovens and hands[0].get_editor_property("HomeReady"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), mw=ovens[0])
        if capture_enabled:  # a summer afternoon, as test_hob does
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        power(True)
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, x=None, y=None):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        where = u.Vector(target.x, y, 0) if y is not None else u.Vector(x, target.y, 0)
        pawn.set_actor_location(u.Vector(where.x, where.y, FLOOR + height + 2), False, True)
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

    def use(at, x=430, y=None):
        state["mw"].set_editor_property("LastRefusal", "")
        yield from stand(at, x, y)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [at.x, at.y, at.z], "handHit": hit.get_actor_label() if hit else None}

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file):
        if not capture_enabled:
            return
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def look():
        # a fixed view for the web pair: from x 4.0 m on the turntable's line, facing east, 12 degrees down
        turn = mw("Turntable")
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(400, turn.y + 8, FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        pc.set_control_rotation(u.Rotator(0, -12, 0))
        yield from seconds(0.4)
        eye = pc.player_camera_manager.get_camera_location()
        result["view"] = {"eye": [eye.x, eye.y, eye.z], "pitch": -12, "yaw": 0}

    door_tag = "interact:" + spec["door"]
    door_box = "storage-use:" + spec["door"]
    panel = u.Vector(*spec["panel"]["centre"]) + u.Vector(0, 0, -6)
    time_button = u.Vector(*spec["time"]["centre"])
    turntable = u.Vector(*spec["turntable"])
    try:
        yield from play()
        check("a fresh microwave is off at the default time", not mw("Running") and not mw("Done")
              and mw("Preset") == spec["preset"] and mw("Shown") == "1:00", shown=mw("Shown"))
        door = actor(door_tag)
        check("the door starts shut", not door.get_editor_property("TargetOpen"))
        check("#2934: the cavity lamp is dark with the door shut", lit(False), lamp=lamp())
        yield from use(panel)
        check("start without a plate is refused", not mw("Running") and mw("LastRefusal") == T["empty"],
              refusal=mw("LastRefusal"), hit=result["lastAim"])
        # a plate out of its cupboard
        cupboard = actor("interact:" + PLATE_FRONT)
        if not cupboard.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + PLATE_FRONT).get_actor_location(), 440)
            yield from seconds(0.6)
        plate_box = actor("carry:" + spec["plates"][0])
        yield from use(plate_box.get_actor_location() + u.Vector(0, 0, 1), 440)
        plate = held()
        check("a plate is taken from its cupboard", plate is not None and plate.get_attach_parent_actor() is not None,
              hit=result["lastAim"])
        # the door: E opens it like a cupboard
        yield from use(actor(door_box).get_actor_location())
        check("E opens the microwave's door", door.get_editor_property("TargetOpen"))
        yield from seconds(0.7)
        yield from use(turntable + u.Vector(0, 0, 6), 420)
        check("E with the plate in the open microwave puts it on the turntable",
              held() is None and (plate.get_actor_location() - turntable).length() < 1, hit=result["lastAim"],
              at=str(plate.get_actor_location()))
        check("#2934: the cavity lamp glows and lights the cavity with the door open", lit(True), lamp=lamp())
        yield from look()
        yield from picture("microwave-open-plate")
        yield from use(panel)
        check("start with the door open is refused", not mw("Running") and mw("LastRefusal") == T["shut"], refusal=mw("LastRefusal"))
        yield from use(actor(door_box).get_actor_location())
        check("E shuts the door", not door.get_editor_property("TargetOpen"), hit=result["lastAim"])
        yield from seconds(0.7)
        check("#2934: the lamp goes out when the door is shut", lit(False), lamp=lamp())
        power(False)
        yield from use(panel)
        check("start in a power cut is refused", not mw("Running") and mw("LastRefusal") == T["power"], refusal=mw("LastRefusal"))
        power(True)
        presets = []
        for _ in range(len(spec["presets"])):
            yield from use(time_button)
            presets.append((mw("Preset"), mw("Shown")))
        check("the time button cycles the presets", [p for p, _ in presets] == [2, 3, 0, 1]
              and [s for _, s in presets] == ["1:30", "2:00", "0:30", "1:00"], presets=presets)
        yield from use(time_button)
        yield from use(time_button)
        yield from use(time_button)
        check("the shortest time is chosen", mw("Preset") == 0 and mw("Shown") == "0:30", shown=mw("Shown"))
        clicks = mw("Clicks")
        check("#2934: each press of the time button clicks", clicks == 7, clicks=clicks)
        yield from use(panel)
        full = spec["presets"][0] / spec["clock"]
        check("E on the panel starts it", mw("Running") and full - 1.0 < mw("Left") <= full + 1e-3, left=mw("Left"), refusal=mw("LastRefusal"))
        yield from seconds(1.2)
        check("it counts down", mw("Left") < full - 0.8 and mw("Shown") != "0:30", left=mw("Left"), shown=mw("Shown"))
        spun = plate.get_attach_parent_actor() or plate
        check("#2934: the start clicked, it hums (the tests run with -nosound: the state) and the turntable turns",
              mw("Clicks") == clicks + 1 and mw("Humming") and mw("HumSound").get_editor_property("looping")
              and mw("Spin") > 50, clicks=mw("Clicks"), spin=mw("Spin"), yaw=spun.get_actor_rotation().yaw)
        check("#2934: the lamp is on while it runs", lit(True), lamp=lamp())
        check("#3175: and the door's pane glows through its mesh", not mw("Pane").get_editor_property("hidden"))
        yield from look()
        yield from picture("microwave-running")
        state["mw"].set_editor_property("Left", full)  # (the picture can outlast the 5 s run at a low frame rate, #3165)
        yield from use(time_button)
        check("the time cannot change while it runs", mw("Preset") == 0 and mw("LastRefusal") == T["stopFirst"])
        # the door opened pauses it, shut again it goes on (#3165: the steps above can outlast the 5 s run at a low frame
        # rate, so the time left is topped up first)
        state["mw"].set_editor_property("Left", full)
        yield from use(actor(door_box).get_actor_location())
        paused = mw("Left")
        yield from seconds(0.8)
        check("an open door pauses it", mw("Running") and abs(mw("Left") - paused) < 0.05, left=mw("Left"), paused=paused)
        check("#2934: and the hum", not mw("Humming"))
        check("#3175: the pane's glow goes out with the door open", mw("Pane").get_editor_property("hidden"))
        # the plate cannot go in again while it runs: take it out and try
        yield from use(plate.get_actor_location() + u.Vector(0, 0, 1), 420)
        check("the plate is taken out of the open microwave", held() == plate, hit=result["lastAim"])
        yield from use(turntable + u.Vector(0, 0, 6), 420)
        check("a plate into the running microwave is refused", held() == plate and mw("LastRefusal") == T["running"],
              refusal=mw("LastRefusal"))
        yield from use(panel)
        check("E on the panel stops it", not mw("Running"))
        yield from use(turntable + u.Vector(0, 0, 6), 420)
        check("the plate goes back in", held() is None and (plate.get_actor_location() - turntable).length() < 1)
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        yield from use(panel)
        check("started again with the door shut", mw("Running"))
        power(False)
        yield from seconds(0.3)
        check("a power cut stops it", not mw("Running"))
        check("#2934: and puts the lamp out", lit(False), lamp=lamp())
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.3)
        check("#2934: the lamp stays dark with the door open in a power cut", lit(False), lamp=lamp())
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        power(True)
        yield from use(panel)
        check("started once more", mw("Running") and full - 1.0 < mw("Left") <= full + 1e-3, left=mw("Left"))
        yield from seconds(full + 0.5)
        check("at 0:00 it stops and shows End", not mw("Running") and mw("Done") and mw("Shown") == T["done"], shown=mw("Shown"))
        check("#2934: the lamp goes out with it", lit(False), lamp=lamp())
        check("#3175: and the pane's glow", mw("Pane").get_editor_property("hidden"))
        check("#2934: and dings once, the hum stopped", mw("Dings") == 1 and not mw("Humming")
              and mw("DingSound").get_name() == "SW_LundenMicroDing", dings=mw("Dings"))
        yield from look()
        yield from picture("microwave-end")
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.3)
        check("opening the door clears End", not mw("Done") and mw("Shown") == "0:30", shown=mw("Shown"))
        yield from use(actor(door_box).get_actor_location())
        yield from seconds(0.7)
        yield from use(panel)
        check("running when the game is left", mw("Running"))
        yield from stop()
        yield from play()
        door = actor(door_tag)
        plate_box = actor("carry:" + spec["plates"][0])
        plates = [actor("carry:" + p).get_attach_parent_actor() for p in spec["plates"]]
        inside = [p for p in plates if (p.get_actor_location() - turntable).length() < 1]
        check("after a restart the microwave is off at the default time and the plate still inside",
              not mw("Running") and mw("Preset") == spec["preset"] and len(inside) == 1, inside=len(inside),
              door=door.get_editor_property("TargetOpen"))
        result["doorOpenAfterRestart"] = door.get_editor_property("TargetOpen")
        yield from look()
        yield from picture("microwave-after-restart")
        u.log("LUNDEN_MICROWAVE_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
