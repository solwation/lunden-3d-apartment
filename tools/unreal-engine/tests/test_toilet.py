"""#3346: the toilets' lids, flush and paper on L_Lunden (BPC_LundenToilet / BP_LundenToilet, build_toilet.py; src/toilet.js,
src/toiletpaper.js), with real E presses through the production hand (BPC_LundenHand.TryUse -> BPC_LundenToilet.TryUse).

1. One BP_LundenToilet per exported toilet, on the toilet's own actor; the export's parts sit where the web puts them.
2. E on the toilet opens the lid (the hinge turns, the lid rises; `lids` +1) and shuts it (nothing counted).
3. E on the button flushes: the button dips, the water drains and comes back over TOILET.refill s; a second press
   while the tank fills does nothing; `flushes` +1.
4. E on the roll pulls a sheet at a time, at most TOILET_PAPER.hang ("Riv av pappret först"); E on the strip tears them
   off into the hand as a wad; E on the roll with the wad in the hand is refused.
5. E on the shut toilet with the wad throws it in: the lid opens (not counted), it flushes (`flushes` +1) and the wad
   swirls away (`toiletPaper` +1). The other toilet's lid counts as another thing (`things.lids` 2).
6. #3382: while it flushes the water shows: the swirl's disc glows on the water and the sheet runs down the bowl; both
   are gone once the tank is full.
7. #3382: a spare roll from the open HAVBÄCK into the hand; on a roll with paper left it is refused ("Använd upp rullen
   först"); on the spent roll it is fitted (full again, the place stays empty); one taken and put back returns.
8. #3382: after a restart of Play In Editor the lids, the rolls' sheets, the strip hanging and the fitted spare are as
   they were (the active player's save).
9. #3387: the visited flats' four toilets (hus-l) have the same lid and flush (main.js visitUse): E opens the lid, E on
   the button flushes and the water drains; nothing is counted, there is no holder or roll, and after the restart the
   lid is shut again (nothing kept).

Copy to Content/Python and run with run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_toilet.
Pictures and toilet-report.json go to Saved/Toilet3346. The save profile is temporary.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

CONTRACT = json.loads((TOOLS / "toilet-contract.json").read_text(encoding="utf-8"))
T, P = CONTRACT["toilet"], CONTRACT["paper"]
TOILET = "/Game/Lunden/Toilet/BP_LundenToilet.BP_LundenToilet_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Toilet3346"
BATH_SWITCH = "interact:light_fixture_l0_x204_z628"  # Badrum (measurements.json interaction.switches)
SPARES = "/Game/Lunden/Toilet/BP_LundenToiletSpares.BP_LundenToiletSpares_C"
CABINET = "interact:int_hogskapet_l0_x185_z724"  # the HAVBÄCK (measurements.json interaction.storage `högskåpet`)
u.AutomationScheduler.set_latent_command_timeout(900)


def ue(p):
    return u.Vector(100 * p[0], 100 * p[2], 100 * p[1])


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("Compose L_Lunden first")
    isolated = save_isolation.isolate()
    state, report = {}, {"checks": [], "pictures": []}
    deadline = time.monotonic() + 840
    OUT.mkdir(parents=True, exist_ok=True)

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The toilet test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end, frames = u.GameplayStatics.get_time_seconds(game) + duration, 0
        while u.GameplayStatics.get_time_seconds(game) < end or frames < 4:
            frames += 1
            yield from wait()

    def check(label, ok, **details):
        report["checks"].append({"label": label, "ok": bool(ok), **{k: str(v) for k, v in details.items()}})
        if not ok:
            hit = state["hand"].get_editor_property("HitActor")
            raise RuntimeError(f"{label}: {details} hit={hit.get_name() if hit else None} "
                               f"point={state['hand'].get_editor_property('HitPoint')}")
        u.log("LUNDEN_TOILET_CHECK " + label)

    def tv(t, name):
        return t.get_editor_property(name)

    def counters():
        saved = state["stats"].call_method("LoadStats")
        return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}

    def stand(t, local_target, local_feet, settle=0.4):
        """Stand at `local_feet` (cm in the toilet's frame) and look at `local_target`."""
        pawn, pc = state["pawn"], state["pc"]
        frame = t.get_actor_transform()
        feet = frame.transform_location(local_feet)
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(settle)
        target = frame.transform_location(local_target)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.25)

    def press(after=0.45):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(after)

    def picture(name):
        if not RHI:
            return
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        viewport_capture.verify(target, size)
        cam = state["pc"].player_camera_manager
        loc, rot = cam.get_camera_location(), cam.get_camera_rotation()
        report["pictures"].append({"name": name, "file": str(target), "camera": {"location": [loc.x, loc.y, loc.z],
                                   "rotation": [rot.pitch, rot.yaw, rot.roll]}})

    def session():
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn:
                hands = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenHand_C"]
                toil = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenToilet_C"]
                if (hands and hands[0].get_editor_property("HomeReady") and toil and toil[0].get_editor_property("Ready")
                        and toil[0].get_editor_property("SpareReady")):
                    break
            yield from wait()
        pc = pawn.get_controller()
        state.update(game=game, pawn=pawn, hand=hands[0], pc=pc, comp=toil[0],
                     stats=pc.get_component_by_class(u.load_class(None, STATS)))
        yield from seconds(1.0)
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                          "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
            sky[0].call_method("UpdateSky")
        for switch in u.GameplayStatics.get_all_actors_with_tag(game, BATH_SWITCH):
            switch.call_method("OpenDoor")

    def stand_world(feet, target, settle=0.4):
        pawn, pc = state["pawn"], state["pc"]
        height = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + height + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(settle)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
        yield from seconds(0.25)

    def all_toilets():
        return sorted(u.GameplayStatics.get_all_actors_of_class(state["game"], u.load_class(None, TOILET)), key=lambda t: str(tv(t, "Id")))

    def toilets_now():  # L1007's; #3387: the visited flats' carry Visit
        return [t for t in all_toilets() if not tv(t, "Visit")]

    try:
        yield from session()
        game, pc = state["game"], state["pc"]

        # 1. the toilets and the export's parts
        everyone = all_toilets()
        toilets, visits = toilets_now(), [t for t in everyone if tv(t, "Visit")]
        check("one BP_LundenToilet per exported toilet, on its actor (#3387: L1007's two and the visited flats' four)",
              len(toilets) == 2 and len(visits) == 4 and all(t.get_attach_parent_actor() == tv(t, "Base") for t in everyone),
              ids=[str(tv(t, "Id")) for t in everyone])
        t0, t1 = toilets
        button = tv(t0, "Button").root_component.get_editor_property("relative_location")
        hinge = tv(t0, "Hinge").root_component.get_editor_property("relative_location")
        report["parts"] = {"button": str(button), "hinge": str(hinge), "pool": str(tv(t0, "Pool").root_component.get_editor_property("relative_location"))}
        want = ue([0, T["tankHeight"] + 0.004, T["tankDepth"] / 2])
        check("the parts sit in the web's frame (X along the wall, Y out of it, Z up)",
              (button - want).length() < 1.0 and abs(hinge.z - 100 * (T["seatHeight"] + 0.002)) < 1.0, button=button, want=want, hinge=hinge)
        before = counters()

        # 2. the lid
        lid = tv(t0, "Lid")
        lid_z = lid.get_actor_location().z
        yield from stand(t0, u.Vector(0, 38, 42), u.Vector(0, 95, 0))
        yield from press()
        yield from seconds(0.8)
        c = counters()
        check("E on the toilet opens its lid and counts it", tv(t0, "LidOpen") and abs(tv(t0, "LidT") - 1) < 1e-3
              and lid.get_actor_location().z > lid_z + 10 and c.get("lids", 0) == before.get("lids", 0) + 1,
              lid_z=lid_z, now=lid.get_actor_location().z, lids=c.get("lids"))
        yield from picture("lid-open")
        yield from stand(t0, u.Vector(0, 38, 42), u.Vector(0, 95, 0))
        yield from press()
        yield from seconds(0.8)
        check("E again shuts it, counting nothing", not tv(t0, "LidOpen") and abs(lid.get_actor_location().z - lid_z) < 0.5
              and counters().get("lids", 0) == before.get("lids", 0) + 1, now=lid.get_actor_location().z)

        # 3. the flush (#3382: with the lid up, uncounted, so the picture shows the water)
        t0.call_method("ToggleLid")
        button_z = tv(t0, "Button").get_actor_location().z
        pool_z = tv(t0, "Pool").get_actor_location().z
        yield from stand(t0, ue(T["flushBox"]["centre"]) + u.Vector(0, 0, 2), u.Vector(0, 80, 0))
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
        yield from seconds(0.15)
        dipped = tv(t0, "Button").get_actor_location().z
        check("E on the button flushes; the button dips", tv(t0, "Flushes") == 1 and tv(t0, "Refill") > 0
              and abs(dipped - (button_z - 100 * T["button"]["dip"])) < 0.05, button=button_z, dipped=dipped)
        yield from seconds(0.6)
        check("the water drains", tv(t0, "Drop") > 0.03 and tv(t0, "Pool").get_actor_location().z < pool_z - 3,
              drop=tv(t0, "Drop"), pool=tv(t0, "Pool").get_actor_location().z)
        swirl, run_sheet = t0.get_editor_property("Swirl"), t0.get_editor_property("Run")
        report["water"] = {"glow": tv(t0, "SwirlGlow"), "angle": tv(t0, "SwirlAngle"), "run": tv(t0, "RunLevel"),
                           "offset": tv(t0, "RunOffset"), "swirlAt": str(swirl.get_world_location()), "swirlScale": str(swirl.get_world_scale()),
                           "pool": str(tv(t0, "Pool").get_actor_location())}
        check("#3382: the water shows while it flushes: the swirl glows on the water, the sheet runs down the bowl",
              swirl.is_visible() and tv(t0, "SwirlGlow") > 0.1 and tv(t0, "SwirlAngle") < 0 and run_sheet.is_visible()
              and tv(t0, "RunLevel") > 0.5 and tv(t0, "RunOffset") > 0
              and abs(swirl.get_world_location().z - tv(t0, "Pool").get_actor_location().z) < 1.0, **report["water"])
        yield from picture("flushing")
        yield from stand(t0, u.Vector(0, 36, 25), u.Vector(0, 95, 0), 0.1)
        yield from picture("flushing-bowl")
        yield from stand(t0, u.Vector(0, 36, 25), u.Vector(0, 60, 0), 0.1)
        yield from picture("flushing-close")
        yield from stand(t0, ue(T["flushBox"]["centre"]) + u.Vector(0, 0, 2), u.Vector(0, 80, 0), 0.1)
        yield from press()
        check("a second press while the tank fills does nothing", tv(t0, "Flushes") == 1)
        yield from seconds(T["refill"])
        c = counters()
        check("the water is back and the tank full; one flush counted", tv(t0, "Refill") == 0 and tv(t0, "Drop") < 1e-4
              and abs(tv(t0, "Pool").get_actor_location().z - pool_z) < 0.05 and c.get("flushes", 0) == before.get("flushes", 0) + 1,
              flushes=c.get("flushes"), drop=tv(t0, "Drop"))
        check("#3382: and the water is still again", not swirl.is_visible() and not run_sheet.is_visible() and tv(t0, "SwirlGlow") == 0,
              glow=tv(t0, "SwirlGlow"))
        yield from stand(t0, u.Vector(0, 36, 25), u.Vector(0, 95, 0))
        yield from picture("still-bowl")
        t0.call_method("ToggleLid")
        yield from seconds(0.8)

        # 4. the roll and the strip
        roll = ue(P["roll"]["axis"])
        front = u.Vector(roll.x, 0, 0)
        roll_front = roll + u.Vector(0, 100 * P["roll"]["radius"], 0)
        for n in range(P["hang"]):
            yield from stand(t0, roll_front, front + u.Vector(0, 70, 0), 0.2)
            yield from press()
            yield from seconds(P["pullTime"] + 0.1)
        check("E on the roll pulls a sheet at a time", tv(t0, "Pulls") == P["hang"] and tv(t0, "Left") == P["sheets"] - P["hang"]
              and abs(tv(t0, "Len") - 100 * (P["tail"] + P["hang"] * P["sheet"])) < 0.01, left=tv(t0, "Left"), length=tv(t0, "Len"))
        yield from picture("paper-hanging")
        yield from stand(t0, roll_front, front + u.Vector(0, 70, 0), 0.2)
        yield from press()
        check("no more than TOILET_PAPER.hang hang", tv(t0, "Pulls") == P["hang"] and tv(t0, "Left") == P["sheets"] - P["hang"])
        strip = roll + u.Vector(0, 100 * P["roll"]["radius"] + 0.5, -tv(t0, "Len") / 2)
        yield from stand(t0, strip, front + u.Vector(0, 70, 0), 0.2)
        yield from press()
        check("E on the strip tears it off into the hand", tv(t0, "Tears") == 1 and tv(t0, "WadState") == 1
              and tv(t0, "WadSheets") == P["hang"] and abs(tv(t0, "Len") - 100 * P["tail"]) < 0.01, tears=tv(t0, "Tears"))
        yield from picture("wad-in-hand")
        yield from stand(t0, roll_front, front + u.Vector(0, 70, 0), 0.2)
        yield from press()
        check("with the wad in the hand the roll refuses", tv(t0, "Pulls") == P["hang"] and tv(t0, "WadState") == 1)

        # 5. thrown into the shut toilet: the lid opens, it flushes, it swirls away
        c0 = counters()
        yield from stand(t0, u.Vector(0, 36, 30), u.Vector(0, 70, 0))
        yield from press(0.05)
        yield from picture("wad-in-bowl")  # (it lands and at once starts to swirl down with the flush, as on the web)
        yield from seconds(0.3)
        check("E on the shut toilet throws the wad in: the lid opens (uncounted) and it flushes",
              tv(t0, "WadState") == 2 and tv(t0, "LidOpen") and tv(t0, "Flushes") == 2 and counters().get("lids", 0) == c0.get("lids", 0)
              and counters().get("flushes", 0) == c0.get("flushes", 0) + 1, state=tv(t0, "WadState"), flushes=tv(t0, "Flushes"))
        wad = t0.get_editor_property("Wad")
        report["wadInBowl"] = {"wad": str(wad.get_world_location()), "visible": wad.is_visible(), "scale": str(wad.get_world_scale()),
                               "pool": str(tv(t0, "Pool").get_actor_location()), "sink": tv(t0, "Sink")}
        check("it is in the bowl at the water", wad.is_visible() and abs(wad.get_world_location().z - tv(t0, "Pool").get_actor_location().z) < 8,
              **report["wadInBowl"])
        yield from seconds(P["swirl"] + 0.5)
        c = counters()
        check("the wad swirls away and counts toiletPaper", tv(t0, "WadState") == 0 and tv(t0, "Thrown") == 1
              and c.get("toiletPaper", 0) == c0.get("toiletPaper", 0) + 1, thrown=tv(t0, "Thrown"), paper=c.get("toiletPaper"))

        # the other toilet: its lid is another thing
        yield from stand(t1, u.Vector(0, 38, 42), u.Vector(0, 95, 0))
        yield from press()
        yield from seconds(0.8)
        c = counters()
        check("the other toilet's lid counts as another one", tv(t1, "LidOpen") and c.get("lids", 0) == before.get("lids", 0) + 2
              and c.get("things.lids", 0) >= 2, lids=c.get("lids"), things=c.get("things.lids"))
        yield from picture("upstairs-lid-open")
        report["counters"] = {k: v for k, v in counters().items() if k in ("lids", "flushes", "toiletPaper", "things.lids", "things.flushes")}

        # 9. #3387: a visited flat's toilet (L1004's downstairs): the lid and the flush, nothing counted, no roll, not kept
        v = visits[0]
        c0 = counters()
        check("#3387: the visited flat's toilet has no holder or roll and keeps nothing",
              not v.get_editor_property("Paper").is_visible() and not v.get_editor_property("Strip").is_visible()
              and not tv(v, "Loaded"), id=tv(v, "Id"))
        vlid = tv(v, "Lid")
        vlid_z = vlid.get_actor_location().z
        yield from stand(v, u.Vector(0, 38, 42), u.Vector(0, 95, 0))
        yield from press()
        yield from seconds(0.8)
        check("#3387: E on it opens its lid, counting nothing", tv(v, "LidOpen") and vlid.get_actor_location().z > vlid_z + 10
              and counters().get("lids", 0) == c0.get("lids", 0), lid_z=vlid_z, now=vlid.get_actor_location().z)
        yield from picture("visit-lid-open")
        vpool_z = tv(v, "Pool").get_actor_location().z
        yield from stand(v, ue(T["flushBox"]["centre"]) + u.Vector(0, 0, 2), u.Vector(0, 80, 0))
        yield from press(0.6)
        check("#3387: E on its button flushes and the water drains, counting nothing", tv(v, "Flushes") == 1
              and tv(v, "Pool").get_actor_location().z < vpool_z - 3 and counters().get("flushes", 0) == c0.get("flushes", 0),
              flushes=tv(v, "Flushes"), pool=tv(v, "Pool").get_actor_location().z)
        yield from stand(v, u.Vector(0, 36, 25), u.Vector(0, 95, 0), 0.1)
        yield from picture("visit-flushing")
        yield from seconds(T["refill"])
        check("#3387: and nothing of it was written", tv(v, "Keeps") == 0)
        visit_id = str(tv(v, "Id"))

        # 7. the spare rolls in the HAVBÄCK
        comp = state["comp"]
        spares = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SPARES))
        check("#3382: one BP_LundenToiletSpares", len(spares) == 1 and comp.get_editor_property("SpareGone") == 0)
        spares = spares[0]
        centres = list(spares.get_editor_property("Centres"))
        cabinet = u.GameplayStatics.get_all_actors_with_tag(game, CABINET)
        check("#3382: the spares stand in the HAVBÄCK", len(cabinet) == 1 and len(centres) == 5
              and all((cc - cabinet[0].get_actor_location()).length() < 120 for cc in centres),
              cabinet=cabinet[0].get_actor_location() if cabinet else None, centres=centres)
        cabinet[0].call_method("OpenDoor")
        yield from seconds(1.0)
        floor = t0.get_actor_location().z
        top = centres[4]  # the front roll on top (interior.js door.toiletRolls[4])
        yield from stand_world(u.Vector(top.x - 25, top.y - 110, floor), top)
        yield from picture("havback-spares")
        yield from press()
        check("#3382: E on a spare takes it into the hand", comp.get_editor_property("SpareHeld") == 4
              and not spares.get_editor_property("Roll4").is_visible() and spares.get_editor_property("HeldRoll").is_visible(),
              held=comp.get_editor_property("SpareHeld"))
        yield from picture("spare-in-hand")
        yield from stand_world(u.Vector(top.x - 25, top.y - 110, floor), top)
        yield from press()
        check("#3382: E on the cabinet's rolls with it puts it back", comp.get_editor_property("SpareHeld") == -1
              and spares.get_editor_property("Roll4").is_visible())
        yield from stand_world(u.Vector(top.x - 25, top.y - 110, floor), top)
        yield from press()
        check("#3382: and takes it again", comp.get_editor_property("SpareHeld") == 4)
        t0.set_editor_property("Left", 1)
        t0.call_method("Shape")
        yield from stand(t0, roll_front, front + u.Vector(0, 70, 0), 0.2)
        yield from press()
        check("#3382: on a roll with paper left it is refused", comp.get_editor_property("SpareHeld") == 4 and tv(t0, "Refits") == 0
              and tv(t0, "Left") == 1)
        t0.set_editor_property("Left", 0)
        t0.call_method("Shape")
        yield from picture("roll-spent")
        yield from stand(t0, roll_front, front + u.Vector(0, 70, 0), 0.2)
        yield from press()
        check("#3382: on the spent roll it is fitted: full again, its place in the cabinet empty", tv(t0, "Refits") == 1
              and tv(t0, "Left") == P["sheets"] and comp.get_editor_property("SpareHeld") == -1
              and comp.get_editor_property("SpareGone") == 16 and not spares.get_editor_property("Roll4").is_visible()
              and comp.get_editor_property("SpareSaves") >= 1, left=tv(t0, "Left"), gone=comp.get_editor_property("SpareGone"))
        yield from picture("roll-fitted")

        # 8. kept over a restart: t0's lid open (the wad's throw), t1's lid open, t1 with a sheet hanging and paper used
        yield from stand(t1, roll_front, front + u.Vector(0, 70, 0), 0.2)
        yield from press()
        yield from seconds(P["pullTime"] + 0.4)
        kept = {str(tv(t, "Id")): {"lid": tv(t, "LidOpen"), "left": tv(t, "Left"), "len": round(tv(t, "Len"), 3)} for t in (t0, t1)}
        report["kept"] = kept
        check("#3382: the toilets wrote their state", tv(t0, "Keeps") >= 1 and tv(t1, "Keeps") >= 1 and kept[str(tv(t1, "Id"))]["left"] == P["sheets"] - 1,
              keeps=[tv(t0, "Keeps"), tv(t1, "Keeps")], kept=kept)
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()
        yield from session()
        game = state["game"]
        again = toilets_now()
        now = {str(tv(t, "Id")): {"lid": tv(t, "LidOpen"), "left": tv(t, "Left"), "len": round(tv(t, "Len"), 3)} for t in again}
        report["restored"] = now
        shut = [t for t in all_toilets() if str(tv(t, "Id")) == visit_id]
        check("#3387: after the restart the visited flat's lid is shut again (nothing kept)", len(shut) == 1 and not tv(shut[0], "LidOpen"))
        comp = state["comp"]
        spares = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SPARES))[0]
        check("#3382: after a restart the lids, the sheets and the strip are as they were", now == kept
              and all(tv(t, "Loaded") and abs(tv(t, "LidT") - (1 if tv(t, "LidOpen") else 0)) < 1e-6 for t in again), kept=kept, now=now)
        check("#3382: and the fitted spare's place is still empty", comp.get_editor_property("SpareGone") == 16
              and not spares.get_editor_property("Roll4").is_visible() and spares.get_editor_property("Roll0").is_visible(),
              gone=comp.get_editor_property("SpareGone"))
        state["pawn"] = u.GameplayStatics.get_player_character(game, 0)
        yield from stand(again[0], u.Vector(0, 38, 42), u.Vector(0, 95, 0))
        yield from picture("restored-lid-open")
        u.log("LUNDEN_TOILET_OK")
    finally:
        (OUT / "toilet-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
