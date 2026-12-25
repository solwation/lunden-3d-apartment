"""Use ordinary E presses to light and put out the courtyard's and L1007's patio kettle grills, restart PIE (#2873).

Copy to Content/Python and run run-tests.ps1 [-WithRhi] with filter Editor.Python.Lunden.test_grill on the composed map.
Run it with run-tests.ps1 -FixedFps 20 (#2341: in real time a key press was lost on a loaded machine).
The test owns a temporary save profile and puts the previous local save files back even on failure.

1. Both grills found their kettle (the root by its tag, the lid's hinge group) and start out and dark.
2. The courtyard grill: E lights it (flames, glowing coals, the fire's light, the lid swung open), E puts it out (it fades).
   Lit, its smoke and sparks show (grill_effects.py: k and the top's height in their primitive data), the whoomp plays, the
   roar runs and it crackles; put out, the lid clacks, the roar stops and the smoke and sparks go with the fire (#2873).
3. The patio kettle: E lights it; with a second left of its burn time it goes out by itself (GRILL.burnSeconds).
4. The whole chicken (BP_LundenOven, src/chicken.js intoGrill): taken from the fridge, refused on the patio kettle while it
   is out ("Tänd grillen först."), on its grate once it burns; it cooks golden while the kettle burns and stops when it goes
   out; E takes it off again. Golden on the burning grate it smokes and sizzles; out, the sizzle stops and the smoke
   lingers on with its clock running down (src/chicken.js update, grill_food_effects.py).
   #2888: with the chicken task chosen, the lit grill, the raw bird laid on it and taken off golden finish it (a pling).
   #3157: on a new day with the task chosen again, the golden bird laid on the burning kettle and then a raw bird placed
   and burnt there each start the task over ("Kycklingen blev inte gyllene. …"): a new raw bird lies at home in the fridge.
3b. #2873: a caught fish (the station's Keep) onto the cold courtyard grill: it lies across its grate ("Tänd grillen så
   grillas fisken"), the lid stays open, it does not cook; lit, it cooks at cookRate('caughtFish', 'grill') and sizzles
   (CaughtFish.cookTick), and the sizzle stops with the fire. With it there the
   chicken is refused ("Ta av fisken först – kycklingen behöver hela grillen"); E with an empty hand takes it off.
   With the chicken on the courtyard grate the fish is refused ("Kycklingen tar hela grillen"); it goes on the patio kettle,
   and a restart keeps it on that grate.
5. The courtyard grill lit with the chicken on its grate; a restart keeps it burning with the time that was left
   (src/keep.js grill) and the chicken on the courtyard grate.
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
OVEN = measurements["interaction"]["oven"]
FRIDGE = measurements["interaction"]["drinks"]["fridgeDoor"]
FISH = json.loads((project.parents[1] / "tools/unreal-engine/fishing-contract.json").read_text(encoding="utf-8"))["fish"][0]["id"]
FISH_WORDS = {"off": "Tänd grillen så grillas fisken", "chicken": "Kycklingen tar hela grillen",
              "fishFirst": "Ta av fisken först – kycklingen behöver hela grillen"}
SLOT_KEYS = ("F1", "F2", "F3", "F4", "F6")
FLOOR = 1.4  # cm: L1007's ground floor (test_oven.py)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the grills before testing them")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
# where to stand: in front of each kettle (cm from its root, Unreal axes), clear of the courtyard's side table (west) and
# the patio's hedge (south)
STAND = {"courtyard": (0, 140), "patio": (0, -130)}


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Grill2873"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 390
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Grill test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        # (#2341: and at least 10 frames: after a hitch one frame alone can span the whole wait)
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 10:
            frames += 1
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
        ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
        state["oven"] = ovens[0] if ovens else None
        while True:  # #2873: the fishing station (the caught fish) has restored its catches
            stations = u.GameplayStatics.get_all_actors_with_tag(game, "river-fishing:station")
            if stations and stations[0].get_editor_property("KeepLoaded"):
                break
            yield from wait()
        state["station"] = stations[0]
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

    def ov(name):
        return state["oven"].get_editor_property(name)

    def stat(key):  # #2876: the local player's saved counter (BPC_LundenStats)
        stats = next(c for c in state["pc"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenStats_C")
        return int(stats.call_method("LoadStats").get_editor_property("Counters").get(key) or 0)

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def chicken_box():
        found = u.GameplayStatics.get_all_actors_with_tag(state["game"], "carry:" + OVEN["chicken"]["id"])
        return found[0] if found else None

    def stand_at(where, target):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], where[2] + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.25)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def grate(which):
        return u.MathLibrary.transform_location(state[which].get_actor_transform(), gp(which, "Grate"))

    def skin():
        c = ov("Skins")[0].get_vector_parameter_value("BaseColorFactor")
        return [round(c.r, 4), round(c.g, 4), round(c.b, 4)]

    def lay_chicken(which):
        """E with the chicken in the hand on the kettle's E box: onto its grate."""
        state["oven"].set_editor_property("LastRefusal", "")
        for _ in range(2):
            if held() is not None:
                yield from use(which)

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

    def closeup(file, which, height=95):
        """A closer look down at the kettle's grate (#2873: the fish on it)."""
        if not capture_enabled:
            return
        base = root(which).get_actor_location()
        dx, dy = STAND[which]
        pawn, pc = state["pawn"], state["pc"]
        h = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(base.x + dx * 0.75 + 25, base.y + dy * 0.75, base.z + h + 2), False, True)
        yield from seconds(0.3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), grate(which)))
        yield from seconds(0.5)
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def daylight(hour):
        skies = u.GameplayStatics.get_all_actors_with_tag(state["game"], "lunden:sky")
        if capture_enabled and skies:
            skies[0].set_editor_properties({"Hour": hour})
            skies[0].call_method("UpdateSky")

    try:
        yield from play()
        # #2888: the chicken task is today's (known and chosen by script; the web picks at random), so the grill flow below
        # walks its goals with E
        tasks = next(c for c in state["pc"].get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenTasks_C")
        tasks.call_method("Discover", ("grillChicken",))
        check("the chicken task is chosen for today (#2888)", tasks.call_method("Choose", (["grillChicken", "makeBed", "washDish"],)))

        def task_record():
            saved = tasks.call_method("LoadTasks")
            return {"goals": [str(x) for x in saved.get_editor_property("Goals")], "done": [str(x) for x in saved.get_editor_property("Done")]}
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
        smoke, sparks = gp("courtyard", "Smoke"), gp("courtyard", "Sparks")

        # (the primitive data written at run time is not readable from Python: the shader's k is the Blueprint's K)
        check("its smoke and sparks rise (#2873)", smoke.is_visible() and sparks.is_visible() and gp("courtyard", "K") > 0.95
              and smoke.get_editor_property("static_mesh").get_name() == "SM_LundenGrillSmoke"
              and sparks.get_editor_property("static_mesh").get_name() == "SM_LundenGrillSparks"
              and smoke.get_attach_parent() is not None and smoke.get_owner().get_attach_parent_actor() == state["courtyard"],
              smoke=str(smoke.get_editor_property("static_mesh")), sparks=str(sparks.get_editor_property("static_mesh")))
        roar = gp("courtyard", "Roar")
        check("it whoomps, roars and crackles (#2873)", gp("courtyard", "Ignites") >= 1 and gp("courtyard", "Crackles") >= 3
              and (roar is not None or "-nosound" in u.SystemLibrary.get_command_line().lower())
              and (roar is None or (roar.is_playing() and roar.get_editor_property("sound").get_name() == "SW_LundenGrillFire")),
              ignites=gp("courtyard", "Ignites"), crackles=gp("courtyard", "Crackles"), roar=str(roar))
        yield from picture("courtyard-grill-lit", "courtyard")
        daylight(13)  # #2873: the smoke against a day sky
        yield from seconds(0.5)
        yield from picture("courtyard-grill-smoke-day", "courtyard")
        daylight(20)
        clacks = gp("courtyard", "Clacks")
        yield from toggle("courtyard", False)
        crackled = gp("courtyard", "Crackles")
        check("put out, the lid clacks and the roar fades away (#2873)", gp("courtyard", "Clacks") == clacks + 1
              and gp("courtyard", "Roar") is None, clacks=gp("courtyard", "Clacks"), roar=str(gp("courtyard", "Roar")))
        # E has its own settling time. Measure the decay from here, including any overshoot on a slow frame.
        start_k = gp("courtyard", "K")
        start_time = u.GameplayStatics.get_time_seconds(state["game"])
        yield from seconds(0.5)
        elapsed = u.GameplayStatics.get_time_seconds(state["game"]) - start_time
        fading = gp("courtyard", "K")
        expected = max(0.0, start_k - elapsed * spec["ease"]["down"])
        check("put out, its fire fades at the web rate",
              0 <= fading < start_k <= 1 and abs(fading - expected) < 0.001 and gp("courtyard", "Burn") == 0,
              startK=start_k, elapsed=elapsed, k=fading, expected=expected, burn=gp("courtyard", "Burn"))
        yield from seconds(2.0)
        check("and is gone, the lid shut", gp("courtyard", "K") == 0 and hid(gp("courtyard", "Light")) and gp("courtyard", "LidK") == 0
              and all(hid(f) for f in gp("courtyard", "Flames")), k=gp("courtyard", "K"), lid=gp("courtyard", "LidK"))
        check("with the smoke and sparks, and no more crackles (#2873)", not smoke.is_visible() and not sparks.is_visible()
              and gp("courtyard", "Crackles") == crackled, crackles=gp("courtyard", "Crackles"), was=crackled)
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
        # 3b. #2873: a caught fish onto the courtyard grill (BP_LundenRiverFishing owns it)
        def sf(name):
            return state["station"].get_editor_property(name)

        def kept_grill():
            return list(sf("KeptGrill"))[fi] if fi < len(sf("KeptGrill")) else None

        def cook():
            return list(sf("KeptCook"))[fi]
        state["station"].call_method("Keep", (FISH,))
        yield from seconds(0.8)
        fish = held()
        fi = list(sf("Kept")).index(fish) if fish in list(sf("Kept")) else -1
        check("a caught fish is in the hand (#2873)", fi >= 0, held=str(fish))
        yield from use("courtyard")
        yield from seconds(0.3)
        check("E on the cold courtyard grill lays the fish across its grate: 'Tänd grillen så grillas fisken' (#2873)",
              held() is None and kept_grill() == 1 and fish.get_attach_parent_actor() == state["courtyard"]
              and (fish.get_actor_location() - grate("courtyard")).length() < 8 and sf("Notice") == FISH_WORDS["off"]
              and gp("courtyard", "HasFish"), grill=kept_grill(), off=(fish.get_actor_location() - grate("courtyard")).length(),
              notice=sf("Notice"), parent=str(fish.get_attach_parent_actor()), hit=result.get("lastAim"))
        before = cook()
        yield from seconds(1.0)
        check("on the cold grill it does not cook, its lid stays open (#2873)", cook() == before and gp("courtyard", "LidK") > 0.99,
              cook=cook(), lid=gp("courtyard", "LidK"))
        yield from closeup("fish-raw-on-courtyard-grate", "courtyard")
        state["courtyard"].call_method("SetOn", (True,))
        start = cook()
        hissed = sf("KeepSizzles")
        t0 = u.GameplayStatics.get_time_seconds(state["game"])
        yield from seconds(2.0)
        rate = (cook() - start) / (u.GameplayStatics.get_time_seconds(state["game"]) - t0)
        check("lit, it cooks at the grill's rate (#2873)", abs(rate - sf("GrillRate")) < 0.15 and sf("GrillRate") > 0,
              rate=rate, want=sf("GrillRate"))
        check("and sizzles once it has cooked a second (CaughtFish.cookTick, #2873)", 1 <= sf("KeepSizzles") - hissed <= 2,
              sizzles=sf("KeepSizzles") - hissed)
        yield from picture("fish-on-courtyard-grill", "courtyard")
        for _ in range(60):  # grilled on until cooked (FISHING.cook.done)
            if cook() >= sf("CookDone") + 0.3:
                break
            yield from seconds(0.5)
        check("and grills until cooked (#2873)", cook() >= sf("CookDone"), cook=cook(), done=sf("CookDone"))
        state["courtyard"].call_method("SetOn", (False,))
        yield from seconds(0.2)
        hissed = sf("KeepSizzles")
        yield from seconds(2.3)
        check("the grill out, the fish's sizzle stops (#2873)", sf("KeepSizzles") == hissed, sizzles=sf("KeepSizzles") - hissed)
        yield from closeup("fish-grilled-on-courtyard-grate", "courtyard")
        # 4. the whole chicken from the fridge onto the patio kettle (BP_LundenOven owns its cooking)
        check("the oven found both grills", state["oven"] is not None and len(ov("Grills")) == 2, grills=len(ov("Grills")) if state["oven"] else 0)
        bird = chicken_box().get_attach_parent_actor()
        home = bird.get_actor_location()
        front = (home.x, home.y - 110, FLOOR)
        fridge = u.GameplayStatics.get_all_actors_with_tag(state["game"], "interact:" + FRIDGE)[0]
        for _ in range(2):  # (a second try when a press was lost in a hitch: the press is one frame long)
            if not fridge.get_editor_property("TargetOpen"):
                yield from stand_at(front, u.GameplayStatics.get_all_actors_with_tag(state["game"], "storage-use:" + FRIDGE)[0].get_actor_location())
                yield from seconds(0.9)
            if held() != bird:
                yield from stand_at(front, chicken_box().get_actor_location())
        check("the chicken is taken from the fridge", held() == bird, hit=result["lastAim"], open=fridge.get_editor_property("TargetOpen"))
        state["oven"].set_editor_property("LastRefusal", "")
        yield from use("courtyard")
        check("with the fish on the courtyard grate the chicken waits: 'Ta av fisken först – …' (#2873)",
              held() == bird and ov("LastRefusal") == FISH_WORDS["fishFirst"], refusal=ov("LastRefusal"), hit=result.get("lastAim"))
        # the chicken into another place, the fish taken off with an empty hand, put away, the chicken back in the hand
        hand = state["hand"]
        bird_slot = hand.get_editor_property("ActiveSlot")

        def free_slot(*but):
            return next(i for i, v in enumerate(hand.get_editor_property("SlotItems")) if v < 0 and i not in but)
        fish_slot = free_slot(bird_slot)
        yield from press(SLOT_KEYS[fish_slot])
        check("the chicken is put away (#2873)", held() is None)
        yield from use("courtyard", fish.get_actor_location() + u.Vector(0, 0, 3))
        yield from seconds(0.3)
        check("E with an empty hand takes the fish off the grate (#2873)", held() == fish and kept_grill() == 0
              and not gp("courtyard", "HasFish"), grill=kept_grill(), hit=result.get("lastAim"))
        yield from press(SLOT_KEYS[free_slot(bird_slot, fish_slot)])
        box = list(sf("KeptBoxes"))[fi]
        check("the fish put away leaves no grab box behind where it was (#2341)", not box.get_actor_enable_collision(),
              box=box.get_actor_label())
        yield from press(SLOT_KEYS[bird_slot])
        check("and the chicken is back in the hand", held() == bird, held=str(held()))
        raw = skin()
        state["oven"].set_editor_property("LastRefusal", "")
        yield from use("patio")
        check("on the cold patio kettle it is refused: 'Tänd grillen först.'", held() == bird and ov("LastRefusal") == OVEN["texts"]["grillOff"],
              refusal=ov("LastRefusal"), hit=result.get("lastAim"))
        said = [list(c.get_editor_property("Said")) for c in state["pc"].get_components_by_class(u.ActorComponent)
                if c.get_class().get_name() == "BPC_LundenTasks_C"]
        check("and the refusal shows on the badge line (#2874)", bool(said) and OVEN["texts"]["grillOff"] in said[0], said=said[0][-3:] if said else None)
        state["patio"].call_method("SetOn", (True,))
        yield from lay_chicken("patio")
        check("E on the burning patio kettle lays the chicken on its grate", held() is None and ov("ChickenGrill") == 2
              and bird.get_attach_parent_actor() == state["patio"] and (bird.get_actor_location() - grate("patio")).length() < 1.5,
              grill=ov("ChickenGrill"), off=(bird.get_actor_location() - grate("patio")).length(), hit=result.get("lastAim"),
              refusal=ov("LastRefusal"), held=str(held()), parent=str(bird.get_attach_parent_actor()))
        start = ov("ChickenCook")
        hissed = ov("ChickenSizzles")
        yield from seconds(2.0)
        check("it cooks while the kettle burns", 1.5 < ov("ChickenCook") - start < 3, cook=ov("ChickenCook"), start=start)
        smoke = ov("ChickenSmoke")
        check("raw, it neither smokes nor sizzles (#2873)", ov("SmokeT") == 0 and ov("ChickenSizzles") == hissed
              and smoke is not None and not smoke.is_visible(), smoke=ov("SmokeT"), sizzles=ov("ChickenSizzles") - hissed)
        grilled = stat("grilledChicken")
        state["oven"].set_editor_property("ChickenCook", OVEN["chicken"]["cookSeconds"] - 0.3)
        yield from seconds(1.6)
        check("the golden chicken counts once as grilledChicken (#2876)", stat("grilledChicken") == grilled + 1,
              was=grilled, now=stat("grilledChicken"))
        golden = skin()
        check("and turns golden", ov("ChickenCook") >= OVEN["chicken"]["cookSeconds"] and sum(golden) < sum(raw), raw=raw, golden=golden)
        lift = smoke.get_world_location() - bird.get_actor_location()
        check("golden on the burning grate it smokes, the smoke over the bird (#2873)",
              abs(ov("SmokeT") - ov("SmokeSeconds")) < 0.01 and ov("SmokeSeconds") > 4 and smoke.is_visible()
              and abs(lift.z - 12) < 0.5 and abs(lift.x) + abs(lift.y) < 0.5, smoke=ov("SmokeT"), visible=smoke.is_visible(), lift=str(lift))
        check("and sizzles about every 0.6-0.9 s (#2873)", 1 <= ov("ChickenSizzles") - hissed <= 3, sizzles=ov("ChickenSizzles") - hissed)
        daylight(13)  # #2873: the chicken's smoke against the day
        yield from closeup("chicken-smoke-on-patio-kettle-day", "patio")
        daylight(20)
        yield from picture("chicken-on-patio-kettle", "patio")
        state["patio"].call_method("SetOn", (False,))
        paused = ov("ChickenCook")
        yield from seconds(0.1)
        hissed, smoked = ov("ChickenSizzles"), ov("SmokeT")
        yield from seconds(1.0)
        check("the kettle out, it stops cooking", abs(ov("ChickenCook") - paused) < 0.01, cook=ov("ChickenCook"))
        check("and sizzling; its smoke lingers on, the clock running down (#2873)", ov("ChickenSizzles") == hissed
              and 0.7 < smoked - ov("SmokeT") < 1.5 and smoke.is_visible(), sizzles=ov("ChickenSizzles") - hissed,
              ran=smoked - ov("SmokeT"))
        yield from use("patio", bird.get_actor_location() + u.Vector(0, 0, 8))
        check("E with an empty hand takes it off the grate", held() == bird and ov("ChickenGrill") == 0, hit=result["lastAim"])
        r = task_record()
        check("lit grill, raw bird placed and taken golden: the chicken task is done with a pling (#2888)",
              {"grillChicken.fire", "grillChicken.place", "grillChicken.golden"} <= set(r["goals"]) and "grillChicken" in r["done"]
              and tasks.get_editor_property("Plings") == 1, record=r, plings=tasks.get_editor_property("Plings"))
        # 4b. #3157: a new day with the chicken task again; a bird that is not raw laid on the grill, and the placed bird burnt,
        # start it over with a new raw bird at home (src/tasks.js failChickenCycle, src/chicken.js renewForTask)
        retry = json.loads((project.parents[1] / "tools/unreal-engine/tasks-contract.json").read_text(encoding="utf-8"))["chicken"]["retry"]
        tasks.call_method("ShiftDay", (1,))
        check("a new day chooses the chicken task again (#3157)", tasks.call_method("Choose", (["grillChicken", "makeBed", "washDish"],)))
        check("the chicken's home in the fridge is known (#3157)", ov("ChickenHomeKnown") and (ov("ChickenHome") - home).length() < 0.5,
              home=str(ov("ChickenHome")))

        def started_over(what, renewals):
            r = task_record()
            check(f"{what}: the task starts over and a new raw bird lies at home (#3157)",
                  held() is None and ov("ChickenCook") == 0 and ov("ChickenGrill") == 0 and not ov("ChickenGrillPlaced")
                  and ov("ChickenRenewals") == renewals and ov("LastSay") == retry and (bird.get_actor_location() - home).length() < 1.5
                  and bird.get_attach_parent_actor() != state["patio"]
                  and not any(g.startswith("grillChicken.") for g in r["goals"]) and "grillChicken" not in r["done"],
                  record=r, cook=ov("ChickenCook"), grill=ov("ChickenGrill"), renewals=ov("ChickenRenewals"), say=ov("LastSay"),
                  off=(bird.get_actor_location() - home).length(), held=str(held()), hit=result.get("lastAim"))

        state["patio"].call_method("SetOn", (True,))
        yield from seconds(0.5)
        check("the golden bird is still in the hand", held() == bird and ov("ChickenCook") >= OVEN["chicken"]["cookSeconds"])
        yield from lay_chicken("patio")
        yield from seconds(0.3)
        started_over("the golden bird laid on the burning kettle", 1)
        check("and it is raw again", sum(skin()) > sum(golden) and abs(sum(skin()) - sum(raw)) < 0.01, skin=skin(), raw=raw)
        fridge_open = fridge.get_editor_property("TargetOpen")
        if not fridge_open:
            yield from stand_at(front, u.GameplayStatics.get_all_actors_with_tag(state["game"], "storage-use:" + FRIDGE)[0].get_actor_location())
            yield from seconds(0.9)
        yield from stand_at(front, chicken_box().get_actor_location())
        check("the new raw bird is taken from the fridge (#3157)", held() == bird, hit=result["lastAim"])
        yield from lay_chicken("patio")
        check("laid raw on the burning kettle it is the task's placed bird (#3157)", held() is None and ov("ChickenGrill") == 2
              and ov("ChickenGrillPlaced") and "grillChicken.place" in task_record()["goals"], record=task_record())
        state["oven"].set_editor_property("LastSay", "")
        state["oven"].set_editor_property("ChickenCook", OVEN["chicken"]["burnSeconds"] - 0.3)
        yield from seconds(0.8)
        started_over("the placed bird burnt on the grate", 2)
        yield from stand_at(front, chicken_box().get_actor_location())
        check("and the new raw bird can be taken again (#3157)", held() == bird, hit=result["lastAim"])
        # 5. the courtyard grill burns on after a restart, with the chicken on its grate
        state["courtyard"].call_method("SetOn", (True,))
        yield from lay_chicken("courtyard")
        check("the chicken lies on the burning courtyard grill", held() is None and ov("ChickenGrill") == 1
              and (bird.get_actor_location() - grate("courtyard")).length() < 1.5, grill=ov("ChickenGrill"), hit=result.get("lastAim"), held=str(held()))
        # #2873: the fish is refused there now; it goes on the (cold) patio kettle instead
        yield from press(SLOT_KEYS[fish_slot])
        check("the fish is taken out of its place (#2873)", held() == fish, held=str(held()))
        yield from use("courtyard")
        check("with the chicken on the courtyard grate the fish is refused: 'Kycklingen tar hela grillen' (#2873)",
              held() == fish and sf("Notice") == FISH_WORDS["chicken"], notice=sf("Notice"), hit=result.get("lastAim"))
        yield from use("patio")
        yield from seconds(0.3)
        check("it lies on the patio kettle's grate (#2873)", held() is None and kept_grill() == 2
              and (fish.get_actor_location() - grate("patio")).length() < 8, grill=kept_grill(), hit=result.get("lastAim"))
        yield from seconds(1.0)
        left = gp("courtyard", "Burn")
        check("the patio kettle is not saved (as on the web)", gp("patio", "Saved") is False)
        grilled = stat("grilledChicken")  # (before PIE ends: the controller goes with it)
        yield from stop()
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        saved = save.get_editor_property("KitchenValues").get("courtyard.grill.Burn")
        check("the courtyard grill's burn time was written to the profile", saved is not None and abs(saved - left) < 2, saved=saved, left=left)
        on_grill = save.get_editor_property("KitchenValues").get("l1007.oven.ChickenGrill")
        check("and the chicken's kettle", on_grill == 1, saved=on_grill)
        fish_grill = save.get_editor_property("KitchenValues").get(f"fishing.kept.{fi}.grill")
        check("and the fish's kettle (#2873)", fish_grill == 2, saved=fish_grill)
        fish_cook = save.get_editor_property("KitchenValues").get(f"fishing.kept.{fi}.cook")  # (the patio kettle burnt on: it grilled)
        yield from play()
        yield from seconds(0.5)
        check("after a restart grilledChicken is kept and the restored bird counts nothing (#2876)",
              grilled >= 1 and stat("grilledChicken") == grilled, was=grilled, now=stat("grilledChicken"))
        check("after a restart the courtyard grill burns on with the time that was left",
              gp("courtyard", "On") and abs(gp("courtyard", "Burn") - saved) < 2 and not gp("patio", "On"), burn=gp("courtyard", "Burn"), saved=saved)
        yield from seconds(1.0)
        bird = chicken_box().get_attach_parent_actor()
        check("and the chicken lies on its grate again", ov("ChickenGrill") == 1 and (bird.get_actor_location() - grate("courtyard")).length() < 1.5,
              grill=ov("ChickenGrill"), off=(bird.get_actor_location() - grate("courtyard")).length())
        fish = list(sf("Kept"))[fi]
        check("and the fish lies on the patio kettle again (#2873)", kept_grill() == 2 and fish.get_attach_parent_actor() == state["patio"]
              and (fish.get_actor_location() - grate("patio")).length() < 8 and abs(cook() - fish_cook) < 0.01 and gp("patio", "HasFish"),
              grill=kept_grill(), off=(fish.get_actor_location() - grate("patio")).length(), parent=str(fish.get_attach_parent_actor()),
              patio=str(state["patio"]), cook=cook(), was=fish_cook, has=gp("patio", "HasFish"))
        yield from picture("chicken-on-courtyard-grill", "courtyard")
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
