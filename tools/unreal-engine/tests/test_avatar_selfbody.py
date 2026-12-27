"""#2669: the own body standing, walking, sitting and getting up (src/avatarselfview.js), the long sit (pose 3, #1237)
and the stair gait's lean (src/avatarstairs.js), in the ordinary L_Lunden PIE with one look code for the first-person
body, the hall mirror and a peer. With an RHI it also saves pictures to Saved/AvatarSelfBody2669."""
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
OUT = PROJECT / "Saved/AvatarSelfBody2669"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
LOOKS = json.loads((TOOLS / "avatar-looks.json").read_text(encoding="utf-8"))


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


def key(game, controller, name, down):
    u.SystemLibrary.execute_console_command(game, f"Input.{'+' if down else '-'}key {name}" + (" 1" if down else ""), controller)


def press_e(game, controller):
    key(game, controller, "E", True)
    yield
    key(game, controller, "E", False)


def watch_step(game, rest, figure, rising):
    """#3295: note when the seat is left and the hips .08 s later, half-way up; True once they are sampled. Looked at every
    frame, because the rise is over long before the wait after a press ends."""
    now = u.GameplayStatics.get_time_seconds(game)
    if "left" not in rising and rest.get_editor_property("Spot") == -1:
        rising["left"] = now
    if "left" in rising and "mid" not in rising and now >= rising["left"] + .08:
        rising.update(mid=figure.get_socket_location("hips"), after=now - rising["left"])
    return "mid" in rising


def watch_rise(game, rest, figure, rising, seconds):
    finish = u.GameplayStatics.get_time_seconds(game) + seconds

    def done():
        watch_step(game, rest, figure, rising)
        return u.GameplayStatics.get_time_seconds(game) >= finish
    yield from wait_for(done, "PIE stopped advancing")


def leave_probe(game, pawn, controller, rest):
    """#3295: what one E press from the seat meets (diagnostics only): the hand's view target and held slot, and what
    UseDoor's door trace hits (build_pilot_doors.py interaction_target: the camera, 220 cm, the pawn ignored)."""
    hand = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"))
    camera = controller.player_camera_manager
    eye, aim = camera.get_camera_location(), camera.get_camera_rotation()
    end = eye + aim.get_forward_vector() * 220
    hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
    if isinstance(hit, tuple):
        hit = hit[-1] if hit[0] else None
    hit = hit.to_tuple() if hit else None
    actor = hit[9] if hit and hit[0] and len(hit) > 9 else None
    parent = actor.get_attach_parent_actor() if actor else None
    prop = lambda obj, name: obj.get_editor_property(name) if obj else None  # noqa: E731
    name = lambda obj: obj.get_name() if obj else None  # noqa: E731
    return {"spot": rest.get_editor_property("Spot"), "alpha": round(rest.get_editor_property("Alpha"), 3),
            "pitch": round(aim.pitch, 1), "handUses": controller.get_editor_property("HandUses"),
            "handHit": name(prop(hand, "HitActor")), "held": prop(hand, "Held"), "handLastUse": prop(hand, "LastUse"),
            "doorTrace": name(actor), "doorTraceParent": name(parent),
            "doorTraceParentClass": parent.get_class().get_name() if parent else None}


def bone_points(mesh, names):
    return {bone: mesh.get_socket_location(bone) for bone in names}


def projection(points, pelvis, facing):
    centre = points[pelvis]
    side = u.Vector(-facing.y, facing.x, 0)
    return {bone: [round((p - centre).dot(facing), 1), round((p - centre).dot(side), 1), round(p.z - centre.z, 1)]
            for bone, p in points.items()}


def anim(avatar):
    return avatar.get_editor_property("Body").get_anim_instance()


def approach_bed(game, pawn, controller, rest, spots, kind):
    """A walkable side of the real upstairs bed that sees the requested spot (as test_avatar_lie.py)."""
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
                continue
            floor = hit[5]
            if not 310 <= floor.z <= 345:
                continue
            pawn.set_actor_location(floor + u.Vector(0, 0, half + 3), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from wait(game, .15)
            eye, _ = pawn.get_actor_eyes_view_point()
            controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, aim))
            yield from wait(game, .15)
            picked = rest.call_method("PickSpot")
            probed.append((index, dx, dy, picked))
            if picked == index and not pawn.character_movement.is_falling():
                return index, spot
    raise RuntimeError(f"No walkable {kind} approach to the ordinary L1007 bed: {probed}")


