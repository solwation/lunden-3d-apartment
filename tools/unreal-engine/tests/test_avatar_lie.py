"""Verify the ordinary L1007 bed and the local, mirrored and peer lying poses."""
import json
import math
from pathlib import Path
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation
import viewport_capture
from png_export import export_png

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
REST = "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "495374113"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = PROJECT / "Saved/AvatarLie2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)


PARTS = json.loads((TOOLS / "avatar-parts.json").read_text(encoding="utf-8"))["pieces"]
HAIR = {p["name"] for p in PARTS if "hair" in p or any(set(box) == {"style"} for box in p["any"])}


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def wait_for(action, reason, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        outcome = action()
        if outcome:
            return outcome
        yield
    raise RuntimeError(reason)


def wait(game, seconds):
    finish = u.GameplayStatics.get_time_seconds(game) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(game) >= finish, "PIE stopped advancing")


def press_e(game, controller):
    u.SystemLibrary.execute_console_command(game, "Input.+key E 1", controller)
    yield
    u.SystemLibrary.execute_console_command(game, "Input.-key E", controller)


def bone_points(mesh, names):
    return {bone: mesh.get_socket_location(bone) for bone in names}


def projection(points, pelvis, facing):
    centre = points[pelvis]
    side = u.Vector(-facing.y, facing.x, 0)
    return {bone: [round((point - centre).dot(facing), 1), round((point - centre).dot(side), 1), round(point.z - centre.z, 1)]
            for bone, point in points.items()}


def trace_lie(avatars, facing, result):
    stock_names = ("head", "pelvis", "foot_l", "foot_r")
    diagnostics = {}
    for name, avatar in avatars.items():
        mesh = avatar.get_editor_property("Body")
        figure = avatar.get_editor_property("Look").get_editor_property("Figure")
        animation = mesh.get_anim_instance()
        diagnostics[name] = {
            "yaw": avatar.get_actor_rotation().yaw,
            "animPose": animation.get_editor_property("Pose"),
            "animResting": animation.get_editor_property("Sitting"),
            "mannequinAlongActorForward": projection(bone_points(mesh, stock_names), "pelvis", facing),
            "figureAlongActorForward": projection(bone_points(figure, ("head", "hips", "footL", "footR")), "hips", facing),
        }
    result["poseDiagnosticsCm"] = diagnostics
    u.log("LUNDEN_AVATAR_LIE_DIAGNOSTICS " + json.dumps(diagnostics))


def check_lie(avatar, name, facing):
    require(avatar.get_editor_property("Pose") == 2, f"{name} never received the real lying pose")
    require(avatar.get_editor_property("LookCode") == LOOK, f"{name} changed the selected look code")
    figure = avatar.get_editor_property("Look").get_editor_property("Figure")
    points = bone_points(figure, ("head", "hips", "footL", "footR"))
    centre = points["hips"]
    for side in "LR":
        foot = points["foot" + side]
        along = (foot - centre).dot(facing)
        require(along > 60, f"{name} foot{side} reaches {along:.1f} cm along the bed, expected >60 cm")
        require(abs(foot.z - centre.z) < 27, f"{name} feet were too far from the horizontal bed pose")
    if name != "first person":
        require((centre - points["head"]).dot(facing) > 36, f"{name} head did not extend toward the pillow")
    return points


def check_hair_box(avatar, name, result):
    """#3277: the hair's culling box holds the head where it really is, or the hair goes away while the head is in view."""
    look = avatar.get_editor_property("Look")
    head = look.get_editor_property("Figure").get_socket_location("head")
    boxes = []
    for comp in look.get_editor_property("PieceComps"):
        mesh = comp.get_skeletal_mesh_asset()
        if mesh and mesh.get_name() in HAIR:
            origin, extent, _ = u.SystemLibrary.get_component_bounds(comp)
            off = [abs(a - b) for a, b in zip(origin.to_tuple(), head.to_tuple())]
            boxes.append({"mesh": mesh.get_name(), "headOffCm": [round(v, 1) for v in off], "halfCm": [round(v, 1) for v in extent.to_tuple()]})
            # a whole head (15 cm round the bone) inside the box
            require(all(o + 15 < e for o, e in zip(off, extent.to_tuple())), f"{name}: the head lies outside its hair's culling box: {boxes}")
    require(boxes, f"{name}: no hair on the figure")
    result.setdefault("hairBoxes", {})[name] = boxes


