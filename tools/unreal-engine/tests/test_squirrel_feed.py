"""#2947: a crouched, still player with a squirrel nut in the hand lures a squirrel on the ground to the hand, where it takes
the nut (squirrel_feed.py), in PIE on L_Lunden with the launcher bridge (peers.csv / game-*.csv, as test_squirrel_nuts.py).

The sky hour is set to a long ground stretch of one squirrel's baked day. The room gives the player a nut (`sq-held`).
1. Standing still 4 m off with the nut: nothing. 2. Crouched and still: the squirrel leaves its day and creeps towards
the hand; getting up before it arrives ends the lure and it goes back to its day. 3. Crouched again: it reaches the hand,
takes the nut (`shared sq f slot born animal` to the launcher) and runs off up a trunk; the room's `sq-fed` empties the
hand and counts squirrelFeeds and the bestiary's `feed` once (the same packet again counts nothing), and the squirrel
runs off with the nut in its mouth (#2947, squirrel_carry.py). While the room's nut is in the hand, the player frame the
pawn offers the launcher carries the held item 'nut' (row 15, the web's `hi`), so a web leader lets this player lure; after
the feed, and after the room no longer lists the nut in the hand (put down), the row is empty again.
Writes Saved/SquirrelFeed2947/result.json (+ PNG with -WithRhi); logs LUNDEN_SQUIRREL_FEED_TEST_OK."""

import codecs
import csv
import io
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
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SquirrelFeed2947"
MAP = "/Game/Lunden/Maps/L_Lunden"
BOOK = "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
NET = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
ROOM = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
GROUND = (0, 1, 2, 4)
SLOT, BORN = 0, 2

u.AutomationScheduler.set_latent_command_timeout(400)


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def one(world, tag):
    actors = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    return actors[0] if len(actors) == 1 else None


def await_value(action, timeout, message):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = action()
        if value:
            return value
        yield
    raise RuntimeError(message)


def seconds(world, count):
    end = u.GameplayStatics.get_time_seconds(world) + count
    yield from await_value(lambda: u.GameplayStatics.get_time_seconds(world) >= end, 60, "The PIE world clock stalled")


def ground_stretch(day):
    """The middle of the longest stretch (>= 12 s) of ground keys inside the loop: (start, end)."""
    loop, t, c = day.get("loop"), day["times"], day["clip"]
    best, i = None, 0
    while i < len(t) - 1:
        if c[i] not in GROUND:
            i += 1
            continue
        j = i
        while j + 1 < len(t) and c[j + 1] in GROUND:
            j += 1
        inside = loop and loop["start"] <= t[i] and t[j] < loop["start"] + loop["length"]
        if inside and t[j] - t[i] >= 12 and (not best or t[j] - t[i] > best[1] - best[0]):
            best = (t[i], t[j])
        i = j + 1
    return best


