"""Grill sausages with ordinary E presses on the patio's and the courtyard's kettle grills, put one in a bun and eat it,
restart PIE (#2873, build_sausages.py BP_LundenSausages; src/sausages.js, src/cooking.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_sausages on the composed map.
The test owns a temporary save profile and puts the previous local save files back even on failure. It sets the sausage pack
and the bun bag down beside the patio kettle by moving them (carrying them there with the hand is test_storage's ground);
every other step is an E press with the view on its target.

1. The bun bag put down outside the pantry: E takes a bun into the hand; E on the ground puts it down.
2. The sausage pack outside the fridge: E takes a sausage; E on the cold patio kettle lays it on the grate (src/sausages.js:
   the grate takes a sausage whether or not the kettle burns), where it does not cook.
3. The kettle lit, it grills (cookRate('sausage', 'grill')), sizzles (#2873) and browns; out, it stops. E with an empty hand
   takes it off.
4. The grilled sausage, E on the bun: into the bun's split, out of the hand; E takes the hot dog, four bites eat it up.
5. A second sausage: raw, a bite is refused ("Grilla korven först"); E lays it on the courtyard grill; the chicken's kettle
   refuses sausages ("Kycklingen tar upp grillen") and the courtyard grill knows its sausage (Food).
5b. #3156: the pack set down on the kitchen counter, a third sausage: E on the hob with the pan in its drawer is refused
   ("Ställ stekpannan på hällen först"); the pan stood on the lit hob (by script), E lays it in the pan, where it fries and
   sizzles and the pan is busy; E with an empty hand takes it out, E lays it back.
6. A restart keeps the sausage on the courtyard grate and the one in the pan, the eaten ones eaten and the pack's count.
7. #2341 (src/life.js close): the right mouse button with an empty hand on the opened bag closes it with a click, E opens it
   again (nothing taken), the right button on the pack in the kitchen closes it too; a restart keeps both closed.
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
SPEC = measurements["interaction"]["sausages"]
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
if not world:
    raise RuntimeError("Compose L_Lunden with the sausages before testing them")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(420)
STAND = {"courtyard": (0, 140), "patio": (0, -130)}  # (test_grill.py: in front of each kettle, cm from its root)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved" / "Sausages2873"
    out.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    deadline = time.monotonic() + 390
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Sausage test timed out")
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

    def sv(name):
        return state["s"].get_editor_property(name)

    def setv(name, index, value):
        values = list(sv(name))
        values[index] = value
        state["s"].set_editor_property(name, values)

    def gp(which, name):
        return state[which].get_editor_property(name)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                grills = {g: u.GameplayStatics.get_all_actors_with_tag(game, "grill:" + g) for g in STAND}
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sausages")
                if hands and found and all(grills.values()) and hands[0].get_editor_property("HomeReady") \
                        and found[0].get_editor_property("Pack") and len(found[0].get_editor_property("Grills")) == 2 \
                        and all(a[0].get_editor_property("Lid") for a in grills.values()):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), s=found[0], **{g: a[0] for g, a in grills.items()})
        if capture_enabled:  # an autumn evening, as test_grill.py
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 9, "Day": 20, "Hour": 18,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        yield from seconds(0.3)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def base(which):
        return gp(which, "Root").get_actor_location()

    def stand(which, target, back=1.0):
        pawn, pc = state["pawn"], state["pc"]
        b = base(which)
        dx, dy = STAND[which]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(b.x + dx * back, b.y + dy * back, b.z + height + 2), False, True)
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

    def use(which, target, back=1.0):
        yield from stand(which, target, back)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def sky(which):
        """E with the view up in the air (no place: the held thing's own action, a bite)."""
        yield from stand(which, base(which) + u.Vector(0, 0, 900))
        yield from press()

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(file, which, target):
        if not capture_enabled:
            return
        pawn, pc = state["pawn"], state["pc"]
        b = base(which)
        dx, dy = STAND[which]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(b.x + dx * 0.9 + 40, b.y + dy * 0.9, b.z + height + 2), False, True)
        yield from seconds(0.3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.6)
        path = out / (file + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], path, state["pc"])
        while not path.is_file():
            yield from wait()
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)

    def colour(i):
        c = sv("SMids")[i].get_vector_parameter_value("BaseColorFactor")
        return [round(c.r, 4), round(c.g, 4), round(c.b, 4)]

    def refused(text):
        return sv("LastRefusal") == text

    try:
        yield from play()
        sausages, buns = list(sv("Sausages")), list(sv("Buns"))
        check("the sausages and buns wait hidden in their pack and bag", len(sausages) == len(SPEC["sausages"]) and len(buns) == len(SPEC["buns"])
              and all(p.get_editor_property("hidden") for p in sv("SParts")) and list(sv("SState")) == [0] * len(sausages))
        # #2341: a Level_l1007_sausages generated before the plates has empty SPlate / SFrom / SHeat: the tick refills them
        for name in ("SPlate", "SFrom", "SHeat"):
            state["s"].set_editor_property(name, [])
        yield from seconds(0.2)
        check("#2341: empty plate arrays (a level from before the plates) are refilled, none on a plate",
              list(sv("SPlate")) == [-1] * len(sausages) and list(sv("SFrom")) == [-1] * len(sausages)
              and len(sv("SHeat")) == len(sausages), plate=list(sv("SPlate")))
        # set the pack and the bag down on the patio beside the kettle (out of the fridge and the pantry)
        b = base("patio")
        pack, bag = sv("Pack"), sv("Bag")
        pack.set_actor_location(b + u.Vector(45, -60, 1), False, True)
        bag.set_actor_location(b + u.Vector(-45, -60, 1), False, True)
        yield from seconds(0.2)
        def shown(links):
            return sum(1 for a in sv(links) if a.static_mesh_component.is_visible())

        check("#2341: the pack and the bag are full", len(sv("PackLinks")) == len(sausages) and len(sv("BagLinks")) == len(buns)
              and shown("PackLinks") == len(sausages) and shown("BagLinks") == len(buns) and not sv("PackOpen"))
        # 1. a bun out of the bag, put down on the ground
        yield from use("patio", sv("BagBox").get_actor_location(), back=0.9)
        check("#2341: the first E opens the bag with a click", sv("BagOpen") and held() is None and list(sv("BunState"))[0] == 0
              and sv("Clicks") == 1, clicks=sv("Clicks"))
        yield from use("patio", sv("BagBox").get_actor_location(), back=0.9)
        check("E on the bun bag takes a bun into the hand", held() == buns[0] and list(sv("BunState"))[0] == 1, hit=result["lastAim"])
        check("#2341: and rustles (sfx.rustle)", sv("Rustles") == 1, rustles=sv("Rustles"))
        yield from use("patio", b + u.Vector(-15, -75, 0), back=0.9)
        check("E on the ground puts the bun down", held() is None and list(sv("BunState"))[0] == 1
              and not buns[0].get_attach_parent_actor(), hit=result["lastAim"], held=str(held()))
        check("#2341: a bun fewer in the bag", shown("BagLinks") == len(buns) - 1, shown=shown("BagLinks"))
        # 2. a sausage out of the pack onto the cold patio kettle
        yield from use("patio", sv("PackBox").get_actor_location(), back=0.9)
        check("#2341: the first E opens the pack", sv("PackOpen") and held() is None and list(sv("SState"))[0] == 0)
        yield from use("patio", sv("PackBox").get_actor_location(), back=0.9)
        check("E on the sausage pack takes a sausage", held() == sausages[0] and list(sv("SState"))[0] == 1
              and not sv("SParts")[0].get_editor_property("hidden"), hit=result["lastAim"])
        check("#2341: the pack opened with a click and gave it with a rustle", sv("Clicks") == 2 and sv("Rustles") == 2,
              clicks=sv("Clicks"), rustles=sv("Rustles"))
        raw = colour(0)
        yield from use("patio", gp("patio", "Pick").get_actor_location())
        spot = u.MathLibrary.transform_location(state["patio"].get_actor_transform(), u.Vector(*SPEC["grills"]["patio"][0]))
        check("E on the cold patio kettle lays it on its grate", held() is None and list(sv("SState"))[0] == 2 and list(sv("SGrill"))[0] == 2
              and sausages[0].get_attach_parent_actor() == state["patio"] and (sausages[0].get_actor_location() - spot).length() < 1.0,
              hit=result["lastAim"], state=list(sv("SState")), off=(sausages[0].get_actor_location() - spot).length())
        check("the kettle knows its sausage and keeps its lid open", gp("patio", "Food") == 1, food=gp("patio", "Food"))
        yield from seconds(1.0)
        check("on a cold grate it does not cook", list(sv("SCook"))[0] == 0, cook=list(sv("SCook"))[0])
        # 3. lit, it grills and browns; out, it stops; E takes it off
        hissed = sv("GrillSizzles")
        state["patio"].call_method("SetOn", (True,))
        yield from seconds(2.0)
        cook = list(sv("SCook"))[0]
        check("the kettle lit, it grills", 1.5 < cook < 3 * SPEC["rate"], cook=cook)
        check("and sizzles at the grate about every 0.9 s (#2873)", 2 <= sv("GrillSizzles") - hissed <= 3,
              sizzles=sv("GrillSizzles") - hissed)
        setv("SCook", 0, SPEC["seconds"] - 0.3)
        yield from seconds(0.8)
        grilled = colour(0)
        check("and browns", list(sv("SCook"))[0] >= SPEC["seconds"] and sum(grilled) < sum(raw), raw=raw, grilled=grilled)
        yield from picture("sausage-on-patio-kettle", "patio", spot)
        state["patio"].call_method("SetOn", (False,))
        paused = list(sv("SCook"))[0]
        yield from seconds(1.0)
        hissed = sv("GrillSizzles")
        check("the kettle out, it stops", abs(list(sv("SCook"))[0] - paused) < 0.01, cook=list(sv("SCook"))[0])
        yield from seconds(1.0)
        check("and its sizzle stops (#2873)", sv("GrillSizzles") == hissed, sizzles=sv("GrillSizzles") - hissed)
        yield from use("patio", sausages[0].get_actor_location() + u.Vector(0, 0, 1))
        check("E with an empty hand takes it off the grate", held() == sausages[0] and list(sv("SState"))[0] == 1 and gp("patio", "Food") == 0,
              hit=result["lastAim"])
        # 4. into the bun, the hot dog eaten
        yield from use("patio", sv("BunBoxes")[0].get_actor_location(), back=0.9)
        check("E on the bun puts the grilled sausage in it", held() is None and list(sv("SState"))[0] == 3 and list(sv("BunSausage"))[0] == 0
              and not sv("BunLinks")[0].get_editor_property("hidden"), hit=result["lastAim"], held=str(held()), refusal=sv("LastRefusal"))
        yield from picture("hotdog-on-patio", "patio", buns[0].get_actor_location())
        yield from use("patio", sv("BunBoxes")[0].get_actor_location(), back=0.9)
        check("E takes the hot dog", held() == buns[0], hit=result["lastAim"])
        chews = sv("Chews")
        for bite in range(SPEC["bites"]["bun"]):
            yield from sky("patio")
        check("#2341: each bite of the hot dog chews (sfx.chew)", sv("Chews") - chews == SPEC["bites"]["bun"], chews=sv("Chews") - chews)
        bitten = state["hand"].get_editor_property("BiteCount")  # (#2341: the last bite has nothing left to move)
        check("the hot dog goes to the mouth for each bite", bitten >= SPEC["bites"]["bun"] - 1, bitten=bitten)
        check("four bites eat it up", held() is None and list(sv("BunState"))[0] == 2 and list(sv("SState"))[0] == 4 and sv("Hotdogs") == 1,
              bites=list(sv("BunBites")), state=list(sv("BunState")), held=str(held()))
        pc = u.GameplayStatics.get_player_controller(state["game"], 0)
        stats = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C")
        counters = {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}
        check("#2341: the eaten hot dog counts 'hotdogs' (Korv med bröd)", counters.get("hotdogs") == 1, counters=counters.get("hotdogs"))
        # 5. a raw sausage: no bite; onto the courtyard grill; the chicken's kettle refuses it
        yield from use("patio", sv("PackBox").get_actor_location(), back=0.9)
        check("a second sausage out of the pack", held() == sausages[1], hit=result["lastAim"])
        check("#2341: the pack shows the four left", shown("PackLinks") == len(sausages) - 2, shown=shown("PackLinks"))
        yield from picture("pack-and-bag", "patio", sv("PackBox").get_actor_location())
        state["s"].set_editor_property("LastRefusal", "")
        yield from sky("patio")
        check("a raw sausage is not eaten: 'Grilla korven först'", held() == sausages[1] and refused(SPEC["texts"]["cook"])
              and list(sv("SBites"))[1] == 0, refusal=sv("LastRefusal"))
        # the whole chicken on the courtyard grate (BP_LundenOven's ChickenGrill; it tells the kettle HasChicken), then home again
        oven = u.GameplayStatics.get_all_actors_with_tag(state["game"], "lunden:oven")[0]
        bird = oven.get_editor_property("Chicken")
        home = (bird.get_attach_parent_actor(), bird.get_actor_location(), bird.get_actor_rotation())
        oven.set_editor_property("ChickenGrill", 1)
        yield from seconds(0.3)
        state["s"].set_editor_property("LastRefusal", "")
        yield from use("courtyard", gp("courtyard", "Pick").get_actor_location())
        chicken = refused(SPEC["texts"]["chicken"]) and held() == sausages[1] and gp("courtyard", "HasChicken")
        result["chickenRefusal"] = {"refusal": sv("LastRefusal"), "held": str(held()), "hit": result["lastAim"]}
        oven.set_editor_property("ChickenGrill", 0)
        bird.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        if home[0]:
            bird.attach_to_actor(home[0], "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        bird.set_actor_location_and_rotation(home[1], home[2], False, True)
        yield from seconds(0.3)
        check("the chicken is off the courtyard grate again", not gp("courtyard", "HasChicken"))
        if held() == sausages[1]:
            yield from use("courtyard", gp("courtyard", "Pick").get_actor_location())
        check("the courtyard grill takes it", held() is None and list(sv("SState"))[1] == 2 and list(sv("SGrill"))[1] == 1
              and gp("courtyard", "Food") == 1, hit=result["lastAim"], state=list(sv("SState")))
        check("a kettle with the chicken on it refused it first: 'Kycklingen tar upp grillen'", chicken, **result["chickenRefusal"])
        # 5b. #3156: a sausage in the frying pan on the hob (src/eggs.js fryingPan store, update)
        hob = u.GameplayStatics.get_all_actors_with_tag(state["game"], "lunden:hob")[0]

        def hv(name):
            return hob.get_editor_property(name)

        def kitchen(target, back=85, key="E"):
            pawn, pc = state["pawn"], state["pc"]
            height = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(target.x - back, target.y, 1.4 + height + 2), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(0.35)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from seconds(0.25)
            yield from press(key)
            hit = state["hand"].get_editor_property("HitActor")
            result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

        pack.set_actor_location(u.Vector(525, 200, 94), False, True)
        yield from seconds(0.2)
        yield from kitchen(sv("PackBox").get_actor_location())
        check("a third sausage out of the pack in the kitchen (#3156)", held() == sausages[2] and list(sv("SState"))[2] == 1,
              hit=result["lastAim"], held=str(held()))
        state["s"].set_editor_property("LastRefusal", "")
        yield from kitchen(hv("HobBox").get_actor_location())
        check("the pan still in its drawer: 'Ställ stekpannan på hällen först' (#3156)", held() == sausages[2]
              and refused("Ställ stekpannan på hällen först"), refusal=sv("LastRefusal"), hit=result["lastAim"])
        pan = hv("Pan")
        pan.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        pan.set_actor_location_and_rotation(hv("PanOnHobLocation"), hv("PanOnHobRotation"), False, True)
        hob.set_editor_property("HobOn", True)
        yield from seconds(0.5)
        check("the pan stands on the lit hob (set by script)", hob.call_method("PanOnHob") and hv("HobOn"))
        sizzles = sv("PanSizzles")
        yield from kitchen(hv("PanBox").get_actor_location())
        anchor = hob.call_method("AnchorWorld")
        check("E on the pan lays the sausage in it (#3156)", held() is None and list(sv("SState"))[2] == 5
              and (sausages[2].get_actor_location() - anchor).length() < 1.5, hit=result["lastAim"], state=list(sv("SState")),
              off=(sausages[2].get_actor_location() - anchor).length(), refusal=sv("LastRefusal"), held=str(held()))
        start = list(sv("SCook"))[2]
        yield from seconds(1.5)
        cook = list(sv("SCook"))[2] - start
        check("it fries on the lit hob and sizzles, the pan busy (#3156)", 1.0 < cook < 2.5 * SPEC["rate"] and sv("PanSizzles") > sizzles
              and hv("PanBusy"), cook=cook, sizzles=sv("PanSizzles"), busy=hv("PanBusy"))
        yield from kitchen(hv("PanBox").get_actor_location())
        yield from seconds(0.3)
        check("E with an empty hand takes it out of the pan (#3156)", held() == sausages[2] and list(sv("SState"))[2] == 1
              and not hv("PanBusy"), hit=result["lastAim"], state=list(sv("SState")), busy=hv("PanBusy"))
        yield from kitchen(hv("PanBox").get_actor_location())
        check("and E lays it back (#3156)", held() is None and list(sv("SState"))[2] == 5, hit=result["lastAim"])
        hob.set_editor_property("HobOn", False)
        yield from seconds(0.3)
        # 6. a restart keeps it all
        yield from stop()
        save = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        values = save.get_editor_property("KitchenValues")
        check("the sausages were written to the profile", values.get("l1007.sausages.s1.state") == 2 and values.get("l1007.sausages.s1.grill") == 1
              and values.get("l1007.sausages.s0.state") == 4 and values.get("l1007.sausages.hotdogs") == 1
              and values.get("l1007.sausages.s2.state") == 5,
              s0=values.get("l1007.sausages.s0.state"), s1=values.get("l1007.sausages.s1.state"))
        yield from play()
        yield from seconds(1.0)
        sausages = list(sv("Sausages"))
        check("#2341: the pack and the bag stay opened, with what is left in them", sv("PackOpen") and sv("BagOpen")
              and shown("PackLinks") == len(sausages) - 3 and shown("BagLinks") == len(buns) - 1,
              pack=shown("PackLinks"), bag=shown("BagLinks"))
        spot = u.MathLibrary.transform_location(state["courtyard"].get_actor_transform(), u.Vector(*SPEC["grills"]["courtyard"][0]))
        check("after a restart the sausage lies on the courtyard grate again", list(sv("SState"))[:3] == [4, 2, 5]
              and (sausages[1].get_actor_location() - spot).length() < 1.0 and not sv("SParts")[1].get_editor_property("hidden")
              and sv("SParts")[0].get_editor_property("hidden") and list(sv("BunState"))[0] == 2,
              state=list(sv("SState")), off=(sausages[1].get_actor_location() - spot).length())
        yield from picture("sausage-on-courtyard-grill", "courtyard", spot)
        # 7. #2341: closing the bag and the pack again (src/life.js close: the right button, Unreal's E has no menu)
        b = base("patio")  # (moved by script before the restart: set down again, as at the start)
        sv("Pack").set_actor_location(u.Vector(525, 200, 94), False, True)
        sv("Bag").set_actor_location(b + u.Vector(-45, -60, 1), False, True)
        yield from seconds(0.2)
        clicks = sv("Clicks")
        yield from stand("patio", sv("BagBox").get_actor_location(), back=0.9)
        yield from press("RightMouseButton")
        check("#2341: the right button on the opened bag closes it with a click", not sv("BagOpen") and held() is None
              and sv("Clicks") == clicks + 1, clicks=sv("Clicks"), hit=str(state["hand"].get_editor_property("HitActor")))
        yield from picture("bag-closed", "patio", sv("BagBox").get_actor_location())
        bags = list(sv("BunState"))
        yield from use("patio", sv("BagBox").get_actor_location(), back=0.9)
        check("#2341: E on the closed bag opens it again, nothing taken", sv("BagOpen") and held() is None
              and list(sv("BunState")) == bags, hit=result["lastAim"])
        yield from stand("patio", sv("BagBox").get_actor_location(), back=0.9)
        yield from press("RightMouseButton")
        check("#2341: and the right button closes it once more", not sv("BagOpen"), clicks=sv("Clicks"))
        yield from kitchen(sv("PackBox").get_actor_location(), key="RightMouseButton")
        check("#2341: the right button on the opened pack in the kitchen closes it", not sv("PackOpen") and held() is None,
              hit=result["lastAim"])
        yield from stop()
        values = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues")
        check("#2341: the profile keeps both closed", values.get("l1007.sausages.PackOpen") == 0 and values.get("l1007.sausages.BagOpen") == 0,
              pack=values.get("l1007.sausages.PackOpen"), bag=values.get("l1007.sausages.BagOpen"))
        u.log("LUNDEN_SAUSAGES_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            original.restore()
            result["ok"] = all(c["ok"] for c in result["checks"])
            (out / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