def approach_bed(game, pawn, controller, rest, spots, kind):
    """Find a walkable side of the real bed that sees the requested spot."""
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    probed = []
    for index, spot in enumerate(spots):
        if spot["kind"] != kind or not spot["item"].startswith("furn_bed_l1_"):
            continue
        aim = u.Vector(*spot["aim"]["unreal"])
        for dx, dy in ((-140, 0), (0, -135), (0, 135), (-105, -70)):
            above = aim + u.Vector(dx, dy, 0)
            hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 130),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            if not hit or not hit[0]:
                probed.append((index, dx, dy, "no floor"))
                continue
            floor = hit[5]
            if not 310 <= floor.z <= 345:
                probed.append((index, dx, dy, round(floor.z, 1)))
                continue
            pawn.set_actor_location(floor + u.Vector(0, 0, half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from wait(game, .15)
            eye, _ = pawn.get_actor_eyes_view_point()
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
            yield from wait(game, .15)
            picked = rest.call_method("PickSpot")
            probed.append((index, dx, dy, round(floor.z, 1), picked))
            if picked == index and not pawn.character_movement.is_falling():
                return index, spot
    raise RuntimeError(f"No walkable {kind} approach to the ordinary L1007 bed: {probed}")


def picture(game, controller):
    target = OUT / "first-person.png"
    target.unlink(missing_ok=True)
    expected = viewport_capture.request(game, target, controller)
    yield from wait_for(lambda: target.is_file() and target.stat().st_size > 32, "No first-person PNG")
    viewport_capture.verify(target, expected)


def external_picture(game, view, origin, facing, name):
    """Use a separate scene camera to photograph the full body beside the upstairs bed."""
    capture = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    side = u.Vector(facing.y, -facing.x, 0)
    eye = origin + facing * 105 + side * 115 + u.Vector(0, 0, 135)
    aim = u.MathLibrary.find_look_at_rotation(eye, origin + u.Vector(0, 0, 15))
    capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                   "capture_every_frame": False, "capture_on_movement": False,
                                   "always_persist_rendering_state": True, "fov_angle": 55})
    view.set_actor_location_and_rotation(eye, aim, False, True)
    (OUT / (name + ".png")).unlink(missing_ok=True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        capture.capture_scene()
        yield
    export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    require(u.EditorLoadingAndSavingUtils.load_map(MAP), "The normal player map could not load")
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.set_editor_property("tags", ["test:2348-camera"])
    spots = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["rest"]["spots"]
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK}
    try:
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world")
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        controller = pawn.get_controller()
        rest, network, receiver = (pawn.get_component_by_class(u.load_class(None, path)) for path in (REST, NETWORK, PEERS))
        require(all((rest, network, receiver)), "The authored player lacks the production rest or network components")
        mirror_class = u.load_class(None, MIRROR)
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, mirror_class)), None),
                                     "The stock mirror did not stream")
        mirrored = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "Mirror did not create its avatar")
        store = u.get_default_object(u.load_class(None, SAVE))
        require(store.call_method("SetLookCode", (LOOK, game)), "Synthetic look did not save")
        require(mirrored.get_editor_property("Look").call_method("ApplyLook", (LOOK,)), "Mirror failed to dress the chosen look")
        with tempfile.TemporaryDirectory(prefix="avatar-lie-", dir=OUT) as bridge:
            network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + bridge.replace(" ", "%20"),))
            require(network.get_editor_property("Appearance") == LOOK, "Bridge did not use the same local look")
            index, spot = yield from approach_bed(game, pawn, controller, rest, spots, "lie")
            start = pawn.get_actor_location()
            yield from press_e(game, controller)
            yield from wait_for(lambda: rest.get_editor_property("Alpha") >= 1 and rest.get_editor_property("Spot") == index,
                                "E did not enter the real lying spot")
            first = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No local lying body")
            yield from wait(game, .6)
            # #2348: the mirror figure lies down in steps, as the web's (2.5 s); our own first-person body does not
            require(mirrored.get_editor_property("LieOn") and not first.get_editor_property("LieOn"),
                    "Only the mirror figure should be lying down in steps")
            yield from wait(game, 2.5)
            facing = mirrored.get_actor_forward_vector()
            trace_lie({"local": first, "mirror": mirrored}, facing, result)
            points = {"local": check_lie(first, "first person", facing), "mirror": check_lie(mirrored, "mirror", facing)}
            pillow_x, pillow_y, _ = spot["eye"]["unreal"]
            head = points["mirror"]["head"]
            require(math.hypot(head.x - pillow_x, head.y - pillow_y) < 12,
                    "The head did not reach the bed's marked pillow")
            require(not first.get_editor_property("Look").get_editor_property("CaptureOnly"),
                    "The first-person body cannot be rendered in the game camera")
            require(mirrored.get_editor_property("Look").get_editor_property("CaptureOnly"),
                    "The full mirror body would intrude into the game camera")
            frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
            require(len(frame) >= 11 and frame[2] == LOOK and frame[9] == "2", f"Unexpected presence frame: {frame}")
            anchor = u.Vector(*(float(v) for v in frame[3:6]))
            require((mirrored.get_actor_location() - anchor).length() < 1 and (first.get_actor_location() - anchor).length() < 1,
                    "Local body and mirror do not share the production presence anchor")
            if RHI:
                view, = u.GameplayStatics.get_all_actors_with_tag(game, "test:2348-camera")
                sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
                sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                           "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
                sky.call_method("UpdateSky")
                controller.set_control_rotation(u.Rotator(yaw=spot["yaw"], pitch=rest.get_editor_property("LiePitchMin") + 2))
                yield from wait(game, .3)
                camera = u.GameplayStatics.get_player_camera_manager(game, 0).get_camera_location()
                normal = mirror.get_editor_property("BestNormal")  # (#2904: one capture serves the mirror glass in use)
                expected = camera - normal * (2 * (camera - mirror.get_editor_property("BestCentre")).dot(normal))
                projected = mirror.get_editor_property("Capture").get_world_location()
                require((projected - expected).length() < 2, "The stock mirror capture no longer reflects the real player camera")
                result["hallMirrorCameraCm"] = projected.to_tuple()
                yield from picture(game, controller)
                yield from external_picture(game, view, points["mirror"]["hips"], facing, "mirror-body")
            row = "\t".join(["other", "Avatarprov", *frame[2:9], "0", *frame[9:]])
            receiver.call_method("ApplyPeers", ("1\tself\n" + row,))
            peer_class = u.load_class(None, PEER)
            remote = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, peer_class)), None),
                                        "The stock peer receiver did not spawn a figure")
            avatar = remote.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
            yield from wait(game, .6)
            points["peer"] = check_lie(avatar, "peer", facing)
            for name, figure in (("lying peer", avatar), ("lying mirror", mirrored)):
                check_hair_box(figure, name, result)
            require((remote.get_actor_location() - anchor).length() < 1, "The peer changed the presence anchor")
            for name in ("hips", "footL", "footR"):
                require(max((points["mirror"][name] - points[k][name]).length() for k in ("local", "peer")) < 2,
                        f"Local, mirrored and peer {name} positions disagree")
            if RHI:
                mirrored.set_actor_hidden_in_game(True)
                yield from external_picture(game, view, points["peer"]["hips"], facing, "peer-body")
                mirrored.set_actor_hidden_in_game(False)
            receiver.call_method("ApplyPeers", ("1\tself",))  # #2672: E would greet the figure lying in the same bed
            yield from wait(game, .6)
            yield from press_e(game, controller)
            yield from wait_for(lambda: rest.get_editor_property("Spot") == -1, "E did not leave the bed")
            yield from wait(game, .4)
            require((pawn.get_actor_location() - start).length() < 5 and not pawn.character_movement.is_falling(),
                    "E did not restore the normal walking capsule")
            result["afterStanding"] = {"firstPersonHidden": first.get_editor_property("hidden"),
                                       "mirrorPose": mirrored.get_editor_property("Pose"),
                                       "restSpot": rest.get_editor_property("Spot")}
            u.log("LUNDEN_AVATAR_STANDING " + json.dumps(result["afterStanding"]))
            # #2669: standing, the same body walks along behind the eye (src/avatarselfview.js standBodyReady)
            require(not result["afterStanding"]["firstPersonHidden"] and first.get_editor_property("Pose") == 0,
                    "The first-person body did not stand up with the player")
            require(result["afterStanding"]["mirrorPose"] == 0, "The mirror did not resume standing")
            sit_index, _ = yield from approach_bed(game, pawn, controller, rest, spots, "sit")
            yield from press_e(game, controller)
            yield from wait_for(lambda: rest.get_editor_property("Alpha") >= 1 and rest.get_editor_property("Spot") == sit_index,
                                "E did not enter the ordinary sitting spot")
            yield from wait(game, .6)
            # #2669: sitting up in bed is the web's long sit (furniture.js sitUp legsUp, measurements spawn.restLegsUp)
            want = 3 if json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"].get(
                "restLegsUp", {}).get("legsUp", [False] * (sit_index + 1))[sit_index] else 1
            check_hair_box(mirrored, "sitting mirror", result)
            require(mirrored.get_editor_property("Pose") == want and first.get_editor_property("Pose") == want
                    and not first.get_editor_property("hidden"), "Sitting was replaced by the lying first-person body")
            mesh = mirrored.get_editor_property("Body")
            sit = projection(bone_points(mesh, ("pelvis", "calf_l", "foot_l")), "pelvis", mirrored.get_actor_forward_vector())
            if want == 1:
                require(sit["calf_l"][0] > 20 and sit["foot_l"][2] < -20 and abs(sit["foot_l"][0]) < 60,
                        f"The original sitting leg posture changed: {sit}")
            else:
                require(sit["foot_l"][0] > 60 and abs(sit["foot_l"][2]) < 25, f"The long sit's legs are not out on the bed: {sit}")
            yield from press_e(game, controller)
            yield from wait_for(lambda: rest.get_editor_property("Spot") == -1, "E did not leave the sitting spot")
            result.update({"bed": spot["item"], "anchorCm": anchor.to_tuple(),
                           "sittingCm": sit,
                           "posesCm": {k: {n: v.to_tuple() for n, v in body.items()} for k, body in points.items()}})
            u.log("LUNDEN_AVATAR_LIE_PIE_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