def frame_packet(file):
    """The packet of one offered game-N.csv (test_network.py saved_packet)."""
    data = file.read_bytes()
    text = data.decode("utf-16" if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig")
    packet = next(r["SourceString"] for r in csv.DictReader(io.StringIO(text, newline="")) if r["Key"] == "Packet")
    for char, escaped in reversed((("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"'))):
        packet = packet.replace(escaped, char)
    return packet


def held_row(net, world):
    """Consume offers like the launcher until a fresh player frame arrives; its fifteenth row (held item, `hi`).
    The bridge is configured after BeginPlay, so no SyncPresence timer runs: take the sample by hand (test_network.py)."""
    end = time.monotonic() + 10
    while time.monotonic() < end:
        last = str(net.get_editor_property("LastGameFile"))
        if last:
            Path(last).unlink(missing_ok=True)
        net.call_method("SyncPresence")
        fresh = str(net.get_editor_property("LastGameFile"))
        if fresh and fresh != last and Path(fresh).exists():
            packet = frame_packet(Path(fresh))
            if packet.startswith("1\n"):
                return packet.split("\n")[14]
        yield from seconds(world, .2)
    raise RuntimeError("The pawn offered no fresh player frame")


def picture(world, eye, target, name):
    view = one(world, "test:2947-feed-camera")
    view.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, target), False, True)
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    hidden = [view, pawn]
    avatar = u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")
    if avatar:
        hidden.extend(u.GameplayStatics.get_all_actors_of_class(world, avatar))
    view.capture_component2d.set_editor_properties({"texture_target": rt, "fov_angle": 45, "hidden_actors": hidden,
                                                    "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                                    "always_persist_rendering_state": True})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        view.capture_component2d.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["site"]["squirrels"]
    need(spec["scare"].get("lure"), "measurements.json has no site.squirrels.scare.lure: export again (#2947)")
    found = [(row, ground_stretch(row["day"])) for row in spec["animals"]]
    row, (g0, g1) = max(((r, s) for r, s in found if s), key=lambda rs: rs[1][1] - rs[1][0])
    clock = (g0 + g1) / 2
    name = row["name"]
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Could not load the normal player map")
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 7, "Day": 15, "Hour": clock / 3600,
                               "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        view = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        view.tags = [u.Name("test:2947-feed-camera")]
        view.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    OUT.mkdir(parents=True, exist_ok=True)
    original = save_isolation.isolate()
    session = Path(tempfile.mkdtemp(prefix="lunden-squirrel-feed-"))
    (session / "peers.csv").write_text("id,name\n", encoding="utf-8")
    result = {"engine": u.SystemLibrary.get_engine_version(), "squirrel": name, "hour": round(clock / 3600, 4), "checks": []}
    problems = []

    def say(check, ok, **extra):
        result["checks"].append({"check": check, "ok": bool(ok), **extra})
        u.log(f"LUNDEN_SQUIRREL_FEED {'ok' if ok else 'FAIL'} {check} {json.dumps(extra, default=str)}")
        if not ok:
            problems.append(check)

    try:
        LEVELS.editor_request_begin_play()
        world = yield from await_value(EDITOR.get_game_world, 35, "The normal map did not start PIE")
        animal = yield from await_value(lambda: one(world, f"squirrel:{name}"), 30, f"Squirrel {name} did not stream")
        day = one(world, f"squirrel-day:{name}")
        index = day.get_editor_property("Index")
        need(day.get_editor_property("LureCm") > 0, "The squirrel has no lure range: build_site.py with the lure rows")
        pawn = yield from await_value(lambda: u.GameplayStatics.get_player_character(world, 0), 25, "No normal player")
        pc = u.GameplayStatics.get_player_controller(world, 0)
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        yield from await_value(lambda: hand.get_editor_property("HomeReady"), 30, "The hand did not initialise")
        net = pawn.get_component_by_class(u.load_class(None, NET))
        room = pawn.get_component_by_class(u.load_class(None, ROOM))
        nuts = yield from await_value(lambda: one(world, "lunden:shared-nuts"), 20, "BP_LundenSharedNuts did not spawn")
        book = pc.get_component_by_class(u.load_class(None, BOOK))
        stats = pc.get_component_by_class(u.load_class(None, STATS))
        yield from await_value(lambda: book.get_editor_property("Book"), 20, "The profile's bestiary did not open")
        net.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(session).replace(" ", "%20"),))

        def push(*lines):
            shared = "\n".join(["1\tme\t3\t3\t\t", *lines])
            text = "Key,SourceString\n" + "".join(f'"{k}","{v.replace(chr(34), chr(34) * 2)}"\n'
                                                  for k, v in (("Packet", "1\tme"), ("Shared", shared)))
            tmp = session / "peers.tmp"
            tmp.write_text(text, encoding="utf-8-sig")
            tmp.replace(session / "peers.csv")
            net.call_method("ReadPeers")
            room.call_method("RefreshShared")
            nuts.call_method("SyncSharedNuts")

        def counted():
            stats.call_method("Flush")
            saved = stats.call_method("LoadStats")
            return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}.get("squirrelFeeds", 0)

        def actions():
            saved = book.get_editor_property("Book")
            keys = [str(k) for k in saved.get_editor_property("ActionKeys")] if saved else []
            return dict(zip(keys, list(saved.get_editor_property("ActionCounts")) if saved else []))

        push(f"sq-held\t{SLOT}\t{BORN}")
        yield from seconds(world, .3)
        need(nuts.get_editor_property("HeldSlot") == SLOT, "The room's nut did not come into the hand")
        held = yield from held_row(net, world)
        say("the player frame carries the nut", held == "nut", held=held)
        yield from seconds(world, .5)
        baked = animal.get_actor_location()
        need(not animal.get_editor_property("hidden") and not day.get_editor_property("Off"), "The squirrel is not out on its day")
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        feeds0 = counted()

        def stand(dx, dy):
            pawn.set_actor_location(baked + u.Vector(dx, dy, half + 5), False, True)
            pawn.character_movement.stop_movement_immediately()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pawn.get_actor_location(), baked))

        # 1. Standing still 4 m off with the nut: no lure.
        stand(-400, 0)
        yield from seconds(world, 1.5)
        say("standing with a nut lures nothing", not day.get_editor_property("Lure") and not day.get_editor_property("Off")
            and day.get_editor_property("Lures") == 0)
        # 2. Crouched and still: the squirrel comes; getting up before it arrives ends it.
        pawn.crouch()
        yield from await_value(lambda: day.get_editor_property("Phase") == 10 and day.get_editor_property("Off"), 10,
                               "A crouched, still player with a nut did not lure the squirrel: " + json.dumps({
                                   "lure": day.get_editor_property("Lure"), "still": day.get_editor_property("StillT"),
                                   "crouched": pawn.character_movement.is_crouching()}))
        say("crouched and still with a nut lures the squirrel", day.get_editor_property("Lures") == 1)
        yield from seconds(world, .3)
        moved = (animal.get_actor_location() - baked).length()
        pawn.un_crouch()
        yield from await_value(lambda: day.get_editor_property("Phase") in (1, 5), 5, "Getting up did not end the lure")
        say("getting up before it arrives ends the lure", day.get_editor_property("Takes") == 0 and moved > 5,
            phase=day.get_editor_property("Phase"), movedCm=moved)
        stand(-3000, 0)  # (away, so the rise does not frighten it on its way back)
        day.set_editor_property("CalmUntil", 0.0)
        yield from await_value(lambda: not day.get_editor_property("Off"), 90, "The squirrel did not go back to its day")
        yield from seconds(world, 2.0)  # (past SQUIRRELS.roseFor: the rise it saw on its return no longer frightens it)
        say("back on its baked day", (animal.get_actor_location() - day.get_editor_property("BakedAt")).length() < 2)
        # 3. Crouched again: it reaches the hand and takes the nut.
        stand(-400, 0)
        yield from seconds(world, .3)
        pawn.crouch()
        yield from await_value(lambda: day.get_editor_property("Phase") == 11, 20, "The squirrel did not reach the hand: " + json.dumps(
            {"phase": day.get_editor_property("Phase"), "gap": day.get_editor_property("HandGap")}))
        hand_at = day.get_editor_property("HandAt")
        at = animal.get_actor_location()
        say("creeps up to the hand", math.hypot(at.x - hand_at.x, at.y - hand_at.y) <= day.get_editor_property("ReachCm") + 5,
            gapCm=math.hypot(at.x - hand_at.x, at.y - hand_at.y))
        if RHI:
            side = pawn.get_actor_location()
            eye = (at + side) * 0.5 + u.Vector(-60, 230, 60)
            picture(world, eye, (at + side) * 0.5 + u.Vector(0, 0, -20), "squirrel-at-the-hand")
        want = f"shared\tsq\tf\t{SLOT}\t{BORN}\t{index}"
        yield from await_value(lambda: nuts.get_editor_property("LastSentCommand") == want, 5,
                               "The take sent no feed: " + str(nuts.get_editor_property("LastSentCommand")))
        say("takes the nut and runs off up a trunk", day.get_editor_property("Takes") == 1 and day.get_editor_property("Phase") == 1)
        # the room commits the feed: the hand empties, squirrelFeeds and the bestiary's feed count once
        push(f"sq-reply\t1\tf\t{SLOT}\t{BORN}\tok", f"sq-fed\t{SLOT}\t{BORN}\t{index}")
        yield from seconds(world, .5)
        ident = f"squirrel:{name}"
        say("the hand is empty", nuts.get_editor_property("HeldSlot") == -1 and not nuts.get_editor_property("Pending"))
        held = yield from held_row(net, world)
        say("the player frame no longer carries the nut after the feed", held == "", held=held)
        say("fed once: hearts, chirp, squirrelFeeds and the bestiary", day.get_editor_property("Feeds") == 1
            and counted() - feeds0 == 1 and actions().get(ident + "|feed") == 1
            and day.get_editor_property("FeedHearts") is not None, feeds=counted() - feeds0, book=actions().get(ident + "|feed"))
        # #2947: it runs off with the nut in its mouth (squirrel_carry.py, the web's hasNut after a take)
        root = day.get_editor_property("NutRoot")
        say("runs off with the nut in its mouth", day.get_editor_property("NutMode") == 1 and day.get_editor_property("NutShown")
            and root is not None and root.is_visible(), phase=day.get_editor_property("Phase"), mode=day.get_editor_property("NutMode"))
        push(f"sq-reply\t1\tf\t{SLOT}\t{BORN}\tok", f"sq-fed\t{SLOT}\t{BORN}\t{index}", "sq-follow-noise")
        yield from seconds(world, .5)
        say("the same answer again counts nothing", day.get_editor_property("Feeds") == 1 and counted() - feeds0 == 1)
        # another room nut in the hand, then put down (the room no longer lists it as held): 'nut', then empty
        pawn.un_crouch()
        stand(-3000, 0)
        push(f"sq-held\t{SLOT + 1}\t{BORN + 1}")
        yield from seconds(world, .3)
        held = yield from held_row(net, world)
        say("a second nut in the hand is in the frame", nuts.get_editor_property("HeldSlot") == SLOT + 1 and held == "nut",
            held=held)
        push()
        yield from seconds(world, .3)
        held = yield from held_row(net, world)
        say("put down: the frame's hand is empty", nuts.get_editor_property("HeldSlot") == -1 and held == "", held=held)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_SQUIRREL_FEED_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_SQUIRREL_FEED_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_SQUIRREL_FEED_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
