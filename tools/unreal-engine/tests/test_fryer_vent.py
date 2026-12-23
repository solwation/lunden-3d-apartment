"""Vent glow and actual fish/fries smoke in Windows PIE (run-tests.ps1 -WithRhi)."""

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
manifest = json.loads((project / "Import/export-manifest.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["airFryer"]
hob_spec = measurements["interaction"]["hob"]
freezer_tag = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("The vent test needs -WithRhi")
camera_tag = "2341-fryer-vent-camera"
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
eye = u.Vector(545, 543, 138)
rotation = u.MathLibrary.find_look_at_rotation(eye, u.Vector(536, 534, 118))
camera = actors.spawn_actor_from_class(u.CameraActor, eye, rotation)
camera.tags = [u.Name(camera_tag)]
camera.camera_component.set_field_of_view(84)
u.AutomationScheduler.set_latent_command_timeout(360)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "exportHash": manifest["sourceHash"],
              "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/FryerVent2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 330
    state = {}
    fryer_stand = (422, 435)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The air fryer vent test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}, aim: {result.get('lastAim')}")

    def actor(tag):
        actors = u.GameplayStatics.get_all_actors_with_tag(state["game"], tag)
        if len(actors) != 1:
            raise RuntimeError(f"Expected one actor tagged {tag}, found {len(actors)}")
        return actors[0]

    def ov(name):
        return state["oven"].get_editor_property(name)

    def power(on):
        u.MaterialLibrary.set_scalar_parameter_value(state["game"], weather, "PowerAvailable", float(on))

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                if hands and ovens and hobs and hands[0].get_editor_property("HomeReady") and ovens[0].get_editor_property("FryerBasket"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0], hob=hobs[0])
        skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if skies:
            skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            skies[0].call_method("UpdateSky")
        # Warm kitchen-only imports can have old duck animation rows. Keep this interior test's report
        # from accumulating warnings every frame. This touches only the PIE copy of off-camera actors.
        duck = u.load_class(None, "/Game/Lunden/Outdoor/BP_LundenRiverDuck.BP_LundenRiverDuck_C")
        if duck:
            for bird in u.GameplayStatics.get_all_actors_of_class(game, duck):
                bird.set_actor_tick_enabled(False)
        power(True)
        yield from seconds(0.45)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def look(target, where=fryer_stand):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], height + 3.4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
        yield from seconds(0.25)

    def use(target, where=fryer_stand):
        yield from look(target, where)
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": str(target), "handHit": hit.get_actor_label() if hit else None, "where": where}
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.45)

    def fryer_use(target):
        yield from use(actor("airfryer:" + target).get_actor_location(), fryer_stand)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def glow():
        return ov("FryerGlowLevel")

    def glowing():
        return ov("FryerGlow").is_visible()

    def smoking():
        return ov("FryerSmoke").is_visible()

    def vent_positions():
        return tuple(v.get_owner().get_actor_location() for v in (ov("FryerGlow"), ov("FryerSmoke")))

    def wait_for(predicate):
        while not predicate():
            yield from wait()

    def picture(name):
        pc = state["pc"]
        pc.set_view_target_with_blend(actor(camera_tag), 0)
        yield from seconds(0.3)
        path = out / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], path, pc)
        yield from wait_for(path.is_file)
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)
        pc.set_view_target_with_blend(state["pawn"], 0)
        yield from seconds(0.2)

    try:
        yield from play()
        check("closed idle basket has no glow or smoke", glow() == 0 and not glowing() and not smoking())
        positions = vent_positions()
        panel_at = u.Vector(*spec["panel"]["centre"])
        rear = u.Vector(*spec["home"]) - u.Vector(*spec["out"])
        check("glow and smoke originate at the rear of the fixed housing",
              all(u.MathLibrary.dot_vector_vector(place - panel_at, rear) > 25 * rear.length() for place in positions),
              glow=str(positions[0]), smoke=str(positions[1]))
        yield from picture("fryer-vent-idle")
        yield from fryer_use("panel")
        check("ordinary E starts a gradual glow without smoke in an empty basket", 0 < glow() < 1 and glowing() and not smoking(), level=glow())
        yield from seconds(1.3)
        check("vent reaches full glow while heating", glow() == 1 and glowing() and not smoking())
        yield from picture("fryer-vent-heating")
        yield from fryer_use("handle")
        check("opening the basket fades the glow and pauses heating", ov("FryerOpen") and 0 < glow() < 1 and not smoking(), level=glow())
        yield from seconds(1.25)
        check("an open paused basket has no glow and leaves the vent fixed", glow() == 0 and not glowing() and vent_positions() == positions)
        yield from fryer_use("handle")
        yield from seconds(1.3)
        check("closing resumes the existing heat and glow", not ov("FryerOpen") and glow() == 1 and glowing())
        power(False)
        yield from seconds(1.4)
        check("power loss ends the glow while retaining a running cycle", ov("FryerRunning") and glow() == 0 and not glowing())
        power(True)
        yield from seconds(1.4)
        check("power return restores the glow", glow() == 1 and glowing())
        yield from stop()
        yield from play()
        yield from seconds(1.4)
        check("a saved running cycle rebuilds the glow at the same vent", ov("FryerRunning") and glow() == 1
              and glowing() and not smoking() and vent_positions() == positions)
        yield from wait_for(lambda: ov("FryerDone"))
        yield from seconds(1.4)
        check("natural End fades to dark without smoke", ov("FryerShown") == "End" and glow() == 0 and not glowing() and not smoking())

        yield from fryer_use("handle")
        pack = u.Vector(*hob_spec["fish"]["packPick"]["centre"])
        front = (pack.x, pack.y - 110)
        if not actor("interact:" + freezer_tag).get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + freezer_tag).get_actor_location(), front)
            yield from seconds(0.7)
        yield from use(pack, front)
        fish = state["hob"].get_editor_property("Fish")
        check("E takes the existing fish from the freezer", held() == fish)
        fryer_stand = (490, 440)
        yield from fryer_use("tray")
        check("E seats the fish in the basket", held() is None and ov("FishInFryer"))
        yield from fryer_use("handle")
        yield from fryer_use("panel")
        yield from seconds(1.4)
        threshold = ov("FishBurnAt")
        check("fresh fish heats and glows without smoke", ov("FryerRunning") and 0 < ov("FishCook") < threshold and not smoking())
        # The existing 20-second cycle may finish before a fish reaches its configured burn time.
        for _ in range(3):
            yield from wait_for(lambda: smoking() or ov("FryerDone"))
            if smoking():
                break
            yield from fryer_use("panel")
        check("fish crossing the existing burn threshold sends smoke from the vent", smoking() and ov("FishCook") >= threshold,
              cook=ov("FishCook"), threshold=threshold)
        yield from picture("fryer-vent-smoke")
        yield from fryer_use("handle")
        check("opening the basket stops burnt-fish smoke", ov("FryerOpen") and not smoking())
        yield from fryer_use("handle")
        check("shutting resumes the burnt fish smoke", ov("FryerRunning") and smoking())
        yield from fryer_use("panel")
        yield from seconds(1.3)
        check("manual off ends both effects even with burnt fish", not ov("FryerRunning") and not smoking() and not glowing())
        yield from stop()

        # Prepare an ordinary old-format save just below the existing fries threshold. E and the next game tick
        # are responsible for crossing it; the test does not write any running state, vent state, or burn rule.
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        values = dict(save.get_editor_property("KitchenValues"))
        values.update({"l1007.airfryer.FishInFryer": 0, "l1007.airfryer.FriesCount": 18,
                       "l1007.airfryer.FriesCook": spec["fries"]["burnAt"] - 0.1})
        save.set_editor_property("KitchenValues", values)
        check("saved fries profile prepared", u.GameplayStatics.save_game_to_slot(save, save_isolation.SLOT, 0))
        yield from play()
        check("restored, nearly burnt basket fries are initially idle", ov("FriesCount") == 18 and not ov("FishInFryer") and not smoking())
        yield from fryer_use("panel")
        check("ordinary E cooks the restored fries past their threshold and emits smoke", ov("FriesCook") >= ov("FriesBurnAt") and smoking(), cook=ov("FriesCook"))
        power(False)
        yield from seconds(1.4)
        check("electricity loss stops smoke even once fries are burnt", not smoking() and not glowing() and ov("FryerRunning"))
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    u.log("LUNDEN_FRYER_VENT_PIE_OK")
