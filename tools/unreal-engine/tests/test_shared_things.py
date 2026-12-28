"""#2616: the Windows hand's things follow the room (src/thingshare.js) in Play In Editor on L_Lunden.

The production BPC_LundenSharedThings gets the launcher's Shared rows (unreal/Launcher/SharedRoom.cs; the launcher's own
xUnit test drives the same rows through a local Worker) from this script instead of the room component, with injected E
presses for the hand. Checks: a welcome lays the remote where the room has it; our take and put are told with the room's
ids; a thing another player holds is hidden and cannot be taken; one they put down lies there and can be taken; a refused
take leaves our hand; home again; a second welcome (reconnect) keeps the room's place; after a later welcome with
Joined flapping (#3091) another player's first take of the remote hides it; #3343: the weapons follow the web's ids, one held by
another is gone, ones put down lie there and can be taken, and the rifle riding its opened drawer stays home; #3352: the
secretary's trinkets and its owl and cactus follow the web's t<i>, one held by another is gone, one put down lies there, and
home again they are back in their drawer and on the top (the hidden drawer's finds stay local); #2781: after a player
switch and back (map restarts while the launcher stays in the room) our own and the others' things follow the room. Run: copy this file to
unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_shared_things
Writes Saved/SharedThings2616/result.json; logs LUNDEN_SHARED_THINGS_TEST_OK.
"""
import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
PLAYERS = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")  # #2781: the player switch
OUT = PROJECT / "Saved/SharedThings2616"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT.mkdir(parents=True, exist_ok=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
if not world:
    raise RuntimeError("Compose L_Lunden first")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():  # a daylight view for the pictures, as test_hand
    sky.set_editor_property(name, value)
eye = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
eye.tags = [u.Name("test:things-capture")]
eye.capture_component2d.set_editor_property("capture_every_frame", False)
eye.capture_component2d.set_editor_property("capture_on_movement", False)
saved_slot = save_isolation.isolate()
u.AutomationScheduler.set_latent_command_timeout(900)
levels.editor_request_begin_play()
HEADER = "1\tme0000\t-1\t-1\t1\t"


def picture(game, name):
    camera = u.GameplayStatics.get_player_camera_manager(game, 0)
    actor = u.GameplayStatics.get_all_actors_with_tag(game, "test:things-capture")[0]
    actor.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = actor.capture_component2d
    pawn = u.GameplayStatics.get_player_character(game, 0)
    target = u.RenderingLibrary.create_render_target2d(game, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    for field, value in {"hidden_actors": [pawn, *pawn.get_attached_actors(True, True)], "texture_target": target,
                         "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR, "fov_angle": player_view.capture_fov(camera, target),
                         "always_persist_rendering_state": True, "override_custom_near_clipping_plane": True,
                         "custom_near_clipping_plane": 28.0}.items():
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(game, target, str(OUT), name + ".png")


@u.AutomationScheduler.add_latent_command
def run():
    result, problems = {"engine": u.SystemLibrary.get_engine_version(), "steps": []}, []
    try:
        deadline = time.monotonic() + 540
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
                    raise RuntimeError("Shared things test timed out")
                yield

        comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
        hand, share = comps["BPC_LundenHand_C"], comps.get("BPC_LundenSharedThings_C")
        if not share:
            raise RuntimeError("Register BPC_LundenSharedThings with build_player.py first")
        while not share.get_editor_property("Ready"):
            yield from seconds(0.2)
        u.SystemLibrary.clear_timer(share, "Sync")  # this script is the room now (K2_ClearTimer)
        wires = list(share.get_editor_property("WireIds"))
        items = [str(n) for n in share.get_editor_property("ItemIds")]
        result["ids"] = dict(zip(items, wires))
        things = list(share.get_editor_property("Things"))
        boxes = list(share.get_editor_property("Boxes"))
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        k = {w: wires.index(w) for w in ("e0", "o0")}
        actor = {w: things[k[w]] for w in k}
        box = {w: boxes[k[w]] for w in k}
        index = {w: tags.index(items[k[w]]) for w in k}
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        homes = {w: actor[w].get_actor_location() for w in k}

        def loc(a):
            v = a.get_actor_location()
            return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]

        def say(label, ok, **more):
            row = {"step": label, "ok": bool(ok), "held": hand.get_editor_property("Held"), **more}
            result["steps"].append(row)
            if not ok:
                problems.append(f"{label}: {row}")

        def sent():
            return [str(s) for s in share.get_editor_property("Sent")]

        def step(*rows, welcome=1):
            share.call_method("Step", ("\n".join([HEADER, f"things\t{welcome}", *rows]),))
            yield

        def stand(x, y, z, target):
            pawn.set_actor_location(u.Vector(x, y, z + half + 4), False, True)
            movement.stop_movement_immediately()
            yield from seconds(0.5)
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), target))
            yield from seconds(0.3)

        def press():
            u.SystemLibrary.execute_console_command(game, "Input.+key E 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, "Input.-key E", pc)
            yield from seconds(0.4)

        def visible(w):
            return not actor[w].get_editor_property("hidden") and box[w].get_actor_enable_collision()

        # 1. The welcome: the remote lies on the hall floor where a web player put it; the ball is at home.
        rows = ["th\te0\t1\tworld\t0\t0\t420\t990\t0.1\t0\t30\t0"]
        yield from step(*rows)
        say("welcome lays the remote", math.dist(loc(actor["e0"]), (420, 990, 0.1)) < 0.2 and abs(actor["e0"].get_actor_rotation().yaw - 30) < 0.2
            and visible("e0") and share.get_editor_property("Live"), at=loc(actor["e0"]), sent=sent())
        # 2. We take it from the floor: told as a take.
        yield from stand(398, 920, 0, actor["e0"].get_actor_location())
        yield from press()
        yield from step(*rows)
        say("our take is told", hand.get_editor_property("Held") == index["e0"] and sent()[-1:] == ["shared\tth\te0\ttake"], sent=sent())
        rows.append("th\te0\t2\theld\t1\t0")  # the room's echo: nothing changes
        yield from step(*rows)
        say("our echo changes nothing", hand.get_editor_property("Held") == index["e0"])
        # 3. We put it on the coffee table: told as a put at the actor's place and turn.
        yield from stand(398, 985, 0, u.Vector(370, 1060, 48.4))
        yield from press()
        yield from step(*rows)
        last = sent()[-1].split("\t")
        at = loc(actor["e0"])
        rot = actor["e0"].get_actor_rotation()
        ok = len(last) == 10 and last[:4] == ["shared", "th", "e0", "put"] and math.dist([float(v) for v in last[4:7]], at) < 0.2 \
            and abs(math.remainder(float(last[8]) - rot.yaw, 360)) < 0.1 and hand.get_editor_property("Held") == -1
        say("our put is told", ok, sent=sent()[-1], at=at)
        rows.append(f"th\te0\t3\tworld\t1\t0\t{at[0]}\t{at[1]}\t{at[2]}\t0\t{rot.yaw}\t0")
        # 4. Another player takes the ball: hidden at home here, and E finds nothing to take.
        rows.append("th\to0\t4\theld\t0\t0")
        yield from step(*rows)
        say("ball held by another is gone", not visible("o0") and share.get_editor_property("HeldByOther")[k["o0"]])
        yield from stand(110, 1108, 325, homes["o0"])
        yield from press()
        say("cannot take what another holds", hand.get_editor_property("Held") == -1)
        # 5. They put it on the floor upstairs: it lies there, and we take it.
        rows.append("th\to0\t5\tworld\t0\t0\t170\t1050\t325.1\t0\t0\t0")
        yield from step(*rows)
        if RHI:
            yield from stand(110, 1108, 325, actor["o0"].get_actor_location())
            picture(game, "ball-put-by-web")
        say("ball lies where they put it", visible("o0") and math.dist(loc(actor["o0"]), (170, 1050, 325.1)) < 0.2, at=loc(actor["o0"]))
        yield from stand(110, 1108, 325, actor["o0"].get_actor_location())
        yield from press()
        yield from step(*rows)
        say("we take the ball they put", hand.get_editor_property("Held") == index["o0"] and sent()[-1] == "shared\tth\to0\ttake", sent=sent()[-2:])
        # 6. The room refuses (they took it first): it leaves our hand and is gone.
        rows.append("th\to0\t6\theld\t0\t1")
        yield from step(*rows)
        say("refused take leaves the hand", hand.get_editor_property("Held") == -1 and not visible("o0")
            and index["o0"] not in list(hand.get_editor_property("SlotItems")))
        # 7. Their holder left: home again, visible and takeable.
        rows.append("th\to0\t7\thome\t0\t0")
        yield from step(*rows)
        say("ball home again", visible("o0") and math.dist(loc(actor["o0"]), [homes["o0"].x, homes["o0"].y, homes["o0"].z]) < 0.2, at=loc(actor["o0"]))
        # 8. Reconnect: offline keeps what we see, a new welcome (the room kept where the remote lies) agrees.
        share.call_method("Offline")
        say("offline keeps the remote", math.dist(loc(actor["e0"]), at) < 0.2 and not share.get_editor_property("Live"))
        yield from step(f"th\te0\t9\tworld\t0\t0\t{at[0]}\t{at[1]}\t{at[2]}\t0\t{rot.yaw}\t0", welcome=2)
        say("second welcome keeps the place", math.dist(loc(actor["e0"]), at) < 0.2 and visible("e0") and visible("o0")
            and share.get_editor_property("Live"), at=loc(actor["e0"]))
        if RHI:
            yield from stand(398, 985, 0, actor["e0"].get_actor_location())
            picture(game, "remote-after-reconnect")
        # 9. Another player sends the remote home: it is back on its spot.
        yield from step(f"th\te0\t10\thome\t0\t0", welcome=2)
        say("remote sent home by another", math.dist(loc(actor["e0"]), [homes["e0"].x, homes["e0"].y, homes["e0"].z]) < 0.2, at=loc(actor["e0"]))
        # 10. #3091: through Sync from the room component, with Joined flapping as on a launcher reconnect. A later welcome
        # without the remote's row lays it home; the room's first row for it (the launcher's revisions start at 1) is
        # another player's take, and the remote must go.
        room = comps["BPC_LundenSharedRoom_C"]
        u.SystemLibrary.clear_timer(room, "RefreshShared")  # this script is the launcher's table now

        def sync(packet, joined=True):  # the room component reads the launcher's table (ReceiveShared), then Sync runs
            room.call_method("ReceiveShared", (packet if joined else "1\t\t-1\t-1\t7\t",))
            if room.get_editor_property("Joined") != joined:
                raise RuntimeError(f"The room component did not take the packet (Joined {not joined})")
            share.call_method("Sync")
            yield

        header = "1\tX\t10\t10\t7\t"
        for welcome in (3, 4):
            yield from sync("", joined=False)
            yield from sync(f"{header}\nthings\t{welcome}")
            yield from sync("", joined=False)
            yield from sync(f"{header}\nthings\t{welcome}")
            yield from sync(f"{header}\nthings\t{welcome}\nth\te0\t1\theld\t0\t0")
            say(f"remote taken by another after welcome {welcome}", not visible("e0") and share.get_editor_property("HeldByOther")[k["e0"]]
                and str(share.get_editor_property("RoomMode")[k["e0"]]) == "held" and share.get_editor_property("Live"),
                seen=share.get_editor_property("SeenRev")[k["e0"]])
            yield from sync("", joined=False)
            say(f"offline brings it home after welcome {welcome}", visible("e0") and not share.get_editor_property("HeldByOther")[k["e0"]])
        # 11. #3343: the weapons and tools (main.js #1975 groups; the rifle is world.things' t61).
        want = {"furn_saber": "s0", "furn_harpoon": "h0", "furn_bow": "a0", "furn_binoculars": "k0", "furn_rifle": "t61",
                **{f"furn_nerf_blaster_{i}": f"b{i}" for i in range(3)}, **{f"furn_wand_{i}": f"w{i}" for i in range(3)},
                **{f"furn_spray_{i}": f"c{i}" for i in range(6)}}
        wrong = {i: (result["ids"].get(i), w) for i, w in want.items() if result["ids"].get(i) != w}
        say("weapon ids follow the web", not wrong, wrong=wrong)
        for w in ("s0", "h0", "c2", "t61"):
            k[w] = wires.index(w)
            actor[w], box[w], index[w] = things[k[w]], boxes[k[w]], tags.index(items[k[w]])
            homes[w] = actor[w].get_actor_location()
        rows = ["th\ts0\t1\theld\t0\t0", "th\th0\t2\tworld\t0\t0\t440\t985\t1\t0\t20\t0",
                "th\tc2\t3\tworld\t0\t0\t405\t1000\t0.1\t0\t0\t0"]
        yield from step(*rows, welcome=5)
        say("saber held by another is gone", not visible("s0") and share.get_editor_property("HeldByOther")[k["s0"]])
        say("harpoon and can lie where they put them", visible("h0") and visible("c2")
            and math.dist(loc(actor["h0"]), (440, 985, 1)) < 0.2 and math.dist(loc(actor["c2"]), (405, 1000, 0.1)) < 0.2,
            harpoon=loc(actor["h0"]), can=loc(actor["c2"]))
        if RHI:
            yield from stand(398, 900, 0, u.Vector(420, 992, 2))
            picture(game, "weapons-put-by-web")
        yield from stand(398, 940, 0, actor["c2"].get_actor_location())
        yield from press()
        yield from step(*rows, welcome=5)
        say("we take the can they put", hand.get_editor_property("Held") == index["c2"] and "shared\tth\tc2\ttake" in sent()[-2:], sent=sent()[-2:])
        # the rifle rides its drawer out: still at home, so nothing is told
        places = list(hand.get_editor_property("ItemPlaces"))
        slot = places[index["t61"]]
        front = list(hand.get_editor_property("StoreFrontActors"))[slot] if slot >= 0 else None
        if front:
            told = len(sent())
            start = front.get_actor_location()
            front.set_actor_location(start + front.get_actor_forward_vector() * 25.0, False, True)
            moved = math.dist(loc(actor["t61"]), [homes["t61"].x, homes["t61"].y, homes["t61"].z])
            yield from step(*rows, welcome=5)
            yield from step(*rows, welcome=5)
            say("rifle in its opened drawer stays home", moved > 5 and not any("\tt61\t" in s for s in sent()[told:]),
                moved=round(moved, 1), sent=sent()[told:])
            front.set_actor_location(start, False, True)
        else:
            say("rifle in its opened drawer stays home", False, slot=slot)
        # 12. #3352: the secretary's trinkets, owl and cactus (world.things t<i>, shared-things-contract.json `secretary`)
        contract = json.loads((PROJECT.parents[1] / "tools/unreal-engine/shared-things-contract.json").read_text(encoding="utf-8"))
        want = contract["secretary"]
        wrong = {i: (result["ids"].get(i), w) for i, w in want.items() if result["ids"].get(i) != w}
        say("secretary ids follow the web", not wrong and not any(i.startswith("furn_secretary_find_") for i in result["ids"]), wrong=wrong)
        car, owl = want["furn_secretary_trinket_0_0"], want["furn_secretary_owl"]
        for w in (car, owl):
            k[w] = wires.index(w)
            actor[w], box[w], index[w] = things[k[w]], boxes[k[w]], tags.index(items[k[w]])
            homes[w] = actor[w].get_actor_location()
        rows = [f"th\t{owl}\t1\theld\t0\t0", f"th\t{car}\t2\tworld\t0\t0\t405\t1000\t0.1\t0\t0\t0"]
        yield from step(*rows, welcome=6)
        say("owl held by another is gone", not visible(owl) and share.get_editor_property("HeldByOther")[k[owl]])
        say("toy car lies where they put it", visible(car) and math.dist(loc(actor[car]), (405, 1000, 0.1)) < 0.2, at=loc(actor[car]))
        if RHI:
            yield from stand(398, 920, 0, actor[car].get_actor_location())
            picture(game, "secretary-car-put-by-web")
        rows += [f"th\t{owl}\t3\thome\t0\t0", f"th\t{car}\t4\thome\t0\t0"]
        yield from step(*rows, welcome=6)
        home = {w: math.dist(loc(actor[w]), [homes[w].x, homes[w].y, homes[w].z]) for w in (car, owl)}
        say("car and owl home again", visible(owl) and all(d < 0.2 for d in home.values()), home=home)
        # 13. #2781: a player switch restarts the map (WBP_LundenPlayers' Restart) while the launcher stays in the room, so
        # its table still has as ours the remote we put on the coffee table and the can in our hand. The new player's
        # map lays the remote where the room has it, shows what the others did, and sends home the can its hand does not
        # carry; back as the first player, the same. The can is in that player's hand again and is ours again (a take).
        k["c2"] = wires.index("c2")

        def switch(how):
            nonlocal game, pawn, pc, movement, comps, hand, share, things, boxes, half
            old = game
            # the pause menu's Byt spelare, as a player does (test_players)
            ui = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
            menu = ui.get_editor_property("Menu")
            menu.call_method("Open", (False,))
            yield
            menu.get_editor_property("ExtPlayers").get_editor_property("on_clicked").broadcast()
            for _ in range(3):
                yield
            made = [x for x in u.ObjectIterator(PLAYERS) if x.get_world() == game and x.is_in_viewport()]
            if len(made) != 1:
                raise RuntimeError(f"Byt spelare made {len(made)} windows")
            how(made[0])
            while True:
                if time.monotonic() > deadline:
                    raise RuntimeError("the map did not restart")
                game = editor.get_game_world()
                pawn = u.GameplayStatics.get_player_character(game, 0) if game and game != old else None
                if pawn:
                    break
                yield
            pc, movement = pawn.get_controller(), pawn.character_movement
            comps = {x.get_class().get_name(): x for x in pawn.get_components_by_class(u.ActorComponent)}
            hand, share = comps["BPC_LundenHand_C"], comps["BPC_LundenSharedThings_C"]
            while not share.get_editor_property("Ready"):
                yield from seconds(0.2)
            u.SystemLibrary.clear_timer(share, "Sync")
            yield from seconds(1.0)  # (the hand's restore of the saved home and held thing)
            things, boxes = list(share.get_editor_property("Things")), list(share.get_editor_property("Boxes"))
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            for w2 in k:
                actor[w2], box[w2] = things[k[w2]], boxes[k[w2]]

        put_at = f"{at[0]}\t{at[1]}\t{at[2]}\t0\t{rot.yaw}\t0"
        table = [f"th\te0\t20\tworld\t1\t0\t{put_at}", "th\to0\t21\tworld\t0\t0\t170\t1050\t325.1\t0\t0\t0",
                 "th\ts0\t22\theld\t0\t0", "th\tc2\t23\theld\t1\t0"]
        yield from step(*table, welcome=7)
        say("before the switch the can is ours in the hand", hand.get_editor_property("Held") == index["c2"])

        def add(w):
            w.get_editor_property("NameBox").set_text(u.Text("Byte"))
            w.call_method("AddPlayer")

        def back(w):
            ids = [str(i) for i in w.get_editor_property("Ids")]
            w.call_method("Pick", (next(n for n, i in enumerate(ids) if i != str(w.get_editor_property("Active"))),))

        for label, how, rows in (("new player", add, table), ("back as the first", back, [*table[:3], "th\tc2\t24\thome\t1\t0"])):
            yield from switch(how)
            told = len(sent())
            yield from step(*rows, welcome=7)
            yield from step(*rows, welcome=7)
            mine = sent()[told:]
            say(f"{label}: the remote lies where the room says", visible("e0") and math.dist(loc(actor["e0"]), at) < 0.2,
                at=loc(actor["e0"]), want=at, sent=mine)
            say(f"{label}: the others' things follow the room", visible("o0") and math.dist(loc(actor["o0"]), (170, 1050, 325.1)) < 0.2
                and not visible("s0") and share.get_editor_property("HeldByOther")[k["s0"]], ball=loc(actor["o0"]))
            if how is add:
                say(f"{label}: the can it does not carry goes home", mine == ["shared\tth\tc2\thome"] and visible("c2")
                    and math.dist(loc(actor["c2"]), [homes["c2"].x, homes["c2"].y, homes["c2"].z]) < 0.2
                    and hand.get_editor_property("Held") != index["c2"], sent=mine, can=loc(actor["c2"]))
            else:
                say(f"{label}: the can it carries is taken again", hand.get_editor_property("Held") == index["c2"]
                    and mine == ["shared\tth\tc2\ttake"], sent=mine)
                if RHI:
                    yield from stand(398, 985, 0, actor["e0"].get_actor_location())
                    picture(game, "remote-after-player-switch")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        u.log("LUNDEN_SHARED_THINGS_TEST " + json.dumps(result))
        if problems:
            raise RuntimeError("LUNDEN_SHARED_THINGS_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_SHARED_THINGS_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
