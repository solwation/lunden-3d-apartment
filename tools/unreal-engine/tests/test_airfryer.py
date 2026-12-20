"""L1007 air fryer via the ordinary first-person E flow, including profile compatibility and restart."""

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
oven_spec = measurements["interaction"]["oven"]
hob_spec = measurements["interaction"]["hob"]
freezer_tag = next(s["front"] for s in measurements["interaction"]["carry"]["stores"] if s["id"] == "freezer")
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "exportHash": manifest["sourceHash"],
              "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/AirFryer2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}
    fryer_stand = (422, 435)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The air fryer PIE test timed out")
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

    def hb(name):
        return state["hob"].get_editor_property(name)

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
        if capture_enabled:
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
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

    def oven_open():
        return actor("interact:" + oven_spec["door"]).get_editor_property("TargetOpen")

    def picture(name, target, where):
        if not capture_enabled:
            return
        yield from look(target, where)
        path = out / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], path, state["pc"])
        while not path.is_file():
            yield from wait()
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)

    def saved_values():
        return dict(u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues"))

    try:
        # Seed the existing save type with an oven-only kitchen map as written before the fryer.
        save_cls = u.load_class(None, "/Game/Lunden/Save/SG_LundenSave.SG_LundenSave_C")
        legacy = u.GameplayStatics.create_save_game_object(save_cls)
        legacy.set_editor_property("KitchenValues", {"l1007.oven.ChickenCook": 2.5})
        check("pre-fryer profile written", u.GameplayStatics.save_game_to_slot(legacy, save_isolation.SLOT, 0)
              and saved_values() == {"l1007.oven.ChickenCook": 2.5})
        yield from play()
        check("pre-fryer save retains oven state with a shut, idle fryer",
              ov("ChickenCook") == 2.5 and not ov("FryerOpen") and not ov("FryerRunning") and ov("FryerLeft") == 0,
              cook=ov("ChickenCook"), left=ov("FryerLeft"), running=ov("FryerRunning"))

        basket = actor(spec["basket"])
        parts = [a for a in basket.get_attached_actors(recursively_include_attached_actors=True)
                 if isinstance(a, u.StaticMeshActor)]
        closed_parts = [a.get_actor_location() for a in parts]
        yield from fryer_use("handle")
        travel = u.Vector(*spec["out"]) - u.Vector(*spec["home"])
        check("E slides the original basket out and leaves the oven door shut",
              ov("FryerOpen") and not oven_open() and (basket.get_actor_location() - u.Vector(*spec["out"])).length() < 0.5,
              at=str(basket.get_actor_location()), parent=str(basket.get_attach_parent_actor()))
        check("the basket's visible meshes travel with it", bool(parts) and all(
              (piece.get_actor_location() - closed - travel).length() < 0.5 for piece, closed in zip(parts, closed_parts)),
              meshes=len(parts), travel=str(travel))
        yield from fryer_use("panel")
        check("E on the panel with the basket open enforces the interlock",
              not ov("FryerRunning") and ov("LastRefusal") == spec["texts"]["open"], refusal=ov("LastRefusal"))

        pack = u.Vector(*hob_spec["fish"]["packPick"]["centre"])
        front = (pack.x, pack.y - 110)
        freezer = actor("interact:" + freezer_tag)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + freezer_tag).get_actor_location(), front)
            yield from seconds(0.7)
        yield from use(pack, front)
        fish = hb("Fish")
        check("E takes the existing fish finger from its freezer pack", held() == fish and hb("FishOut"), held=str(held()))
        # Walk around the end of the open freezer door to approach the basket from the east.
        fryer_stand = (490, 440)
        yield from fryer_use("tray")
        slot = u.MathLibrary.transform_location(ov("FryerAnchor").get_actor_transform(), u.Vector(*spec["fish"]["location"]))
        check("E places that fish on the basket's crisper plate",
              held() is None and ov("FishInFryer") and not ov("FishInPan") and not ov("FishOnTray")
              and fish.get_attach_parent_actor() == ov("FryerAnchor") and (fish.get_actor_location() - slot).length() < 0.5,
              held=str(held()), seated=ov("FishInFryer"), at=str(fish.get_actor_location()))
        yield from fryer_use("handle")
        check("E shuts the basket and carries the fish with it",
              not ov("FryerOpen") and ov("FishInFryer") and (basket.get_actor_location() - u.Vector(*spec["home"])).length() < 0.5,
              at=str(basket.get_actor_location()))
        yield from fryer_use("panel")
        check("E starts the displayed cycle and heats the shared fish independently of the oven",
              ov("FryerRunning") and 0 < ov("FryerLeft") <= spec["cycleSeconds"] and ov("FishCook") > 0
              and ov("FryerShown").startswith(f'{spec["temperature"]}°C') and not ov("LampOn") and ov("ChickenCook") == 2.5,
              left=ov("FryerLeft"), panel=ov("FryerShown"), cook=ov("FishCook"))
        yield from picture("air-fryer-countdown", u.Vector(*spec["panel"]["centre"]) + u.Vector(0, 0, -6), (487, 451))

        door_target = actor("storage-use:" + oven_spec["door"]).get_actor_location()
        previous = ov("FryerLeft")
        yield from use(door_target, (400, door_target.y))
        yield from seconds(0.8)
        check("opening the separate oven does not pause the closed fryer",
              oven_open() and ov("LampOn") and ov("FryerLeft") < previous and ov("FryerRunning"))
        yield from fryer_use("handle")
        paused = (ov("FryerLeft"), ov("FishCook"))
        yield from seconds(0.75)
        check("opening the basket pauses the timer and fish while the oven remains open",
              ov("FryerOpen") and ov("FryerRunning") and oven_open() and paused == (ov("FryerLeft"), ov("FishCook")),
              paused=paused)
        values = saved_values()
        check("the paused fryer and existing oven state have distinct persistent fields",
              values["l1007.airfryer.FryerRunning"] == 1 and values["l1007.airfryer.FryerOpen"] == 1
              and values["l1007.airfryer.FishInFryer"] == 1 and values["l1007.airfryer.FryerLeft"] == paused[0]
              and values["l1007.oven.ChickenCook"] == 2.5, left=values.get("l1007.airfryer.FryerLeft"))
        yield from stop()
        yield from play()
        fish = hb("Fish")
        check("the saved paused cycle, the seated fish and the oven's existing data survive a restart",
              ov("FryerRunning") and ov("FryerOpen") and ov("FishInFryer") and oven_open() and ov("ChickenCook") == 2.5
              and ov("FryerLeft") == paused[0] and ov("FishCook") == paused[1]
              and fish.get_attach_parent_actor() == ov("FryerAnchor"), left=ov("FryerLeft"), cook=ov("FishCook"))
        yield from fryer_use("handle")
        check("closing the basket resumes heating", not ov("FryerOpen") and ov("FryerLeft") < paused[0]
              and ov("FishCook") > paused[1], left=ov("FryerLeft"), cook=ov("FishCook"))
        power(False)
        yield from seconds(0.1)
        paused = (ov("FryerLeft"), ov("FishCook"))
        yield from seconds(0.7)
        check("a power cut darkens the panel and suspends the timer and cooking",
              ov("FryerShown") == "" and paused == (ov("FryerLeft"), ov("FishCook")), paused=paused)
        check("a power cut darkens the separate oven lamp without changing its open door", oven_open() and not ov("LampOn"))
        power(True)
        while ov("FryerRunning"):
            yield from wait()
        check("power resumes the cycle and the fish reaches golden as the display says End",
              ov("FryerDone") and ov("FryerShown") == spec["texts"]["done"] and ov("FryerLeft") == 0
              and oven_spec["fish"]["seconds"] <= ov("FishCook") < oven_spec["fish"]["burnAt"],
              cook=ov("FishCook"), panel=ov("FryerShown"))
        yield from fryer_use("handle")
        check("opening the finished basket clears End", ov("FryerOpen") and ov("FryerShown") == "")
        yield from picture("golden-fish-finger-in-air-fryer", fish.get_actor_location() + u.Vector(4, 4, 7), (487, 451))
        yield from fryer_use("tray")
        check("E takes the same cooked fish out of the basket", held() == fish and not ov("FishInFryer")
              and ov("FishCook") >= oven_spec["fish"]["seconds"], held=str(held()), cook=ov("FishCook"))
        yield from fryer_use("handle")
        yield from fryer_use("panel")
        yield from fryer_use("panel")
        check("E on the panel stops an active cycle with the oven door still open",
              not ov("FryerRunning") and ov("FryerShown") == "" and oven_open() and ov("LampOn"))
        u.log("LUNDEN_AIRFRYER_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
