"""Verify the indoor cat behind L1007's doors in the composed game world (#2655).

The player character stands on one side of a real door and the door's own interactable opens it (the use the E key
runs), so BP_LundenIndoorCat hears the change as the game does. For each scene in indoor-cats-scenes.json (shared with
the web capture, indoor-cats-web.cjs) the draws are pinned to the scene's set and spot: the cat must stand on the spot the
web's placement gave for that door and side, with the clip that goes with it, and is photographed from the player's eye.
A sleeper wakes with a stretch when the player comes within CAT_REST.wake and then sits and washes; a cat left alone walks
off (on furniture it turns away where it is) and is gone. Unpinned, the rest plan follows the sky (evening: the bed,
overcast day: a radiator, sun: the month and hour's sun patch, no rest: the floor) and a reopened door moves or loses it.

#2937: Miele (her painted tabby maps as the coat master's BaseColorTexture, her name, mieleLock until she has walked off, MieleDaily's extra chance
until she is seen that day) and kittens (KITTEN.chance, their own model, max(furniture, KITTEN.furniture) up on furniture,
a game on the spot after KITTEN.every s, a KITTEN.run times quicker walk off).

#2938: meowing and the fish finger; purring (a pat, after the fish, renewed in the arms), the stretch on waking and before the
tail goes up, the tail straight up (standing, turning on the spot; walking off), the flank wash and the tail round the paws,
and the hurt cat (a Nerf dart through it: it hisses and runs, no pat, no cat behind a door for CAT_HURT.away s).
#2344: the rifle, a wand and the lit lightsaber (their own Blueprints) hurt it the same way, not past it or through the floor.
#2344: a raw caught fish held out in the hand lures it (lure_checks).
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import player_view  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402
import cat_fur_check  # noqa: E402

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/IndoorCats2655"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)
WALK, LOOK, WASH, SLEEP, EAT = range(5)  # #2938: Eat
PLAY_FIRST = 5  # #2937: a kitten's three games
STRETCH, WRAP, FLANK, WALK_TAIL, STAND_TAIL = range(8, 13)  # #2938: the small motions
HOB = "/Game/Lunden/Kitchen/BP_LundenHob.BP_LundenHob_C"


def today_key():
    t = time.localtime()
    return t.tm_year * 10000 + t.tm_mon * 100 + t.tm_mday


def xyz(p):
    return [round(p.x, 2), round(p.y, 2), round(p.z, 2)]


@u.AutomationScheduler.add_latent_command
def indoor_cats():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["indoorCats"]
    scenes = json.loads((TESTS / "indoor-cats-scenes.json").read_text(encoding="utf-8"))
    doors = {d["id"]: (i, d) for i, d in enumerate(spec["doors"])}
    result = {"engine": u.SystemLibrary.get_engine_version(), "models": len(spec["cats"]), "doors": len(spec["doors"]),
              "spots": len(spec["spots"]["cm"]), "scenes": {}}
    start_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not start_world:
        raise RuntimeError("The composed world is required")
    authored_sky, = u.GameplayStatics.get_all_actors_of_class(start_world, u.load_class(None, SKY))
    authored_sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Month": 7, "Day": 15, "TimeScale": 0.0,
                                       "Rain": 0.0, "Snow": 0.0, "Wet": 0.0, "WeatherOvercast": 0.0})
    saved = save_isolation.isolate()
    until = time.monotonic() + 780

    def wait():
        if time.monotonic() > until:
            raise RuntimeError("Timed out in the indoor cat game test")
        yield

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat"):
                break
            yield from wait()
        sky, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        control = pawn.get_controller()
        cat, = u.GameplayStatics.get_all_actors_with_tag(game, "indoor-cat")
        figures = cat.get_editor_property("FigureActors")
        clip_count = len(spec["kitten"]["clipNames"])
        if len(figures) != len(spec["cats"]) or len(cat.get_editor_property("AllClips")) != len(spec["cats"]) * clip_count:
            raise RuntimeError("Every breed and coat needs its model and clips")
        miele_at = spec["mieleIndex"]
        for f, row in zip(figures, spec["cats"], strict=True):
            mesh = f.skeletal_mesh_component
            if not all(mesh.get_material(i).get_base_material().get_name() == "M_OutdoorCatCoat" for i in range(mesh.get_num_materials())):
                raise RuntimeError(f"{row['name']}'s mesh must draw the exported coat colours")
            if row.get("miele"):  # #2937: her coat and tail draw the painted tabby maps (the glTF master's BaseColorTexture)
                maps = [mesh.get_material(i).get_texture_parameter_value("BaseColorTexture") for i in range(mesh.get_num_materials())]
                maps = sorted({m.get_name() for m in maps if m and not m.get_path_name().startswith("/Engine/")})
                if len(maps) < 2:
                    raise RuntimeError(f"Miele must draw her two tabby maps, found {maps}")
                result["mieleMaps"] = maps
            result.setdefault("fur", {})[row["name"]] = cat_fur_check.check(mesh, row["fur"], row["name"])  # #2921
            if not f.actor_has_tag("cat-coat:" + row["coat"]):
                raise RuntimeError(f"{row['name']} must keep its breed and coat")

        def game_time():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = game_time() + seconds
            while game_time() < end:
                yield from wait()

        def get(name):
            return cat.get_editor_property(name)

        def door_actor(door_id):
            found = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + door_id)
            if len(found) != 1:
                raise RuntimeError(f"Expected one interactable for {door_id}, found {len(found)}")
            return found[0]

        def stand(at, look_at=None):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(at.x, at.y, at.z + half + 5), False, True)
            pawn.character_movement.stop_movement_immediately()
            if look_at is not None:
                camera = control.player_camera_manager
                control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), look_at))

        def door_side(door_id, side, cm=90):
            _, d = doors[door_id]
            c, n = d["centreCm"], d["normal"]
            sign = 1 if side == 0 else -1
            return u.Vector(c[0] + n[0] * cm * sign, c[1] + n[1] * cm * sign, c[2])

        def open_from(door_id, side, kitten=False, miele=False, **force):
            """Close the door, stand on `side`, then open it with its own interactable (as E does)."""
            leaf = door_actor(door_id)
            leaf.call_method("CloseDoor")
            yield from frames(0.2)
            stand(door_side(door_id, side))
            yield from frames(0.3)
            cat.set_editor_properties({"ForceRoll": force.get("roll", -1.0), "ForceSet": force.get("set", -1),
                                       "ForceSpot": force.get("spot", -1), "ForceFigure": force.get("figure", -1),
                                       "ForceKitten": kitten, "ForceMiele": miele})
            leaf.call_method("OpenDoor")
            yield from frames(0.4)
            cat.set_editor_property("TailWait", 99.0)  # (#2938: no tail raised in the middle of a check)

        def set_sky(hour, month, overcast=0.0):
            sky.set_editor_properties({"Hour": hour, "Month": month, "Day": 15, "Rain": 0.0, "Snow": 0.0, "WeatherOvercast": overcast})

        def reset():
            if get("Visible"):
                cat.call_method("HideCat")
            cat.set_editor_properties({"ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1, "ForceKitten": False,
                                       "ForceMiele": False, "MieleLock": False, "PlayWait": 99.0,
                                       "KittenChance": 0.0})  # (a pinned grown cat stays grown; the kitten checks set their own)

        def freest(sitting):
            """(cm, direction): the freest of 16 directions on the cat's floor (a Visibility trace 15 cm up)."""
            def free(a):
                d = u.Vector(math.cos(a), math.sin(a), 0)
                start = sitting + u.Vector(0, 0, 15)
                hit = u.SystemLibrary.line_trace_single(game, start, start + d * 400, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                                        u.DrawDebugTrace.NONE, True)
                hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
                parts = hit.to_tuple() if hit else None
                return (float(parts[3]) if parts and parts[0] else 400.0), d
            return max((free(k * math.pi / 8) for k in range(16)), key=lambda r: r[0])

        def figure():
            return figures[get("Figure")]

        def photograph(name, target):
            camera = control.player_camera_manager
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
            yield from frames(0.4)
            if not RHI:
                return None
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected_shot = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait()
            view = camera.get_camera_rotation()
            size = viewport_capture.verify(path, expected_shot)
            return {"size": size, "eyeCm": xyz(camera.get_camera_location()), "yaw": view.yaw, "pitch": view.pitch,
                    "horizontalFov": player_view.horizontal_fov(camera, *size[:2])}

        def need(ok, what, **seen):
            if not ok:
                raise RuntimeError(f"{what}: {seen}")

        def stat_counters():
            """#3183: the player's stats slot (BPC_LundenStats.LoadStats) as {counter: value}."""
            stats = next(c for c in control.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenStats_C")
            return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}

        def miele_checks(sc):
            """#2937: her name and lock, the lock opening once she has walked off, and MieleDaily's extra chance.
            #3183: found she bursts into hearts, says "Du hittade Miele!" (then "Miele igen!") and counts `miele` in the stats;
            MieleDaily's day is kept in the stats slot and read back."""
            weights = [float(w) for w in get("Weights")]
            only = [0.0] * miele_at + [1.0] * (len(weights) - miele_at)  # (every draw gives her)
            without = weights[:miele_at] + [weights[miele_at - 1]] * (len(weights) - miele_at)  # (no draw gives her)
            out = {}
            reset()
            cat.set_editor_properties({"Weights": only, "DailyKey": today_key(), "DailySeen": False, "DailyCats": 0})
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=sc["set"], spot=sc["spot"])  # (#3190: the scene's spot, seen from the doorway)
            need(get("Figure") == miele_at and get("IsMiele") and get("MieleLock") and get("CatName") == spec["miele"]["name"],
                 "a draw of Miele", figure=get("Figure"), name=get("CatName"), lock=get("MieleLock"))
            before, bursts, finds = stat_counters(), get("HeartBursts"), get("MieleFinds")
            stand(door_side(sc["door"], sc["side"], scenes["eyeFromDoorCm"]), figure().get_actor_location() + u.Vector(0, 0, 18))
            yield from frames(0.4)
            need(get("MieleSeen") and get("DailySeen"), "Miele in view in the doorway counts as seen", seen=get("MieleSeen"))
            out["named"] = get("CatName")
            # #3183: Miele found
            shot = yield from photograph("miele-found", figure().get_actor_location() + u.Vector(0, 0, 25))
            after = stat_counters()
            need(get("HeartBursts") == bursts + 1 and get("MieleFinds") == finds + 1, "found she bursts into hearts", bursts=get("HeartBursts") - bursts,
                 finds=get("MieleFinds") - finds)
            need(after.get("miele", 0) == before.get("miele", 0) + 1 and get("MieleAgain") == (before.get("miele", 0) > 0),
                 "Miele found counts `miele` once", before=before.get("miele"), after=after.get("miele"), again=get("MieleAgain"))
            need(after.get("mieleDay.day") == today_key() and after.get("mieleDay.seen") == 1, "MieleDaily's day is kept in the stats",
                 day=after.get("mieleDay.day"), seen=after.get("mieleDay.seen"))
            cat.set_editor_properties({"DailyLoaded": False, "DailySeen": False, "DailyCats": 5, "DailyKey": 0})
            cat.call_method("LoadDaily")
            need(get("DailySeen") and get("DailyKey") == today_key(), "MieleDaily is read back from the stats (a restart)",
                 seen=get("DailySeen"), key=get("DailyKey"))
            out["found"] = {"again": get("MieleAgain"), "miele": after.get("miele"), "mieleDay": [after.get(k) for k in
                            ("mieleDay.day", "mieleDay.cats", "mieleDay.seen")], **({"shot": shot} if shot else {})}
            # gone behind the reopened door (not walked off): still out, so a draw of her gives a huskatt
            yield from open_from(sc["door"], sc["side"], roll=0.1, set=0)
            need(not get("Visible") and get("MieleLock"), "Miele vanished behind the door keeps her lock", lock=get("MieleLock"))
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=0)
            need(get("Visible") and get("Figure") < spec["huskattCount"] and not get("IsMiele"), "while she is out a draw of her is a huskatt",
                 figure=get("Figure"))
            out["lockedGives"] = spec["cats"][get("Figure")]["name"]
            # walked off: she may come again
            reset()
            cat.set_editor_properties({"Weights": only})
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=0)
            cat.set_editor_property("Ignored", spec["ignoredSeconds"])
            end = game_time() + 15
            fading = None
            while get("Visible") and game_time() < end:
                yield from frames(0.05)
                if fading is None and get("FadeOn") and 0.2 < get("FadeNow") < 0.8:  # #3192: half faded, on its fading coat
                    mesh = figure().skeletal_mesh_component
                    mats = [mesh.get_material(i) for i in range(mesh.get_num_materials())]
                    need(all(isinstance(m, u.MaterialInstanceDynamic) and m.get_base_material().get_name() == "M_LundenCatFade" for m in mats)
                         and abs(mats[0].get_scalar_parameter_value("CatFade") - get("FadeNow")) < 0.05, "the walk off fades the coat",
                         mats=[m.get_name() for m in mats], fade=get("FadeNow"))
                    fading = {"fade": round(get("FadeNow"), 2), "slots": len(mats)}
                    shot = yield from photograph("cat-fade", figure().get_actor_location() + u.Vector(0, 0, 18))
                    if shot:
                        fading["shot"] = shot
            need(not get("Visible") and not get("MieleLock"), "Miele walked off opens her lock", lock=get("MieleLock"))
            mesh = figure().skeletal_mesh_component
            need(fading and not get("FadeOn") and get("FadeNow") == 1.0
                 and mesh.get_material(0).get_base_material().get_name() == "M_OutdoorCatCoat", "faded out, then its own coat again",
                 fading=fading, base=mesh.get_material(0).get_base_material().get_name())
            out["fade"] = fading
            # MieleDaily: the day's k-th other cat; clamp((k - grace) / (by - grace), 0, 1)
            by = int(spec["miele"]["daily"]["by"])
            daily = []
            for cats_before, seen, want in ((by - 1, False, True), (0, False, False), (by - 1, True, False)):
                reset()
                cat.set_editor_properties({"Weights": without, "DailyKey": today_key(), "DailyCats": cats_before, "DailySeen": seen})
                yield from open_from(sc["door"], sc["side"], roll=0.0, set=0)
                got = get("Figure") == miele_at
                after = get("DailyCats")
                need(got == want and after == cats_before + (0 if got or seen else 1), "MieleDaily", before=cats_before, seen=seen, got=got,
                     after=after, extra=get("Extra"))
                daily.append({"catsBefore": cats_before, "seenToday": seen, "miele": got, "extra": round(get("Extra"), 3)})
            out["daily"] = daily
            reset()
            cat.set_editor_properties({"Weights": weights, "DailyCats": 0, "DailySeen": False})
            return out

        def kitten_checks(sc):
            """#2937: KITTEN.chance, never Miele, its furniture chance, a game on the spot and its name."""
            out = {}
            chair = next(x for x in scenes["scenes"] if x["file"] == "chair-sit")
            for chance, want in ((1.0, True), (0.0, False)):
                reset()
                cat.set_editor_property("KittenChance", chance)
                yield from open_from(sc["door"], sc["side"], roll=0.0, set=0, figure=2)
                need(get("IsKitten") == want and get("Figure") == (spec["kittenOf"][2] if want else 2), "KITTEN.chance", chance=chance,
                     figure=get("Figure"))
                if want:
                    name = get("CatName")
                    need(name in spec["kitten"]["names"] or (name.startswith("Lilla ") and name[6:] in spec["names"]), "a kitten name", name=name)
                    out["name"] = name
            cat.set_editor_property("KittenChance", spec["kitten"]["chance"])
            reset()
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=0, kitten=True, miele=True)
            need(get("Figure") == miele_at and not get("IsKitten"), "Miele is always grown", figure=get("Figure"))
            # up on furniture: max(CAT_FURNITURE.chance, KITTEN.furniture) for a kitten-to-be, the furniture chance otherwise
            cat.set_editor_properties({"FurnitureChance": 0.0001, "KittenFurniture": 1.0, "RestChance": 0.0})
            ups = {}
            for kitten in (True, False):
                reset()
                yield from open_from(chair["door"], chair["side"], roll=0.0, figure=2, kitten=kitten)
                ups["kitten" if kitten else "grown"] = get("LastSet")
            need(ups == {"kitten": 1, "grown": 0}, "a kitten goes up on the furniture more often", sets=ups)
            out["furnitureSet"] = ups
            cat.set_editor_properties({"FurnitureChance": spec["chances"]["furniture"], "KittenFurniture": spec["kitten"]["furniture"],
                                       "RestChance": spec["chances"]["rest"]})
            # a game on the spot after its wait, KITTEN.play s, then back to the sitting blocks
            reset()
            room = next(x for x in scenes["scenes"] if x["file"] == "miele-floor")  # (a floor spot well in view from the door)
            yield from open_from(room["door"], room["side"], roll=0.0, set=0, spot=room["spot"], figure=2, kitten=True)
            plays = get("Plays")
            at = figure().get_actor_location()
            stand(door_side(room["door"], room["side"], scenes["eyeFromDoorCm"]))
            cat.set_editor_property("PlayWait", 0.05)
            yield from frames(0.25)
            game = get("Clip")
            need(get("Plays") == plays + 1 and PLAY_FIRST <= game < PLAY_FIRST + 3 and get("PlayT") > 0, "a kitten's game", clip=game)
            shot = yield from photograph("kitten-play", at + u.Vector(0, 0, 10))
            moved = (figure().get_actor_location() - at).length()
            yield from frames(spec["kitten"]["playSeconds"] + 0.4)
            need(get("PlayT") == 0 and get("Clip") in (WASH, LOOK, WRAP, FLANK) and moved < 1, "after the game it sits again on the spot", clip=get("Clip"),
                 moved=moved)
            wait_s = get("PlayWait")
            need(0 < wait_s <= spec["kitten"]["every"][1], "the next game waits KITTEN.every", wait=wait_s)
            out["play"] = {"clip": spec["kitten"]["clipNames"][game], "nextWaitS": round(wait_s, 2), **({"shot": shot} if shot else {})}
            # #3183: after a pat a kitten pounces at you (KITTEN.pounce), KITTEN.play s facing you, then turns and runs
            need(abs(get("Pounce") - spec["kitten"].get("pounce", 0.5)) < 1e-6, "KITTEN.pounce", pounce=get("Pounce"))
            reset()
            yield from open_from(room["door"], room["side"], roll=0.0, set=0, spot=room["spot"], figure=2, kitten=True)
            stand(door_side(room["door"], room["side"], scenes["eyeFromDoorCm"]), figure().get_actor_location() + u.Vector(0, 0, 10))
            cat.set_editor_properties({"Pounce": 1.0, "PlayWait": 99.0})
            pounces = get("Pounces")
            cat.call_method("Pet")
            cat.set_editor_property("PetT", 0.05)
            yield from frames(0.3)
            at = figure().get_actor_location()
            need(get("Leaving") and get("Pounces") == pounces + 1 and get("PounceT") >= 0 and get("Clip") == PLAY_FIRST,
                 "a kitten pounces after the pat", pounces=get("Pounces") - pounces, t=get("PounceT"), clip=get("Clip"))
            shot = yield from photograph("kitten-pounce", at + u.Vector(0, 0, 10))
            need((figure().get_actor_location() - at).length() < 1, "it pounces on the spot")
            yield from frames(spec["kitten"]["playSeconds"] + 0.6)
            ran = (figure().get_actor_location() - at).length()
            need(get("PounceT") < 0 and (ran > 5 or not get("Visible")) and get("Clip") != PLAY_FIRST, "then it runs off", ran=ran,
                 clip=get("Clip"), t=get("PounceT"))
            out["pounce"] = {"ranCm": round(ran, 1), **({"shot": shot} if shot else {})}
            cat.set_editor_property("Pounce", spec["kitten"].get("pounce", 0.5))
            out["cup"] = yield from cup_checks(room)
            reset()
            return out

        def cup_checks(room):
            """#3183: a kitten walks to a cup standing on its floor and bats it over (src/cat.js updateToy, main.js cat.onTip);
            a grown cat leaves it, a lying cup is left alone, and stood up again it goes over again."""
            coffee = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenCoffee.BP_LundenCoffee_C"))
            cup = coffee.get_editor_property("Cups")[0]
            home = cup.get_actor_location()
            reset()
            yield from open_from(room["door"], room["side"], roll=0.0, set=0, spot=room["spot"], figure=2, kitten=True)
            cat.set_editor_property("PlayWait", 99.0)
            at = figure().get_actor_location()
            eye = door_side(room["door"], room["side"], scenes["eyeFromDoorCm"])
            away = u.Vector(eye.x - at.x, eye.y - at.y, 0)
            on_floor = u.Vector(at.x + away.x / away.length() * 60, at.y + away.y / away.length() * 60, at.z)
            stand(eye, on_floor)

            def put(where):
                cup.set_actor_location_and_rotation(where, u.Rotator(), False, True)
                amounts = list(coffee.get_editor_property("CupAmounts"))
                amounts[0] = 0.5
                coffee.set_editor_property("CupAmounts", amounts)
                cat.set_editor_property("ToyScanT", 0.0)

            def until_tipped(tips, secs=8.0):
                end = game_time() + secs
                while get("Tips") == tips and game_time() < end:
                    yield from frames(0.05)

            tips = get("Tips")
            put(on_floor)
            yield from frames(0.3)
            need(get("ToyPhase") in (1, 2) and get("Tips") == tips, "the cup catches its eye", phase=get("ToyPhase"))
            yield from until_tipped(tips)
            turn, lies = cup.get_actor_rotation(), cup.get_actor_location()
            gap = (figure().get_actor_location() - on_floor).length()
            spills = get("Spills")
            mark = spills[0].get_world_location() if len(spills) == 1 else on_floor
            ahead = u.Vector(mark.x - on_floor.x, mark.y - on_floor.y, 0).length()  # #3311: 12 cm in front, not at the base
            need(get("Tips") == tips + 1 and abs(turn.pitch + 90) < 1 and coffee.get_editor_property("CupAmounts")[0] == 0
                 and 3 < lies.z - on_floor.z < 5 and gap < 30 and len(spills) == 1 and 10 < ahead < 14, "the kitten bats the cup over",
                 tips=get("Tips") - tips, pitch=turn.pitch, lift=lies.z - on_floor.z, gap=gap, spills=len(spills),
                 spillAhead=round(ahead, 1), phase=get("ToyPhase"), clip=get("Clip"))
            shot = yield from photograph("kitten-cup", on_floor + u.Vector(0, 0, 8))
            yield from frames(0.8)
            cat.set_editor_property("ToyScanT", 0.0)  # (no wait for KITTEN.look: a lying cup is not looked at again)
            yield from frames(0.4)
            need(get("ToyPhase") == 0 and get("Tips") == tips + 1, "a lying cup is left alone", phase=get("ToyPhase"))
            put(figure().get_actor_location() + u.Vector(away.x / away.length() * 60, away.y / away.length() * 60, 0))
            yield from until_tipped(tips + 1)
            need(get("Tips") == tips + 2, "stood up again it goes over again", tips=get("Tips") - tips, phase=get("ToyPhase"))
            reset()
            yield from open_from(room["door"], room["side"], roll=0.0, set=0, spot=room["spot"], figure=2)
            put(on_floor)
            yield from frames(1.0)
            need(get("ToyPhase") == 0 and get("Tips") == tips + 2 and abs(cup.get_actor_rotation().pitch) < 1, "a grown cat leaves cups alone",
                 phase=get("ToyPhase"))
            cup.set_actor_location_and_rotation(home, u.Rotator(), False, True)
            coffee.set_editor_property("CupAmounts", [0.0] * len(coffee.get_editor_property("CupAmounts")))
            return {"gapCm": round(gap, 1), "pitch": round(turn.pitch, 1), **({"shot": shot} if shot else {})}

        def weapon_checks(sc):
            """#2344: the gun, the lightsaber and a wand (their own Blueprints' shots) hurt the cat as the dart does, once per
            flight; a shot past it, or at it through the floor, does not."""
            def controller(tag):
                found, = u.GameplayStatics.get_all_actors_with_tag(game, tag)
                return found

            rifle, nerf, saber = (controller(t) for t in ("rifle:controller", "nerf:controller", "saber:controller"))

            def middle():
                return figure().get_actor_location() + u.Vector(0, 0, 18 * get("FigureSize")[get("Figure")])

            def aim(at):
                camera = control.player_camera_manager
                control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), at))

            def shoot():
                rifle.set_editor_property("FireT", 0.0)  # (runs down only in the hand)
                rifle.call_method("Shoot")

            def wave():
                nerf.call_method("Wave", (nerf.get_editor_property("Wands")[0], 0.0))

            def checked(weapon, hurts, before):
                need(get("Hurts") == hurts + 1 and get("Leaving") and get("HurtFlight") and abs(get("AwayFor") - spec["hurt"]["away"]) < 1
                     and abs(get("Speed") - spec["leave"]["speedCm"] * spec["hurt"]["speed"]) < 0.01,
                     f"{weapon}: it hisses and runs", hurts=get("Hurts") - hurts, away=get("AwayFor"), speed=get("Speed"))
                after = stat_counters()
                return {k: v - before.get(k, 0) for k, v in after.items() if v != before.get(k, 0) and "cat" in k.lower()}

            sitting = way = None

            def out_again():
                """The first scene's cat, seen from its doorway (the fish spot's floor has a part without a material, where
                the rifle's own ShotHit logs an error that would fail the test)."""
                nonlocal sitting, way
                reset()
                cat.set_editor_property("AwayFor", 0.0)  # (a hurt cat keeps away CAT_HURT.away s)
                eye = door_side(sc["door"], sc["side"], scenes["eyeFromDoorCm"])
                for spot in range(8):
                    reset()
                    yield from open_from(sc["door"], sc["side"], roll=0.0, set=0, figure=0, spot=spot)
                    cat.set_editor_properties({"PlayWait": 99.0, "TailWait": 99.0})
                    stand(eye)
                    yield from frames(0.5)
                    if u.SystemLibrary.line_trace_single(game, control.player_camera_manager.get_camera_location(), middle(),
                                                         u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn], u.DrawDebugTrace.NONE, True) is None:
                        break
                sitting = figure().get_actor_location()
                flat = u.Vector(eye.x - sitting.x, eye.y - sitting.y, 0)
                way = flat * (1.0 / flat.length())
                stand(eye, sitting + u.Vector(0, 0, 18))
                yield from frames(2.0)  # (the door leaf out of the way)
                need(get("Visible") and not get("Leaving"), "a sitting cat to aim at", visible=get("Visible"), leaving=get("Leaving"))

            out = {}
            for weapon, fire in (("rifle", shoot), ("wand", wave)):
                yield from out_again()
                hurts = get("Hurts")
                # past it, and at it with the floor in between
                aim(middle() + u.Vector(-way.y, way.x, 0) * 90)
                yield from frames(0.3)
                fire()
                yield from frames(0.4)
                need(get("Hurts") == hurts, f"{weapon}: a shot past the cat", hurts=get("Hurts") - hurts)
                figure().set_actor_location(sitting - u.Vector(0, 0, 70), False, True)
                aim(middle())
                yield from frames(0.3)
                fire()
                yield from frames(0.4)
                need(get("Hurts") == hurts, f"{weapon}: the floor shields it", hurts=get("Hurts") - hurts)
                figure().set_actor_location(sitting, False, True)
                aim(middle())
                yield from frames(0.4)
                need(get("Hurts") == hurts, f"{weapon}: looking at it is harmless", hurts=get("Hurts") - hurts)
                before = stat_counters()
                fire()
                end = game_time() + 0.5
                while get("Hurts") == hurts and game_time() < end:
                    yield from frames(0.02)
                counted = checked(weapon, hurts, before)
                shot = yield from photograph(f"hurt-{weapon}", middle())
                aim(middle())
                yield from frames(0.4)
                fire()
                yield from frames(0.3)
                need(get("Hurts") == hurts + 1, f"{weapon}: once per flight", hurts=get("Hurts") - hurts)
                out[weapon] = {"counted": counted, **({"shot": shot} if shot else {})}

            # the lightsaber: taken off its hooks with E, then the cat put on the line from the eye to the blade's tip
            reset()
            contract = json.loads((TESTS.parent / "saber-contract.json").read_text(encoding="utf-8"))
            model = saber.get_editor_property("Saber")
            at = u.MathLibrary.transform_location(model.get_actor_transform(), u.Vector(*contract["carry"]["grab"]["centre"]))
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(at.x + 95, at.y, contract["saber"]["floor"] + half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(0.4)
            aim(at)
            yield from frames(0.3)
            for _ in range(2):  # (an injected key may be missed once)
                u.SystemLibrary.execute_console_command(game, "Input.+key E 1", control)
                yield
                u.SystemLibrary.execute_console_command(game, "Input.-key E", control)
                yield from frames(0.6)
                if saber.get_editor_property("Held"):
                    break
            need(saber.get_editor_property("Held") and saber.get_editor_property("BladeScale") >= 0.999, "the lit lightsaber in the hand",
                 held=saber.get_editor_property("Held"), blade=saber.get_editor_property("BladeScale"))
            yield from out_again()
            control.set_control_rotation(u.Rotator(yaw=control.get_control_rotation().yaw, pitch=-20, roll=0))
            yield from frames(1.0)  # (the turn's swing settles)

            def on_blade():
                """A point near the tip on the line from the eye, and whether the room leaves it in sight of the eye."""
                eye = control.player_camera_manager.get_camera_location()
                tip = u.MathLibrary.transform_location(model.get_actor_transform(), saber.get_editor_property("TipLocal"))
                point = eye + (tip - eye) * 0.9
                ignore = [pawn] + list(saber.get_editor_property("BurnIgnore"))
                return point, not u.SystemLibrary.line_trace_single(game, eye, point, u.TraceTypeQuery.ECC_VISIBILITY, False, ignore,
                                                                    u.DrawDebugTrace.NONE, True)

            for turn in range(8):  # (the blade's side of the view may be furniture or a wall here)
                if on_blade()[1]:
                    break
                control.set_control_rotation(u.Rotator(yaw=control.get_control_rotation().yaw + 45, pitch=-20, roll=0))
                yield from frames(1.0)
            need(on_blade()[1], "a clear line along the blade")
            hurts = get("Hurts")
            figure().set_actor_location(sitting + u.Vector(-way.y, way.x, 0) * 120, False, True)
            yield from frames(0.3)
            need(get("Hurts") == hurts, "the blade away from it is harmless", hurts=get("Hurts") - hurts)
            drop = middle() - figure().get_actor_location()
            before = stat_counters()
            figure().set_actor_location(on_blade()[0] - drop, False, True)
            end = game_time() + 0.5
            while get("Hurts") == hurts and game_time() < end:
                yield from frames(0.02)
            counted = checked("saber", hurts, before)
            shot = yield from photograph("hurt-saber", middle())
            need(get("Hurts") == hurts + 1, "saber: once per flight", hurts=get("Hurts") - hurts)
            out["saber"] = {"counted": counted, **({"shot": shot} if shot else {})}
            reset()
            return out

        def lure_checks(sc):
            """#2344 (#1766): a raw caught fish held out in the hand lures the cat: it walks to where the hand has it, follows
            it and eats it out of the hand; a cooked one does not. One lying on the floor is eaten too."""
            fishing, = u.GameplayStatics.get_all_actors_of_class(
                game, u.load_class(None, "/Game/Lunden/Generated/RiverFishing/BP_LundenRiverFishing.BP_LundenRiverFishing_C"))
            hand = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"))

            def held():
                return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

            def used(k):
                return fishing.get_editor_property("KeptUsed")[k]

            def set_cook(k, value):
                cooks = list(fishing.get_editor_property("KeptCook"))
                cooks[k] = value
                fishing.set_editor_property("KeptCook", cooks)

            def flat(a, b):
                return u.Vector(a.x - b.x, a.y - b.y, 0).length()

            reset()
            cat.set_editor_property("AwayFor", 0.0)
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=0, figure=0)
            cat.set_editor_properties({"PlayWait": 99.0, "TailWait": 99.0, "FishScanT": 99.0})
            yield from frames(2.0)  # (the door leaf out of the way)
            need(get("Visible") and get("On") == 0, "a cat sitting on the floor", on=get("On"))
            sitting = figure().get_actor_location()
            clear_cm, way = freest(sitting)  # (the player where the fish finger's stands: the cat walks toward the camera)
            eye = sitting + way * min(clear_cm - 40, 160)
            stand(eye, sitting + u.Vector(0, 0, 18))
            yield from frames(0.3)
            fishing.call_method("Keep", (0,))
            yield from frames(0.8)
            catch = held()
            kept = list(fishing.get_editor_property("Kept"))
            need(catch in kept, "a kept catch in the hand")
            index, size = kept.index(catch), catch.get_actor_scale3d()
            set_cook(index, 1.0e6)
            cat.set_editor_property("FishScanT", 0.0)
            yield from frames(1.2)
            need(get("FishPhase") == 0 and get("FishCatch") == -1, "a cooked fish does not lure", phase=get("FishPhase"))
            set_cook(index, 0.0)
            end = game_time() + 2
            while get("FishPhase") == 0 and game_time() < end:
                yield from frames(0.05)
            need(get("FishPhase") == 1 and get("FishCatch") == index and get("CatchHeld"), "the fish held out catches its eye",
                 phase=get("FishPhase"), catch=get("FishCatch"), fish=catch.get_actor_location(), cat=sitting)
            first = catch.get_actor_location()
            end = game_time() + 3
            while get("FishPhase") != 2 and game_time() < end:
                yield from frames(0.05)
            yield from frames(0.3)
            aside = u.Vector(-way.y, way.x, 0)

            def open_side(d):
                start = sitting + way * 60 + u.Vector(0, 0, 15)
                return u.SystemLibrary.line_trace_single(game, start, start + d * 80, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn],
                                                         u.DrawDebugTrace.NONE, True) is None
            aside = aside if open_side(aside) else aside * -1.0
            stand(eye + aside * 25, sitting + aside * 25 + u.Vector(0, 0, 18))  # (the hand moves)
            end = game_time() + 1.5  # (the hand, then the cat's step: a frame or two behind)
            while True:
                yield from frames(0.1)
                moved = flat(catch.get_actor_location(), first)
                follow = flat(get("FishAt"), catch.get_actor_location())
                if (moved > 10 and follow < 3) or get("FishPhase") != 2 or game_time() > end:
                    break
            need(get("FishPhase") == 2 and moved > 10 and follow < 3, "it follows the fish as the hand moves",
                 phase=get("FishPhase"), moved=moved, follow=follow)
            walk_shot = yield from photograph("lure-walk", figure().get_actor_location() + u.Vector(0, 0, 14))
            before = stat_counters()
            eaten = get("CatchesEaten")
            end = game_time() + 12
            while get("FishPhase") != 3 and game_time() < end:
                yield from frames(0.05)
            yield from frames(0.2)  # (the Eat clip starts on the step after it arrives)
            need(get("FishPhase") == 3 and get("Clip") == EAT, "it eats out of the hand", phase=get("FishPhase"), clip=get("Clip"),
                 gap=flat(figure().get_actor_location(), catch.get_actor_location()))
            gap = flat(figure().get_actor_location(), catch.get_actor_location())
            yield from frames(1.2)
            shrunk = catch.get_actor_scale3d().x / size.x
            eat_shot = yield from photograph("lure-eat", figure().get_actor_location() + u.Vector(0, 0, 10))
            end = game_time() + 6
            while get("FishPhase") == 3 and game_time() < end:
                yield from frames(0.1)
            yield from frames(0.4)
            after = stat_counters()
            need(get("CatchesEaten") == eaten + 1 and hand.get_editor_property("Held") < 0 and not used(index) and shrunk < 0.95
                 and catch.get_editor_property("hidden") and after.get("catFishFeeds", 0) == before.get("catFishFeeds", 0) + 1,
                 "the fish is gone out of the hand and counted", eaten=get("CatchesEaten") - eaten, held=hand.get_editor_property("Held"),
                 used=used(index), shrunk=shrunk)
            # one lying on the floor
            cat.set_editor_property("FishScanT", 99.0)
            fishing.call_method("Keep", (0,))
            yield from frames(0.8)
            catch = held()
            need(catch is not None, "another catch")
            index = list(fishing.get_editor_property("Kept")).index(catch)
            here = figure().get_actor_location()
            spot = u.Vector(here.x, here.y, sitting.z + 3) + freest(u.Vector(here.x, here.y, sitting.z))[1] * 60
            hand.call_method("Release", (spot, u.Rotator(), False))
            yield from frames(0.3)
            eaten = get("CatchesEaten")
            cat.set_editor_property("FishScanT", 0.0)
            end = game_time() + 14
            while get("CatchesEaten") == eaten and game_time() < end:
                yield from frames(0.1)
            yield from frames(0.4)
            need(get("CatchesEaten") == eaten + 1 and not used(index), "the fish on the floor is eaten", eaten=get("CatchesEaten") - eaten,
                 phase=get("FishPhase"), at=catch.get_actor_location(), cat=here)
            reset()
            return {"heldGapCm": round(gap, 1), "movedCm": round(moved), "shrunk": round(shrunk, 2),
                    **({"walkShot": walk_shot, "eatShot": eat_shot} if eat_shot else {})}

        def life_checks(sc, sitting, way, clear_cm):
            """#2938: purring, the tail up with the stretch and the turn, the flank wash, the tail round the paws, walking off tail up
            and the hurt cat, on the fish test's floor spot with the player looking at it from its free side."""
            out = {}

            def until(ok, secs=1.0):
                """Frames until `ok()` (a long frame after a teleport may hold a step back), at most `secs` of game time."""
                end = game_time() + secs
                while not ok() and game_time() < end:
                    yield from frames(0.05)

            def place():
                reset()
                yield from open_from(sc["door"], sc["side"], roll=0.0, set=0, figure=0)
                cat.set_editor_properties({"PlayWait": 99.0, "TailWait": 99.0})
                figure().set_actor_location(sitting, False, True)
                stand(sitting + way * min(clear_cm - 40, 160), sitting)
                yield from frames(0.2)

            # purring: a new pat purrs (PET_TIME), a pat while it purrs does not start another; in the arms, renewed
            yield from place()
            purrs = get("PurrCount")
            cat.call_method("Pet")
            yield from frames(0.1)
            cat.call_method("Pet")
            need(get("PurrCount") == purrs + 1 and get("PurrKind") == 0, "a pat purrs once", purrs=get("PurrCount") - purrs)
            cat.call_method("PickUp")
            need(get("Carried") and get("PurrKind") == 2 and get("PurrCount") == purrs + 2, "taken up it purrs", purrs=get("PurrCount") - purrs)
            yield from frames(spec["purr"]["carrySeconds"] + 0.3)
            need(get("PurrCount") == purrs + 3, "in the arms the purr is renewed", purrs=get("PurrCount") - purrs)
            cat.call_method("PutBack")
            need(not get("Carried") and get("PurrT") == 0, "put down the purr stops", t=get("PurrT"))
            # #3208: PutBack sets the cat down DROP_AHEAD (45 cm) in front of the feet, not at them (a dropped literal)
            gap = figure().get_actor_location() - pawn.get_actor_location()
            need(25 < u.Vector(gap.x, gap.y, 0).length() < 70, "put back in front of the feet", cm=u.Vector(gap.x, gap.y, 0).length())
            out["purr"] = {"pat": 1, "carriedRenewed": 1}
            # the tail up after a long sit: a stretch first, then on its feet, turning on the spot
            yield from place()
            yaw0 = figure().get_actor_rotation().yaw
            cat.set_editor_properties({"SitT": spec["stretchAfter"] + 5, "TailWait": 0.01})
            yield from until(lambda: get("Clip") == STRETCH)
            need(get("TailUp") and get("TailStretch") and get("Clip") == STRETCH, "the tail goes up with a stretch first", clip=get("Clip"),
                 **{k: get(k) for k in ("TailUp", "TailStretch", "TailWait", "TailRaises", "SitT", "Rest", "Leaving", "Released", "Carried",
                                        "PetT", "FishPhase", "Visible", "Ignored", "Waking", "Block", "IsKitten")})
            cat.set_editor_property("TailWait", 99.0)
            stretch_shot = yield from photograph("stretch", sitting + u.Vector(0, 0, 10))
            yield from frames(spec["rest"]["stretchSeconds"] + spec["tailUp"]["turn"] + 0.3)
            turned = abs((figure().get_actor_rotation().yaw - yaw0 + 540) % 360 - 180)
            need(get("Clip") == STAND_TAIL and not get("TailStretch") and turned > 80, "then up, tail up, turned round", clip=get("Clip"), turned=turned)
            tail_shot = yield from photograph("tail-up", figure().get_actor_location() + u.Vector(0, 0, 14))
            cat.set_editor_property("TailWait", 0.01)
            yield from until(lambda: not get("TailUp") and get("Clip") != STAND_TAIL)
            need(not get("TailUp") and get("Clip") in (WASH, LOOK, WRAP, FLANK), "the tail down, it sits", clip=get("Clip"))
            out["tailUp"] = {"turnedDeg": round(turned), **({"stretchShot": stretch_shot, "shot": tail_shot} if tail_shot else {})}
            # the flank: a washing cycle after the first (FlankShare 1 here); the tail round the paws: a 'wrap' block
            yield from place()
            cat.set_editor_properties({"FlankShare": 1.0, "SitT": 6.5, "Block": 0, "Choice": 0, "Cycle": 0})
            yield from until(lambda: get("Clip") == FLANK)
            need(get("Clip") == FLANK, "washing the flank", clip=get("Clip"))
            yield from frames(1.2)
            flank_shot = yield from photograph("wash-flank", sitting + u.Vector(0, 0, 12))
            cat.set_editor_properties({"FlankShare": spec["flank"], "Choice": 1})
            yield from frames(1.5)
            need(get("Clip") == WRAP, "the tail round the paws", clip=get("Clip"))
            wrap_shot = yield from photograph("tail-wrap", sitting + u.Vector(0, 0, 10))
            out["sit"] = {"flank": True, "wrap": True, **({"flankShot": flank_shot, "wrapShot": wrap_shot} if wrap_shot else {})}
            # walking off tail up (CAT_TAIL_UP.leave; 1 here)
            yield from place()
            cat.set_editor_properties({"TailLeave": 1.0, "Ignored": spec["ignoredSeconds"]})
            yield from until(lambda: get("Clip") == WALK_TAIL, 2.0)
            need(get("Leaving") and get("Clip") == WALK_TAIL, "off it goes, tail up", clip=get("Clip"))
            walk_shot = yield from photograph("walk-tail", figure().get_actor_location() + u.Vector(0, 0, 14))
            cat.set_editor_property("TailLeave", spec["tailUp"]["leave"])
            out["walkTail"] = {"clip": "WalkTail", **({"shot": walk_shot} if walk_shot else {})}
            # hurt: a Nerf dart (one of build_nerf.py's resting darts) flies through its middle
            yield from place()
            darts = [a for a in get("NerfActors") if a.get_actor_location().z < -4000]
            need(darts, "a resting Nerf dart", found=len(get("NerfActors")))
            dart = darts[0]
            home = dart.get_actor_location()
            middle = figure().get_actor_location() + u.Vector(0, 0, 18)
            side = u.Vector(-way.y, way.x, 0)
            dart.set_actor_location(middle + side * 60, False, True)
            yield from frames(0.1)
            hurts = get("Hurts")
            dart.set_actor_location(middle - side * 60, False, True)
            yield from until(lambda: get("Hurts") > hurts, 0.5)
            dart.set_actor_location(home, False, True)
            need(get("Hurts") == hurts + 1 and get("Leaving") and get("HurtFlight") and abs(get("AwayFor") - spec["hurt"]["away"]) < 1,
                 "a dart through it: it hisses and runs", hurts=get("Hurts") - hurts, away=get("AwayFor"))
            need(abs(get("Speed") - spec["leave"]["speedCm"] * spec["hurt"]["speed"]) < 0.01, "it runs at CAT_HURT.speed", speed=get("Speed"))
            run_speed = get("Speed")
            hurt_shot = yield from photograph("hurt-flee", figure().get_actor_location() + u.Vector(0, 0, 12))
            cat.call_method("Pet")
            need(get("PetT") == 0 and get("Leaving"), "no pat while it runs from being hurt", pet=get("PetT"))
            end = game_time() + 12
            while get("Visible") and game_time() < end:
                yield from frames(0.2)
            need(not get("Visible"), "the hurt cat is gone")
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=0)
            need(not get("Visible") and get("AwayFor") > 0, "no cat behind a door while it keeps away", away=get("AwayFor"))
            cat.set_editor_property("AwayFor", 0.0)
            yield from open_from(sc["door"], sc["side"], roll=0.0, set=0)
            need(get("Visible"), "after CAT_HURT.away a cat turns up again")
            out["hurt"] = {"speedCm": round(run_speed, 1), "awayS": spec["hurt"]["away"], **({"shot": hurt_shot} if hurt_shot else {})}
            out["lure"] = yield from lure_checks(sc)  # (before the weapons: the saber stays in the hand)
            out["weapons"] = yield from weapon_checks(sc)
            reset()
            return out

        sets = spec["sets"]
        for scene in scenes["scenes"]:
            reset()
            set_sky(scene["hour"], scene["month"])
            index, _ = doors[scene["door"]]
            base = (index * 2 + scene["side"]) * sets + scene["set"]
            count = spec["setCount"][base]
            if count <= scene["spot"]:
                raise RuntimeError(f"{scene['label']}: the set has {count} spots")
            spot = spec["setSpots"][spec["setStart"][base] + scene["spot"]]
            pinned = miele_at if scene["figure"] == "miele" else scene["figure"]
            shown = spec["kittenOf"][pinned] if scene.get("kitten") else pinned
            yield from open_from(scene["door"], scene["side"], roll=0.0, set=scene["set"], spot=scene["spot"], figure=pinned,
                                 kitten=bool(scene.get("kitten")))
            cat.set_editor_property("PlayWait", 99.0)  # (no kitten game in the picture)
            want = spec["spots"]["cm"][spot]
            if not get("Visible") or get("LastSpot") != spot or get("Figure") != shown:
                raise RuntimeError(f"{scene['label']}: visible {get('Visible')} spot {get('LastSpot')} (want {spot}) figure {get('Figure')} (want {shown})")
            got = figure().get_actor_location()
            miss = max(abs(a - b) for a, b in zip(xyz(got), want, strict=True))
            yaw_miss = abs((figure().get_actor_rotation().yaw - spec["spots"]["yaw"][spot] + 540) % 360 - 180)
            sleep = spec["spots"]["sleep"][spot]
            clip = get("Clip")
            if miss > 1 or yaw_miss > 1 or figure().get_editor_property("hidden") or clip != (SLEEP if sleep else WASH):
                raise RuntimeError(f"{scene['label']}: at {xyz(got)} (want {want}), yaw off {yaw_miss}, clip {clip}, sleep {sleep}")
            row = {"door": scene["door"], "side": scene["side"], "set": scene["set"], "spot": spot, "cat": spec["cats"][shown]["name"],
                   "atCm": xyz(got), "missCm": round(miss, 2), "on": spec["spots"]["on"][spot], "sleep": sleep,
                   "clip": spec["clipNames"][clip], "name": get("CatName")}
            stand(door_side(scene["door"], scene["side"], scenes["eyeFromDoorCm"]))  # in the doorway: the web's spot is seen from there
            yield from frames(0.3)
            shot = yield from photograph(scene["file"], got + u.Vector(0, 0, 12))
            if shot:
                row["shot"] = shot
            if scene.get("wake"):
                wakes = get("Wakes")
                door_at = door_side(scene["door"], scene["side"])
                towards = u.Vector(door_at.x - got.x, door_at.y - got.y, 0)
                gap = max(towards.length(), 1.0)
                near_cm = min(100.0, gap)  # within CAT_REST.wake (1.5 m), on the line back to the doorway
                stand(u.Vector(got.x + towards.x / gap * near_cm, got.y + towards.y / gap * near_cm, door_at.z))
                yield from frames(0.3)
                if get("Wakes") != wakes + 1 or get("Clip") != STRETCH or not get("Waking"):
                    raise RuntimeError(f"{scene['label']}: the sleeper must wake with a stretch when the player comes near")
                yield from frames(spec["rest"]["stretchSeconds"] + 0.4)
                if get("Rest") != 0 or get("Clip") != WASH:
                    raise RuntimeError(f"{scene['label']}: after the stretch it must sit and wash (rest {get('Rest')}, clip {get('Clip')})")
                row["woke"] = True
            if scene.get("leave"):
                stand(door_side(scene["door"], scene["side"]))
                yield from frames(0.2)
                before = figure().get_actor_location()
                cat.set_editor_property("Ignored", spec["ignoredSeconds"])
                yield from frames(0.2)
                if not get("Leaving"):
                    raise RuntimeError(f"{scene['label']}: left alone it must walk off")
                leave_d = get("LeaveD")
                lv = spec["leave"]
                speed = lv["speedCm"] * (spec["kitten"]["run"] if spec["cats"][shown].get("kitten") else 1.0)  # #2937
                if abs(get("Speed") - speed) > 0.01:
                    raise RuntimeError(f"{scene['label']}: leaves at {get('Speed')} cm/s, want {speed}")
                limit = max(0.5, leave_d / speed + 0.5 + lv["riseSeconds"] - lv["fadeSeconds"]) + lv["fadeSeconds"] + 1.0
                end = game_time() + limit
                walked = 0.0
                while game_time() < end and get("Visible"):
                    walked = max(walked, (figure().get_actor_location() - before).length())
                    yield from frames(0.1)
                if get("Visible") or not figure().get_editor_property("hidden"):
                    raise RuntimeError(f"{scene['label']}: it must be gone after walking off (leave {leave_d} cm)")
                if row["on"] == 0 and (leave_d <= 0 or walked < min(leave_d, 30) * 0.8):
                    raise RuntimeError(f"{scene['label']}: on the floor it must walk away ({walked} of {leave_d} cm)")
                row["leave"] = {"plannedCm": round(leave_d, 1), "walkedCm": round(walked, 1), "speedCm": round(speed, 1)}
            result["scenes"][scene["file"]] = row

        # the rest plan, unpinned: the sky decides the set (src/catrest.js restPlan), no rest gives the floor
        plan = []
        for case in scenes["plan"]:
            reset()
            set_sky(case["hour"], case["month"], case.get("overcast", 0.0))
            cat.set_editor_properties({"RestChance": case["restChance"], "FurnitureChance": 0.0})
            yield from frames(0.3)
            yield from open_from(case["door"], case["side"], roll=0.0)
            got = get("LastSet")
            plan.append({**case, "got": got, "sunY": round(sky.get_editor_property("SunDirection").z, 4)})
            if got != case["want"] or not get("Visible"):
                raise RuntimeError(f"rest plan {case}: set {got}")
        cat.set_editor_properties({"RestChance": spec["chances"]["rest"], "FurnitureChance": spec["chances"]["furniture"]})
        result["plan"] = plan

        # reopening the cat's own door after closing it: it moves (a roll at or above CAT vanish) or is gone (below)
        reset()
        first = scenes["scenes"][0]
        yield from open_from(first["door"], first["side"], roll=0.0, set=0)
        encounters = get("Encounters")
        yield from open_from(first["door"], first["side"], roll=0.9, set=0)
        if not get("Visible") or get("Encounters") != encounters:
            raise RuntimeError("Reopened with a high roll, the same cat must have moved")
        vanished = get("Vanished")
        yield from open_from(first["door"], first["side"], roll=0.1, set=0)
        if get("Visible") or get("Vanished") != vanished + 1:
            raise RuntimeError("Reopened with a low roll, the cat must be gone")
        # an empty door: no cat on a roll above CHANCE_APPEAR
        yield from open_from(first["door"], first["side"], roll=0.5)
        if get("Visible"):
            raise RuntimeError("Above the appear chance no cat may turn up")
        result["reopen"] = {"moved": True, "vanished": True, "noAppearAbove": spec["chances"]["appear"]}

        # #2937: Miele and kittens
        result["miele"], result["kitten"] = (yield from miele_checks(first)), (yield from kitten_checks(first))

        # #2938: meowing, and the fish finger on the floor: noticed, walked to, eaten (a bite at a time) with chewing
        reset()
        meows = get("MeowCount")  # (before the door opens: its first meow may come as soon as open_from's wait ends)
        yield from open_from(first["door"], first["side"], roll=0.0, set=0, figure=0)
        cat.set_editor_property("PlayWait", 99.0)
        need(get("Visible") and get("Rest") == 0, "a cat sitting on the floor for the fish finger", rest=get("Rest"))
        yield from frames(spec["meow"]["found"][0] + spec["meow"]["found"][1] + 0.3)
        need(get("MeowCount") > meows, "a cat meows when it is found", meows=get("MeowCount"))
        hob, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, HOB))
        fish = hob.get_editor_property("Fish")
        sitting = figure().get_actor_location()
        door_at = door_side(first["door"], first["side"])
        towards = u.Vector(door_at.x - sitting.x, door_at.y - sitting.y, 0)
        gap = max(towards.length(), 1.0)
        clear_cm, way = freest(sitting)
        need(clear_cm >= 200, "a free way on the cat's floor for the fish finger", clearCm=clear_cm)
        put = sitting + way * 100
        fish.detach_from_actor(u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD, u.DetachmentRule.KEEP_WORLD)
        fish.set_actor_location(put, False, True)
        hob.set_editor_property("FishOut", True)
        stand(sitting + way * min(clear_cm - 40, 230), sitting)
        meows, chews = get("MeowCount"), get("Chews")
        seen, eat_shot = [], None
        end = game_time() + 3 + spec["fish"]["notice"] + 150 / spec["fish"]["speedCm"] + spec["fish"]["eat"] + 2
        while game_time() < end and get("FishEaten") == 0:
            phase = get("FishPhase")
            if not seen or seen[-1] != phase:
                seen.append(phase)
            if phase == 3 and eat_shot is None and game_time() > 0:
                eat_shot = (yield from photograph("fish-eat", figure().get_actor_location() + u.Vector(0, 0, 10))) or {}
                need(get("Clip") == EAT, "eating it plays the Eat clip", clip=get("Clip"))
            yield from frames(0.05)
        moved = (figure().get_actor_location() - sitting).length()
        need(get("FishEaten") == 1 and not hob.get_editor_property("FishOut") and seen[:3] == [0, 1, 2] and 3 in seen,
             "the cat notices, walks to and eats the fish finger", phases=seen, eaten=get("FishEaten"))
        need(moved > 40 and get("Chews") >= chews + 3 and get("MeowCount") > meows, "it walked there, chewed and meowed",
             movedCm=moved, chews=get("Chews"), meows=get("MeowCount"))
        need(get("PurrKind") == 1 and get("PurrCount") > 0, "after the fish finger it purrs", kind=get("PurrKind"))
        result["fish"] = {"phases": seen, "movedCm": round(moved), "chews": get("Chews") - chews, "meows": get("MeowCount") - meows,
                          **({"shot": eat_shot} if eat_shot else {})}
        result["life"] = yield from life_checks(first, sitting, way, clear_cm)
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_INDOOR_CATS_PIE_OK " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shot"}
                                                         for k, v in result["scenes"].items()}, ensure_ascii=False)
              + " plan " + json.dumps(plan))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
