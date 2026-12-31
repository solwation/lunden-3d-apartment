"""#2672: another player's choice menu, a fixed-line conversation and the hug, on the ordinary L_Lunden.

The player stands at the web's start spot (outdoors, src/config.js START) and joins a room (BPC_LundenSharedRoom's
launcher rows: the header, `conv 1`). Four other players arrive through the production receiver
(BPC_LundenNetworkPeers.ApplyPeers): one standing in front of the player (p-near, within HUG.range), one beside it
(p-two), one seated (pose 1) and one lying (pose 2). With the keyboard's own presses (Input.+key) and the view on p-near:
1. the menu shows under the crosshair: "prata med", "krama" (src/ghosts.js choices + src/conversation.js rows);
2. E opens "prata med": hälsa på, konversera, tillbaka; 2 opens "konversera": the four kinds and tillbaka; 3 (skämta)
   writes `shared\\tcv\\tp-near\\tjoke` for the launcher and the rows wait for the room ("vänta på bekräftelse");
3. the room's receipt (`cv self p-near self:1 joke`) shows our line in the chat; p-near's line to us (`cv p-near self
   p-near:1 flirt 20000`) shows in the chat, opens its mouth and adds "svara" to the talk page; after
   CONVERSATION.everyMs "svara" writes `shared\\tcv\\tp-near\\treply\\tp-near:1`;
4. Backspace goes back to the main page; 2 (krama) writes `shared\\tg\\tp-near\\t14`; the room's receipt
   (`hug self p-near …`) makes p-near embrace towards us: both hands reach HUG.hands, it steps (distance - HUG.gap)/2 in,
   and the chat says "Anonym: Kram på dig, Avatarprov!"; after HUG.duration it stands where it stood;
5. a hug between p-near and p-two: both turn to each other and step in (picture for the web comparison).
The launcher's side of every row is SharedRoomTests (GreetingsHugsAndConversationsTravelBothWaysThroughTheLocalWorker).
Run:  copy tools\\unreal-engine\\tests\\test_player_menu.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_player_menu
Writes Saved/player-menu-2672/result.json and, with an RHI, the viewport pictures; logs LUNDEN_PLAYER_MENU_OK.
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
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
START = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["start"]
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/player-menu-2672"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
H, C, MENU = SOCIAL["hug"], SOCIAL["conversation"], SOCIAL["menu"]

u.AutomationScheduler.set_latent_command_timeout(300)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
slab = ACTORS.spawn_actor_from_class(u.StaticMeshActor, u.Vector(START["unreal"][0], START["unreal"][1], START["unreal"][2] - 5.0))
slab.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
slab.set_actor_scale3d(u.Vector(8, 8, 0.1))  # (a checkout without the imported world has no ground here)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK, "checks": {}, "shots": {}}
failures = []
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_PLAYER_MENU {name}: {'ok' if ok else 'FAILED'} {detail}")
    if not ok:
        failures.append(f"{name}: {detail}")


def wait_for(action, reason, timeout=30.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = action()
        if found:
            return found
        yield
    raise RuntimeError(reason)


def look_of(avatar):
    return [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]


def peer_row(frame, pid, name, feet, yaw, pose):
    f = list(frame)
    f[3:6] = [f"{v:.2f}" for v in (feet.x, feet.y, feet.z)]
    f[6] = f"{yaw:.2f}"
    f[8], f[9] = "0", str(pose)
    return "\t".join([pid, name, *f[2:9], "0", *f[9:]])


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        BRIDGE.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        control = pawn.get_controller()
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        network, receiver, shared = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, PEERS, SHARED))
        clock = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731

        def seconds(n):
            end = clock() + n
            yield from wait_for(lambda: clock() >= end, "PIE stopped advancing", n + 30)

        def press(key):
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", control)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", control)
            yield from seconds(0.25)  # (RefreshPlayerMenu runs every 0.1 s)

        def rows():
            return list(shared.get_editor_property("MenuIds"))

        def sent(text):
            found = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
            return [w for w in found if text in w or text.replace("\t", "\\t") in w]  # (the bridge's string table escapes tabs)

        def clear_bridge():
            for old in BRIDGE.glob("game-*.csv"):
                old.unlink()

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            yield from seconds(0.8)  # (no motion blur from the last turn of the view)
            # the viewport with its UI (the menu under the crosshair): the shot command's showui
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        sx, sy, sz = START["unreal"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(sx, sy, sz + half + 3), False, True)
        control.set_control_rotation(u.Rotator(yaw=START["unrealYaw"], pitch=0))
        yield from seconds(1.0)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        feet = pawn.get_nav_agent_location()
        yaw = START["unrealYaw"]
        ahead, side = u.Rotator(yaw=yaw).get_forward_vector(), u.Rotator(yaw=yaw + 90).get_forward_vector()
        spots = {"p-near": (feet + ahead * 110.0, 0), "p-two": (feet + ahead * 110.0 + side * 120.0, 0),
                 "p-sit": (feet + ahead * 230.0 + side * 170.0, 1), "p-lie": (feet + ahead * 260.0 - side * 190.0, 2)}
        packet = "1\tself\n" + "\n".join(peer_row(frame, pid, "Avatarprov", at, yaw + 180.0, pose) for pid, (at, pose) in spots.items())
        receiver.call_method("ApplyPeers", (packet,))
        peer_class = u.load_class(None, PEER)
        figures = yield from wait_for(lambda: (lambda d: d if len(d) == 4 else None)(
            {a.get_editor_property("PeerId"): a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)}), "No players")
        avatars = {pid: a.get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor") for pid, a in figures.items()}
        yield from wait_for(lambda: all(a and a.get_editor_property("LookCode") == LOOK for a in avatars.values()), "Looks not applied")
        shared.call_method("ReadRoomHeader", (["1", "self", "10", "10", "", ""],))
        shared.call_method("ReadRoomEvent", (["conv", str(C["version"])],))
        yield from seconds(0.8)
        poses = {pid: avatars[pid].get_editor_property("Pose") for pid in spots}
        check("poses_over_receiver", poses == {pid: pose for pid, (_, pose) in spots.items()}, f"poses={poses}")

        # 1. the menu under the crosshair
        def aim(pid):
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(
                camera.get_camera_location(), figures[pid].get_actor_location() + u.Vector(0, 0, 122.0)))
        aim("p-near")
        yield from wait_for(lambda: shared.get_editor_property("MenuOpen"), "The menu did not open", 10)
        shown = str(shared.get_editor_property("MenuShown"))
        result["menuMain"] = shown
        check("menu_main", rows() == ["talk", "hug"] and "Prata med Avatarprov  ◀ E" in shown and "Krama Avatarprov" in shown,
              f"rows={rows()} shown={shown!r}")
        yield from shot("unreal-menu-main")

        # 2. E: prata med; 2: konversera; 3: skämta
        yield from press("E")
        check("menu_talk", rows() == ["greet", "conversation", "back"], f"rows={rows()}")
        yield from press("Two")
        check("menu_conversation", rows() == [*C["kinds"], "back"], f"rows={rows()} shown={shared.get_editor_property('MenuShown')!r}")
        yield from shot("unreal-menu-conversation")
        clear_bridge()
        yield from press("Three")
        joke = sent("shared\tcv\tp-near\tjoke")
        reasons = list(shared.get_editor_property("MenuReasons"))
        check("conversation_sent", len(joke) == 1 and reasons[0] == MENU["reasons"]["pending"], f"sent={joke} reasons={reasons}")

        # 3. the room's receipt, then the other's line to us
        lines = lambda: list(shared.get_editor_property("ChatLines"))  # noqa: E731
        shared.call_method("ReadRoomEvent", (["5", "cv", "self", "p-near", "self:1", "joke", "20000", ""],))
        check("own_line_in_chat", lines()[-1] == "Anonym: " + C["lines"]["joke"] and not shared.get_editor_property("ConvPending"),
              f"last={lines()[-1]!r}")
        shared.call_method("ReadRoomEvent", (["6", "cv", "p-near", "self", "p-near:1", "flirt", "20000", ""],))
        near_look = look_of(avatars["p-near"])
        mouth = 0.0
        end = clock() + 0.6
        while clock() < end:
            mouth = max(mouth, float(near_look.get_editor_property("MouthValue")))
            yield
        check("their_line_talks", lines()[-1] == "Avatarprov: " + C["lines"]["flirt"] and mouth > 0.05,
              f"last={lines()[-1]!r} mouth={mouth:.2f}")
        yield from press("BackSpace")
        check("reply_offered", rows() == ["greet", "conversation", "reply", "back"], f"rows={rows()}")
        yield from seconds(C["every"])  # CONVERSATION.everyMs after our last line
        clear_bridge()
        yield from press("Three")
        reply = sent("shared\tcv\tp-near\treply\tp-near:1")
        check("reply_sent", len(reply) == 1, f"sent={reply} files={[f.name for f in BRIDGE.glob('game-*.csv')]}")

        # 3b. #3472: with a child's figure there is no flirting: not offered, not sent, not heard (HeightScale below childScale)
        near = avatars["p-near"]
        tall = near.get_editor_property("HeightScale")
        no_flirt = lambda kind: shared.call_method("NoFlirt", (kind, "self", "p-near"))  # noqa: E731
        check("adults_may_flirt", tall > C["childScale"] and not no_flirt("flirt"), f"tall={tall}")
        near.set_editor_property("HeightScale", 0.7)
        yield from press("Two")
        check("child_no_flirt", rows() == [k for k in C["kinds"] if k not in C["adultOnly"]] + ["back"]
              and all(no_flirt(k) for k in C["adultOnly"]) and not no_flirt("joke"), f"rows={rows()}")
        before = len(lines())
        shared.call_method("ReadRoomEvent", (["7", "cv", "p-near", "self", "p-near:2", "flirt", "20000", ""],))
        check("child_flirt_not_heard", len(lines()) == before, f"last={lines()[-1]!r}")
        # #3489: a grown-up chosen as Vuxen may be short (the look code's s8), but never as short as a small child
        near_code = look_of(near).get_editor_property("LookCode")
        look_of(near).call_method("ParseLook", ("012340100150s8",))
        near.set_editor_property("HeightScale", (C["childScale"] + C["grownScale"]) / 2)
        check("short_grown_up_may_flirt", not no_flirt("flirt"))
        near.set_editor_property("HeightScale", 0.7)
        check("mark_needs_the_height", no_flirt("flirt"))
        look_of(near).call_method("ParseLook", (near_code,))
        near.set_editor_property("HeightScale", tall)
        yield from press("BackSpace")

        # 4. back to the main page, krama
        yield from press("BackSpace")
        check("back_to_main", rows() == ["talk", "hug"], f"rows={rows()}")
        clear_bridge()
        yield from press("Two")
        asked = sent("shared\tg\tp-near\t14")
        check("hug_sent", len(asked) == 1, f"sent={asked}")
        before = avatars["p-near"].get_actor_location()
        shared.call_method("ReadRoomEvent", (["8", "hug", "self", "p-near", "self:4242"],))
        shared.call_method("ReadRoomEvent", (["9", "hug", "self", "p-near", "self:4242"],))  # (a duplicate receipt: once)
        check("hug_line", lines()[-1] == "Anonym: " + H["line"].replace("{n}", "Avatarprov")
              and sum(1 for line in lines() if H["line"].replace("{n}", "Avatarprov") in line) == 1, f"last={lines()[-1]!r}")
        yield from seconds(1.2)
        fig = near_look.get_editor_property("Figure")
        hands = {}
        for key in "RL":
            target = fig.get_world_transform().transform_location(near_look.get_editor_property(f"Hand{key}Target"))
            hands[key] = round((fig.get_socket_location("hand" + key) - target).length(), 2)
        # where the hands are in the figure's own frame (cm forward / left / up from its feet) against HUG.hands
        body = avatars["p-near"]
        fwd = body.get_actor_forward_vector()
        right = u.Vector(0, 0, 1).cross(fwd)  # (Unreal's right)
        held = {}
        for key in "RL":
            d = fig.get_socket_location("hand" + key) - body.get_actor_location()
            held[key] = [round(u.Vector.dot(d, fwd), 1), round(-u.Vector.dot(d, right), 1), round(d.z, 1)]
        web = {k: [round(v[2] * 100, 1), round(v[0] * 100, 1), round(v[1] * 100, 1)] for k, v in H["hands"].items()}
        moved = avatars["p-near"].get_actor_location()
        toward = (feet - before)
        toward.z = 0
        step = u.Vector.dot(moved - before, toward.normal())
        want = (toward.length() - H["gap"] * 100.0) / 2.0
        result["hug"] = {"amount": float(near_look.get_editor_property("HugAmount")), "handMissCm": hands,
                         "stepCm": round(step, 2), "wantCm": round(want, 2), "headPitch": float(near_look.get_editor_property("GestureHeadPitch")),
                         "handsBodyCm": held, "webHandsCm": web}
        # the hands in front of the body where the web holds them (within 8 cm: the figures' proportions and the
        # shoulder joint they are placed from)
        placed = all(math.dist(held[k], web[k]) < 8.0 for k in "RL")
        check("hug_pose", result["hug"]["amount"] > 0.99 and max(hands.values()) < 3.0 and abs(step - want) < 3.0 and placed
              and float(near_look.get_editor_property("CueHug")) > 0.99, json.dumps(result["hug"]))
        yield from seconds(H["duration"])
        back = (avatars["p-near"].get_actor_location() - before).length()
        check("hug_lets_go", float(near_look.get_editor_property("HugT")) < 0 and back < 1.0
              and float(near_look.get_editor_property("HandLAlpha")) == 0, f"offset={back:.2f}")

        # 5. two other players hug: both turn to each other and step in
        two_look = look_of(avatars["p-two"])
        a0, b0 = avatars["p-near"].get_actor_location(), avatars["p-two"].get_actor_location()
        # (seen from the side: the player steps back to face the pair's middle)
        middle = (a0 + b0) * 0.5
        pawn.set_actor_location(middle - ahead * 260.0 + u.Vector(0, 0, half + 3), False, True)
        yield
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), middle + u.Vector(0, 0, 95.0)))
        yield from seconds(0.5)
        shared.call_method("ReadRoomEvent", (["10", "hug", "p-near", "p-two", "p-near:77"],))
        yield from seconds(0.3)
        yield from shot("unreal-hug-players")  # (about 1.2 s in: fully embraced, HUG.contact 0.7 to release 1.9)
        a1, b1 = avatars["p-near"].get_actor_location(), avatars["p-two"].get_actor_location()
        gap = (a1 - b1).length()
        facing = [u.Vector.dot(avatars[x].get_actor_forward_vector(), (o - avatars[x].get_actor_location()).normal())
                  for x, o in (("p-near", b1), ("p-two", a1))]
        result["pair"] = {"gapCm": round(gap, 2), "facing": [round(f, 3) for f in facing],
                          "amounts": [float(near_look.get_editor_property("HugAmount")), float(two_look.get_editor_property("HugAmount"))]}
        check("pair_hug", abs(gap - H["gap"] * 100.0) < 3.0 and min(facing) > 0.99, json.dumps(result["pair"]))
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_PLAYER_MENU_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_PLAYER_MENU_OK")
