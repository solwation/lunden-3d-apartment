"""#2823 PIE verification: first-person hand motions (reach, pet, wash/dry + water drops, two-arm cat hug, bicycle grip)
and avatar look (skin tone, sleeve colour, long/short bare arm, ring + metal, bracelet, watch) on L_Lunden.

Run via run-tests.ps1 -Filter Editor.Python.Lunden.test_hand_motions (with -WithRhi for comparison screenshots).
Writes Saved/Hand2823/result.json and PNGs; logs LUNDEN_HAND_2823_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import player_view  # noqa: E402
import save_isolation  # noqa: E402
from png_export import export_png  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Hand2823"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT.mkdir(parents=True, exist_ok=True)
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
CONTRACT = json.loads((TOOLS / "hand-contract.json").read_text(encoding="utf-8"))

HAND_CLS = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
WASH_CLS = "/Game/Lunden/HandWash/BPC_LundenHandWash.BPC_LundenHandWash_C"
CAT_CLS = "/Game/Lunden/Cats/BP_LundenIndoorCat.BP_LundenIndoorCat_C"
SAVE_LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
AVATAR_CLS = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"

editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0}.items():
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:hand2823-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def all_hand_components(hand):
    out = []
    for prop in ("HandParts", "HandLeftParts", "HandExtraParts"):
        out.extend(list(hand.get_editor_property(prop)))
    return out


def picture(game, pawn, hand, name):
    """Capture the player's first-person view (960x600) with both arms, accessories and drops visible."""
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = u.GameplayStatics.get_all_actors_with_tag(game, "test:hand2823-capture")[0]
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = actor.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    keep = set(all_hand_components(hand))
    comp.clear_hidden_components()
    for c in pawn.get_components_by_class(u.PrimitiveComponent):
        if c not in keep:
            comp.hide_component(c)
    av_cls = u.load_class(None, AVATAR_CLS)
    avatars = list(u.GameplayStatics.get_all_actors_of_class(game, av_cls)) if av_cls else []
    for field, value in {
        "hidden_actors": [actor, *pawn.get_attached_actors(True, True), *avatars],
        "texture_target": target,
        "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
        "fov_angle": player_view.capture_fov(camera, target),
        "always_persist_rendering_state": True,
        "override_custom_near_clipping_plane": True,
        "custom_near_clipping_plane": 10.0,
    }.items():
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, 960, 600)
    at, rot = camera.get_camera_location(), camera.get_camera_rotation()
    return {
        "unreal": [round(v, 2) for v in (at.x, at.y, at.z)],
        "yaw": round(rot.yaw, 2),
        "pitch": round(rot.pitch, 2),
        "fov": round(camera.get_fov_angle(), 2),
    }


