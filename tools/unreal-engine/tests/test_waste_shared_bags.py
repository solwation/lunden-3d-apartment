"""#2898: Unreal shared room rubbish bags (take, put down, throw away with versioned requests, hand reservation,
ack/denial/stale handling, and single daily task credit) in PIE on L_Lunden.

Writes Saved/WasteShared2898/result.json (+ PNGs with -WithRhi); logs LUNDEN_WASTE_SHARED_TEST_OK.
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
from png_export import export_png
import save_isolation

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
SPEC = MEASURE["waste"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "WasteShared2898"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
NET = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
FOOD, PACKAGE = 0, 1


def stat_counters(world):
    pc = u.GameplayStatics.get_player_controller(world, 0)
    stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
    return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()} if stats else {}


def task_goals(world):
    pc = u.GameplayStatics.get_player_controller(world, 0)
    tasks = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenTasks_C"), None)
    return [str(x) for x in tasks.call_method("LoadTasks").get_editor_property("Goals")] if tasks else []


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


def vec(values):
    return u.Vector(*values)


def photo(world, where, target, name, hide_avatar=False):
    view = one(world, "test:2898-shared-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    hidden_actors = [view, pawn, *pawn.get_attached_actors()]
    if hide_avatar:
        avatar_cls = u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")
        if avatar_cls:
            hidden_actors.extend(u.GameplayStatics.get_all_actors_of_class(world, avatar_cls))
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": hidden_actors, "fov_angle": 60.0})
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
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2898-shared-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    session_dir = Path(tempfile.mkdtemp(prefix="lunden-waste-shared-"))
    (session_dir / "peers.csv").write_text("id,name\n", encoding="utf-8")
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)

    def look(world, pawn, pc, pos, floor_z, point):
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], floor_z + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, 0.35)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, 0.25)

    def aim(world, pawn, pc, hand, target, front, floor_z, accepts):
        side = u.Vector(-front.y, front.x, 0)
        for out, across in ((75, 0), (60, 0), (90, 0), (70, -25), (70, 25), (105, 0)):
            spot = target + front * out + side * across
            yield from look(world, pawn, pc, (spot.x, spot.y), floor_z, target)
            hand.call_method("Look")
            if accepts(hand.get_editor_property("HitActor")):
                return
        raise RuntimeError(f"Could not aim at {target} (last hit {hand.get_editor_property('HitActor')})")

    bins = SPEC["bins"]
    front_of = lambda row: u.Vector(row["axes"]["y"][0], row["axes"]["y"][1], 0).normal()  # noqa: E731
    floor = bins[0]["base"][2] - 12

    try:
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand = pawn.get_component_by_class(hand_cls)
        net = pawn.get_component_by_class(net_cls)
        room = pawn.get_component_by_class(room_cls)
        waste = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:waste") or [None])[0],
                                 deadline, "No waste actor")
        yield from until(lambda: hand.get_editor_property("HomeReady") and waste.get_editor_property("Loaded"),
                         deadline, "Hand or waste did not initialize")
        pc = pawn.get_controller()
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")

        # Wire real launcher bridge on BPC_LundenNetwork + BPC_LundenSharedRoom (as test_boule_shared.py).
        net.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(session_dir).replace(" ", "%20"),))

        def escape_csv(text):
            return text.replace('"', '""')

        def push_packet(*lines):
            shared = "\n".join(["1\tme\t3\t3\t\t", "waste-ready\t1", *lines])
            text = "Key,SourceString\n" + "".join(
                f'"{k}","{escape_csv(v)}"\n' for k, v in (("Packet", "1\tme"), ("Shared", shared))
            )
            tmp = session_dir / "peers.tmp"
            tmp.write_text(text, encoding="utf-8-sig")
            tmp.replace(session_dir / "peers.csv")
            net.call_method("ReadPeers")
            room.call_method("RefreshShared")
            waste.call_method("SyncSharedBins")

        def sent_commands(needle):
            out = []
            for f in session_dir.glob("game-*.csv"):
                raw = f.read_bytes()
                txt = raw.decode("utf-16", errors="replace") if raw[:2] == b"\xff\xfe" else raw.decode("utf-8-sig", errors="replace")
                if needle in txt or needle.replace("\t", "\\t") in txt:
                    out.append(txt)
            return out

        # Kitchen floor position in front of the sink cabinet.
        f = front_of(bins[1])
        bag_pos = vec(bins[1]["base"]) + f * 95
        bag_pos.z = floor
        v1 = "11111111-1111-1111-1111-111111111111"
        v2 = "22222222-2222-2222-2222-222222222222"
        v3 = "33333333-3333-3333-3333-333333333333"
        v4 = "44444444-4444-4444-4444-444444444444"
        v5 = "55555555-5555-5555-5555-555555555555"
        v6 = "66666666-6666-6666-6666-666666666666"

        # 1. Read shared bag rows (one world package bag, one other-held food bag).
        push_packet(
            f"waste-move\trubbishBag#1\t{v1}",
            f"waste-bag\trubbishBag#1\t1\t2\t0\t1\t0\tworld\t{bag_pos.x:.2f}\t{bag_pos.y:.2f}\t{bag_pos.z:.2f}\t15",
            "waste-bag\trubbishBag#2\t0\t3\t2\t0\t0\tother",
        )
        yield from seconds(world, 0.2)
        shared_ids = list(waste.get_editor_property("SharedBagIds"))
        shared_actors = list(waste.get_editor_property("SharedBagActors"))
        check("shared bag rows populate separate pool",
              shared_ids[:2] == ["rubbishBag#1", "rubbishBag#2"] and waste.get_editor_property("SharedBagCount") == 2,
              ids=shared_ids)
        bag1, bag2 = shared_actors[0], shared_actors[1]
        check("world shared bag spawns visible at room pose; other bag stays hidden",
              not hidden(bag1) and bag1.get_actor_location().distance(bag_pos) < 1.0 and hidden(bag2),
              at=str(bag1.get_actor_location()), want=str(bag_pos), hidden2=hidden(bag2))
        check("local bag slots stay untouched by room bags",
              not any(waste.get_editor_property("BagAmount")))

        # 2. Aim at world shared bag and press E -> reserves hand & sends take with version & tag 1.
        target_pt = bag1.get_actor_location() + u.Vector(0, 0, 13.5)
        yield from aim(world, pawn, pc, hand, target_pt, f, floor, lambda hit: hit == bag1)
        yield from press(world, pc)
        check("take reserves hand before ack and sends versioned shared wm take",
              waste.get_editor_property("SharedMovePending")
              and waste.get_editor_property("SharedHandReserved")
              and hand.call_method("IsSharedWasteBusy")
              and waste.get_editor_property("SharedLastSent") == f"shared\twm\t1\trubbishBag#1\t{v1}\ttake"
              and bool(sent_commands(f"shared\twm\t1\trubbishBag#1\t{v1}\ttake")),
              sent=waste.get_editor_property("SharedLastSent"),
              pending=waste.get_editor_property("SharedMovePending"))
        # Slot switching is blocked while reserved, and another E does not send a second request.
        active_slot = hand.get_editor_property("ActiveSlot")
        check("slot switch blocked while hand is reserved",
              not hand.call_method("SelectSlot", ((active_slot + 1) % 5,)))
        yield from press(world, pc)
        check("second E while pending is refused without sending a second tag",
              waste.get_editor_property("SharedMoveTag") == 1
              and waste.get_editor_property("LastRefusal") == "Väntar på den delade påsen",
              tag=waste.get_editor_property("SharedMoveTag"), refusal=waste.get_editor_property("LastRefusal"))

        # 3. Stale rejection unreserves the hand and shows refusal.
        push_packet(
            "waste-reply\t1\tstale",
            f"waste-move\trubbishBag#1\t{v2}",
            f"waste-bag\trubbishBag#1\t1\t2\t0\t1\t0\tworld\t{bag_pos.x:.2f}\t{bag_pos.y:.2f}\t{bag_pos.z:.2f}\t15",
        )
        yield from seconds(world, 0.15)
        check("stale reply clears pending reservation and reports refusal",
              not waste.get_editor_property("SharedMovePending")
              and not waste.get_editor_property("SharedHandReserved")
              and not hand.call_method("IsSharedWasteBusy")
              and waste.get_editor_property("SharedHeldBagId") == ""
              and waste.get_editor_property("LastRefusal") == "Påsen hann flyttas",
              refusal=waste.get_editor_property("LastRefusal"))

        # 4. Retry take with v2 -> ok ack attaches bag to camera and keeps hand reserved.
        yield from aim(world, pawn, pc, hand, target_pt, f, floor, lambda hit: hit == bag1)
        yield from press(world, pc)
        check("retry take sends tag 2 with v2",
              waste.get_editor_property("SharedLastSent") == f"shared\twm\t2\trubbishBag#1\t{v2}\ttake",
              sent=waste.get_editor_property("SharedLastSent"))
        push_packet(
            "waste-reply\t2\tok",
            f"waste-move\trubbishBag#1\t{v3}",
            "waste-bag\trubbishBag#1\t1\t2\t0\t1\t0\tmine",
        )
        yield from seconds(world, 0.15)
        check("ok take attaches bag to camera and reserves hand",
              not waste.get_editor_property("SharedMovePending")
              and waste.get_editor_property("SharedHeldBagId") == "rubbishBag#1"
              and waste.get_editor_property("SharedHandReserved")
              and not hidden(bag1)
              and bag1.get_attach_parent_actor() == pc.player_camera_manager,
              held=waste.get_editor_property("SharedHeldBagId"), parent=str(bag1.get_attach_parent_actor()))
        if RHI:
            eye = pc.player_camera_manager.get_camera_location()
            photo(world, eye + u.Vector(0, 0, 5) - f * 25, bag1.get_actor_location(), "shared-bag-in-hand")

        # 5. Put down on the kitchen floor -> sends shared wm put with v3, ok moves bag to floor.
        put_target = vec(bins[1]["base"]) + f * 95 + u.Vector(-f.y, f.x, 0) * 45
        put_target.z = floor
        yield from look(world, pawn, pc, (put_target.x + f.x * 80, put_target.y + f.y * 80), floor, put_target)
        yield from press(world, pc)
        put_cmd = str(waste.get_editor_property("SharedLastSent"))
        put_fields = put_cmd.split("\t")
        check("put sends versioned shared wm put with 10 fields",
              len(put_fields) == 10 and put_fields[:6] == ["shared", "wm", "3", "rubbishBag#1", v3, "put"]
              and waste.get_editor_property("SharedMovePending"),
              cmd=put_cmd)
        px, py, pz, pyaw = put_fields[6], put_fields[7], put_fields[8], put_fields[9]
        push_packet(
            "waste-reply\t3\tok",
            f"waste-move\trubbishBag#1\t{v4}",
            f"waste-bag\trubbishBag#1\t1\t2\t0\t1\t0\tworld\t{px}\t{py}\t{pz}\t{pyaw}",
        )
        yield from seconds(world, 0.15)
        placed_vec = u.Vector(float(px), float(py), float(pz))
        check("ok put detaches bag to floor and releases hand",
              not waste.get_editor_property("SharedMovePending")
              and waste.get_editor_property("SharedHeldBagId") == ""
              and not waste.get_editor_property("SharedHandReserved")
              and bag1.get_attach_parent_actor() is None
              and not hidden(bag1)
              and bag1.get_actor_location().distance(placed_vec) < 1.0,
              at=str(bag1.get_actor_location()), want=str(placed_vec))
        if RHI:
            photo(world, placed_vec - f * 45 + u.Vector(0, 0, 145), placed_vec, "shared-bag-on-floor", hide_avatar=True)

        # 6. Take again (tag 4 -> ok), carry to portik drop-off: wrong container refused, denied drop gives no credit,
        # confirmed ok applies drop-off and daily task credit ONCE.
        yield from aim(world, pawn, pc, hand, bag1.get_actor_location() + u.Vector(0, 0, 13.5), f, floor, lambda hit: hit == bag1)
        yield from press(world, pc)
        push_packet(
            "waste-reply\t4\tok",
            f"waste-move\trubbishBag#1\t{v5}",
            "waste-bag\trubbishBag#1\t1\t2\t0\t1\t0\tmine",
        )
        yield from seconds(world, 0.15)
        check("re-take succeeds with v4", waste.get_editor_property("SharedHeldBagId") == "rubbishBag#1")

        tasks = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenTasks_C")
        check("resetKitchen task active", tasks.call_method("Choose", (["resetKitchen", "washDish", "makeBed"],)))
        drops, containers = list(waste.get_editor_property("DropBoxes")), SPEC["containers"]
        ground = containers[0]["base"][2]

        def at_container(k):
            box = drops[k]
            for front in (front_of(containers[k]), front_of(containers[k]) * -1):
                try:
                    yield from aim(world, pawn, pc, hand, box.get_actor_location(), front, ground, lambda hit: hit == box)
                    return
                except RuntimeError:
                    continue
            raise RuntimeError(f"Could not aim at {containers[k]['sort']} container")

        yield from at_container(FOOD)
        yield from press(world, pc)
        check("wrong drop-off container refused locally without sending command",
              waste.get_editor_property("SharedMoveTag") == 4
              and waste.get_editor_property("LastRefusal") == "Förpackningspåsen → Förpackningar",
              tag=waste.get_editor_property("SharedMoveTag"), refusal=waste.get_editor_property("LastRefusal"))

        yield from at_container(PACKAGE)
        yield from press(world, pc)
        check("matching drop-off container sends tag 5 drop 1",
              waste.get_editor_property("SharedLastSent") == f"shared\twm\t5\trubbishBag#1\t{v5}\tdrop\t1"
              and waste.get_editor_property("SharedMovePending"),
              sent=waste.get_editor_property("SharedLastSent"))

        # Denied drop (bad): zero credit, bag stays held.
        push_packet(
            "waste-reply\t5\tbad",
            f"waste-move\trubbishBag#1\t{v6}",
            "waste-bag\trubbishBag#1\t1\t2\t0\t1\t0\tmine",
        )
        yield from seconds(world, 0.15)
        check("denied drop gives no rubbish credit and keeps bag held",
              waste.get_editor_property("RubbishOut") == 0
              and stat_counters(world).get("rubbishOut", 0) == 0
              and "resetKitchen.rubbish" not in task_goals(world)
              and waste.get_editor_property("Lids") == 0
              and waste.get_editor_property("SharedHeldBagId") == "rubbishBag#1"
              and waste.get_editor_property("LastRefusal") == "Fel kärl för den här påsen",
              goals=task_goals(world), refusal=waste.get_editor_property("LastRefusal"))

        # Confirmed drop (tag 6 -> ok, bag removed from room).
        yield from press(world, pc)
        check("retry drop sends tag 6 with v6",
              waste.get_editor_property("SharedLastSent") == f"shared\twm\t6\trubbishBag#1\t{v6}\tdrop\t1",
              sent=waste.get_editor_property("SharedLastSent"))
        push_packet(
            "waste-reply\t6\tok",
        )
        yield from seconds(world, 0.2)
        check("ok drop removes bag, lifts lid, and credits stats and daily task once",
              not waste.get_editor_property("SharedMovePending")
              and waste.get_editor_property("SharedHeldBagId") == ""
              and not waste.get_editor_property("SharedHandReserved")
              and hidden(bag1)
              and waste.get_editor_property("RubbishOut") == 1
              and stat_counters(world).get("rubbishOut") == 1
              and waste.get_editor_property("Lids") == 1
              and list(waste.get_editor_property("LidT"))[PACKAGE] > 0
              and "resetKitchen.rubbish" in task_goals(world),
              rubbish=waste.get_editor_property("RubbishOut"),
              counters=stat_counters(world),
              goals=task_goals(world))

        # Re-delivering another snapshot that still carries waste-reply 6 ok must NOT double-credit.
        push_packet(
            "waste\t1\t0\t0",
            "waste-reply\t6\tok",
        )
        yield from seconds(world, 0.15)
        check("repeated ok reply does not double-credit rubbishOut or lids",
              waste.get_editor_property("RubbishOut") == 1
              and stat_counters(world).get("rubbishOut") == 1
              and waste.get_editor_property("Lids") == 1)

        # Local save has no shared bag pollution.
        saved = u.GameplayStatics.load_game_from_slot(library.call_method("SlotName", (world,)), 0)
        if saved:
            kv = {str(k): float(v) for k, v in saved.get_editor_property("KitchenValues").items()}
            check("local save untouched by shared bag moves",
                  not any("rubbishBag" in k for k in kv), keys=list(kv.keys()))

        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_WASTE_SHARED_TEST " + json.dumps(report))
        u.log("LUNDEN_WASTE_SHARED_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        shutil.rmtree(session_dir, ignore_errors=True)
        yield from save_isolation.restore_after_play(isolation, UWS)