def picture(game, controller, name):
    target = OUT / (name + ".png")
    target.unlink(missing_ok=True)
    expected = viewport_capture.request(game, target, controller)
    yield from wait_for(lambda: target.is_file() and target.stat().st_size > 32, f"No {name} PNG")
    viewport_capture.verify(target, expected)


def external_picture(game, view, origin, facing, name):
    capture = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(game, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    side = u.Vector(facing.y, -facing.x, 0)
    eye = origin + facing * 105 + side * 150 + u.Vector(0, 0, 90)
    aim = u.MathLibrary.find_look_at_rotation(eye, origin + facing * 40)
    capture.set_editor_properties({"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                   "capture_every_frame": False, "capture_on_movement": False,
                                   "always_persist_rendering_state": True, "fov_angle": 60})
    view.set_actor_location_and_rotation(eye, aim, False, True)
    (OUT / (name + ".png")).unlink(missing_ok=True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        capture.capture_scene()
        yield
    export_png(u.RenderingLibrary.export_render_target, game, target, OUT, name, 960, 600)


# The flat's own winder stair (src/config.js STAIR; Unreal X = web x, Y = web z, cm): flight A east, the winders round
# the pivot (4.645, 6.654), flight B west to the upper slab
STAIR_PATH = [(300, 713), (440, 712), (500, 695), (512, 662), (500, 628), (455, 618), (395, 618), (330, 618)]


def walk_stair(game, pawn, controller, first, samples):
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(STAIR_PATH[0][0], STAIR_PATH[0][1], half + 5), False, True)
    pawn.character_movement.stop_movement_immediately()
    yield from wait(game, .5)
    key(game, controller, "W", True)
    try:
        for x, y in STAIR_PATH[1:]:
            stop = u.GameplayStatics.get_time_seconds(game) + 6
            while True:
                p = pawn.get_actor_location()
                if math.hypot(x - p.x, y - p.y) <= 22:
                    break
                require(u.GameplayStatics.get_time_seconds(game) < stop, f"The stair walk stalled at {p} on the way to {(x, y)}")
                controller.set_control_rotation(u.Rotator(yaw=math.degrees(math.atan2(y - p.y, x - p.x)), pitch=-45))
                a = anim(first)
                samples.append({"z": round(p.z - half, 1), "c": round(a.get_editor_property("StairC"), 3),
                                "roll": round(a.get_editor_property("StairRoll"), 2), "shrink": round(a.get_editor_property("StairShrink"), 3),
                                "lift": round(a.get_editor_property("StairLift"), 2),
                                "footL": round(a.get_editor_property("FootOffL"), 1), "footR": round(a.get_editor_property("FootOffR"), 1)})
                yield
    finally:
        key(game, controller, "W", False)


def floor_beside(game, pawn, around):
    """A floor point within 10 cm of the player's own floor height, 90-160 cm beside `around` (for a peer that stands, not floats)."""
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    level = pawn.get_actor_location().z - half
    for r in (110, 140, 160, 90):
        for a in range(0, 360, 30):
            above = around + u.Vector(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), 0)
            above.z = level + 60
            hit = u.SystemLibrary.line_trace_single(game, above, above - u.Vector(0, 0, 120),
                                                    u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            hit = hit.to_tuple() if hit else None
            if hit and hit[0] and abs(hit[5].z - level) < 10:
                return hit[5]
    raise RuntimeError("No floor beside the player for the peer")


def peer_row(frame, feet=None, yaw=None, pose=None):
    f = list(frame)
    if feet is not None:
        f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    if yaw is not None:
        f[6] = f"{yaw:.2f}"
    if pose is not None:
        f[8], f[9] = "0", str(pose)
    return "1\tself\n" + "\t".join(["other", "Avatarprov", *f[2:9], "0", *f[9:]])


u.AutomationScheduler.set_latent_command_timeout(240)


@u.AutomationScheduler.add_latent_command
def run():
    require(u.EditorLoadingAndSavingUtils.load_map(MAP), "The normal player map could not load")
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.set_editor_property("tags", ["test:2669-camera"])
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
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The stock mirror did not stream")
        mirrored = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "Mirror did not create its avatar")
        store = u.get_default_object(u.load_class(None, SAVE))
        require(store.call_method("SetLookCode", (LOOK, game)), "Synthetic look did not save")
        require(mirrored.get_editor_property("Look").call_method("ApplyLook", (LOOK,)), "Mirror failed to dress the chosen look")
        if RHI:
            sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
            sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14,
                                       "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
            sky.call_method("UpdateSky")

        # 1. Standing in front of the hall mirror: the own body stands SELF_STAND.back behind the eye, same look
        v = LOOKS["mirror"]["view"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(0, 0, half + 3), False, True)
        controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-5))
        yield from wait(game, .8)
        first = yield from wait_for(lambda: mirror.get_editor_property("FirstPersonRest"), "No first-person standing body")
        feet = pawn.get_nav_agent_location()
        forward = u.Rotator(yaw=controller.get_control_rotation().yaw).get_forward_vector()
        back = (feet - first.get_actor_location()).dot(forward)
        scale = first.get_editor_property("HeightScale")
        stand = {"hidden": first.get_editor_property("hidden"), "pose": first.get_editor_property("Pose"),
                 "lookCode": first.get_editor_property("LookCode"), "backCm": round(back, 2), "heightScale": scale,
                 "sideCm": round(abs((feet - first.get_actor_location()).cross(forward).z), 2)}
        result["standing"] = stand
        u.log("LUNDEN_SELFBODY_STANDING " + json.dumps(stand))
        require(not stand["hidden"] and stand["pose"] == 0, "The own body is not shown standing")
        require(not first.get_actor_enable_collision(), "The own body can catch the player's use ray")
        require(stand["lookCode"] == LOOK, "The own body does not wear the chosen look")
        require(abs(back - LOOKS["mirror"]["selfStand"]["back"] * 100 * scale) < 2 and stand["sideCm"] < 2,
                "The standing body is not rooted SELF_STAND.back behind the eye")
        if RHI:
            yield from picture(game, controller, "mirror-standing")
            controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-70))
            yield from wait(game, .4)
            yield from picture(game, controller, "first-person-standing")

        # 2. Walking on the flat floor: the same body walks, no stair lean
        # back to the mirror view, then a few steps towards the glass (the hall is narrow behind it)
        pawn.set_actor_location(u.Vector(*v["unreal"]) + u.Vector(-40, 0, half + 3), False, True)
        controller.set_control_rotation(u.Rotator(yaw=v["unrealYaw"], pitch=-10))
        yield from wait(game, .3)
        key(game, controller, "W", True)
        yield from wait(game, .3)
        walk = {"hidden": first.get_editor_property("hidden"), "speed": round(first.get_editor_property("Speed"), 1),
                "moving": anim(first).get_editor_property("Moving"), "stairC": round(anim(first).get_editor_property("StairC"), 3),
                "mirrorSpeed": round(mirrored.get_editor_property("Speed"), 1)}
        key(game, controller, "W", False)
        result["walking"] = walk
        u.log("LUNDEN_SELFBODY_WALKING " + json.dumps(walk))
        require(not walk["hidden"] and walk["moving"] and walk["speed"] > 50, "The own body does not walk with the player")
        require(abs(walk["speed"] - walk["mirrorSpeed"]) < 1, "The own body and the mirror walk at different speeds")
        require(abs(walk["stairC"]) < 0.1, "A flat floor reads as a slope")
        yield from wait(game, .3)

        # 3. Sitting on the bed, then getting up: the body stays, sits, and blends back up
        long_spots = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["restLegsUp"]["legsUp"]
        index, spot = yield from approach_bed(game, pawn, controller, rest, spots, "sit")
        want = 3 if long_spots[index] else 1  # #2669: the web sits up in bed with the legs on the duvet (furniture.js sitUp, legsUp)
        for attempt in range(3):  # (an E injected on the frame after a teleport can be dropped)
            yield from press_e(game, controller)
            yield from wait(game, 1.0)
            if rest.get_editor_property("Spot") == index:
                break
        result["sitAttempts"] = attempt + 1
        yield from wait_for(lambda: rest.get_editor_property("Alpha") >= 1 and rest.get_editor_property("Spot") == index,
                            f"E did not enter the ordinary sitting spot (spot {rest.get_editor_property('Spot')})")
        yield from wait(game, .6)
        figure = first.get_editor_property("Look").get_editor_property("Figure")
        seated_hips = figure.get_socket_location("hips")
        bridge = OUT / "bridge"
        bridge.mkdir(exist_ok=True)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
        frame_seated = network.call_method("LocalFrame").rstrip("\n").split("\n")
        legs = projection(bone_points(figure, ("hips", "footL", "footR")), "hips", mirrored.get_actor_forward_vector())
        sit = {"spot": index, "item": spot["item"], "want": want, "hidden": first.get_editor_property("hidden"),
               "pose": first.get_editor_property("Pose"), "mirrorPose": mirrored.get_editor_property("Pose"),
               "framePose": frame_seated[9] if len(frame_seated) > 9 else None, "legsCm": legs,
               "longSitSpots": [i for i, v in enumerate(long_spots) if v],
               "toMirrorCm": round((first.get_actor_location() - mirrored.get_actor_location()).length(), 2)}
        result["sitting"] = sit
        u.log("LUNDEN_SELFBODY_SITTING " + json.dumps(sit))
        require(not sit["hidden"] and sit["pose"] == want and sit["mirrorPose"] == want and sit["framePose"] == str(want),
                f"The own body, mirror and presence frame do not sit in pose {want}")
        if want == 3:
            for side in "LR":
                f = legs["foot" + side]
                require(f[0] > 65 and abs(f[2]) < 25, f"local long sit: foot{side} {f} is not stretched out on the bed")
            require(legs["footL"][1] < -3 < 3 < legs["footR"][1], f"local long sit: the legs are swapped {legs}")
        require(sit["toMirrorCm"] < 1, "The seated own body and the mirror figure are not at the same anchor")
        if RHI:
            controller.set_control_rotation(u.Rotator(yaw=spot["yaw"], pitch=-55))
            yield from wait(game, .3)
            yield from picture(game, controller, "first-person-seated")
            view, = u.GameplayStatics.get_all_actors_with_tag(game, "test:2669-camera")
            yield from external_picture(game, view, mirrored.get_actor_location(), mirrored.get_actor_forward_vector(), "mirror-figure-long-sit")
        # #3295: E from the seat goes through UseDoor (#2917): the hand's TryUse, then a door the view trace hits, and only
        # then Rest.Use. Log what each press meets; retry as the sit does (an injected E can be dropped: #2669's run needed
        # two presses to sit); if every press fails, call UseDoor once directly, to tell a dropped key from a taken press.
        leave, rising = [], {}
        for attempt in range(3):
            before = leave_probe(game, pawn, controller, rest)
            key(game, controller, "E", True)
            yield
            watch_step(game, rest, figure, rising)
            key(game, controller, "E", False)
            yield from watch_rise(game, rest, figure, rising, .5)
            leave.append({"before": before, "after": leave_probe(game, pawn, controller, rest)})
            if rest.get_editor_property("Spot") == -1:
                break
        if rest.get_editor_property("Spot") != -1:
            before = leave_probe(game, pawn, controller, rest)
            controller.call_method("UseDoor")
            yield from watch_rise(game, rest, figure, rising, .5)
            leave.append({"direct": True, "before": before, "after": leave_probe(game, pawn, controller, rest)})
        result["leaveAttempts"] = leave
        u.log("LUNDEN_SELFBODY_LEAVE_E " + json.dumps(leave, default=str))
        yield from wait_for(lambda: rest.get_editor_property("Spot") == -1, f"E did not leave the sitting spot: {leave}", timeout=5)
        yield from wait_for(lambda: "mid" in rising or watch_step(game, rest, figure, rising), "The rise was not sampled", timeout=5)
        mid_hips = rising["mid"]
        yield from wait(game, .6)
        end_hips = figure.get_socket_location("hips")
        base = first.get_actor_location().z
        rise = {"seatedHipsOverFeet": round(seated_hips.z - base, 1), "midHipsOverFeet": round(mid_hips.z - base, 1),
                "standingHipsOverFeet": round(end_hips.z - base, 1), "midAfter": round(rising["after"], 3), "hidden": first.get_editor_property("hidden"),
                "pose": first.get_editor_property("Pose")}
        result["standUp"] = rise
        u.log("LUNDEN_SELFBODY_STANDUP " + json.dumps(rise))
        require(not rise["hidden"] and rise["pose"] == 0, "The own body did not stay with the player after getting up")
        require(rise["midHipsOverFeet"] < rise["standingHipsOverFeet"] - 3, "Getting up jumps straight to standing")

        # 4. A peer in the long sit (pose 3) and on a stair (src/avatarstairs.js), with the same look
        bridge = OUT / "bridge"
        bridge.mkdir(exist_ok=True)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        result["frame"] = frame
        require(len(frame) >= 11 and frame[2] == LOOK, f"Unexpected presence frame: {frame}")
        origin = floor_beside(game, pawn, pawn.get_nav_agent_location())
        receiver.call_method("ApplyPeers", (peer_row(frame, origin, 0.0, 3),))
        remote = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, PEER))), None),
                                     "The stock peer receiver did not spawn a figure")
        avatar = remote.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
        yield from wait(game, .8)
        facing = avatar.get_actor_forward_vector()
        long_sit = projection(bone_points(avatar.get_editor_property("Look").get_editor_property("Figure"),
                                          ("hips", "footL", "footR", "head")), "hips", facing)
        result["longSitCm"] = long_sit
        u.log("LUNDEN_SELFBODY_LONGSIT " + json.dumps(long_sit))
        require(avatar.get_editor_property("Pose") == 3 and avatar.get_editor_property("LookCode") == LOOK, "The peer is not in the long sit")
        require(long_sit["footL"][1] < -3 < 3 < long_sit["footR"][1], "The long sit has its left leg on the right side")
        for side in "LR":
            f = long_sit["foot" + side]
            require(f[0] > 65 and abs(f[2]) < 25, f"foot{side} {f} is not stretched out in front at seat height")
        require(long_sit["head"][2] > 50, "The long sit's torso is not upright")
        if RHI:
            yield from external_picture(game, view, avatar.get_actor_location(), facing, "peer-long-sit")
        # 5. The own body on the flat's real stair (the same ABP as the mirror and every peer)
        samples = []
        yield from walk_stair(game, pawn, controller, first, samples)
        climb = [x for x in samples if x["c"] > 0.2]
        result["realStair"] = {"samples": len(samples), "climbing": len(climb),
                               "maxC": max((x["c"] for x in samples), default=0), "maxRoll": max((x["roll"] for x in samples), default=0),
                               "minShrink": min((x["shrink"] for x in samples), default=1), "maxLift": max((x["lift"] for x in samples), default=0),
                               "footRange": [min(min(x["footL"], x["footR"]) for x in samples), max(max(x["footL"], x["footR"]) for x in samples)],
                               "risesCm": round(samples[-1]["z"] - samples[0]["z"], 1) if samples else 0}
        u.log("LUNDEN_SELFBODY_REAL_STAIR " + json.dumps(result["realStair"]))
        (OUT / "stair-samples.json").write_text(json.dumps(samples) + "\n", encoding="utf-8")
        rs = result["realStair"]
        require(rs["risesCm"] > 150, f"The walk did not climb the stair ({rs})")
        require(rs["maxC"] > 0.4 and rs["maxRoll"] > 8 and rs["minShrink"] < 0.97 and rs["maxLift"] > 4, f"No stair gait on the real stair ({rs})")
        require(rs["footRange"][0] < -3 or rs["footRange"][1] > 3, f"The feet never followed the treads ({rs})")
        if RHI:
            # half way up flight A: look down at the own feet on the treads, then photograph the mirror figure there
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(300, 713, half + 5), False, True)
            controller.set_control_rotation(u.Rotator(yaw=0, pitch=-10))
            key(game, controller, "W", True)
            yield from wait_for(lambda: pawn.get_actor_location().x > 405, "Did not reach the middle of flight A", 8)
            controller.set_control_rotation(u.Rotator(yaw=0, pitch=-60))
            yield from picture(game, controller, "first-person-stair")
            key(game, controller, "W", False)
            mirrored_on = mirrored.get_actor_location()
            view, = u.GameplayStatics.get_all_actors_with_tag(game, "test:2669-camera")
            yield from external_picture(game, view, mirrored_on, mirrored.get_actor_forward_vector(), "mirror-figure-stair")
        stairs = {}
        for name, rise_per_cm in (("up", 18 / 28), ("down", -18 / 28)):
            start = origin + u.Vector(0, 0, 300 if name == "down" else 0)
            for i in range(14):
                at = start + u.Vector(28 * i, 0, 18 * i * (1 if name == "up" else -1))
                receiver.call_method("ApplyPeers", (peer_row(frame, at, 0.0, 0),))
                yield from wait(game, .2)
            a = anim(avatar)
            stairs[name] = {"stairC": round(a.get_editor_property("StairC"), 3), "roll": round(a.get_editor_property("StairRoll"), 2),
                            "sinkCm": round(a.get_editor_property("StairSink"), 2), "speed": round(avatar.get_editor_property("Speed"), 1)}
        result["stairsPeer"] = stairs
        u.log("LUNDEN_SELFBODY_STAIRS " + json.dumps(stairs))
        require(stairs["up"]["stairC"] > 0.4 and stairs["up"]["roll"] > 10, "Climbing does not lean forward")
        require(stairs["down"]["stairC"] < -0.4 and stairs["down"]["roll"] < -5, "Descending does not lean back")
        require(stairs["down"]["sinkCm"] > stairs["up"]["sinkCm"] > 1, "The hips do not sink on the stair")
        u.log("LUNDEN_SELFBODY_PIE_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        yield from save_isolation.restore_after_play(original, EDITOR)