u.AutomationScheduler.set_latent_command_timeout(240)


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "steps": [], "views": {}}, []
    try:
        deadline = time.monotonic() + 210
        pawn = None
        while not pawn:
            if time.monotonic() > deadline:
                raise RuntimeError("PIE did not possess a pawn")
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            yield
        pc, movement = pawn.get_controller(), pawn.character_movement
        now = lambda: u.GameplayStatics.get_time_seconds(game)

        def seconds(t):
            end = now() + t
            while now() < end:
                if time.monotonic() > deadline:
                    raise RuntimeError("test_hand_motions timed out")
                yield

        def key(name, value):
            cmd = f"Input.+key {name} {value}" if value else f"Input.-key {name}"
            u.SystemLibrary.execute_console_command(game, cmd, pc)

        def press(wait=0.35):
            key("E", 1)
            yield
            key("E", 0)
            if wait > 0:
                yield from seconds(wait)

        def say(label, ok, **more):
            row = {"step": label, "ok": bool(ok), **more}
            result["steps"].append(row)
            if not ok:
                problems.append(f"{label}: {row}")

        hand_cls = u.load_class(None, HAND_CLS)
        wash_cls = u.load_class(None, WASH_CLS)
        cat_cls = u.load_class(None, CAT_CLS)
        save_lib = u.load_class(None, SAVE_LIB)
        hand = pawn.get_component_by_class(hand_cls)
        wash = pawn.get_component_by_class(wash_cls)
        if not hand or not wash:
            raise RuntimeError("Missing BPC_LundenHand or BPC_LundenHandWash on player")

        while not hand.get_editor_property("HomeReady"):
            if time.monotonic() > deadline:
                raise RuntimeError("BPC_LundenHand.HomeReady did not become true")
            yield
        if RHI:
            skies = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            if skies:
                skies[0].call_method("UpdateSky")
        yield from seconds(0.5)

        half = pawn.capsule_component.get_scaled_capsule_half_height()
        rparts = list(hand.get_editor_property("HandParts"))
        lparts = list(hand.get_editor_property("HandLeftParts"))
        extra = list(hand.get_editor_property("HandExtraParts"))
        say("rig components created", len(rparts) == 3 and len(lparts) == 3 and len(extra) == 8,
            right=len(rparts), left=len(lparts), extra=len(extra))
        r_drops, l_drops, r_ring, l_ring, r_brac, l_brac, r_watch, l_watch = extra

        def stand(x, y, z, target):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.35)
            eye_p = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye_p, target))
            yield from seconds(0.25)

        # --- 1. Avatar look on held item (skin, sleeve colour, sleeves short/long, ring + metal, bracelet, watch) ---
        C = M["interaction"]["carry"]
        rem_idx, rem_item = next((n, i) for n, i in enumerate(C["items"]) if i["id"].startswith("furn_remote_"))
        remote = u.GameplayStatics.get_all_actors_with_tag(game, rem_item["id"])[0]
        rem_home = remote.get_actor_location()
        yield from stand(398, 985, 1.4, rem_home)
        yield from press(0.3)
        say("remote taken for look test", hand.get_editor_property("Held") == rem_idx and hand.get_editor_property("ActiveHandMode") == 3)

        look_by_name = {f["name"]: f for f in CONTRACT["fixtures"]["looks"]}
        # Custom look 1: dark skin (9), red long sleeves (10), gold right ring (9, metal 0), left classic watch (1)
        lk1 = look_by_name["dark-red-long-gold-right-ring-left-watch"]
        u.get_default_object(save_lib).call_method("SetLookCode", (lk1["code"], game))
        yield from seconds(0.15)
        skin_mid = hand.get_editor_property("SkinMID")
        sleeve_mid = hand.get_editor_property("SleeveMID")
        metal_mid = hand.get_editor_property("MetalMID")
        skin_col1 = skin_mid.get_vector_parameter_value("SkinColor")
        want_skin1 = CONTRACT["colours"]["palettes"]["skin"][9]["linear"]
        sleeve_col1 = sleeve_mid.get_vector_parameter_value("SleeveColor")
        want_top1 = CONTRACT["colours"]["palettes"]["top"][10]["linear"]
        say("look1 dark skin + red long sleeve + right gold ring applied via SyncLook",
            hand.get_editor_property("LookSkinIndex") == 9
            and hand.get_editor_property("LookTopIndex") == 10
            and hand.get_editor_property("LookSleeved") is True
            and hand.get_editor_property("LookRing") == 9
            and hand.get_editor_property("LookMetal") == 0
            and hand.get_editor_property("LookWatch") == 1
            and rparts[1].is_visible()
            and rparts[2].static_mesh.get_name() == "SM_LundenHandArm"
            and r_ring.is_visible()
            and not l_ring.is_visible()
            and not r_watch.is_visible()
            and math.dist((skin_col1.r, skin_col1.g, skin_col1.b), want_skin1) < 1e-3
            and math.dist((sleeve_col1.r, sleeve_col1.g, sleeve_col1.b), want_top1) < 1e-3,
            skin=[round(skin_col1.r, 4), round(skin_col1.g, 4), round(skin_col1.b, 4)],
            sleeve=[round(sleeve_col1.r, 4), round(sleeve_col1.g, 4), round(sleeve_col1.b, 4)],
            ringMesh=r_ring.static_mesh.get_name() if r_ring.static_mesh else None)
        if RHI:
            result["views"]["look-dark-red-ring"] = picture(game, pawn, hand, "unreal-look-dark-red-ring")

        # Custom look 2: light skin (0), short sleeves (bare arm, no cuff), silver metal (1), right bracelet (5) + right sport watch (6)
        lk2 = look_by_name["light-short-silver-left-ring-right-bracelet-watch"]
        u.get_default_object(save_lib).call_method("SetLookCode", (lk2["code"], game))
        yield from seconds(0.15)
        metal_col2 = metal_mid.get_vector_parameter_value("MetalColor")
        want_metal2 = CONTRACT["colours"]["palettes"]["metal"][1]["linear"]
        say("look2 bare arm (no cuff) + right silver bracelet + right sport watch",
            hand.get_editor_property("LookSkinIndex") == 0
            and hand.get_editor_property("LookSleeved") is False
            and not rparts[1].is_visible()
            and rparts[2].static_mesh.get_name() == "SM_LundenHandBareArm"
            and not r_ring.is_visible()
            and r_brac.is_visible()
            and r_watch.is_visible()
            and math.dist((metal_col2.r, metal_col2.g, metal_col2.b), want_metal2) < 1e-3,
            armMesh=rparts[2].static_mesh.get_name() if rparts[2].static_mesh else None,
            bracMesh=r_brac.static_mesh.get_name() if r_brac.static_mesh else None,
            watchMesh=r_watch.static_mesh.get_name() if r_watch.static_mesh else None)
        if RHI:
            result["views"]["look-bare-watch-bracelet"] = picture(game, pawn, hand, "unreal-look-bare-watch-bracelet")

        # Switch back to look 1 for the motion views (high contrast dark skin + red sleeve + gold right ring + left watch)
        u.get_default_object(save_lib).call_method("SetLookCode", (lk1["code"], game))
        yield from seconds(0.15)

        # Put remote back home
        yield from stand(398, 985, 1.4, rem_home)
        yield from press(0.3)
        say("remote returned home", hand.get_editor_property("Held") == -1 and hand.get_editor_property("ActiveHandMode") == 0)

        # --- 2. Reach motion (E on a shut tap / BP_LundenSwingDoor with empty hand) ---
        tap_row = next(row for row in M["interaction"]["taps"] if row["id"] == "tap_blandaren_l0_x42_z468")
        tap = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + tap_row["id"])[0]
        tap_pt = u.Vector(*tap_row["pick"]["unreal"])
        for dx, dy in ((90, 0), (0, -95), (0, 95), (60, 40), (60, -40), (-60, 40), (-60, -40), (45, 0)):
            yield from stand(tap_pt.x + dx, tap_pt.y + dy, 1.4, tap_pt)
            hand.call_method("Look")
            hit = hand.get_editor_property("HitActor")
            if hit and hit.get_attach_parent_actor() == tap and hand.get_editor_property("HitDistance") > 60.0:
                break
        if tap.get_editor_property("TargetOpen"):
            tap.call_method("CloseDoor")
            yield from seconds(0.4)
        # Press E on shut tap -> opens tap AND triggers StartReach(HitPoint) with spread open hand (ActiveHandMode == 6)
        key("E", 1)
        yield
        key("E", 0)
        reach_ok = False
        r_loc = [0.0, 0.0, 0.0]
        for _ in range(40):
            yield
            rt = hand.get_editor_property("ReachT")
            if hand.get_editor_property("ActiveHandMode") == 6 and 0.30 <= rt < 0.70:
                r_loc = [round(v, 2) for v in rparts[0].get_editor_property("relative_location").to_tuple()]
                reach_ok = (rparts[0].is_visible()
                            and rparts[0].static_mesh.get_name() == "SM_LundenHand_spread"
                            and not lparts[0].is_visible()
                            and r_loc[0] > 40.0 and r_loc[2] > -45.0)
                if RHI and reach_ok:
                    at = hand.get_editor_property("HitPoint")
                    result["views"]["reach"] = {**picture(game, pawn, hand, "unreal-reach"), "reachT": round(rt, 3),
                                                "point": [round(v, 2) for v in (at.x, at.y, at.z)]}
                break
        say("reach animation plays on E for tap/door with spread hand", reach_ok,
            mode=hand.get_editor_property("ActiveHandMode"),
            reachT=round(hand.get_editor_property("ReachT"), 3),
            mesh=rparts[0].static_mesh.get_name() if rparts[0].static_mesh else None,
            rLoc=r_loc)
        yield from seconds(0.5)
        say("reach hides again after 0.4 s", hand.get_editor_property("ActiveHandMode") == 0 and not rparts[0].is_visible())

        # The front door goes through the hand's fall-through to UseDoor, not through another component's TryUse
        door_row = next(d for d in M["doors"] if d["id"] == "door_l0_x80_z0")
        door = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + door_row["id"])[0]
        hinge = door_row["hinge"]["unreal"]
        mid = u.Vector(hinge[0] + door_row["width"] * 50, hinge[1], 110)
        yield from stand(mid.x, mid.y + 95, hinge[2] + 1.4, mid)
        was_open = door.get_editor_property("TargetOpen")
        key("E", 1)
        yield
        key("E", 0)
        door_reach = False
        for _ in range(40):
            yield
            if hand.get_editor_property("ActiveHandMode") == 6 and 0.30 <= hand.get_editor_property("ReachT") < 0.70:
                door_reach = rparts[0].is_visible() and not lparts[0].is_visible()
                break
        say("reach plays on E for the front door, which still opens",
            door_reach and door.get_editor_property("TargetOpen") != was_open,
            mode=hand.get_editor_property("ActiveHandMode"), reachT=round(hand.get_editor_property("ReachT"), 3),
            wasOpen=was_open, open=door.get_editor_property("TargetOpen"))
        yield from seconds(0.6)
        yield from stand(tap_pt.x + dx, tap_pt.y + dy, 1.4, tap_pt)  # back at the tap for the wash

        # --- 3. Wash hands (both full arms + cuffs + avatar look + water drops) ---
        if not tap.get_editor_property("TargetOpen"):
            yield from press(0.4)
        yield from press(0.85)
        say("wash shows both full arms + cuffs + right ring + left watch + wet drops",
            hand.get_editor_property("ActiveHandMode") == 5
            and wash.get_editor_property("Job") == 1
            and all(p.is_visible() for p in rparts)
            and all(p.is_visible() for p in lparts)
            and r_ring.is_visible()
            and l_watch.is_visible()
            and r_drops.is_visible()
            and l_drops.is_visible()
            and hand.get_editor_property("HandWet") > 0.3,
            mode=hand.get_editor_property("ActiveHandMode"),
            wet=round(hand.get_editor_property("HandWet"), 3),
            drops=[r_drops.is_visible(), l_drops.is_visible()])
        if RHI:
            result["views"]["wash"] = picture(game, pawn, hand, "unreal-wash")
        yield from seconds(1.8)
        say("after wash hands stay wet and hidden while empty",
            wash.get_editor_property("Job") == 0 and hand.get_editor_property("HandWet") > 0.8 and not rparts[0].is_visible())

        # --- 4. Petting & Two-arm Hug on indoor cat ---
        cat_actors = list(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, CAT_CLS)))
        say("indoor cat controller found", len(cat_actors) == 1)
        if cat_actors:
            cat = cat_actors[0]
            figs = list(cat.get_editor_property("FigureActors"))
            fig = figs[0]
            # Place cat on living-room floor visible and uncarried so we can pet and pick up via real E
            cat_pos = u.Vector(340, 960, 0.0)
            fig.set_actor_location_and_rotation(cat_pos, u.Rotator(0, 0, 90), False, True)
            fig.set_actor_hidden_in_game(False)
            cat.set_editor_properties({"Visible": True, "Carried": False, "Leaving": False, "Released": False,
                                       "PetT": 0.0, "Figure": 0, "Rest": 0})
            yield from stand(340, 895, 1.4, u.Vector(cat_pos.x, cat_pos.y, 24.0))
            yield from press(0.4)
            say("petting indoor cat shows palm-down right hand stroking cat (curl 0.15)",
                hand.get_editor_property("ActiveHandMode") == 4
                and cat.get_editor_property("PetT") > 0.5
                and all(p.is_visible() for p in rparts)
                and not lparts[0].is_visible()
                and rparts[0].static_mesh.get_name() == "SM_LundenHand_015",
                mode=hand.get_editor_property("ActiveHandMode"),
                petT=round(cat.get_editor_property("PetT"), 2),
                mesh=rparts[0].static_mesh.get_name() if rparts[0].static_mesh else None,
                rLoc=[round(v, 2) for v in rparts[0].get_editor_property("relative_location").to_tuple()])
            if RHI:
                result["views"]["pet"] = picture(game, pawn, hand, "unreal-pet")

            # Second E while purring picks up the cat -> two-arm hug (ActiveHandMode == 2, curl 0.45)
            yield from press(0.35)
            say("carrying indoor cat shows two-arm hug (curl 0.45) with right ring + left watch",
                cat.get_editor_property("Carried") is True
                and hand.get_editor_property("ActiveHandMode") == 2
                and all(p.is_visible() for p in rparts)
                and all(p.is_visible() for p in lparts)
                and rparts[0].static_mesh.get_name() == "SM_LundenHand_045"
                and lparts[0].static_mesh.get_name() == "SM_LundenHand_045"
                and r_ring.is_visible()
                and l_watch.is_visible(),
                mode=hand.get_editor_property("ActiveHandMode"),
                rMesh=rparts[0].static_mesh.get_name() if rparts[0].static_mesh else None,
                lMesh=lparts[0].static_mesh.get_name() if lparts[0].static_mesh else None)
            if RHI:
                result["views"]["hug"] = picture(game, pawn, hand, "unreal-hug")

            # Put cat down via PutBack so hand is free for bicycle test
            cat.call_method("PutBack")
            yield from seconds(0.25)
            say("putting cat down hides hug arms", not cat.get_editor_property("Carried") and hand.get_editor_property("ActiveHandMode") == 0)

        # --- 5. Bicycle handlebar grip (both hands gripping handlebar, curl 1.00) ---
        bike_ctls = list(u.GameplayStatics.get_all_actors_with_tag(game, "yard-bicycle:controller"))
        say("yard bicycle controller found", len(bike_ctls) == 1)
        if bike_ctls:
            bike_ctl = bike_ctls[0]
            pick = bike_ctl.get_editor_property("Pick")
            pp_loc = pick.get_actor_location()
            pawn.set_actor_location(u.Vector(pp_loc.x + 70, pp_loc.y, pp_loc.z + half - 25), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.4)
            bike_ctl.call_method("Mount")
            yield from seconds(0.25)
            # Tilt camera toward the handlebars (-38 deg) so both gripping hands, cuffs, bar and courtyard are framed
            cur_rot = pc.get_control_rotation()
            pc.set_control_rotation(u.Rotator(0.0, -38.0, cur_rot.yaw))
            # Step explicit ticks so PlayerCameraManager AND BPC_LundenHand.EventTick both sync to -38 deg
            for _ in range(10):
                yield
            r_bloc = [round(v, 2) for v in rparts[0].get_editor_property("relative_location").to_tuple()]
            l_bloc = [round(v, 2) for v in lparts[0].get_editor_property("relative_location").to_tuple()]
            say("riding bicycle shows both hands gripping handlebars (curl 1.00)",
                bike_ctl.get_editor_property("Active") is True
                and hand.get_editor_property("ActiveHandMode") == 1
                and all(p.is_visible() for p in rparts)
                and all(p.is_visible() for p in lparts)
                and rparts[0].static_mesh.get_name() == "SM_LundenHand_100"
                and lparts[0].static_mesh.get_name() == "SM_LundenHand_100"
                and r_ring.is_visible()
                and l_watch.is_visible()
                and r_bloc[0] > 50.0 and -50.0 < r_bloc[2] < -20.0
                and abs(r_bloc[1] - 25.0) < 6.0 and abs(l_bloc[1] + 25.0) < 6.0,
                mode=hand.get_editor_property("ActiveHandMode"),
                active=bike_ctl.get_editor_property("Active"),
                rLoc=r_bloc,
                lLoc=l_bloc)
            if RHI:
                result["views"]["bike"] = picture(game, pawn, hand, "unreal-bike")
            bike_ctl.call_method("Dismount")
            yield from seconds(0.3)
            say("dismounting bicycle clears grip and hides arms",
                not bike_ctl.get_editor_property("Active") and hand.get_editor_property("ActiveHandMode") == 0 and not rparts[0].is_visible())

        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_HAND_2823_RESULT " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_HAND_2823 failed: " + "; ".join(problems))
        u.log("LUNDEN_HAND_2823_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
