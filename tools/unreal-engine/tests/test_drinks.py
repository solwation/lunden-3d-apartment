"""#2641: milk from the fridge, poured into a drinking glass and drunk with the ordinary inputs, in PIE on L_Lunden.

1. The shut fridge: E aimed at the carton opens the door instead of taking it (the web's carton is reachable only open).
2. A drinking glass out of the glass cabinet onto the worktop; the carton taken; E on the glass pours LIFE.drink.pourMl,
   then what is left to the brim; a third pour is refused ("Dricksglaset är fullt").
3. The carton back on its shelf; the glass taken; a click (LeftMouseButton, the web's "Dricka") takes a sip: less milk,
   the nearest level shows, the glass dirty (BPC_LundenDishes.Soil, the milky film).
4. Restart: the carton's milk, the glass's milk and its dirt come back from the profile; the glass stands where it was.
5. Negative cases: the last of the carton pours what is left, then "Mjölken är slut"; the glass drunk empty says
   "Dricksglaset är tomt" and a click with it does not put it down.
#2915: the hint line ("Tryck E för att hälla mjölk i dricksglaset" with the carton aimed at a glass, "Klicka för att
dricka" with the glass in the hand, the refusals); mid-pour the carton tipped, the level part-way and the pour sound
started; mid-sip the glass raised and tipped, the gulp played. Pictures mid-pour and mid-sip.
Copy to Content/Python and run with filter Editor.Python.Lunden.test_drinks (-RenderOffScreen for the pictures).
The test owns a temporary save profile and puts the previous local save files back even on failure.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

measurements = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))
spec = measurements["interaction"]["drinks"]
carry = measurements["interaction"]["carry"]
GLASS = spec["glasses"][0]["id"]
GLASS_FRONT = next(i["store"]["front"] for i in carry["items"] if i["id"] == GLASS)
WORKTOP = u.Vector(*measurements["interaction"]["hob"]["pan"]["onHob"]["location"]) + u.Vector(0, 75, 0)  # test_hob's worktop
DRAWER = "int_ladan_l0_x521_z446"  # under WORKTOP: its use box reaches the worktop's height (see put_down)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the drinks before testing them")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(300)
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
DISHES = "/Game/Lunden/Dishes/BPC_LundenDishes.BPC_LundenDishes_C"


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Drinks2641"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 270
    state = {}
    dishes_cls = u.load_class(None, DISHES)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Drinks test timed out")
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

    def glass_ml():
        return list(drinks("GlassMl"))[0]

    def dirt():
        d = state["pawn"].get_component_by_class(dishes_cls)
        tags = [str(t) for t in d.get_editor_property("ItemTags")]
        return list(d.get_editor_property("Levels"))[tags.index(GLASS)]

    def shown():
        """The milk level actors of the first glass that are visible (1-based)."""
        lv = list(drinks("Levels"))[:spec["steps"]]
        return [k + 1 for k, a in enumerate(lv) if not a.get_editor_property("hidden")]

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
        if capture_enabled:  # a summer afternoon, as test_hob
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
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
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def click():
        """A left click (UsePrimaryClick → TryFlashlightClick → DrinkHeld); recorded so the report says which input ran."""
        state["drinks"].set_editor_property("LastRefusal", "")
        before = (drinks("Sips"), drinks("LastRefusal"))
        yield from press("LeftMouseButton")
        result.setdefault("clicks", []).append({"sips": [before[0], drinks("Sips")], "refusal": drinks("LastRefusal")})
        yield from seconds(spec["sipSeconds"] + 0.1)

    def poured():
        """#2915: the pour runs LIFE.drink.pour s; wait on its end (state, not a fixed delay)."""
        while drinks("PourIndex") >= 0:
            yield from wait()
        yield from seconds(0.4)  # (the carton eases back)

    def tipped(thing):
        """Degrees between the thing's up axis and its held pose's (#2915: the carton's tilt, the glass at the mouth)."""
        hand = state["hand"]
        base = list(hand.get_editor_property("HeldRotation"))[hand.get_editor_property("Held")]
        rel = thing.root_component.get_editor_property("relative_rotation")
        a, b = base.get_up_vector(), rel.get_up_vector()
        return math.degrees(math.acos(max(-1.0, min(1.0, a.x * b.x + a.y * b.y + a.z * b.z))))

    def raised(thing):
        hand = state["hand"]
        base = list(hand.get_editor_property("HeldLocation"))[hand.get_editor_property("Held")]
        return (thing.root_component.get_editor_property("relative_location") - base).length()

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

    def look_at_worktop():
        # the ordinary game camera from x 4.3 m, a step back from the worktop, facing it (web yaw -90), slightly down
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(430, WORKTOP.y, FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        pc.set_control_rotation(u.Rotator(0, -30, 0))
        yield from seconds(0.4)
        eye = pc.player_camera_manager.get_camera_location()
        result["view"] = {"eye": [eye.x, eye.y, eye.z], "pitch": -30, "yaw": 0, "webAt": [eye.x / 100, eye.y / 100, -90, -30, 0]}

    def frozen(file):
        """#2915: a picture mid-movement: game time slowed while the capture runs, so the pose holds."""
        u.GameplayStatics.set_global_time_dilation(state["game"], 0.0001)
        try:
            yield from picture(file)
        finally:
            u.GameplayStatics.set_global_time_dilation(state["game"], 1.0)

    def camera_now(glass):
        """#2915: the eye, the view and the glass for the web's counterpart (drinks-motion-web.cjs)."""
        cam = state["pc"].player_camera_manager
        eye, rot, at = cam.get_camera_location(), cam.get_camera_rotation(), glass.get_actor_location()
        return {"eye": [eye.x, eye.y, eye.z], "pitch": rot.pitch, "yaw": rot.yaw, "glassAt": [at.x, at.y, at.z],
                "fov": cam.get_fov_angle()}

    def web_pair(file, glass):
        at = glass.get_actor_location()
        result.setdefault("web", []).append({"file": file, "glass": [at.x, at.y, at.z], "ml": glass_ml(), "dirty": dirt() == 2})

    def put_down():
        """E on the worktop (WORKTOP). #2915: the drawer under it has a use box up to the worktop's height, so the view
        ray sometimes ends in it and E opens the drawer instead (both before and after #2915): then shut it and retry
        from a step further back."""
        for back in (0, 8, 16):
            yield from use(WORKTOP, (430 - back, WORKTOP.y))
            if held() is None:
                return
            drawer = door(DRAWER)
            if drawer.get_editor_property("TargetOpen"):
                result.setdefault("drawerRetries", []).append(back)
                drawer.call_method("CloseDoor")
                yield from seconds(0.6)

    def door(front):
        return actor("interact:" + front)

    def opened(front, where):
        if not door(front).get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + front).get_actor_location(), where)
            yield from seconds(0.9)
        check(f"{front} is open", door(front).get_editor_property("TargetOpen"))

    try:
        yield from play()
        check("a fresh profile: the carton full and the glasses empty",
              drinks("MilkMl") == spec["milk"]["ml"] and all(v == 0 for v in drinks("GlassMl")) and shown() == [])
        carton, carton_box = drinks("Carton"), actor("carry:" + spec["carton"]["id"])
        home = carton.get_actor_location()
        fridge = door(spec["fridgeDoor"])
        # 1. the shut fridge: E aimed at the carton opens the door, the carton stays
        if fridge.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + spec["fridgeDoor"]).get_actor_location(), (home.x, home.y - 110))
            yield from seconds(0.9)
        check("the fridge starts shut", not fridge.get_editor_property("TargetOpen"))
        yield from use(carton_box.get_actor_location(), (home.x, home.y - 110))
        check("through the shut fridge E opens the door and does not take the carton",
              held() is None and fridge.get_editor_property("TargetOpen"))
        yield from seconds(0.9)
        # 2. a drinking glass out of the open glass cabinet onto the worktop
        yield from opened(GLASS_FRONT, (440, 214))
        glass_box = actor("carry:" + GLASS)
        glass = glass_box.get_attach_parent_actor()
        yield from use(glass_box.get_actor_location(), (440, glass_box.get_actor_location().y))
        check("a drinking glass is taken from the cabinet", held() == glass)
        yield from put_down()
        check("the empty glass is put down on the worktop", held() is None)
        yield from use(carton_box.get_actor_location(), (home.x, home.y - 110))
        check("the carton is taken from the open fridge", held() == carton)
        yield from stand(glass_box.get_actor_location(), (430, WORKTOP.y))
        for _ in range(10):
            if drinks("HintWords") == "Tryck E för att hälla mjölk i dricksglaset":
                break
            yield from seconds(0.1)
        hit = state["hand"].get_editor_property("HitActor")
        check("#2915: the carton aimed at the glass: the hint names the pour",
              drinks("HintWords") == "Tryck E för att hälla mjölk i dricksglaset", hint=drinks("HintWords"),
              aimed=hit.get_actor_label() if hit else None)
        sounds = drinks("PourSounds")
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        mid = {"glass": glass_ml(), "milk": drinks("MilkMl"), "tilt": tipped(carton), "hint": drinks("HintWords"),
               "sounds": drinks("PourSounds") - sounds}
        result["midPour"] = {**mid, **camera_now(glass), "carton": carton.get_actor_location().z}
        check("#2915: mid-pour the carton is tipped, the level part-way, the pour sound started and the hint shows the job",
              mid["tilt"] > 30 and 0 < mid["glass"] < spec["pourMl"] and mid["milk"] == spec["milk"]["ml"] and mid["sounds"] == 1
              and mid["hint"].startswith("Hälla mjölk i dricksglaset … "), **mid)
        yield from frozen("mid-pour")
        yield from poured()
        check("#2915: after the pour the carton is upright again", tipped(carton) < 3, tilt=tipped(carton))
        check("E on the glass with the carton pours LIFE.drink.pourMl",
              glass_ml() == spec["pourMl"] and drinks("MilkMl") == spec["milk"]["ml"] - spec["pourMl"] and held() == carton,
              glass=glass_ml(), milk=drinks("MilkMl"), refusal=drinks("LastRefusal"))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        yield from poured()
        check("the second pour fills to the brim only", glass_ml() == spec["glass"]["ml"]
              and drinks("MilkMl") == spec["milk"]["ml"] - spec["glass"]["ml"], glass=glass_ml(), milk=drinks("MilkMl"))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("a full glass is refused", drinks("LastRefusal") == spec["texts"]["full"] and glass_ml() == spec["glass"]["ml"])
        check("#2915: the refusal is shown on the hint line", drinks("HintWords") == spec["texts"]["full"], hint=drinks("HintWords"))
        check("the full glass shows its top level", shown() == [spec["steps"]], shown=shown())
        yield from look_at_worktop()
        yield from picture("milk-poured")
        web_pair("web-milk-poured", glass)
        # 3. the carton back on its shelf, the glass in the hand, a click takes a sip
        yield from use(home, (home.x, home.y - 110))
        check("E at the carton's place puts it back in the fridge", held() is None
              and (carton.get_actor_location() - home).length() < 1, at=str(carton.get_actor_location()))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("the full glass is taken", held() == glass)
        check("the glass starts clean", dirt() == 0)
        check("#2915: the glass in the hand: the hint names drinking", drinks("HintWords") == "Klicka för att dricka",
              hint=drinks("HintWords"))
        gulps = drinks("Gulps")
        state["drinks"].set_editor_property("LastRefusal", "")
        yield from press("LeftMouseButton")
        while drinks("SipIndex") < 0 and drinks("Sips") == 0:  # (the click lands when the hand takes it)
            yield from wait()
        start = u.GameplayStatics.get_time_seconds(state["game"])
        yield from seconds(max(0.0, drinks("SipStart") + spec["sipSeconds"] * 0.55 - start))
        mid = {"raised": raised(glass), "tipped": tipped(glass), "hint": drinks("HintWords"), "gulps": drinks("Gulps") - gulps}
        result["midSip"] = {**mid, **camera_now(glass), "ml": glass_ml(), "k": (u.GameplayStatics.get_time_seconds(
            state["game"]) - drinks("SipStart")) / spec["sipSeconds"]}
        check("#2915: mid-sip the glass is at the mouth and tipped, the gulp played, the hint shows the job",
              mid["raised"] > 15 and mid["tipped"] > 40 and mid["gulps"] == 1 and mid["hint"].startswith("Dricka … "), **mid)
        yield from frozen("mid-sip")
        yield from seconds(spec["sipSeconds"])
        check("#2915: after the sip the glass is back in its held pose", raised(glass) < 1 and tipped(glass) < 3,
              raised=raised(glass), tipped=tipped(glass))
        sip = spec["glass"]["ml"] - spec["sipMl"]
        check("a click takes a sip of milk", glass_ml() == sip and drinks("Sips") == 1 and held() == glass, glass=glass_ml())
        check("the milk's film makes the glass dirty", dirt() == 2)
        check("the level nearest the amount shows", shown() == [round(sip / spec["glass"]["ml"] * spec["steps"])], shown=shown())
        yield from picture("milk-in-hand")
        yield from click()
        left = sip - spec["sipMl"]
        check("another sip", glass_ml() == left, glass=glass_ml())
        yield from put_down()
        check("the glass with milk left is put down", held() is None)
        spot = glass.get_actor_location()
        yield from stop()
        saved = dict(u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues"))
        check("the carton's and the glass's milk and the glass's dirt are in the profile",
              saved.get("l1007.drinks.milk") == spec["milk"]["ml"] - spec["glass"]["ml"] and saved.get("l1007.drinks." + GLASS) == left
              and saved.get("l1007.dishes." + GLASS) == 2, saved={k: v for k, v in saved.items() if "drinks" in k or GLASS in k})
        # 4. restart
        yield from play()
        glass = actor("carry:" + GLASS).get_attach_parent_actor()
        check("after a restart the milk is back in the carton and the glass", drinks("MilkMl") == spec["milk"]["ml"] - spec["glass"]["ml"]
              and glass_ml() == left and dirt() == 2, milk=drinks("MilkMl"), glass=glass_ml())
        check("the glass stands where it was and its milk rides with it", (glass.get_actor_location() - spot).length() < 1
              and list(drinks("LiquidRoots"))[0].get_attach_parent_actor() == glass
              and shown() == [round(left / spec["glass"]["ml"] * spec["steps"])], shown=shown())
        yield from look_at_worktop()
        yield from picture("milk-after-restart")
        web_pair("web-milk-after-restart", glass)
        # 5. the last of the carton, then "Mjölken är slut"; the glass drunk empty
        carton, carton_box = drinks("Carton"), actor("carry:" + spec["carton"]["id"])
        state["drinks"].set_editor_property("MilkMl", 30.0)  # (shortcut: what three more full glasses would leave)
        yield from opened(spec["fridgeDoor"], (home.x, home.y - 110))
        yield from use(carton_box.get_actor_location(), (home.x, home.y - 110))
        check("the carton is taken again", held() == carton)
        glass_box = actor("carry:" + GLASS)
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        yield from poured()
        check("the last 30 ml pour in", glass_ml() == left + 30 and drinks("MilkMl") == 0, glass=glass_ml(), milk=drinks("MilkMl"))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("the empty carton is refused", drinks("LastRefusal") == spec["texts"]["empty"] and glass_ml() == left + 30)
        yield from use(home, (home.x, home.y - 110))
        check("the empty carton goes back on its shelf", held() is None)
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("the glass is taken again", held() == glass)
        for _ in range(round((left + 30) / spec["sipMl"])):
            yield from click()
        check("sips drink the glass empty", glass_ml() == 0 and shown() == [], glass=glass_ml())
        yield from click()
        check("an empty glass refuses a sip and stays in the hand", drinks("LastRefusal") == spec["texts"]["drained"] and held() == glass)
        check("#2915: the refusal is shown on the hint line", drinks("HintWords") == spec["texts"]["drained"], hint=drinks("HintWords"))
        u.log("LUNDEN_DRINKS_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
