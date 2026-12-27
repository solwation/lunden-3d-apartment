"""The AK-47, a wand and the lightsaber shoot glasses, bottles and the coffee jug to pieces (#3240, src/breaking.js
Breaker.smash for BREAK.kinds glass / whisky / jug; `can`: a dart breaks only the light kinds).

Copy to Content/Python and run run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_nerf_bottles.

PIE on L_Lunden, on the courtyard 1.5 m in front of the Nerf target as the cup and glass tests:
  1. a living room glass (BESTÅ's first) with wine: the AK-47 (BP_LundenRifle.Shoot, no spread) from about 4 m breaks it:
     GlassShattered +1, no bullet hole, the range points with BREAK.weapons.rifle 1.
  2. BESTÅ's first whisky bottle: a Nerf dart at it leaves it whole (not `light`); a wand's magic (BP_LundenNerf.Wave) from
     about 4 m breaks it: ThingShattered +1, 18 glass shards, the whisky splashes, no stars, back home hidden at once.
  3. the coffee jug on the Moccamaster with coffee in it: the lightsaber's line (ShotCup with ShotSaber, as saber_burn.py
     BurnCheck) breaks it: the coffee splashes, BREAK.saberBonus 1 point.
  4. with GlassBack shortened to 3 s (BREAK.back is 45 s) the bottle and the jug show again at home, takeable.
Pictures under Saved/NerfBottles3240 when rendering.
"""

