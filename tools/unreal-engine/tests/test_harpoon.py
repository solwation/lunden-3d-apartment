"""Open the cushion box by Höje å, take the harpoon gun, shoot the spear, strike a fish and put the gun back (#3066,
src/harpoon.js, src/harpoonflight.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_harpoon.

PIE on L_Lunden at 13:00 (the sky's clock stopped, so the river's fish stand still), real input where the web has one:
1. The box stands on the south shore with its lid shut: the gun in it is hidden and its grab box off (Harpoon.target).
2. E on the lid opens it: the gun shows; E on the gun takes it (the controller counts the take).
3. A click shoots the spear along the view into the river: the spear leaves the gun with the line, flies (in the water
   slowed), turns back at the line's end or sticks in the bed, and is reeled into the gun again (Phase 0, docked).
   A second shot is refused while the spear is out.
4. A shot put on a course through a fish (the controller's state set as Harpoon.shoot would from 2 m before it, the player
   hovering over the water) strikes it: the fish leaves the river, comes back on the spear and lies at the player's feet as
   a kept catch, with the web's words. #2355: it counts as the rod's catch (main.js onCatch): fishCaught and the species'
   counter +1, the fishing quest's rod and catch steps reached, its Djurbok card found with one more catch and its length as
   the longest catch.
   #2355: the weekly shark's fin is a target: the spear's step through it picks it; struck, the spear comes back empty and
   (without a room) the fin lies at the player's feet, counted as the shark's catch (sharkFin, its Djurbok card).
   #2355: the swimmer's attacking shark (#1947) is a target while it is on its way with its fin more than half up; struck, the
   attack is over (it leaves, with attack.again's pause) and its fin lies at the feet the same way; a spear meeting it after
   that changes nothing.
5. E aimed at its home puts the gun back; E on the lid shuts it and the gun is hidden again.
#3343 (4d, 4e): joined, a catch back in the gun waits for the room's verdict; the launcher's slip says "Fisken slet sig från
harpunen" and lays nothing, a believed one lies at the feet; a swimmer's catch lies ashore (Fishing.spearSpot) with the web's words.
#3299: SolidHit (and the rifle's ShotHit) through a blocking part without a material (a bare box the test puts 100 m up) hits
it without a script error, and from 2 m over the stuck spear both still pass Höje å's surface down to the bed.
Pictures under Saved/Harpoon3066 when rendering.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Harpoon3066"
C = json.loads((REPO / "tools/unreal-engine/harpoon-contract.json").read_text(encoding="utf-8"))
SHARK = json.loads((REPO / "tools/unreal-engine/shark-contract.json").read_text(encoding="utf-8"))  # #2355
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
FISHING = "/Game/Lunden/Generated/RiverFishing/BP_LundenRiverFishing.BP_LundenRiverFishing_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
BARE_TAG, BARE_HALF = "test:bare-part-3299", 50.0  # (#3299: a box component has no material: GetMaterial(0) is None)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


@u.AutomationScheduler.add_latent_command
def harpoon():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 380
    result = {"engine": u.SystemLibrary.get_engine_version(), "play": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    bare = actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*C["box"]["pose"]["location"]) + u.Vector(0, 0, 10000))
    bare.set_editor_property("tags", [BARE_TAG])
    bare.collision_component.set_box_extent(u.Vector(BARE_HALF, BARE_HALF, BARE_HALF))
    bare.collision_component.set_collision_profile_name("BlockAll")

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result, default=str)[:3000]}")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def key(name, settle=.25):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", player)
        yield from frames(settle)

    def prop(name):
        return ctrl.get_editor_property(name)

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        cam = player.player_camera_manager
        eye, ahead = cam.get_camera_location(), cam.get_camera_rotation().get_forward_vector()
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested)), "eye": xyz(eye), "look": xyz(eye + ahead * 100),
                                 "fov": round(cam.get_fov_angle(), 2), "phase": prop("Phase"), "spear": xyz(prop("P"))}

    def held():
        return hand.get_editor_property("Held")

    def counters():
        """#2355: the statistics' counters (BPC_LundenStats.LoadStats, as test_fish_quest.py)."""
        stats = player.get_component_by_class(u.load_class(None, STATS))
        saved = stats.call_method("LoadStats")
        return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}

    def card(card_id):
        """#2355: the controller's Djurbok card: (found, catches, longest cm)."""
        saved = player.get_component_by_class(u.load_class(None, BESTIARY)).get_editor_property("Book")
        if not saved:
            return (False, 0, 0)
        keys = [str(k) for k in saved.get_editor_property("ActionKeys")]
        ids = [str(k) for k in saved.get_editor_property("BestIds")]
        return (card_id in [str(k) for k in saved.get_editor_property("FoundIds")],
                int(saved.get_editor_property("ActionCounts")[keys.index(card_id + "|catch")]) if card_id + "|catch" in keys else 0,
                int(saved.get_editor_property("BestCm")[ids.index(card_id)]) if card_id in ids else 0)

    def book_page(name, card_id):
        """#2355: Meny → Djurbok → the card's page (as test_fish_quest.py): its "Dina möten" text and a picture."""
        menu = player.get_component_by_class(u.load_class(None, "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C")).get_editor_property("Menu")
        menu.call_method("Open", (False,))
        yield
        menu.get_editor_property("ExtBestiary").get_editor_property("on_clicked").broadcast()
        for _ in range(8):
            yield
        cls = u.load_class(None, "/Game/Lunden/Bestiary/WBP_LundenBestiary.WBP_LundenBestiary_C")
        panel = next(w for w in u.ObjectIterator(cls) if w.get_world() == game and w.is_in_viewport())
        panel.call_method("ShowDetail", ([str(k) for k in panel.get_editor_property("CardIds")].index(card_id),))
        for _ in range(30):
            yield
        words = str(panel.get_editor_property("StatsBox").get_content().get_text())
        for _ in range(3):
            yield
        next(b for b in u.ObjectIterator(u.ScrollBox) if b.get_name() == "DetailScroll" and b.get_world() == game).scroll_to_end()
        for _ in range(10):
            yield
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        if RHI:
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', player)
            for _ in range(90):
                yield
        panel.remove_from_parent()
        menu.call_method("Close")
        for _ in range(3):
            yield
        yield from frames(.3)
        return words

    def look_at(point):
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), point))

    def until_ready(limit, sample=None):
        end = elapsed() + limit
        while prop("Phase") != 0:
            if elapsed() > end:
                raise RuntimeError(f"The spear must come back within {limit} s: phase {prop('Phase')} at {xyz(prop('P'))}")
            if sample:
                sample()
            yield from wait("the spear's way out and back")

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "harpoon:controller") if game else []
            if pawn and ctrls:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        gun, spear, lid = prop("Gun"), prop("Spear"), prop("Lid")
        index = list(hand.get_editor_property("ItemTags")).index(C["carry"]["id"])
        home = gun.get_actor_transform()

        # 1. stand on the land side of the box (its front, the web's +z: the contract's box axis y) and look at it
        box = C["box"]["pose"]
        front = u.Vector(*box["axes"]["y"])
        centre = u.Vector(*box["location"]) + u.Vector(0, 0, C["box"]["inner"]["hb"] / 2)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        stand = u.Vector(*box["location"]) + front * 75  # (close enough to see into the box)
        pawn.set_actor_location(u.Vector(stand.x, stand.y, box["location"][2] + half + 40), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(1.0)
        look_at(centre)
        yield from frames(.5)
        shut = {"step": "shut", "gunHidden": gun.get_editor_property("hidden"), "shown": prop("Shown"),
                "pickCollides": prop("GunPick").get_actor_enable_collision(), "lidOpen": lid.get_editor_property("TargetOpen"),
                "home": xyz(home.translation), "pawn": xyz(pawn.get_actor_location())}
        result["play"].append(shut)
        if not shut["gunHidden"] or shut["pickCollides"] or shut["lidOpen"]:
            raise RuntimeError(f"With the lid shut the gun must be hidden and out of reach: {shut}")
        yield from photo("box-shut")

        # 2. E on the lid opens it, E on the gun takes it
        yield from key("E", 1.0)
        opened = {"step": "open", "lidOpen": lid.get_editor_property("TargetOpen"), "gunHidden": gun.get_editor_property("hidden"),
                  "pickCollides": prop("GunPick").get_actor_enable_collision()}
        result["play"].append(opened)
        if not opened["lidOpen"] or opened["gunHidden"] or not opened["pickCollides"]:
            raise RuntimeError(f"E on the lid must open it and show the gun: {opened}")
        look_at(u.MathLibrary.transform_location(home, u.Vector(*C["carry"]["grab"]["centre"])))
        yield from frames(.3)
        yield from photo("box-open")
        yield from key("E", .3)
        if held() != index or prop("Takes") != 1 or not prop("Held"):
            raise RuntimeError(f"E must take the gun: held {held()} (want {index}), takes {prop('Takes')}")

        # 3. shoot into the river (away from the land side, down at the water)
        player.set_control_rotation(u.Rotator(roll=0, pitch=-20, yaw=u.MathLibrary.make_rot_from_x(front * -1).yaw))
        yield from frames(.4)
        yield from photo("held")
        asked = prop("Asks")
        stuck_time = prop("StuckTime")
        ctrl.set_editor_property("StuckTime", 2.0)  # (#2355: a stuck spear waits through the picture below, which can take longer
        # than a short flight, its 0.35 s stick and the reel back; restored after it)
        yield from key("LeftMouseButton", .03)
        if prop("Asks") == asked:  # (an injected click is sometimes lost: as test_saber.py)
            result["injectedClickRetries"] = 1
            yield from key("LeftMouseButton", .03)
        if prop("Shots") != 1 or prop("Phase") == 0:
            raise RuntimeError(f"A click must shoot the spear: shots {prop('Shots')}, phase {prop('Phase')}, asks {prop('Asks')}, "
                               f"held {held()} / {prop('Held')}, fired {prop('FiredAt')}, catch {prop('Catch')}")
        refused = ctrl.call_method("Shoot")
        refused = refused[0] if isinstance(refused, tuple) else refused
        track = {"maxGap": 0.0, "phases": [], "wetSpeeds": [], "drySpeeds": []}
        fishing = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, FISHING))

        def sample():
            p, ph = prop("P"), prop("Phase")
            gap = (p - gun.get_actor_location()).length()
            track["maxGap"] = max(track["maxGap"], round(gap, 1))
            if not track["phases"] or track["phases"][-1] != ph:
                track["phases"].append(ph)
            if ph == 1:
                wet = ctrl.call_method("Wet", (p,))
                (track["wetSpeeds"] if (wet[0] if isinstance(wet, tuple) else wet) else track["drySpeeds"]).append(round(prop("Vel").length()))
        yield from frames(.12)
        line_shown = not prop("Line").get_editor_property("hidden")
        yield from photo("shot")
        sample()
        ctrl.set_editor_property("StuckTime", stuck_time)
        yield from until_ready(6, sample)
        flown = {"step": "shot", "refusedSecond": not bool(refused), "lineShown": line_shown, "track": track,
                 "sticks": prop("Sticks"), "lastStick": xyz(prop("LastStick")), "wets": prop("Wets"),
                 "docked": spear.get_attach_parent_actor() == gun, "lineHidden": prop("Line").get_editor_property("hidden")}
        flown["wetSpeeds"] = track["wetSpeeds"][:3] + track["wetSpeeds"][-3:]
        wet_at = ctrl.call_method("Wet", (prop("LastStick") + u.Vector(0, 0, 3),))
        flown["stuckUnderWater"] = bool(wet_at[0] if isinstance(wet_at, tuple) else wet_at)
        flown["drySpeeds"] = track["drySpeeds"][:3]
        del track["wetSpeeds"], track["drySpeeds"]
        result["play"].append(flown)
        if not flown["refusedSecond"] or not line_shown or not flown["docked"] or not flown["lineHidden"] or 3 not in track["phases"] \
                or track["maxGap"] > C["harpoon"]["line"] + 150:
            raise RuntimeError(f"The spear must fly on its line and be reeled back into the gun: {flown}")

        # 3b. #3299: the solid traces branch on IsValid before reading the hit part's material: a part without one is a hit,
        # and the river's surface is still passed (the harpoon's SolidHit and the rifle's ShotHit, whose controller is in the map)
        rifle, = u.GameplayStatics.get_all_actors_with_tag(game, "rifle:controller")
        bare_box, = u.GameplayStatics.get_all_actors_with_tag(game, BARE_TAG)
        at = bare_box.get_actor_location()
        span = (at - u.Vector(300, 0, 0), at + u.Vector(300, 0, 0))
        solid, shot = ctrl.call_method("SolidHit", span), rifle.call_method("ShotHit", span)
        bare_row = {"step": "bare part", "harpoon": [bool(solid[0]), xyz(solid[2])], "rifle": [bool(shot[0]), xyz(shot[1])],
                    "rifleOnBox": shot[4] == bare_box.collision_component, "box": xyz(at)}
        if prop("Sticks") > 0:
            bed = prop("LastStick")
            down = (bed + u.Vector(0, 0, 200), bed - u.Vector(0, 0, 50))
            solid, shot = ctrl.call_method("SolidHit", down), rifle.call_method("ShotHit", down)

            def under(point):
                wet = ctrl.call_method("Wet", (point + u.Vector(0, 0, 3),))
                return bool(wet[0] if isinstance(wet, tuple) else wet)
            bare_row["river"] = {"bed": xyz(bed), "harpoon": xyz(solid[2]), "rifle": xyz(shot[1]),
                                 "under": [under(solid[2]), under(shot[1])], "hit": [bool(solid[0]), bool(shot[0])]}
        result["play"].append(bare_row)
        river = bare_row.get("river", {"under": [True, True], "hit": [True, True]})
        if not bare_row["harpoon"][0] or not bare_row["rifle"][0] or not bare_row["rifleOnBox"] \
                or abs(bare_row["harpoon"][1][0] - (at.x - BARE_HALF)) > 2 or not all(river["hit"]) or not all(river["under"]):
            raise RuntimeError(f"A part without a material must be a hit, and the river's surface passed: {bare_row}")

        # 4. a fish struck: hover 2.5 m over the nearest fish shown and put the spear on a course through it
        fish_actors = list(fishing.get_editor_property("FishActors")) if fishing else []
        if not fish_actors:
            fishing.call_method("FindFish")
            fish_actors = list(fishing.get_editor_property("FishActors"))
        shown = [(i, f) for i, f in enumerate(fish_actors) if f and f.get_component_by_class(u.StaticMeshComponent).is_visible()]
        if not shown:
            raise RuntimeError("No river fish shown to strike")
        i, fish = min(shown, key=lambda p: (p[1].get_actor_location() - stand).length())
        target = fish.get_actor_location()
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FLYING)
        pawn.set_actor_location(target + u.Vector(0, 0, 250 + half), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.5)
        look_at(target)
        yield from frames(.3)
        kept_before = sum(1 for k in fishing.get_editor_property("KeptUsed") if k)
        catches = fishing.get_editor_property("Catches")
        word = str(fishing.get_editor_property("SpeciesWord")[fishing.get_editor_property("FishSpecies")[i]])
        fish_cm = int(fishing.get_editor_property("FishCm")[i])
        counted_before, card_before = counters(), card("fish:" + word)
        down = (target - player.player_camera_manager.get_camera_location()).normal()
        ctrl.set_editor_property("P", target - down * (C["harpoon"]["spear"] + 200))
        ctrl.set_editor_property("Vel", down * C["harpoon"]["speed"])
        ctrl.set_editor_property("PT", 0.0)
        spear.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        ctrl.set_editor_property("Phase", 1)
        while prop("Phase") == 1:
            yield from wait("the spear's strike")
        struck = {"step": "strike", "fish": i, "target": xyz(target), "hits": prop("Hits"), "catch": prop("Catch"),
                  "carriedShown": not prop("Carried").get_editor_property("hidden"), "fishHidden": not fish.get_component_by_class(u.StaticMeshComponent).is_visible(),
                  "cm": prop("LastCatchCm")}
        result["play"].append(struck)
        if struck["hits"] != 1 or struck["catch"] != i or not struck["carriedShown"] or not struck["fishHidden"]:
            raise RuntimeError(f"The spear must strike the fish and bring it back: {struck}")
        reel = prop("Reel")
        ctrl.set_editor_property("Reel", 60.0)  # (for the picture only: the spear comes back at 14 m/s)
        yield from frames(.15)
        yield from photo("fish-on-spear")
        ctrl.set_editor_property("Reel", reel)
        yield from until_ready(4)
        kept_after = sum(1 for k in fishing.get_editor_property("KeptUsed") if k)
        landed = {"step": "landed", "landings": prop("Landings"), "kept": kept_after - kept_before, "catches": fishing.get_editor_property("Catches") - catches,
                  "notice": str(fishing.get_editor_property("Notice")), "carriedHidden": prop("Carried").get_editor_property("hidden"), "held": held()}
        result["play"].append(landed)
        if landed["landings"] != 1 or landed["kept"] != 1 or landed["catches"] != 1 or not landed["notice"].startswith("Du harpunerade en ") \
                or not landed["carriedHidden"] or held() != index:
            raise RuntimeError(f"Back in the gun the fish must lie at the player's feet as a catch: {landed}")
        # #2355: counted as the rod's catch (main.js onCatch)
        counted, after = counters(), card("fish:" + word)
        tally = {"step": "counted", "species": word, "cm": fish_cm, "card": list(after), "cardBefore": list(card_before),
                 "fishCaught": counted.get("fishCaught", 0) - counted_before.get("fishCaught", 0),
                 "bySpecies": counted.get("fishBySpecies." + word, 0) - counted_before.get("fishBySpecies." + word, 0),
                 "quest": {k: v for k, v in counted.items() if k.startswith("fishQuest.")}}
        result["play"].append(tally)
        if tally["fishCaught"] != 1 or tally["bySpecies"] != 1 or not after[0] or after[1] != card_before[1] + 1 \
                or after[2] != max(card_before[2], fish_cm) or tally["quest"].get("fishQuest.rod", 0) < 1 or tally["quest"].get("fishQuest.catch", 0) < 1:
            raise RuntimeError(f"A harpooned fish must count as the rod's catch: statistics, Djurbok card and the quest: {tally}")
        tally["page"] = yield from book_page("bestiary-card", "fish:" + word)
        if f"{fish_cm} cm" not in tally["page"]:
            raise RuntimeError(f"The card's page must show the harpooned length as its longest catch: {tally}")
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        look_at(pawn.get_actor_location() - u.Vector(0, 0, half))
        yield from frames(.4)

        # 4b. #2355: the weekly shark's fin is a target too (Harpoon.collect): with its controller (river_shark.py; it stands at the
        # fin while the shark is up) put on a step of the spear, FishHit picks it (hit.shark round 0.3 m under the controller).
        # Struck, the spear comes back empty; without a room the catch is yours: back in the gun the fin lies at the feet (not in
        # the hand: the gun stays there), the catch is counted (sharkFin, the shark's Djurbok card) with the web's words.
        pawn.set_actor_location(u.Vector(stand.x, stand.y, box["location"][2] + half + 40), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(1.0)
        sharks = u.GameplayStatics.get_all_actors_with_tag(game, "river-shark:controller")
        if len(sharks) != 1:
            raise RuntimeError(f"One shark controller expected, found {len(sharks)}")
        fishing.call_method("SharkFind")
        aim = stand + u.Vector(0, 0, 400)  # (in the air over the shore: no river fish on that step)
        sharks[0].set_actor_location(aim + u.Vector(0, 0, 30), False, True)
        ctrl.call_method("FishHit", (aim - u.Vector(150, 0, 0), aim + u.Vector(150, 0, 0)))
        picked = {"step": "shark target", "best": prop("BestFish"), "k": round(prop("BestK"), 3)}
        sharks[0].set_actor_location(aim + u.Vector(0, 0, 30 + C["harpoon"]["hitShark"] + 20), False, True)
        ctrl.call_method("FishHit", (aim - u.Vector(150, 0, 0), aim + u.Vector(150, 0, 0)))
        picked["missedAbove"] = prop("BestFish")
        result["play"].append(picked)
        if picked["best"] != -2 or abs(picked["k"] - .5) > .01 or picked["missedAbove"] != -1:
            raise RuntimeError(f"The spear's step through the shark's fin must pick the shark, and miss it just out of reach: {picked}")
        fins_before = sum(1 for k in fishing.get_editor_property("FinUsed") if k)
        counted_before, card_before = counters(), card("fish:shark")
        hits = prop("Hits")
        ctrl.set_editor_property("P", player.player_camera_manager.get_camera_location() + u.Vector(0, 0, 300))
        ctrl.call_method("Strike", (-2,))
        speared = {"step": "shark struck", "hits": prop("Hits") - hits, "catch": prop("Catch"), "phase": prop("Phase"),
                   "carriedHidden": prop("Carried").get_editor_property("hidden"), "pending": fishing.get_editor_property("SpearPending")}
        yield from until_ready(4)
        yield from frames(.3)
        used = list(fishing.get_editor_property("FinUsed"))
        fin = next((f for n, f in enumerate(fishing.get_editor_property("Fins")) if used[n]), None)
        counted, after = counters(), card("fish:shark")
        speared.update({"catchAfter": prop("Catch"), "landed": fishing.get_editor_property("SpearLanded"), "fins": sum(1 for k in used if k) - fins_before,
                        "notice": str(fishing.get_editor_property("Notice")), "held": held(),
                        "finUpZ": round(fin.get_actor_up_vector().z, 3) if fin else None,
                        "finFromFeet": round(u.MathLibrary.vector_distance2d(fin.get_actor_location(), pawn.get_actor_location()), 1) if fin else None,
                        "sharkFin": counted.get("sharkFin", 0) - counted_before.get("sharkFin", 0), "card": list(after), "cardBefore": list(card_before)})
        result["play"].append(speared)
        if speared["hits"] != 1 or speared["catch"] != -2 or speared["catchAfter"] != -1 or not speared["pending"] or not speared["carriedHidden"] or speared["landed"] != 1 or speared["fins"] != 1 \
                or speared["notice"] != SHARK["texts"]["speared"] or speared["held"] != index or not fin or fin.get_editor_property("hidden") \
                or speared["finFromFeet"] > 120 or abs(speared["finUpZ"]) > .3 or speared["sharkFin"] != 1 or not after[0] or after[1] != card_before[1] + 1:
            raise RuntimeError(f"A harpooned shark must leave its fin at the feet and count as the shark's catch: {speared}")
        away = fin.get_actor_location() - pawn.get_actor_location()
        away.z = 0
        look_at(fin.get_actor_location() + away.normal() * 90)  # (the gun's placing ghost stands where the view meets the ground)
        yield from frames(.3)
        yield from photo("shark-fin-at-feet")

        # 4c. #2355: the swimmer's attacking shark (river_shark_attack.py in BP_LundenRiverSwim; sharkHunt.target) is a target
        # while it is on its way (AttackPhase 1) with its fin more than half up: 0.3 m under the water line at its place.
        # Struck (SharkHunt.harpooned) it leaves (AttackPhase 2) with attack.again's pause; back in the gun its fin lies at the
        # feet as the weekly shark's does (no room asked). Struck again while it leaves: nothing (harpooned() is false).
        swims = u.GameplayStatics.get_all_actors_with_tag(game, "river-swim:local")
        if len(swims) != 1:
            raise RuntimeError(f"One local swim actor expected, found {len(swims)}")
        swim = swims[0]
        swim.set_editor_property("AttackTest", False)

        def hunter(show):
            swim.set_editor_property("AttackPhase", 1)
            swim.set_editor_property("AttackShow", show)
            swim.set_editor_property("AttackPos", aim + u.Vector(0, 0, 30))
        sharks[0].set_actor_location(aim + u.Vector(0, 0, 30 + C["harpoon"]["hitShark"] + 400), False, True)  # (the weekly one out of reach)
        hunter(1.0)
        ctrl.call_method("FishHit", (aim - u.Vector(150, 0, 0), aim + u.Vector(150, 0, 0)))
        aimed = {"step": "attacking shark target", "best": prop("BestFish"), "k": round(prop("BestK"), 3)}
        hunter(0.4)
        ctrl.call_method("FishHit", (aim - u.Vector(150, 0, 0), aim + u.Vector(150, 0, 0)))
        aimed["lowFin"] = prop("BestFish")
        swim.set_editor_property("AttackPhase", 0)
        swim.set_editor_property("AttackShow", 1.0)
        ctrl.call_method("FishHit", (aim - u.Vector(150, 0, 0), aim + u.Vector(150, 0, 0)))
        aimed["idle"] = prop("BestFish")
        result["play"].append(aimed)
        if aimed["best"] != -3 or abs(aimed["k"] - .5) > .01 or aimed["lowFin"] != -1 or aimed["idle"] != -1:
            raise RuntimeError(f"The spear's step through the attacking shark's fin must pick it only on its way with the fin up: {aimed}")
        fins_before = sum(1 for k in fishing.get_editor_property("FinUsed") if k)
        counted_before, card_before = counters(), card("fish:shark")
        hits, landed_before, hunters = prop("Hits"), fishing.get_editor_property("SpearLanded"), prop("HunterHits")
        hunter(1.0)
        ctrl.set_editor_property("P", player.player_camera_manager.get_camera_location() + u.Vector(0, 0, 300))
        ctrl.call_method("Strike", (-3,))
        ended = {"step": "attacking shark struck", "hits": prop("Hits") - hits, "catch": prop("Catch"), "phase": prop("Phase"),
                 "hunterHits": prop("HunterHits") - hunters, "attackPhase": swim.get_editor_property("AttackPhase"),
                 "cool": swim.get_editor_property("AttackCool"), "carriedHidden": prop("Carried").get_editor_property("hidden")}
        yield from until_ready(4)
        yield from frames(.3)
        used = list(fishing.get_editor_property("FinUsed"))
        counted, after = counters(), card("fish:shark")
        ended.update({"catchAfter": prop("Catch"), "landed": fishing.get_editor_property("SpearLanded") - landed_before,
                      "fins": sum(1 for k in used if k) - fins_before, "notice": str(fishing.get_editor_property("Notice")), "held": held(),
                      "sharkFin": counted.get("sharkFin", 0) - counted_before.get("sharkFin", 0), "card": list(after), "cardBefore": list(card_before),
                      "attackPhaseAfter": swim.get_editor_property("AttackPhase")})
        result["play"].append(ended)
        if ended["hits"] != 1 or ended["catch"] != -3 or ended["phase"] != 3 or ended["hunterHits"] != 1 or ended["attackPhase"] != 2 \
                or abs(ended["cool"] - SHARK["attack"]["again"]) > 1e-3 or not ended["carriedHidden"] or ended["catchAfter"] != -1 \
                or ended["landed"] != 1 or ended["fins"] != 1 or ended["notice"] != SHARK["texts"]["speared"] or ended["held"] != index \
                or ended["sharkFin"] != 1 or after[1] != card_before[1] + 1 or ended["attackPhaseAfter"] == 1:
            raise RuntimeError(f"A harpooned attacking shark must end the attack and leave its fin at the feet: {ended}")
        hits, hunters, landed_before = prop("Hits"), prop("HunterHits"), fishing.get_editor_property("SpearLanded")
        swim.set_editor_property("AttackPhase", 2)
        ctrl.call_method("Strike", (-3,))
        late = {"step": "attacking shark already leaving", "hits": prop("Hits") - hits, "catch": prop("Catch"),
                "hunterHits": prop("HunterHits") - hunters}
        yield from until_ready(4)
        late["landed"] = fishing.get_editor_property("SpearLanded") - landed_before
        result["play"].append(late)
        if late["hits"] != 1 or late["catch"] != -1 or late["hunterHits"] != 0 or late["landed"] != 0:
            raise RuntimeError(f"A spear meeting the attacking shark after the attack must bring nothing: {late}")
        yield from photo("attacking-shark-fin-at-feet")

        # 4d. #3343: the room's verdict (Harpoon.landed). The launcher's table is this script now (rows injected into the
        # player's shared-room component): joined and no answer yet, the spear back in the gun waits; the launcher's slip
        # (`rf-verdict <seq> <fish> 0`: the room lists that fish as somebody else's catch) then says "Fisken slet sig från
        # harpunen" and lays nothing.
        room = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenSharedRoom_C"][0]
        u.SystemLibrary.clear_timer(room, "RefreshShared")
        header = "1\tX\t10\t10\t7\t"
        fish_actors = list(fishing.get_editor_property("FishActors"))
        shown = [j for j, f in enumerate(fish_actors) if f and f.get_component_by_class(u.StaticMeshComponent).is_visible()]
        j = shown[0]
        room.call_method("ReceiveShared", (f"{header}\nrfg\nrf-verdict\t5\t{(j + 1) % 18}\t1",))
        kept_before = sum(1 for k in fishing.get_editor_property("KeptUsed") if k)
        landings, catches = prop("Landings"), fishing.get_editor_property("Catches")
        ctrl.set_editor_property("P", ctrl.call_method("MuzzleAt"))  # (back at once: the wait runs from the strike)
        ctrl.call_method("Strike", (j,))
        yield from until_ready(4)
        yield from frames(.3)
        waiting = {"step": "waits for the room", "waiting": prop("Waiting"), "catch": prop("Catch"), "seen": prop("VerdictSeen"),
                   "landings": prop("Landings") - landings}
        room.call_method("ReceiveShared", (f"{header}\nrfg\nrf-verdict\t6\t{j}\t0",))
        yield from frames(.3)
        slipped = {"step": "slip", "waiting": prop("Waiting"), "catch": prop("Catch"), "slips": prop("Slips"),
                   "notice": str(fishing.get_editor_property("Notice")), "landings": prop("Landings") - landings,
                   "kept": sum(1 for k in fishing.get_editor_property("KeptUsed") if k) - kept_before,
                   "catches": fishing.get_editor_property("Catches") - catches}
        result["play"] += [waiting, slipped]
        if not waiting["waiting"] or waiting["catch"] != j or waiting["seen"] != 5 or waiting["landings"] != 0 \
                or slipped["waiting"] or slipped["catch"] != -1 or slipped["slips"] != 1 or slipped["notice"] != C["texts"]["lost"] \
                or slipped["kept"] != 0 or slipped["catches"] != 0 or slipped["landings"] != 1:
            raise RuntimeError(f"Joined, the catch must wait for the room and a slip lay nothing: {waiting} {slipped}")
        # the room believed the next one (rf-verdict 1): laid as before
        k2 = shown[1]
        ctrl.set_editor_property("P", ctrl.call_method("MuzzleAt"))
        ctrl.call_method("Strike", (k2,))
        room.call_method("ReceiveShared", (f"{header}\nrfg\nrf-verdict\t7\t{k2}\t1",))
        yield from until_ready(4)
        yield from frames(.3)
        believed = {"step": "believed", "waiting": prop("Waiting"), "slips": prop("Slips"),
                    "kept": sum(1 for k in fishing.get_editor_property("KeptUsed") if k) - kept_before,
                    "notice": str(fishing.get_editor_property("Notice"))}
        result["play"].append(believed)
        if believed["waiting"] or believed["slips"] != 1 or believed["kept"] != 1 or not believed["notice"].endswith(C["texts"]["feet"]):
            raise RuntimeError(f"A catch the room believed must lie at the feet: {believed}")
        room.call_method("ReceiveShared", ("1\t\t-1\t-1\t7\t",))  # offline again: believed at once

        # 4e. #3343: a swimmer's catch lies ashore (Fishing.spearSpot): in the river over a fish, swimming, the catch is laid
        # on the dry exit across their side of the river and the words say so
        k3 = [x for x in shown if x not in (j, k2)][0]
        over = fish_actors[k3].get_actor_location()
        _, _, water_z = fishing.call_method("RiverProject", (over,))
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_FALLING)
        pawn.set_actor_location(u.Vector(over.x, over.y, water_z + half + 20), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(2.0)
        swimming = swim.get_editor_property("Phase")
        ctrl.set_editor_property("P", ctrl.call_method("MuzzleAt"))
        ctrl.call_method("Strike", (k3,))
        yield from until_ready(4)
        yield from frames(.3)
        spot = prop("SpotAt")
        kept = list(fishing.get_editor_property("Kept"))[fishing.get_editor_property("KeepIndex")]
        ashore = {"step": "swimmer's catch ashore", "swimPhase": swimming, "ashore": prop("SpotAshore"), "ashores": prop("Ashores"),
                  "spot": xyz(spot), "kept": xyz(kept.get_actor_location()), "pawn": xyz(pawn.get_actor_location()),
                  "notice": str(fishing.get_editor_property("Notice"))}
        ashore["away"] = round(((spot - pawn.get_actor_location()) * u.Vector(1, 1, 0)).length(), 1)
        result["play"].append(ashore)
        if swimming == 0 or not ashore["ashore"] or ashore["ashores"] != 1 or (kept.get_actor_location() - spot).length() > 1 \
                or not ashore["notice"].endswith(C["texts"]["shore"]) or ashore["away"] > C["harpoon"]["bank"] + 2000:
            raise RuntimeError(f"A swimmer's harpooned fish must lie on the bank: {ashore}")
        look_at(spot)
        yield from frames(.3)
        yield from photo("swimmer-catch-ashore")

        # 5. back to the box: E at its home puts it back, E on the lid shuts it
        pawn.set_actor_location(u.Vector(stand.x, stand.y, box["location"][2] + half + 40), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(1.0)
        look_at(home.translation)
        yield from frames(.3)
        yield from key("E", .4)
        back = {"step": "put back", "held": held(), "puts": prop("Puts"), "at": xyz(gun.get_actor_location())}
        result["play"].append(back)
        if held() != -1 or prop("Puts") != 1 or (gun.get_actor_location() - home.translation).length() > 1:
            raise RuntimeError(f"E at its home must put the gun back in the box: {back}")
        pick = [a for a in lid.get_attached_actors() if any(str(t).startswith("storage-use:") for t in a.tags)]
        look_at(pick[0].get_actor_location() if pick else centre)
        yield from frames(.3)
        yield from key("E", 1.0)
        closed = {"step": "shut again", "lidOpen": lid.get_editor_property("TargetOpen"), "gunHidden": gun.get_editor_property("hidden"),
                  "pickCollides": prop("GunPick").get_actor_enable_collision()}
        result["play"].append(closed)
        if closed["lidOpen"] or not closed["gunHidden"] or closed["pickCollides"]:
            raise RuntimeError(f"E on the open lid must shut it over the gun: {closed}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_HARPOON_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
        actors.destroy_actor(bare)
