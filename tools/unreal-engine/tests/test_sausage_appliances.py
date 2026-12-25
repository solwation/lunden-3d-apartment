"""Sausages on the oven tray and in the air fryer with ordinary E presses, a restart while they cook, and the one-kind-of-
food refusals (#2341; src/cookstores.js, build_sausages.py UseSausages / TickSausages).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_sausage_appliances on the
composed map. The test owns a temporary save profile and puts the previous local save files back even on failure. It sets
the sausage pack down on the kitchen floor by moving it; every other step is an E press with the view on its target.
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
I = measurements["interaction"]
OVEN, FRYER, SPEC, HOB = I["oven"], I["airFryer"], I["sausages"], I["hob"]
FREEZER = next(s["front"] for s in I["carry"]["stores"] if s["id"] == "freezer")
FRIDGE = I["drinks"]["fridgeDoor"]
TRAY_FULL = "Det får inte plats mer i ugnsplåten"
FLOOR = 1.4
PACK_SPOT = u.Vector(440, 300, FLOOR)
weather = u.EditorAssetLibrary.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
    raise RuntimeError("Compose L_Lunden with the kitchen before testing it")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(480)


@u.AutomationScheduler.add_latent_command
def run():
    result = {"source": measurements["sourceCommit"], "engine": u.SystemLibrary.get_engine_version(), "checks": []}
    out = project / "Saved/SausageAppliances2341"
    out.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 450
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The sausage appliance PIE test timed out")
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

    def sv(name):
        return state["s"].get_editor_property(name)

    def hb(name):
        return state["hob"].get_editor_property(name)

    def setv(name, index, value):
        values = list(sv(name))
        values[index] = value
        state["s"].set_editor_property(name, values)

    def play():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                ovens = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:oven")
                hobs = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:hob")
                found = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sausages")
                if hands and ovens and hobs and found and hands[0].get_editor_property("HomeReady") \
                        and ovens[0].get_editor_property("FryerBasket") and found[0].get_editor_property("Pack"):
                    break
            yield from wait()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pawn.get_controller(), oven=ovens[0], hob=hobs[0], s=found[0])
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", state["pc"])
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1.0)
        yield from seconds(0.5)

    def stop():
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()

    def look(target, where):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(where[0], where[1], FLOOR + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(0.35)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.25)

    def press():
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.45)

    def use(target, where):
        state["s"].set_editor_property("LastRefusal", "")
        state["oven"].set_editor_property("LastRefusal", "")
        yield from look(target, where)
        yield from press()
        hit = state["hand"].get_editor_property("HitActor")
        result["lastAim"] = {"target": [target.x, target.y, target.z], "handHit": hit.get_actor_label() if hit else None}

    def held():
        hand = state["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def picture(name, target, where):
        if not capture_enabled:
            return
        yield from look(target, where)
        yield from seconds(0.6)
        path = out / (name + ".png")
        path.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], path, state["pc"])
        while not path.is_file():
            yield from wait()
        result.setdefault("pictures", {})[path.name] = viewport_capture.verify(path, size)

    def cook(i):
        return list(sv("SCook"))[i]

    def on_spot(i, parent, rel):
        spot = u.MathLibrary.transform_location(parent.get_actor_transform(), u.Vector(*rel))
        return (sv("Sausages")[i].get_actor_location() - spot).length()

    def door():
        return actor("interact:" + OVEN["door"])

    def set_door(open_):
        target = actor("storage-use:" + OVEN["door"]).get_actor_location()
        for _ in range(2):
            if door().get_editor_property("TargetOpen") != open_:
                yield from use(target, (400, target.y))
                yield from seconds(ov("DoorSeconds") + 0.3)
        check(f"the oven door is {'open' if open_ else 'shut'}", door().get_editor_property("TargetOpen") == open_)

    def take_from_pack():
        box = sv("PackBox").get_actor_location()
        if not sv("PackOpen"):  # (#2341: the first E opens the pack)
            yield from use(box, (370, box.y))
        yield from use(box, (370, box.y))

    try:
        yield from play()
        sausages = list(sv("Sausages"))
        tray = ov("Tray")
        sv("Pack").set_actor_location(PACK_SPOT, False, True)
        yield from seconds(0.3)
        tray_spots = [s["location"] for s in OVEN["sausage"]["spots"]]
        at_tray = lambda dy: tray.get_actor_location() + u.Vector(-4, dy, 1)
        stand_tray = lambda: (370, tray.get_actor_location().y)
        # 1. two sausages from the pack onto the tray in the open oven; a third is refused
        yield from set_door(True)
        yield from take_from_pack()
        check("E on the pack takes a sausage", held() == sausages[0], held=str(held()))
        yield from use(u.Vector(*OVEN["cavity"]["centre"]), stand_tray())
        check("E into the open oven lays it on the tray", held() is None and list(sv("SState"))[0] == 6
              and sausages[0].get_attach_parent_actor() == tray and on_spot(0, tray, tray_spots[0]) < 1,
              state=list(sv("SState")), refusal=sv("LastRefusal"), off=on_spot(0, tray, tray_spots[0]))
        yield from take_from_pack()
        yield from use(at_tray(9), stand_tray())
        check("the second takes the other spot", held() is None and list(sv("SState"))[1] == 6 and list(sv("SSpot"))[1] == 1
              and on_spot(1, tray, tray_spots[1]) < 1, state=list(sv("SState")), refusal=sv("LastRefusal"))
        yield from take_from_pack()
        yield from use(at_tray(0), stand_tray())
        check("a third is refused: the tray is full", held() == sausages[2] and sv("LastRefusal") == TRAY_FULL,
              refusal=sv("LastRefusal"))
        yield from picture("sausages-raw-on-tray", tray.get_actor_location(), (390, tray.get_actor_location().y))
        # 2. the third into the pulled-out basket
        handle = actor("airfryer:handle").get_actor_location()
        stand_fryer = (422, 435)
        yield from use(handle, stand_fryer)
        check("E on the handle pulls the basket out", ov("FryerOpen") and held() == sausages[2])
        stand_fryer = (490, 440)  # (from the east, as test_airfryer: from the west the ray passes the basket)
        yield from use(actor("airfryer:tray").get_actor_location(), stand_fryer)
        anchor = ov("FryerAnchor")
        check("E on the basket lays the sausage on its plate", held() is None and list(sv("SState"))[2] == 7
              and sausages[2].get_attach_parent_actor() == anchor and on_spot(2, anchor, FRYER["sausage"]["spots"][0]) < 1,
              state=list(sv("SState")), refusal=sv("LastRefusal"), off=on_spot(2, anchor, FRYER["sausage"]["spots"][0]))
        yield from picture("sausage-raw-in-basket", sausages[2].get_actor_location(), stand_fryer)
        check("lying still, nothing cooks", cook(0) == 0 and cook(2) == 0, cook=list(sv("SCook")))
        # 3. a fish finger is refused in the basket with a sausage in it
        pack = u.Vector(*HOB["fish"]["packPick"]["centre"])
        front = (pack.x, pack.y - 110)
        freezer = actor("interact:" + FREEZER)
        if not freezer.get_editor_property("TargetOpen"):
            yield from use(actor("storage-use:" + FREEZER).get_actor_location(), front)
            yield from seconds(0.7)
        yield from use(pack, front)
        fish = hb("Fish")
        check("a fish finger is taken from the freezer", held() == fish, held=str(held()))
        yield from use(actor("airfryer:tray").get_actor_location() + u.Vector(0, 0, 2), stand_fryer)
        check("the basket with a sausage refuses the fish finger", held() == fish and ov("LastRefusal") == "Korgen har korven",
              refusal=ov("LastRefusal"), sausage=sv("LastRefusal"))
        yield from use(pack, front)  # back into its pack
        if held() is not None:
            yield from use(u.Vector(470, 330, FLOOR), (430, 330))
        check("the fish finger is put away", held() is None, held=str(held()))
        yield from use(actor("storage-use:" + FREEZER).get_actor_location(), front)
        yield from seconds(0.7)
        # 4. both appliances cook at once
        yield from use(actor("airfryer:handle").get_actor_location(), stand_fryer)
        yield from use(actor("airfryer:panel").get_actor_location(), stand_fryer)
        check("the fryer runs with the sausage", ov("FryerRunning") and not ov("FryerOpen"), refusal=ov("LastRefusal"))
        yield from set_door(False)
        start = [cook(0), cook(2)]
        hissed = sv("FryerSizzles")
        yield from seconds(2.0)
        oven_done, fryer_done = cook(0) - start[0], cook(2) - start[1]
        check("#2341: the running air fryer sizzles at its basket every 1.1 s (src/cookstores.js)",
              1 <= sv("FryerSizzles") - hissed <= 3, sizzles=sv("FryerSizzles") - hissed)
        rate = OVEN["sausage"]["rate"]
        check("the shut oven cooks the tray's sausages at its rate and the fryer its own at its rate",
              1.6 * rate < oven_done < 2.6 * rate and 1.6 < fryer_done < 2.6 and abs(cook(1) - cook(0)) < 0.2,
              oven=oven_done, fryer=fryer_done)
        # 5. a restart mid-process
        left = ov("FryerLeft")
        before = list(sv("SCook"))[:3]
        yield from stop()
        values = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0).get_editor_property("KitchenValues")
        saved = [(values.get(f"l1007.sausages.s{i}.state"), values.get(f"l1007.sausages.s{i}.cook")) for i in range(3)]
        check("the three sausages' places and cooking were written to the profile",
              [s for s, _ in saved] == [6, 6, 7] and all(abs(c - b) < 0.5 for (_, c), b in zip(saved, before)),
              saved=saved, before=before)
        yield from play()
        sausages, tray, anchor = list(sv("Sausages")), ov("Tray"), ov("FryerAnchor")
        yield from seconds(0.5)
        check("after a restart they lie on the tray and in the basket and go on cooking",
              list(sv("SState"))[:3] == [6, 6, 7] and on_spot(0, tray, tray_spots[0]) < 1
              and on_spot(2, anchor, FRYER["sausage"]["spots"][0]) < 1 and cook(0) > before[0] and ov("FryerRunning")
              and ov("FryerLeft") < left + 0.1,
              state=list(sv("SState")), cook=list(sv("SCook")), before=before, left=[ov("FryerLeft"), left])
        for i in range(3):
            setv("SCook", i, max(cook(i), SPEC["seconds"] - 0.5))
        yield from seconds(1.5)
        check("they grill brown", all(c >= SPEC["seconds"] for c in list(sv("SCook"))[:3]), cook=list(sv("SCook")))
        # 6. served: out of the basket and off the tray with an empty hand, onto a plate spot, eaten
        yield from use(actor("airfryer:handle").get_actor_location(), stand_fryer)
        check("the basket is pulled out", ov("FryerOpen"), refusal=ov("LastRefusal"))
        yield from picture("sausage-grilled-in-basket", sausages[2].get_actor_location(), stand_fryer)
        yield from use(sausages[2].get_actor_location() + u.Vector(0, 0, 0.8), stand_fryer)
        check("E with an empty hand takes the sausage, not the basket", held() == sausages[2] and list(sv("SState"))[2] == 1
              and ov("FryerOpen"), held=str(held()), state=list(sv("SState")))
        chews = sv("Chews")
        for _ in range(SPEC["bites"]["sausage"]):
            yield from use(tray.get_actor_location() + u.Vector(-200, 0, 250), (370, 300))
        check("#2341: each bite chews (sfx.chew)", sv("Chews") - chews == SPEC["bites"]["sausage"], chews=sv("Chews") - chews)
        check("three bites eat it", held() is None and list(sv("SState"))[2] == 4, state=list(sv("SState")),
              bites=list(sv("SBites")))
        yield from set_door(True)
        yield from picture("sausages-grilled-on-tray", tray.get_actor_location(), (390, tray.get_actor_location().y))
        yield from use(sausages[0].get_actor_location() + u.Vector(0, 0, 0.8), stand_tray())
        check("E with an empty hand takes a sausage off the tray, the tray stays", held() == sausages[0]
              and list(sv("SState"))[0] == 1 and tray.get_attach_parent_actor() != state["pc"].player_camera_manager,
              held=str(held()), state=list(sv("SState")))
        u.log("LUNDEN_SAUSAGE_APPLIANCES_PIE_OK")
    finally:
        try:
            if editor.get_game_world():
                yield from stop()
        finally:
            isolation.restore()
            result["ok"] = all(c["ok"] for c in result["checks"])
            (out / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