import json
import math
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
RESULTS = PROJECT / "Saved/NerfBottles3240"
P = json.loads((REPO / "tools/unreal-engine/nerf-params.json").read_text(encoding="utf-8"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
DRINKS = "/Game/Lunden/Kitchen/BP_LundenDrinks.BP_LundenDrinks_C"
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee.BP_LundenCoffee_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(480)


def xyz(v):
    return [round(v.x, 3), round(v.y, 3), round(v.z, 3)]


def cm(p):
    """web metres (x, y up, z) -> Unreal cm (x, z, y)"""
    return u.Vector(p[0] * 100, p[2] * 100, p[1] * 100)


@u.AutomationScheduler.add_latent_command
def nerf_bottles():
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 460
    result = {"engine": u.SystemLibrary.get_engine_version(), "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)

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

    def put(**values):
        for name, value in values.items():
            ctrl.set_editor_property(name, value)

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        cam = player.player_camera_manager
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested))}
        result["shots"][name]["camera"] = {"location": xyz(cam.get_camera_location()), "rotation": [round(a, 3) for a in (
            cam.get_camera_rotation().pitch, cam.get_camera_rotation().yaw)], "fov": cam.get_fov_angle()}

    def ground_under(x, y, top):
        hit = u.SystemLibrary.line_trace_single(game, u.Vector(x, y, top), u.Vector(x, y, top - 600), u.TraceTypeQuery.ECC_VISIBILITY, False,
                                               [pawn], u.DrawDebugTrace.NONE, True)
        hit = hit[-1] if isinstance(hit, tuple) and hit[0] else (None if isinstance(hit, tuple) else hit)
        parts = hit.to_tuple() if hit else None
        return parts[4].z if parts and parts[0] else top - 600

    def stand(feet, look_at):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(feet + u.Vector(0, 0, half + 3), False, True):
            raise RuntimeError(f"Could not stand at {xyz(feet)}")
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.4)
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), look_at))
        yield from frames(.3)

    def held():
        return hand.get_editor_property("Held")

    def click(settle):
        """A left click that reaches the hand. An injected console click is now and then not seen by the game (the
        controller's click event never runs, so the blaster is not asked: Asks stays); it is sent once more and noted."""
        asked = prop("Asks")
        yield from key("LeftMouseButton", settle)
        if prop("Asks") == asked:
            result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
            yield from key("LeftMouseButton", settle)

    def place(thing, box, spot):
        """Stand a thing (its grab box's bottom 1.5 cm over the ground) at `spot`; returns its box's middle."""
        ground = ground_under(spot.x, spot.y, spot.z + 100)
        thing.set_actor_location(u.Vector(spot.x, spot.y, ground), False, True)
        origin, extent = box.get_actor_bounds(True)
        thing.set_actor_location(u.Vector(spot.x, spot.y, 2 * ground - (origin.z - extent.z + 1.5)), False, True)
        return box.get_actor_bounds(True)[0], ground

    def shards():
        first = prop("GlassFrom")
        return sum(1 for i, a in enumerate(prop("ShardActors")) if i >= first and not a.get_editor_property("hidden"))

    def counts():
        return {"shattered": prop("Shattered"), "glasses": prop("GlassShattered"), "things": prop("ThingShattered"),
                "painted": prop("Painted"), "magics": prop("Magics"), "holes": rifle.get_editor_property("HolesMade"),
                "hits": rifle.get_editor_property("Hits"), "mended": prop("ThingMended")}

    def diff(before):
        return {k: v - before[k] for k, v in counts().items()}

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller") if game else []
            drinks = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, DRINKS)) if game else []
            hands = pawn.get_components_by_class(u.load_class(None, HAND)) if pawn else []
            if pawn and ctrls and drinks and hands and len(ctrls[0].get_editor_property("ShardActors")) > 0 \
                    and len(drinks[0].get_editor_property("Glasses")) > drinks[0].get_editor_property("LivingStart") \
                    and hands[0].get_editor_property("HomeReady"):
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        drink = drinks[0]
        hand = hands[0]
        player = pawn.get_controller()
        rifle, = u.GameplayStatics.get_all_actors_with_tag(game, "rifle:controller")
        rifle.set_editor_property("Spread", 0.0)
        item_tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        put(GlassBack=3.0)
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        flat = u.Vector(normal.x, normal.y, 0).normal()
        spot = centre + flat * 150
        side = flat.cross(u.Vector(0, 0, 1))

        # 1. the AK-47 breaks a glass
        k = drink.get_editor_property("LivingStart")
        glass, box = drink.get_editor_property("Glasses")[k], drink.get_editor_property("GlassBoxes")[k]
        hand.call_method("CacheHome", (item_tags.index(str(drink.get_editor_property("GlassTags")[k]).replace("carry:", "")), glass))
        mid, ground = place(glass, box, spot)
        for name, value in (("GlassMl", 120.0), ("GlassDrink", 1)):
            values = list(drink.get_editor_property(name))
            values[k] = value
            drink.set_editor_property(name, values)
        near = u.Vector(spot.x, spot.y, ground) + flat * 60 + side * 45
        far = spot + flat * 400
        far = u.Vector(far.x, far.y, ground_under(far.x, far.y, centre.z + 100))
        yield from stand(far, mid)
        eye = player.player_camera_manager.get_camera_location()
        metres = (eye - mid).length() / 100
        before = counts()
        rifle.call_method("Shoot")
        row = diff(before)
        row.update({"metres": round(metres, 2), "points": prop("LastBreakPoints"), "glassHidden": glass.get_editor_property("hidden"),
                    "boxCollision": box.get_actor_enable_collision()})
        yield from frames(.1)  # (ShardStep shows them)
        row["liveShards"] = shards()
        result["rifleGlass"] = row
        if row["glasses"] != 1 or row["shattered"] != 1 or row["holes"] or row["hits"] or not row["glassHidden"] or row["boxCollision"] \
                or row["liveShards"] != 14 or row["painted"] != 1 or row["points"] < 1:
            raise RuntimeError(f"The AK-47 must break the glass: {row}")

        # 2. a dart leaves a whisky bottle whole; a wand's magic breaks it
        tags, kinds = [str(t) for t in prop("ThingTags")], list(prop("ThingKinds"))
        bi, ji = kinds.index(3), kinds.index(5)
        result["things"] = {"tags": tags, "kinds": kinds}
        bbox = u.GameplayStatics.get_all_actors_with_tag(game, tags[bi])[0]
        bottle = bbox.get_attach_parent_actor()
        bhand = item_tags.index(tags[bi].replace("carry:", ""))
        hand.call_method("CacheHome", (bhand, bottle))
        bhome = bottle.get_actor_location()
        yield from frames(9.5)  # (the glass's shards are gone)
        bmid, ground = place(bottle, bbox, spot)
        result["bottleStart"] = {"id": tags[bi], "home": xyz(bhome), "mid": xyz(bmid)}
        yield from stand(near, bmid)
        yield from photo("bottle-before")
        start = bmid + flat * 400
        speed, grav = prop("Speed"), prop("Gravity")
        t = 400 / speed
        before = counts()
        ctrl.call_method("Fire", (start, (bmid + u.Vector(0, 0, 0.5 * grav * t * t) - start).normal()))
        yield from frames(0.6)
        dart = diff(before)
        result["dartBottle"] = dart
        if dart["things"] or dart["shattered"] or bottle.get_editor_property("hidden"):
            raise RuntimeError(f"A dart must not break a bottle (BREAK.kinds.whisky is not light): {dart}")
        yield from stand(far, bmid)
        metres = (player.player_camera_manager.get_camera_location() - bmid).length() / 100
        before = counts()
        ctrl.call_method("Wave", (list(prop("Wands"))[0], 0.0))
        row = diff(before)
        row.update({"metres": round(metres, 2), "points": prop("LastBreakPoints"), "hidden": bottle.get_editor_property("hidden"),
                    "boxCollision": bbox.get_actor_enable_collision(), "atHome": round((bottle.get_actor_location() - bhome).length(), 2)})
        yield from frames(.1)
        row["liveShards"] = shards()
        yield from stand(near, bmid)
        yield from photo("bottle-shattered")
        result["wandBottle"] = row
        if row["things"] != 1 or row["shattered"] != 1 or row["magics"] or not row["hidden"] or row["boxCollision"] \
                or row["atHome"] > 0.5 or row["liveShards"] != 18 or row["painted"] != 1 or row["points"] < 1:
            raise RuntimeError(f"A wand's magic must break the whisky bottle: {row}")

        # 3. the lightsaber's line breaks the jug on the Moccamaster
        jbox = u.GameplayStatics.get_all_actors_with_tag(game, tags[ji])[0]
        jug = jbox.get_attach_parent_actor()
        jhome = jug.get_actor_location()
        coffee, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, COFFEE))
        coffee.set_editor_property("JugCoffee", 0.6)
        jmid = jbox.get_actor_bounds(True)[0]
        way = None
        for yaw in range(0, 360, 30):
            d = u.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
            if ctrl.call_method("ThingOnPath", (jmid + d * 80, jmid - d * 10)) == ji:
                way = d
                break
        if way is None:
            raise RuntimeError("No clear horizontal line to the jug")
        feet = jmid + way * 140
        feet = u.Vector(feet.x, feet.y, ground_under(feet.x, feet.y, jmid.z + 50))
        yield from stand(feet, jmid)
        yield from photo("jug-before")
        before = counts()
        put(ShotFrom=jmid + way * 80, ShotTo=jmid - way * 10, ShotSaber=True)
        ctrl.call_method("ShotCup")
        put(ShotSaber=False)
        row = diff(before)
        row.update({"broke": prop("ShotBroke"), "points": prop("LastBreakPoints"), "hidden": jug.get_editor_property("hidden"),
                    "boxCollision": jbox.get_actor_enable_collision(), "atHome": round((jug.get_actor_location() - jhome).length(), 2)})
        yield from frames(.25)
        yield from photo("jug-shattered")
        under = []
        try:
            got = u.SystemLibrary.line_trace_multi(game, jmid, jmid - u.Vector(0, 0, 100), u.TraceTypeQuery.ECC_VISIBILITY, True,
                                                   [jug, jbox, *jug.get_attached_actors()], u.DrawDebugTrace.NONE, True)
            hits = got[-1] if isinstance(got, tuple) else got
            for hit in hits or []:
                t = hit.to_tuple()
                under.append([t[9].get_actor_label() if t[9] else None, round(t[4].z, 1)])
        except Exception as e:  # (diagnostics only)
            under.append(str(e))
        under.append(["mid", round(jmid.z, 1)])
        row["under"] = under[:6]
        result["saberJug"] = row
        if not row["broke"] or row["things"] != 1 or row["shattered"] != 1 or row["points"] != 1 or not row["hidden"] \
                or row["boxCollision"] or row["atHome"] > 0.5 or row["painted"] != 1:
            raise RuntimeError(f"The lightsaber must break the jug: {row}")

        # 4. back at home after BREAK.back (here 3 s), whole and takeable
        yield from frames(3.2)
        back = {"mended": prop("ThingMended") - before["mended"], "bottleHidden": bottle.get_editor_property("hidden"),
                "bottleBox": bbox.get_actor_enable_collision(), "bottleHome": round((bottle.get_actor_location() - bhome).length(), 2),
                "jugHidden": jug.get_editor_property("hidden"), "jugBox": jbox.get_actor_enable_collision(),
                "backAt": list(prop("ThingBackAt"))}
        result["back"] = back
        if back["mended"] < 1 or back["bottleHidden"] or not back["bottleBox"] or back["bottleHome"] > 0.5 or back["jugHidden"] \
                or not back["jugBox"] or any(x > 0 for x in back["backAt"]):
            raise RuntimeError(f"The bottle and the jug must come back home after BREAK.back s: {back}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_NERF_BOTTLES_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
