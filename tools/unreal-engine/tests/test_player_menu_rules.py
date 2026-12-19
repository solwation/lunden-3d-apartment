"""#2997: the player menu's last web rules on the ordinary L_Lunden: the weapon rules and the first greeting's count.

The player ("Olof", saved name) stands at the web's start spot and joins a room that speaks conversations (`conv 1`).
Sarah arrives through the production receiver (BPC_LundenNetworkPeers.ApplyPeers) within CONVERSATION.range.
1. The conversation page offers its kinds; while Sarah holds a Nerf blaster (`h` nerf) every kind says "gå närmare utan
   vapen" (src/conversation.js reason: `p.armed`), and nothing more once she puts it away;
2. greeting Sarah writes the packet and counts `greets` once (src/main.js greetPlayer: bump('greets', 1, 'player:Sarah'),
   once per player and session); a second greeting after GHOSTS.greetEvery is sent but not counted again;
3. with a Nerf blaster in our own hand (BPC_LundenHand.Take) the menu's rows do nothing (greetPlayer's weaponKey guard,
   the conversation's `allowed`): no greeting, no page change, SendConversation refuses; "tillbaka" still works.
The touch buttons' short labels (src/main.js shortButtonLabel) are not applicable: the Windows game has no touch buttons.
Run:  copy tools\\unreal-engine\\tests\\test_player_menu_rules.py unreal\\Lunden\\Content\\Python\\   (untracked copy)
      run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_player_menu_rules
Writes Saved/player-menu-rules-2997/result.json (with an RHI the armed menu's picture); logs LUNDEN_MENU_RULES_OK.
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

SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
START = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["start"]
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
PEERS = "/Game/Lunden/Network/BPC_LundenNetworkPeers.BPC_LundenNetworkPeers_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
LOOK = "012340100177"
OUT = PROJECT / "Saved/player-menu-rules-2997"
BRIDGE = OUT / "bridge"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
M = SOCIAL["menu"]
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
STATS = "BPC_LundenStats_C"

u.AutomationScheduler.set_latent_command_timeout(400)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
slab = ACTORS.spawn_actor_from_class(u.StaticMeshActor, u.Vector(START["unreal"][0], START["unreal"][1], START["unreal"][2] - 5.0))
slab.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
slab.set_actor_scale3d(u.Vector(8, 8, 0.1))  # (a checkout without the imported world has no ground here)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "look": LOOK, "checks": {}, "shots": {}}
failures = []
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_MENU_RULES {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def peer_row(frame, pid, name, feet, yaw, pose=0):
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

        def rows():
            return list(shared.get_editor_property("MenuIds"))

        def reasons():
            return [str(r) for r in shared.get_editor_property("MenuReasons")]

        def sent(text):
            found = [f.read_text(encoding="utf-8-sig", errors="replace") for f in BRIDGE.glob("game-*.csv")]
            return [w for w in found if text.replace("\t", "\\t") in w or text in w]

        def clear_bridge():
            for old in BRIDGE.glob("game-*.csv"):
                old.unlink()

        def greets():
            stats = next(c for c in control.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == STATS)
            saved = stats.call_method("LoadStats")
            return int(dict((str(k), int(v)) for k, v in saved.get_editor_property("Counters").items()).get("greets", 0))

        def shot(name):
            if not RHI:
                return
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            yield from seconds(0.3)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = str(path)

        def run_row(row):
            yield from wait_for(lambda: row in rows(), f"no row {row} in {rows()}", 10)
            shared.call_method("RunChoice", (rows().index(row),))
            yield from seconds(0.3)

        store = u.get_default_object(u.load_class(None, SAVE))
        store.call_method("SetLookCode", (LOOK, game))
        store.call_method("SetPlayerName", ("Olof", game))
        sx, sy, sz = START["unreal"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(sx, sy, sz + half + 3), False, True)
        yaw = START["unrealYaw"]
        control.set_control_rotation(u.Rotator(yaw=yaw, pitch=0))
        yield from seconds(1.0)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        frame = network.call_method("LocalFrame").rstrip("\n").split("\n")
        feet = pawn.get_nav_agent_location()
        ahead = u.Rotator(yaw=yaw).get_forward_vector()
        packet = "1\tself\n" + peer_row(frame, "p-sarah", "Sarah", feet + ahead * 110.0, yaw + 180.0)
        receiver.call_method("ApplyPeers", (packet,))
        peer_class = u.load_class(None, PEER)
        figure = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, peer_class)), None), "No player")
        shared.call_method("ReadRoomHeader", (["1", "self", "10", "10", "", ""],))
        shared.call_method("ReadRoomEvent", (["conv", "1"],))
        yield from seconds(0.8)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), figure.get_actor_location() + u.Vector(0, 0, 122.0)))
        yield from wait_for(lambda: shared.get_editor_property("MenuTarget") == "p-sarah", "No menu on Sarah", 10)

        # 1. the conversation's weapon reason
        yield from run_row("talk")
        yield from run_row("conversation")
        kinds = [r for r in rows() if r != "back"]
        calm = reasons()
        receiver.call_method("ReadHeld", (["i", "p-sarah", "nerf"],))
        yield from seconds(0.4)
        armed = reasons()
        yield from shot("unreal-menu-armed-reason")
        receiver.call_method("ReadHeld", (["i", "p-sarah", ""],))
        yield from seconds(0.4)
        again = reasons()
        result["conversation"] = {"rows": rows(), "calm": calm, "armed": armed, "again": again}
        check("peer_armed_reason", kinds and all(r == "" for r in calm) and all(r == M["reasons"]["armed"] for r in armed[:len(kinds)])
              and armed[-1] == "" and all(r == "" for r in again), json.dumps(result["conversation"], ensure_ascii=False))
        yield from run_row("back")  # (back to the talk page)

        # 2. the first greeting's count
        before = greets()
        clear_bridge()
        yield from run_row("greet")
        first = sent("shared\tg\tp-sarah\t")
        after_first = greets()
        yield from seconds(float(SOCIAL["greet"]["every"]) + 0.3)
        clear_bridge()
        yield from run_row("greet")
        second = sent("shared\tg\tp-sarah\t")
        result["greets"] = [before, after_first, greets()]
        check("first_greeting_counts", len(first) == 1 and len(second) == 1 and after_first == before + 1 and greets() == after_first
              and list(shared.get_editor_property("GreetedNames")) == ["Sarah"], f"counts={result['greets']} sent={len(first)},{len(second)}")

        # 3. our own weapon: the rows do nothing
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        yield from wait_for(lambda: hand.get_editor_property("HomeReady"), "the hand's homes", 30)
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        index = tags.index("furn_nerf_blaster_0")
        blaster = u.GameplayStatics.get_all_actors_with_tag(game, "furn_nerf_blaster_0")[0]
        home = blaster.get_actor_transform()
        hand.call_method("Take", (index, blaster, blaster))
        yield from seconds(0.5)
        held = network.call_method("HeldState")
        yield from seconds(float(SOCIAL["greet"]["every"]) + 0.3)
        page = shared.get_editor_property("MenuPage")
        clear_bridge()
        yield from run_row("greet")
        greeted = sent("shared\tg\tp-sarah\t")
        yield from run_row("conversation")
        stayed = shared.get_editor_property("MenuPage")
        refused = shared.call_method("SendConversation", ("p-sarah", "joke", ""))
        yield from run_row("back")
        back = shared.get_editor_property("MenuPage")
        hand.call_method("Release", (home.translation, home.rotation.rotator(), True))
        result["ownArmed"] = {"held": held, "page": page, "greeted": len(greeted), "stayed": stayed, "refused": refused, "back": back}
        check("own_armed_rows", held == "nerf" and page == 1 and not greeted and stayed == 1 and not refused and back == 0,
              json.dumps(result["ownArmed"]))
    except Exception as e:
        failures.append(f"exception: {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_MENU_RULES_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_MENU_RULES_OK")
