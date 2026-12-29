"""The AK-47 in the NORDLI chest in Sovrum 1's Klk: take it, shoot, fire automatically, reload and put it back (#3069,
src/rifle.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_rifle.

PIE on L_Lunden, real input where the web has one:
1. The chest's wide bottom drawer is shut: the rifle lies in it on the drawer's pivot, the zone's still copy is hidden and the
   rifle's grab box is off.
2. E on the drawer opens it (the rifle rides out with it, its grab box answers); E on the rifle takes it (the click).
3. A click at the floor fires one shot: a round gone, the flash, the recoil, a bullet hole where the eye's line meets the floor.
4. The button held (HoldOverride stands in for a held mouse button): automatic fire at RIFLE.rpm until the magazine is
   empty, then the reload: the magazine drops and lands on the floor, a fresh one clicks in, the magazine is full again.
5. At the Nerf target (risen while the rifle is held) a shot at the face scores and leaves a hole on it.
6. Back at the drawer: E into the open drawer puts the rifle back, E on the drawer shuts it with the rifle in it.
#3299: ShotHit through a blocking part without a material (a bare box the test puts 100 m up) hits it without a script error.
Pictures under Saved/Rifle3069 when rendering.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Rifle3069"
C = json.loads((REPO / "tools/unreal-engine/rifle-contract.json").read_text(encoding="utf-8"))
DRAWER = "furn_nordli_l1_x450_z524__79"
ZONE_GUN = "furn_nordli_l1_x450_z524__78"
ROW = next(r for r in json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["storage"] if r["id"] == DRAWER)
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
BARE_TAG, BARE_HALF = "test:bare-part-3299", 50.0  # (#3299: a box component has no material: GetMaterial(0) is None)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(400)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


@u.AutomationScheduler.add_latent_command
def rifle():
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
    bare = actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*ROW["closed"]["unreal"]) + u.Vector(0, 0, 10000))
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
                                 "fov": round(cam.get_fov_angle(), 2), "ammo": prop("Ammo")}

    def held():
        return hand.get_editor_property("Held")

    def look_at(point):
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), point))

    def click():
        asked = prop("Asks")
        yield from key("LeftMouseButton", .03)
        if prop("Asks") == asked:  # (an injected click is sometimes lost: as test_saber.py)
            result["injectedClickRetries"] = result.get("injectedClickRetries", 0) + 1
            yield from key("LeftMouseButton", .03)

    def stand_at_drawer():
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        pawn.set_actor_location(u.Vector(stand.x, stand.y, closed.z + half + 10), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(1.0)

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = u.GameplayStatics.get_all_actors_with_tag(game, "rifle:controller") if game else []
            nerfs = u.GameplayStatics.get_all_actors_with_tag(game, "nerf:controller") if game else []
            if pawn and ctrls and nerfs:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        nerf = nerfs[0]
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not hand.get_editor_property("HomeReady"):
            yield from wait("the hand's homes")
        gun, drawer, mag = prop("Gun"), prop("Drawer"), prop("Mag")
        index = list(hand.get_editor_property("ItemTags")).index(C["carry"]["id"])
        home = gun.get_actor_transform()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        closed, opened = (u.Vector(*ROW[k]["unreal"]) for k in ("closed", "open"))
        outward = (opened - closed).normal()
        stand = closed + outward * 50  # (the Klk's floor in front of the chest is 73 cm deep)
        front = [a for a in drawer.get_attached_actors() if any(str(t) == "storage-use:" + DRAWER for t in a.tags)]

        # 0. #3299: a shot meeting a part without a material hits it (ShotHit branches on IsValid before reading the material)
        bare_box, = u.GameplayStatics.get_all_actors_with_tag(game, BARE_TAG)
        at = bare_box.get_actor_location()
        out = ctrl.call_method("ShotHit", (at - u.Vector(300, 0, 0), at + u.Vector(300, 0, 0)))
        bare_row = {"step": "bare part", "hit": bool(out[0]), "point": xyz(out[1]), "box": xyz(at),
                    "onBox": out[4] == bare_box.collision_component}
        result["play"].append(bare_row)
        if not bare_row["hit"] or not bare_row["onBox"] or abs(out[1].x - (at.x - BARE_HALF)) > 2:
            raise RuntimeError(f"A shot must hit a part without a material: {bare_row}")

        # 1. the shut drawer
        yield from stand_at_drawer()
        zone = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, ZONE_GUN)]
        shut = {"step": "shut", "onDrawer": gun.get_attach_parent_actor() == drawer, "home": xyz(home.translation),
                "contractHome": C["home"]["location"], "zoneCopyHidden": [a.get_editor_property("hidden") for a in zone],
                "pickCollides": prop("GunPick").get_actor_enable_collision(), "drawerOpen": drawer.get_editor_property("TargetOpen"),
                "frontPick": bool(front)}
        result["play"].append(shut)
        if not shut["onDrawer"] or shut["pickCollides"] or shut["drawerOpen"] or not zone or not all(shut["zoneCopyHidden"]) or not front \
                or (home.translation - u.Vector(*C["home"]["location"])).length() > 1:
            raise RuntimeError(f"The rifle must lie in the shut drawer, out of reach, the zone's copy hidden: {shut}")

        # 2. E on the drawer's front opens it; E on the rifle takes it
        look_at(front[0].get_actor_location())
        yield from frames(.3)
        yield from key("E", 1.0)
        moved = gun.get_actor_location() - home.translation
        opened_row = {"step": "open", "drawerOpen": drawer.get_editor_property("TargetOpen"), "moved": xyz(moved),
                      "pickCollides": prop("GunPick").get_actor_enable_collision()}
        result["play"].append(opened_row)
        if not opened_row["drawerOpen"] or abs(moved.dot(outward) - C["drawer"]["out"]) > 1.5 or not opened_row["pickCollides"]:
            raise RuntimeError(f"E must open the drawer with the rifle riding out in it: {opened_row}")
        look_at(u.MathLibrary.transform_location(gun.get_actor_transform(), u.Vector(*C["carry"]["grab"]["centre"])))
        yield from frames(.3)
        yield from photo("drawer-open")
        yield from key("E", .4)
        if held() != index or prop("Takes") != 1 or not prop("Held"):
            raise RuntimeError(f"E must take the rifle: held {held()} (want {index}), takes {prop('Takes')}")

        # 3. out at the Nerf target (risen while the rifle is held): one click at its face from 6 m fires one shot that scores
        centre, normal = nerf.get_editor_property("FaceCentre"), nerf.get_editor_property("FaceNormal")
        pawn.set_actor_location(centre + normal * 600 + u.Vector(0, 0, 20), False, True)
        pawn.character_movement.stop_movement_immediately()
        while nerf.get_editor_property("K") < 0.999:
            yield from wait("the target to rise")
        yield from frames(.5)
        centre = nerf.get_editor_property("FaceCentre")
        look_at(centre)
        yield from frames(.3)
        yield from photo("held")
        ctrl.set_editor_property("FlashT", 5.0)  # (for the picture only: the web's flash lasts 0.045 s)
        yield from frames(1.5)  # (the flash's material compiles on its first frame in the editor)
        yield from photo("flash")
        if RHI:
            # #3253: same star, camera and sunlight at the old emissive strength. No random shot or recoil between frames.
            surfaces = [part.static_mesh_component for part in prop("FlashParts")]
            materials = [mesh.get_material(0) for mesh in surfaces]
            for mesh in surfaces:
                mesh.create_dynamic_material_instance(0).set_scalar_parameter_value("FlashGlow", 4.0)
            ctrl.set_editor_property("FlashT", 5.0)
            yield from frames(1.5)
            yield from photo("flash-before")
            for mesh, material in zip(surfaces, materials):
                mesh.set_material(0, material)
        ctrl.set_editor_property("FlashT", 0.0)
        yield from frames(.2)
        before = {k: nerf.get_editor_property(k) for k in ("Total", "TargetHits")}
        yield from click()
        one = {"step": "one shot at the target", "shots": prop("Shots"), "ammo": prop("Ammo"), "hits": prop("Hits"), "holes": prop("HolesMade"),
               "hit": xyz(prop("LastHit")), "face": xyz(centre), "targetHits": prop("TargetHits"),
               "nerfHits": nerf.get_editor_property("TargetHits") - before["TargetHits"], "points": nerf.get_editor_property("Total") - before["Total"],
               "targetMarks": len(nerf.get_editor_property("TargetMarks")), "kick": round(prop("Kick"), 3)}
        yield from frames(.3)
        one["firingAfterRelease"] = prop("Firing")
        one["shotsAfterRelease"] = prop("Shots")
        result["play"].append(one)
        if one["shots"] != 1 or one["ammo"] != C["rifle"]["mag"] - 1 or one["hits"] != 1 or one["holes"] != 1 or one["firingAfterRelease"] \
                or one["shotsAfterRelease"] != 1 or one["targetHits"] != 1 or one["nerfHits"] != 1 or one["points"] <= 0 or one["targetMarks"] < 1:
            raise RuntimeError(f"A click must fire one shot that scores on the target and leaves a hole on it: {one}")
        yield from photo("target")

        # 4. held (HoldOverride for the held mouse button): automatic fire at the ground 3.5 m ahead until empty, then the reload
        feet = pawn.get_actor_location() - u.Vector(0, 0, half)
        look_at(feet - u.Vector(normal.x, normal.y, 0).normal() * 350)
        yield from frames(.3)
        ctrl.set_editor_property("HoldOverride", True)
        start, t0 = prop("Shots"), elapsed()
        yield from click()
        yield from frames(1.0)
        rate = (prop("Shots") - start) / (elapsed() - t0)
        while prop("Reload") < 0 and prop("ReloadIn") <= 0 and prop("Ammo") > 0:
            yield from wait("the magazine to empty")
        auto = {"step": "automatic", "rate": round(rate, 2), "shots": prop("Shots"), "ammo": prop("Ammo"), "holes": prop("HolesMade"),
                "hit": xyz(prop("LastHit")), "actor": prop("LastHitActor").get_actor_label() if prop("LastHitActor") else None}
        ctrl.set_editor_property("HoldOverride", False)
        while prop("MagsDropped") < 1:
            yield from wait("the magazine to drop")
        yield from frames(.1)
        yield from photo("reload")
        while prop("Reload") >= 0:
            yield from wait("the reload")
        while prop("MagsLanded") < 1:
            yield from wait("the magazine to land")
        drop = prop("Drops")[0]
        auto.update({"reloads": prop("Reloads"), "ammoAfter": prop("Ammo"), "dropped": prop("MagsDropped"), "landed": prop("MagsLanded"),
                     "dropAt": xyz(drop.get_actor_location()), "dropShown": not drop.get_editor_property("hidden"),
                     "magShown": mag.static_mesh_component.is_visible()})
        result["play"].append(auto)
        if abs(rate - C["rifle"]["rpm"] / 60) > 1.5 or auto["shots"] != C["rifle"]["mag"] or auto["holes"] != C["rifle"]["mag"] \
                or auto["reloads"] != 1 or auto["ammoAfter"] != C["rifle"]["mag"] or not auto["dropShown"] or not auto["magShown"]:
            raise RuntimeError(f"Held, it must fire at RIFLE.rpm until empty, a hole for each, and reload: {auto}")
        look_at(prop("LastHit"))
        yield from frames(.2)
        yield from photo("holes")
        look_at(drop.get_actor_location())
        yield from frames(.2)
        yield from photo("dropped-magazine")

        # 5. back to the drawer: E into it puts the rifle back, E on its front shuts it
        yield from stand_at_drawer()
        look_at(home.translation + outward * C["drawer"]["out"])
        yield from frames(.3)
        yield from key("E", .5)
        back = {"step": "put back", "held": held(), "puts": prop("Puts"), "onDrawer": gun.get_attach_parent_actor() == drawer,
                "at": xyz(gun.get_actor_location())}
        result["play"].append(back)
        if held() != -1 or prop("Puts") != 1 or not back["onDrawer"]:
            raise RuntimeError(f"E into the open drawer must put the rifle back in it: {back}")
        look_at(front[0].get_actor_location())
        yield from frames(.3)
        yield from key("E", 1.0)
        shut2 = {"step": "shut again", "drawerOpen": drawer.get_editor_property("TargetOpen"), "at": xyz(gun.get_actor_location()),
                 "fromHome": round((gun.get_actor_location() - home.translation).length(), 2),
                 "pickCollides": prop("GunPick").get_actor_enable_collision()}
        result["play"].append(shut2)
        if shut2["drawerOpen"] or shut2["fromHome"] > 1.0 or shut2["pickCollides"]:
            raise RuntimeError(f"E must shut the drawer with the rifle back at home in it: {shut2}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_RIFLE_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
        actors.destroy_actor(bare)
