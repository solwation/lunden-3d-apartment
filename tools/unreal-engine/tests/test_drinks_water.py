"""#2914: tap water in the drinking glass and pouring out at the tap, with the ordinary inputs, in PIE on L_Lunden.

1. A drinking glass from the glass cabinet; at the shut kitchen tap E turns it on (BPC_LundenDishes); E again fills the
   glass with water (dishes.js fillWater): the level rises over LIFE.drink.fill s to the brim, in the water's material,
   with the pour's sound for as long (#2341).
2. E with the full glass pours it out (pourOut, the web's first allowed row); E fills it again.
3. A click takes a sip of water: the glass is used, not dirty. E at the running tap tops it up to the brim.
4. On the worktop, the carton refuses it: "Häll ut vattnet först". Restart: the water and the used glass come back
   from the profile.
5. Washing: E at the running tap with the full used glass pours it out first (not washed); E again washes it.
6. Milk in the glass: FillWater refuses it ("Häll ut mjölken först", the fillWater check); E pours the milk out.
Copy to Content/Python and run with filter Editor.Python.Lunden.test_drinks_water (-RenderOffScreen for the pictures).
The test owns a temporary save profile and puts the previous local save files back even on failure.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/python"))
import save_isolation  # noqa: E402
from png_export import export_png  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["drinks"]
carry = measurements["interaction"]["carry"]
TAP = next(t for t in measurements["interaction"]["taps"] if t["name"] == "köksblandaren")
GLASS = spec["glasses"][0]["id"]
GLASS_FRONT = next(i["store"]["front"] for i in carry["items"] if i["id"] == GLASS)
WORKTOP = u.Vector(*measurements["interaction"]["hob"]["pan"]["onHob"]["location"]) + u.Vector(0, 75, 0)  # test_hob's worktop
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the drinks before testing them")
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
DISHES = "/Game/Lunden/Dishes/BPC_LundenDishes.BPC_LundenDishes_C"
CAP, SIP, FILL = spec["glass"]["ml"], spec["sipMl"], 1.6  # FILL: LIFE.drink.fill (build_drinks.py reads it into FillSeconds)
OUT = project / "Saved" / "DrinksWater2914"
if RHI:
    sky = [a for a in u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")]
    if sky:
        sky[0].set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    camera = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
    camera.tags = [u.Name("test:2914-camera")]
    camera.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 280
    state = {}
    dishes_cls = u.load_class(None, DISHES)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Drinks water test timed out")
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

    def drinks(name):
        return state["drinks"].get_editor_property(name)

    def ml():
        return list(drinks("GlassMl"))[0]

    def water():
        return list(drinks("GlassWater"))[0]

    def dishes():
        return state["pawn"].get_component_by_class(dishes_cls)

    def dirt():
        d = dishes()
        tags = [str(t) for t in d.get_editor_property("ItemTags")]
        return list(d.get_editor_property("Levels"))[tags.index(GLASS)]

    def shown():
        lv = list(drinks("Levels"))[:spec["steps"]]
        return [k + 1 for k, a in enumerate(lv) if not a.get_editor_property("hidden")]

    def watery():
        """Every level of the first glass wears the water material."""
        lv = list(drinks("Levels"))[:spec["steps"]]
        mat = drinks("WaterMaterial")
        return all(a.static_mesh_component.get_material(0) == mat for a in lv)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:drinks")
                if hands and found and hands[0].get_editor_property("HomeReady") and found[0].get_editor_property("Loaded"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), drinks=found[0])
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def stand(target, where):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + height + 2), False, True)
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

    def use(target, where, key="E"):
        state["drinks"].set_editor_property("LastRefusal", "")
        yield from stand(target, where)
        yield from press(key)

    def click():
        yield from press("LeftMouseButton")
        yield from seconds(spec["sipSeconds"] + 0.1)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def tap():
        return actor("interact:" + TAP["id"])

    def at_tap():
        """Aim the normal hand ray at the kitchen tap (test_dishes.py's aim) and press E."""
        point = u.Vector(*TAP["pick"]["unreal"])
        state["drinks"].set_editor_property("LastRefusal", "")
        for dx, dy in ((-90, 0), (-70, -40), (-70, 40), (-110, 0), (-60, 0)):
            yield from stand(point, (point.x + dx, point.y + dy))
            state["hand"].call_method("Look")
            hit = state["hand"].get_editor_property("HitActor")
            if hit and hit.get_attach_parent_actor() == tap():
                yield from press()
                return
        raise RuntimeError("Could not aim a normal hand ray at the kitchen tap")

    def filled():
        yield from seconds(FILL + 0.4)

    def photo(where, target, name):
        if not RHI:
            return
        view = actor("test:2914-camera")
        view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
        comp = view.capture_component2d
        rt = u.RenderingLibrary.create_render_target2d(state["game"], 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
        rt.set_editor_property("target_gamma", 2.2)
        comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                    "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                    "hidden_actors": [view, state["pawn"]], "fov_angle": 55.0})
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(24):
            comp.capture_scene()
        (OUT / (name + ".png")).unlink(missing_ok=True)
        export_png(u.RenderingLibrary.export_render_target, state["game"], rt, OUT, name, 960, 600)
        result.setdefault("pictures", {})[name] = {"eye": [where.x, where.y, where.z], "target": [target.x, target.y, target.z]}

    def door(front):
        return actor("interact:" + front)

    def opened(front, where):
        if not door(front).get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + front).get_actor_location(), where)
            yield from seconds(0.9)
        check(f"{front} is open", door(front).get_editor_property("TargetOpen"))

    try:
        yield from play()
        check("a fresh profile: the glasses empty, no water", all(v == 0 for v in drinks("GlassMl"))
              and not any(drinks("GlassWater")) and list(drinks("TapIds")) and drinks("FillSeconds") == FILL,
              taps=list(drinks("TapIds")), fill=drinks("FillSeconds"))
        # 1. a glass from the cabinet; at the shut tap E turns it on, then fills
        yield from opened(GLASS_FRONT, (440, 214))
        glass_box = actor("carry:" + GLASS)
        glass = glass_box.get_attach_parent_actor()
        yield from use(glass_box.get_actor_location(), (440, glass_box.get_actor_location().y))
        check("a drinking glass is taken from the cabinet", held() == glass)
        tap().call_method("CloseDoor")
        yield from seconds(0.6)
        yield from at_tap()
        check("at the shut tap E turns it on, the empty glass stays in the hand",
              tap().get_editor_property("TargetOpen") and held() == glass and ml() == 0)
        yield from at_tap()
        check("E at the running tap starts filling", drinks("FillIndex") == 0)
        wave = drinks("FillSound")  # #2341: dishes.js fillWater: sfx.pour(at the glass, LIFE.drink.fill)
        check("the filling glass sounds (sfx.pour for LIFE.drink.fill s)", drinks("FillSounds") == 1 and wave is not None
              and abs(wave.get_editor_property("duration") - (FILL + 0.05)) < 0.02,
              sound=wave.get_path_name() if wave else None, duration=wave.get_editor_property("duration") if wave else None)
        yield from seconds(FILL / 2 - 0.35)
        half = ml()
        check("the level rises while it fills", 0 < half < CAP and water(), ml=half)
        yield from filled()
        check("the glass is full of water at LIFE.drink.fill s", ml() == CAP and water() and drinks("Fills") == 1
              and drinks("FillIndex") == -1 and shown() == [spec["steps"]] and watery(), ml=ml(), shown=shown())
        result["half"] = half
        photo(glass.get_actor_location() + u.Vector(-32, -12, 14), glass.get_actor_location() + u.Vector(0, 0, 5), "unreal-water-at-tap")
        # 2. E with the full glass pours it out; E fills again
        yield from at_tap()
        check("E with a full glass of water pours it out", ml() == 0 and not water() and drinks("PourOuts") == 1 and shown() == [])
        yield from at_tap()
        yield from filled()
        check("E fills it again", ml() == CAP and water() and drinks("Fills") == 2 and drinks("FillSounds") == 2)
        # 3. a sip of water: used, not dirty; E tops it up
        check("the glass starts clean", dirt() == 0)
        yield from click()
        check("a click takes a sip of water", ml() == CAP - SIP and drinks("Sips") == 1 and held() == glass, ml=ml())
        check("a sip of water makes the glass used, not dirty", dirt() == 1, dirt=dirt())
        yield from at_tap()
        yield from filled()
        check("E at the running tap tops the water up to the brim", ml() == CAP and drinks("Fills") == 3 and drinks("PourOuts") == 1)
        # 4. on the worktop the carton refuses it
        yield from use(WORKTOP, (430, WORKTOP.y))
        check("the glass of water is put down on the worktop", held() is None)
        carton, carton_box = drinks("Carton"), actor("carry:" + spec["carton"]["id"])
        home = carton.get_actor_location()
        yield from opened(spec["fridgeDoor"], (home.x, home.y - 110))
        yield from use(carton_box.get_actor_location(), (home.x, home.y - 110))
        check("the carton is taken", held() == carton)
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("the carton refuses a glass of water: Häll ut vattnet först", drinks("LastRefusal") == "Häll ut vattnet först"
              and ml() == CAP and water() and drinks("MilkMl") == spec["milk"]["ml"], refusal=drinks("LastRefusal"))
        yield from use(home, (home.x, home.y - 110))
        check("the carton goes back on its shelf", held() is None)
        at = glass.get_actor_location()
        photo(at + u.Vector(-32, -12, 14), at + u.Vector(0, 0, 5), "unreal-water-glass")
        result["web"] = {"glass": [at.x, at.y, at.z], "eye": [at.x - 32, at.y - 12, at.z + 14], "target": [at.x, at.y, at.z + 5]}
        yield from stop()
        saved = dict(u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues"))
        check("the water and the used glass are in the profile", saved.get("l1007.drinks." + GLASS) == CAP
              and saved.get("l1007.drinks." + GLASS + ".water") == 1 and saved.get("l1007.dishes." + GLASS) == 1,
              saved={k: v for k, v in saved.items() if GLASS in k})
        yield from play()
        glass = actor("carry:" + GLASS).get_attach_parent_actor()
        glass_box = actor("carry:" + GLASS)
        check("after a restart the water is back, in its material, and the glass is used",
              ml() == CAP and water() and watery() and dirt() == 1 and shown() == [spec["steps"]], ml=ml(), shown=shown())
        # 5. washing: the full used glass is poured out first, then washed
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("the glass of water is taken from the worktop", held() == glass)
        if not tap().get_editor_property("TargetOpen"):  # (E at a shut tap would pour the water out: pourOut needs no stream)
            tap().call_method("OpenDoor")
            yield from seconds(0.6)
        check("the tap runs", tap().get_editor_property("TargetOpen"))
        washed = dishes().get_editor_property("Washed")
        yield from at_tap()
        check("E with the full used glass at the running tap pours it out, no wash yet", ml() == 0 and not water()
              and dishes().get_editor_property("Washed") == washed and not dishes().get_editor_property("Scrubbing") and dirt() == 1)
        yield from at_tap()
        yield from seconds(2.4 + 0.5)
        check("E again washes the empty glass clean", dirt() == 0 and dishes().get_editor_property("Washed") == washed + 1)
        # 6. milk in the glass: FillWater refuses it, E pours it out
        yield from use(WORKTOP, (430, WORKTOP.y))
        check("the clean glass is put down", held() is None)
        carton, carton_box = drinks("Carton"), actor("carry:" + spec["carton"]["id"])
        home = carton.get_actor_location()
        yield from opened(spec["fridgeDoor"], (home.x, home.y - 110))
        yield from use(carton_box.get_actor_location(), (home.x, home.y - 110))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        yield from seconds(spec["pourSeconds"] + 0.5)  # (#2915: the glass fills while the carton tips)
        check("milk pours into the empty glass", abs(ml() - spec["pourMl"]) < 0.01 and not water() and not watery(), ml=ml())
        yield from use(home, (home.x, home.y - 110))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("the glass of milk is taken", held() == glass)
        state["drinks"].set_editor_property("LastRefusal", "")
        state["drinks"].call_method("FillWater", (0, tap()))
        check("FillWater refuses milk in the glass: Häll ut mjölken först", drinks("LastRefusal") == "Häll ut mjölken först"
              and abs(ml() - spec["pourMl"]) < 0.01 and drinks("FillIndex") == -1, refusal=drinks("LastRefusal"))
        pours = drinks("PourOuts")
        yield from at_tap()
        check("E at the tap pours the milk out (the web's first allowed row)", ml() == 0 and drinks("PourOuts") == pours + 1)
        u.log("LUNDEN_DRINKS_WATER_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (OUT / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
