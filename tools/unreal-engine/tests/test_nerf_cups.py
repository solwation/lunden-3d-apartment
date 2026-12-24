"""A Nerf dart shoots a coffee cup to pieces (#3240, src/breaking.js Breaker.smash for the dart).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_nerf_cups.

PIE on L_Lunden: coffee cup 0, with coffee in it, is stood on the ground 1.5 m in front of the Nerf target (the open
courtyard); BP_LundenNerf.Fire sends a dart at its middle from 4 m (aimed up for the dart's drop). The cup goes (hidden, no
collision, its box and liquid too), BREAK.kinds.cup.shards shards fly out, fall and lie, the coffee splashes under it,
`shattered` is counted with the range points of Breaker.points(d, 'dart'), and the dart flies on at 0.3 of its speed.
Opening the cabinet (UseCoffee on its box) brings the cup back to its shelf, empty and shown (cups.js refill).
Then an AK-47 shot (BP_LundenRifle.Shoot, no spread) breaks cup 1 and a wand's magic (BP_LundenNerf.Wave) cup 2, each
stood on the same spot and aimed at from about 4 m: the cup goes, the points are Breaker.points(d, 1) from the eye,
and no bullet hole or magic follows.
Pictures under Saved/NerfCups3240 when rendering.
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
RESULTS = PROJECT / "Saved/NerfCups3240"
P = json.loads((REPO / "tools/unreal-engine/nerf-params.json").read_text(encoding="utf-8"))
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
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
def nerf_cups():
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
            coffees = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenCoffee.BP_LundenCoffee_C")) if game else []
            if pawn and ctrls and coffees and len(ctrls[0].get_editor_property("ShardActors")) > 0:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        coffee = coffees[0]
        player = pawn.get_controller()
        cup = coffee.get_editor_property("Cups")[0]
        box = coffee.get_editor_property("CupBoxes")[0]
        centre, normal = prop("FaceCentre"), prop("FaceNormal")
        flat = u.Vector(normal.x, normal.y, 0).normal()
        spot = centre + flat * 150
        ground = ground_under(spot.x, spot.y, centre.z + 100)
        cup.set_actor_location(u.Vector(spot.x, spot.y, ground), False, True)
        cup.set_actor_hidden_in_game(False)  # (the cups wait hidden in their closed cabinet)
        result["cupStart"] = {"hidden": cup.get_editor_property("hidden"), "collision": cup.get_actor_enable_collision()}
        amounts = list(coffee.get_editor_property("CupAmounts"))
        amounts[0] = 0.6
        coffee.set_editor_property("CupAmounts", amounts)
        yield from stand(u.Vector(spot.x, spot.y, ground) + flat * 60 + flat.cross(u.Vector(0, 0, 1)) * 45, u.Vector(spot.x, spot.y, ground + 5))
        yield from photo("cup-before")
        # the shot: from 4 m along the target's normal at the cup's middle height, aimed up for the drop
        mid = u.Vector(spot.x, spot.y, ground + 4.5)
        start = mid + flat * 400
        speed, grav = prop("Speed"), prop("Gravity")
        t = 400 / speed
        aim = (mid + u.Vector(0, 0, 0.5 * grav * t * t) - start).normal()
        before = {"shattered": prop("Shattered"), "painted": prop("Painted")}
        result["onPath"] = ctrl.call_method("CupOnPath", (start, mid - flat * 20))
        ctrl.call_method("Fire", (start, aim))
        darts = prop("DVel")
        path = []
        v0 = darts[0].length() if darts else 0
        broke_at = None
        while elapsed() < 1e9:
            if prop("Shattered") > before["shattered"]:
                broke_at = elapsed()
                break
            path.append(xyz(prop("DPos")[0]))
            if not any(prop("DFlying")):
                break
            yield from wait("the dart's flight")
        yield from frames(.25)
        yield from photo("cup-shattered")
        live = [i for i, a in enumerate(prop("ShardActors")) if not a.get_editor_property("hidden")]
        shown = [c.get_owner().get_actor_label() for c in cup.get_components_by_class(u.PrimitiveComponent) if c.is_visible() and not c.get_editor_property("hidden_in_game")]
        for child in cup.get_attached_actors():
            shown += [child.get_actor_label() for c in child.get_components_by_class(u.PrimitiveComponent) if not c.get_editor_property("hidden_in_game") and c.is_visible()]
        row = {"shattered": prop("Shattered") - before["shattered"], "cupHidden": cup.get_editor_property("hidden") and not shown,
               "cupCollision": cup.get_actor_enable_collision(), "boxCollision": box.get_actor_enable_collision(),
               "liveShards": len(live), "painted": prop("Painted") - before["painted"], "points": prop("LastBreakPoints")}
        yield from frames(1.5)
        row["shardsDown"] = sum(1 for i in live if prop("ShardDown")[i])
        row["shardHeights"] = [round(prop("ShardPos")[i].z - prop("ShardGround")[i], 2) for i in live]
        result["break"] = row
        result["mid"] = xyz(mid)
        result["path"] = path[:40]
        want = int(min(60, math.floor(0.8 * 1.5 * max(0, 4 - 2) ** 1.5)))  # (Breaker.points from about 4 m: the dart's point before the cup)
        if row["shattered"] != 1 or not row["cupHidden"] or row["cupCollision"] or row["boxCollision"] or row["liveShards"] != 10 \
                or row["painted"] != 1 or not (want - 1 <= row["points"] <= want) or row["shardsDown"] < 8:
            raise RuntimeError(f"A dart must shoot the cup to pieces: {row} onPath {result.get('onPath')} start {result.get('cupStart')} mid {result['mid']} path {result['path'][:14]}")
        # opening the cabinet brings it back to its shelf, empty (cups.js refill)
        coffee.set_editor_property("CabinetOpen", False)
        refilled = coffee.get_editor_property("Refilled")
        coffee.call_method("UseCoffee", (coffee.get_editor_property("CabinetBox"), None, False))
        yield from frames(.3)
        home = coffee.get_editor_property("CupHomes")[0]
        back = {"refilled": coffee.get_editor_property("Refilled") - refilled, "open": coffee.get_editor_property("CabinetOpen"),
                "atHome": round((cup.get_actor_location() - home).length(), 2), "hidden": cup.get_editor_property("hidden"),
                "collision": cup.get_actor_enable_collision(), "boxCollision": box.get_actor_enable_collision(),
                "amount": coffee.get_editor_property("CupAmounts")[0],
                "meshesShown": sum(1 for a in [cup, *cup.get_attached_actors()] for c in a.get_components_by_class(u.StaticMeshComponent)
                                   if not c.get_editor_property("hidden_in_game") and not a.get_editor_property("hidden"))}
        result["refill"] = back
        if back["refilled"] != 1 or not back["open"] or back["atHome"] > 0.5 or back["hidden"] or not back["collision"] \
                or not back["boxCollision"] or back["amount"] > 0.01 or back["meshesShown"] < 1:
            raise RuntimeError(f"Opening the cabinet must bring the broken cup back to its shelf: {back}")
        # the AK-47's shot and a wand's magic (#3240): cups 1 and 2 on the same spot, aimed at from about 4 m
        rifle, = u.GameplayStatics.get_all_actors_with_tag(game, "rifle:controller")
        rifle.set_editor_property("Spread", 0.0)
        near = u.Vector(spot.x, spot.y, ground) + flat * 60 + flat.cross(u.Vector(0, 0, 1)) * 45
        far = spot + flat * 400
        far = u.Vector(far.x, far.y, ground_under(far.x, far.y, centre.z + 100))
        wands = list(prop("Wands"))
        for index, weapon in ((1, "rifle"), (2, "wand")):
            cup = coffee.get_editor_property("Cups")[index]
            cup.set_actor_location(u.Vector(spot.x, spot.y, ground), False, True)
            cup.set_actor_hidden_in_game(False)
            yield from frames(8.5 if index == 1 else 8.0)  # (the last break's shards are gone)
            yield from stand(near, u.Vector(spot.x, spot.y, ground + 5))
            yield from photo(f"{weapon}-before")
            yield from stand(far, u.Vector(spot.x, spot.y, ground + 4.5))
            eye = player.player_camera_manager.get_camera_location()
            metres = (eye - u.Vector(spot.x, spot.y, ground + 4.5)).length() / 100 - 0.05
            count = lambda: {"shattered": prop("Shattered"), "holes": rifle.get_editor_property("HolesMade"),
                             "hits": rifle.get_editor_property("Hits"), "magics": prop("Magics")}
            before = count()
            if weapon == "rifle":
                rifle.call_method("Shoot")
            else:
                ctrl.call_method("Wave", (wands[0], 0.0))
            row = {k: v - before[k] for k, v in count().items()}
            row.update({"metres": round(metres, 2), "points": prop("LastBreakPoints"),
                        "want": int(min(60, math.floor(0.8 * max(0.0, metres - 2) ** 1.5))),
                        "cupHidden": cup.get_editor_property("hidden"), "cupCollision": cup.get_actor_enable_collision(),
                        "liveShards": sum(1 for a in prop("ShardActors") if not a.get_editor_property("hidden"))})
            yield from stand(near, u.Vector(spot.x, spot.y, ground + 5))
            yield from photo(f"{weapon}-shattered")
            row["liveShards"] = sum(1 for a in prop("ShardActors") if not a.get_editor_property("hidden"))
            result[weapon] = row
            if row["shattered"] != 1 or row["holes"] or row["hits"] or row["magics"] or not row["cupHidden"] or row["cupCollision"] \
                    or row["liveShards"] != 10 or row["points"] != row["want"] or row["points"] < 1:
                raise RuntimeError(f"The {weapon} must break the cup: {row}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_NERF_CUPS_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
