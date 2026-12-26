"""A Nerf dart shoots a living room glass to pieces (#3240, src/breaking.js Breaker.smash for BREAK.kinds.glass).

Copy to Content/Python and run run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_nerf_glasses.

PIE on L_Lunden: BP_LundenDrinks' first living room glass (BESTÅ's), with wine in it, is taken from its home (the hand's
CacheHome, as a take does) and stood on the ground 1.5 m in front of the Nerf target, as the cup test does; BP_LundenNerf.Fire
sends a dart at its middle from 4 m. The glass goes (hidden, its box without collision) and is back at its home at once,
BREAK.kinds.glass.shards glass shards fly out, fall and lie, the wine splashes under it, `shattered` is counted with the
range points of Breaker.points(d, 'dart'), and the dart flies on at 0.3 of its speed (the dart's speed right after).
With GlassBack shortened to 3 s (BREAK.back is 45 s) the glass shows again at home, its box takeable, and empty
(BP_LundenDrinks.TickHome, Glass.goHome).
Pictures under Saved/NerfGlasses3240 when rendering.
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
RESULTS = PROJECT / "Saved/NerfGlasses3240"
P = json.loads((REPO / "tools/unreal-engine/nerf-params.json").read_text(encoding="utf-8"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
DRINKS = "/Game/Lunden/Kitchen/BP_LundenDrinks.BP_LundenDrinks_C"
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
def nerf_glasses():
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
        k = drink.get_editor_property("LivingStart")
        glass = drink.get_editor_property("Glasses")[k]
        box = drink.get_editor_property("GlassBoxes")[k]
        tag = str(drink.get_editor_property("GlassTags")[k]).replace("carry:", "")
        index = [str(t) for t in hand.get_editor_property("ItemTags")].index(tag)
        home = glass.get_actor_location()
        hand.call_method("CacheHome", (index, glass))
        result["glass"] = {"id": tag, "handIndex": index, "home": xyz(home), "name": drink.get_editor_property("GlassNames")[k]}
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        flat = u.Vector(normal.x, normal.y, 0).normal()
        spot = centre + flat * 150
        result["flat"] = xyz(flat)
        ground = ground_under(spot.x, spot.y, centre.z + 100)
        glass.set_actor_location(u.Vector(spot.x, spot.y, ground), False, True)
        origin, extent = box.get_actor_bounds(True)
        lift = ground - (origin.z - extent.z + 1.5)
        glass.set_actor_location(u.Vector(spot.x, spot.y, ground + lift), False, True)
        origin, extent = box.get_actor_bounds(True)
        for name, value in (("GlassMl", 120.0), ("GlassDrink", 1)):
            values = list(drink.get_editor_property(name))
            values[k] = value
            drink.set_editor_property(name, values)
        put(GlassBack=3.0)
        result["glassStart"] = {"hidden": glass.get_editor_property("hidden"), "boxCollision": box.get_actor_enable_collision(),
                                "mid": xyz(origin), "extent": xyz(extent)}
        yield from stand(u.Vector(spot.x, spot.y, ground) + flat * 60 + flat.cross(u.Vector(0, 0, 1)) * 45, origin)
        yield from photo("glass-before")
        mid = origin
        start = mid + flat * 400
        speed, grav = prop("Speed"), prop("Gravity")
        t = 400 / speed
        aim = (mid + u.Vector(0, 0, 0.5 * grav * t * t) - start).normal()
        before = {"shattered": prop("Shattered"), "glasses": prop("GlassShattered"), "painted": prop("Painted"), "mended": prop("GlassMended")}
        result["onPath"] = ctrl.call_method("GlassOnPath", (start, mid - flat * 20))
        ctrl.call_method("Fire", (start, aim))
        slot = (prop("Next") - 1) % len(prop("DVel"))
        path = []
        speeds = []
        while True:
            if prop("GlassShattered") > before["glasses"]:
                break
            path.append(xyz(prop("DPos")[slot]))
            speeds.append(round(prop("DVel")[slot].length(), 1))
            if not prop("DFlying")[slot]:
                break
            yield from wait("the dart's flight")
        after_speed = round(prop("DVel")[slot].length(), 1)
        yield from frames(.25)
        yield from photo("glass-shattered")
        first = prop("GlassFrom")
        shards = prop("ShardActors")
        live = [i for i, a in enumerate(shards) if i >= first and not a.get_editor_property("hidden")]
        row = {"shattered": prop("Shattered") - before["shattered"], "glasses": prop("GlassShattered") - before["glasses"],
               "glassHidden": glass.get_editor_property("hidden"), "boxCollision": box.get_actor_enable_collision(),
               "atHome": round((glass.get_actor_location() - home).length(), 2), "liveShards": len(live),
               "chinaShards": sum(1 for i, a in enumerate(shards) if i < first and not a.get_editor_property("hidden")),
               "painted": prop("Painted") - before["painted"], "points": prop("LastBreakPoints"),
               "speedBefore": speeds[-1] if speeds else None, "speedAfter": after_speed,
               "material": shards[first].static_mesh_component.get_material(0).get_name()}
        yield from frames(1.5)
        row["shardsDown"] = sum(1 for i in live if prop("ShardDown")[i])
        result["break"] = row
        result["path"] = path[:40]
        want = int(min(60, math.floor(0.8 * 1.5 * max(0, 4 - 2) ** 1.5)))
        slowed = row["speedBefore"] and row["speedAfter"] < 0.45 * row["speedBefore"]
        if row["shattered"] != 1 or row["glasses"] != 1 or not row["glassHidden"] or row["boxCollision"] or row["atHome"] > 0.5 \
                or row["liveShards"] != 14 or row["chinaShards"] or row["painted"] != 1 or not (want - 1 <= row["points"] <= want) \
                or row["shardsDown"] < 11 or not slowed:
            raise RuntimeError(f"A dart must shoot the glass to pieces: {row} onPath {result.get('onPath')} start {result.get('glassStart')} path {path[:14]}")
        # BREAK.back (here 3 s) after the break it is whole at home again, empty (Glass.goHome)
        yield from frames(2.0)
        back = {"mended": prop("GlassMended") - before["mended"], "hidden": glass.get_editor_property("hidden"),
                "boxCollision": box.get_actor_enable_collision(), "atHome": round((glass.get_actor_location() - home).length(), 2),
                "ml": drink.get_editor_property("GlassMl")[k]}
        result["back"] = back
        if back["mended"] != 1 or back["hidden"] or not back["boxCollision"] or back["atHome"] > 0.5 or back["ml"] > 0.5:
            raise RuntimeError(f"The broken glass must come back home after BREAK.back s, empty: {back}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_NERF_GLASSES_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
