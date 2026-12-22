"""#2947: Unreal shared squirrel nuts (render ground + 3D drop nuts, take with E & hand reservation,
refusal/stale handling, hold visually, place at 3D coordinates with generation & ack, sq-fed notice, disconnect)
in PIE on L_Lunden via the real peers.csv / game-*.csv launcher bridge.

Writes Saved/SquirrelNuts2947/result.json (+ PNGs with -WithRhi); logs LUNDEN_SQUIRREL_NUTS_TEST_OK.
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SquirrelNuts2947"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
NET = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 30, "PIE clock stalled")


def press(world, pc, key="E"):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from seconds(world, 0.3)


def hidden(actor):
    for name in ("hidden", "bHidden"):
        try:
            return bool(actor.get_editor_property(name))
        except Exception:
            continue
    return bool(actor.is_hidden_ed())


def photo(world, where, target, name, fov=50.0, include_held=False):
    view = one(world, "test:2947-nuts-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    hidden_actors = [view, pawn]
    if not include_held:
        hidden_actors.extend(pawn.get_attached_actors())
    avatar_cls = u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")
    if avatar_cls:
        hidden_actors.extend(u.GameplayStatics.get_all_actors_of_class(world, avatar_cls))
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": hidden_actors, "fov_angle": fov})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(400)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls = u.load_class(None, HAND)
    net_cls = u.load_class(None, NET)
    room_cls = u.load_class(None, ROOM)
    need(hand_cls and net_cls and room_cls, "Build hand and shared network Blueprints first")
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": 13,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2947-nuts-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    session_dir = Path(tempfile.mkdtemp(prefix="lunden-nuts-shared-"))
    (session_dir / "peers.csv").write_text("id,name\n", encoding="utf-8")
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)
        u.log(f"LUNDEN_SQUIRREL_NUTS_CHECK ok {label} {json.dumps(more)}")

    try:
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand = pawn.get_component_by_class(hand_cls)
        net = pawn.get_component_by_class(net_cls)
        room = pawn.get_component_by_class(room_cls)
        nuts = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:shared-nuts") or [None])[0],
                                deadline, "BP_LundenSharedNuts did not spawn on BeginPlay")
        yield from until(lambda: hand.get_editor_property("HomeReady"), deadline, "Hand did not initialize")
        pc = pawn.get_controller()
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")

        # Wire real launcher bridge on BPC_LundenNetwork + BPC_LundenSharedRoom.
        net.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(session_dir).replace(" ", "%20"),))

        def escape_csv(text):
            return text.replace('"', '""')

        def push_packet(*lines, joined=True):
            header = "1\tme\t3\t3\t\t" if joined else "1\t\t-1\t-1\t\t"
            shared = "\n".join([header, *lines]) if joined else header
            text = "Key,SourceString\n" + "".join(
                f'"{k}","{escape_csv(v)}"\n' for k, v in (("Packet", "1\tme" if joined else "1\t"), ("Shared", shared))
            )
            tmp = session_dir / "peers.tmp"
            tmp.write_text(text, encoding="utf-8-sig")
            tmp.replace(session_dir / "peers.csv")
            net.call_method("ReadPeers")
            room.call_method("RefreshShared")
            nuts.call_method("SyncSharedNuts")

        def sent_commands(needle):
            out = []
            for f in session_dir.glob("game-*.csv"):
                raw = f.read_bytes()
                txt = raw.decode("utf-16", errors="replace") if raw[:2] == b"\xff\xfe" else raw.decode("utf-8-sig", errors="replace")
                if needle in txt or needle.replace("\t", "\\t") in txt:
                    out.append(txt)
            return out

        def look_at(point):
            cam_loc = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(cam_loc, point))
            yield from seconds(world, 0.25)

        # Place two nuts right in front of the player on the starting floor.
        half_h = pawn.capsule_component.get_scaled_capsule_half_height()
        feet = pawn.get_actor_location() - u.Vector(0, 0, half_h)
        fwd = pawn.get_actor_forward_vector()
        fwd = u.Vector(fwd.x, fwd.y, 0.0).normal()
        side = u.Vector(-fwd.y, fwd.x, 0.0)
        acorn_xy = feet + fwd * 85.0 - side * 18.0
        hazel_pos = feet + fwd * 85.0 + side * 18.0 + u.Vector(0, 0, 0.4)

        # 1. Ground acorn (6 fields -> ground trace supplies Z) + 3D placed hazelnut (10 fields -> exact 3D pose).
        push_packet(
            f"sq-nut\t0\t2\t0\t{acorn_xy.x:.2f}\t{acorn_xy.y:.2f}",
            f"sq-nut\t1\t5\t1\t{hazel_pos.x:.2f}\t{hazel_pos.y:.2f}\t{hazel_pos.z:.2f}\t0\t45\t0",
        )
        yield from seconds(world, 0.2)
        actors = list(nuts.get_editor_property("SlotActors"))
        acorn, hazel = actors[0], actors[1]
        check("renders ground acorn and 3D hazelnut from room rows",
              nuts.get_editor_property("VisibleNutCount") == 2
              and acorn is not None and not hidden(acorn)
              and hazel is not None and not hidden(hazel)
              and abs(acorn.get_actor_location().x - acorn_xy.x) < 1.0
              and abs(acorn.get_actor_location().y - acorn_xy.y) < 1.0
              and abs(acorn.get_actor_location().z - feet.z) < 25.0
              and hazel.get_actor_location().distance(hazel_pos) < 1.0
              and abs(((hazel.get_actor_rotation().yaw - 45.0) + 180.0) % 360.0 - 180.0) < 1.0,
              acornAt=str(acorn.get_actor_location()), hazelAt=str(hazel.get_actor_location()), feetZ=feet.z)

        if RHI:
            mid = (acorn.get_actor_location() + hazel.get_actor_location()) * 0.5 + u.Vector(0, 0, 3.0)
            cam_pos = mid - fwd * 55.0 + u.Vector(0, 0, 26.0)
            photo(world, cam_pos, mid, "1-shared-nuts-world", fov=42.0)

        # 2. Aim at ground acorn (slot 0, born 2) and press E -> reserves hand & sends shared sq t 0 2.
        yield from look_at(acorn.get_actor_location() + u.Vector(0, 0, 4.0))
        hand.call_method("Look")
        check("view ray hits acorn pick sphere", hand.get_editor_property("HitActor") == acorn,
              hit=str(hand.get_editor_property("HitActor")))
        yield from press(world, pc)
        check("take reserves hand before ack and sends shared sq t 0 2",
              nuts.get_editor_property("Pending")
              and nuts.get_editor_property("SharedHandReserved")
              and hand.call_method("IsSharedNutBusy")
              and nuts.get_editor_property("LastSentCommand") == "shared\tsq\tt\t0\t2"
              and bool(sent_commands("shared\tsq\tt\t0\t2")),
              sent=nuts.get_editor_property("LastSentCommand"))

        # 3. Pending reply keeps reservation; refused reply releases hand & shows notice.
        push_packet(
            "sq-reply\t1\tt\t0\t2\tpending",
            f"sq-nut\t0\t2\t0\t{acorn_xy.x:.2f}\t{acorn_xy.y:.2f}",
            f"sq-nut\t1\t5\t1\t{hazel_pos.x:.2f}\t{hazel_pos.y:.2f}\t{hazel_pos.z:.2f}\t0\t45\t0",
        )
        yield from seconds(world, 0.1)
        check("pending reply keeps hand reserved",
              nuts.get_editor_property("Pending") and nuts.get_editor_property("SharedHandReserved"))

        push_packet(
            "sq-reply\t1\tt\t0\t2\tno",
            f"sq-nut\t1\t5\t1\t{hazel_pos.x:.2f}\t{hazel_pos.y:.2f}\t{hazel_pos.z:.2f}\t0\t45\t0",
        )
        yield from seconds(world, 0.1)
        check("refused take clears reservation, hides gone nut, and shows notice",
              not nuts.get_editor_property("Pending")
              and not nuts.get_editor_property("SharedHandReserved")
              and not hand.call_method("IsSharedNutBusy")
              and nuts.get_editor_property("HeldSlot") == -1
              and hidden(acorn)
              and nuts.get_editor_property("LastNotice") == "Nöten hann tas",
              notice=nuts.get_editor_property("LastNotice"))

        # 4. Take hazelnut (slot 1, born 5) -> confirm with ok + sq-held -> held visually on camera.
        yield from look_at(hazel.get_actor_location() + u.Vector(0, 0, 4.0))
        hand.call_method("Look")
        check("view ray hits hazelnut pick sphere", hand.get_editor_property("HitActor") == hazel)
        yield from press(world, pc)
        check("sends shared sq t 1 5",
              nuts.get_editor_property("Pending")
              and nuts.get_editor_property("LastSentCommand") == "shared\tsq\tt\t1\t5"
              and bool(sent_commands("shared\tsq\tt\t1\t5")))

        push_packet("sq-reply\t2\tt\t1\t5\tok", "sq-held\t1\t5")
        yield from seconds(world, 0.15)
        check("confirmed take holds nut visually attached to camera and reserves hand",
              not nuts.get_editor_property("Pending")
              and nuts.get_editor_property("HeldSlot") == 1
              and nuts.get_editor_property("HeldBorn") == 5
              and nuts.get_editor_property("SharedHandReserved")
              and hand.call_method("IsSharedNutBusy")
              and not hidden(hazel)
              and hazel.get_attach_parent_actor() == pc.player_camera_manager,
              parent=str(hazel.get_attach_parent_actor()))

        if RHI:
            cam_loc = pc.player_camera_manager.get_camera_location()
            photo(world, cam_loc, hazel.get_actor_location(), "2-shared-nut-held", fov=55.0, include_held=True)

        # 5. Aim at floor spot and press E -> sends 3D put command; refused put keeps nut in hand.
        put_target = feet + fwd * 95.0
        yield from look_at(put_target)
        yield from press(world, pc)
        put_cmd = nuts.get_editor_property("LastSentCommand")
        put_parts = put_cmd.split("\t")
        check("put sends shared sq p 1 5 with 6 numeric 3D pose coordinates",
              nuts.get_editor_property("Pending")
              and len(put_parts) == 11
              and put_parts[:5] == ["shared", "sq", "p", "1", "5"]
              and bool(sent_commands("shared\tsq\tp\t1\t5\t")),
              cmd=put_cmd)

        push_packet("sq-reply\t3\tp\t1\t5\tno", "sq-held\t1\t5")
        yield from seconds(world, 0.1)
        check("refused put keeps nut in hand and shows notice",
              not nuts.get_editor_property("Pending")
              and nuts.get_editor_property("HeldSlot") == 1
              and nuts.get_editor_property("SharedHandReserved")
              and not hidden(hazel)
              and nuts.get_editor_property("LastNotice") == "Kunde inte lägga ner nöten",
              notice=nuts.get_editor_property("LastNotice"))

        # 6. Confirmed put detaches nut at authoritative 3D pose and releases hand.
        yield from press(world, pc)
        check("retries put after refusal", nuts.get_editor_property("Pending"))
        placed = feet + fwd * 95.0 + u.Vector(0, 0, 0.4)
        push_packet(
            "sq-reply\t4\tp\t1\t5\tok",
            f"sq-nut\t1\t5\t1\t{placed.x:.2f}\t{placed.y:.2f}\t{placed.z:.2f}\t0\t30\t0",
        )
        yield from seconds(world, 0.15)
        check("confirmed put places nut at 3D coordinates and frees hand",
              not nuts.get_editor_property("Pending")
              and nuts.get_editor_property("HeldSlot") == -1
              and not nuts.get_editor_property("SharedHandReserved")
              and not hand.call_method("IsSharedNutBusy")
              and hazel.get_attach_parent_actor() is None
              and not hidden(hazel)
              and hazel.get_actor_location().distance(placed) < 1.0,
              at=str(hazel.get_actor_location()), want=str(placed))

        # 7. Feeding notification (sq-fed) removes held nut and shows notice.
        push_packet("sq-held\t1\t5")
        yield from seconds(world, 0.1)
        check("sq-held re-attaches nut", nuts.get_editor_property("HeldSlot") == 1)
        push_packet("sq-fed\t1\t5\t0")
        yield from seconds(world, 0.1)
        check("sq-fed frees hand, hides nut, increments FedCount and notices",
              nuts.get_editor_property("HeldSlot") == -1
              and not nuts.get_editor_property("SharedHandReserved")
              and hidden(hazel)
              and nuts.get_editor_property("FedCount") == 1
              and nuts.get_editor_property("LastNotice") == "Ekorren tog din nöt!")

        # 8. Disconnect hides all nuts and clears hand reservation.
        push_packet(f"sq-nut\t1\t5\t1\t{placed.x:.2f}\t{placed.y:.2f}\t{placed.z:.2f}\t0\t30\t0")
        yield from seconds(world, 0.1)
        check("nut visible before disconnect", nuts.get_editor_property("VisibleNutCount") == 1)
        push_packet(joined=False)
        yield from seconds(world, 0.1)
        check("disconnect hides all nuts and releases hand",
              nuts.get_editor_property("VisibleNutCount") == 0
              and not nuts.get_editor_property("SharedHandReserved")
              and hidden(hazel))

        report["ok"] = True
        report["count"] = len(checked)
        (OUT / "result.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        u.log(f"LUNDEN_SQUIRREL_NUTS_TEST_OK {len(checked)} checks")
    finally:
        shutil.rmtree(session_dir, ignore_errors=True)
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
