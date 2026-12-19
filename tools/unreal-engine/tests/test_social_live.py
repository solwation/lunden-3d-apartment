"""#2998: one of two real game clients that greet, talk and hug through the same local room.

PlayerBridgeTests.TwoGameClientsGreetTalkAndHugThroughTheLocalWorker starts cloudflare/dev.mjs on loopback, opens two
launcher PlayerBridges and two editors (LiveNetworkEditor) that run this script in PIE on L_Lunden, each with its own
-LundenPlayersBridge, -UserDir (so its own save slot) and LUNDEN_SOCIAL_ROLE: "a" (Anna) stands at the web's start spot,
"b" (Bertil) 1.1 m ahead of her (within HUG.range), facing her. Nothing is injected: every figure, line and receipt comes
through the production network component, the launcher and the Worker. The two scripts only pace each other with marker
files (<role>-<step>) in LUNDEN_SOCIAL_LIVE_DIR, where each also writes <role>-result.json and its pictures.
1. both see the other's figure with its name, and the room;
2. Anna presses E on Bertil's figure and "hälsa på": her chat says her greeting; Bertil's game shows Anna's figure
   waving and talking and her greeting to him in the chat;
3. Anna's "konversera" → "skämta": the room's receipt puts her line in both chats and moves her mouth for Bertil; Bertil
   answers with "svara" on his own menu: his reply reaches both chats and moves his mouth for Anna;
4. Anna's "krama": the room's receipt makes the other's figure embrace on both sides (HugAmount 1 at the middle of
   HUG.duration), the line "Anna: Kram på dig, Bertil!" once in both chats, and both stand free after HUG.duration.
Logs LUNDEN_SOCIAL_LIVE_OK (or LUNDEN_SOCIAL_LIVE_FAILED, which fails the automation test).
"""
import json
import math
import os
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

ROLE = os.environ.get("LUNDEN_SOCIAL_ROLE", "")
OTHER = {"a": "b", "b": "a"}.get(ROLE, "")
SHARED_DIR = Path(os.environ.get("LUNDEN_SOCIAL_LIVE_DIR", "."))
NAMES = {"a": "Anna", "b": "Bertil"}
LOOKS = {"a": "012340100177", "b": "120310101175"}
SOCIAL = json.loads((REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8"))
START = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]["start"]
MAP = "/Game/Lunden/Maps/L_Lunden"
PEER = "/Game/Lunden/Network/BP_LundenPeer.BP_LundenPeer_C"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)
H, C, G = SOCIAL["hug"], SOCIAL["conversation"], SOCIAL["greet"]
GAP = 110.0  # cm between the two players: within HUG.range (1.35 m) and CONVERSATION.range

u.AutomationScheduler.set_latent_command_timeout(900)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
slab = ACTORS.spawn_actor_from_class(u.StaticMeshActor, u.Vector(START["unreal"][0], START["unreal"][1], START["unreal"][2] - 5.0))
slab.static_mesh_component.set_static_mesh(u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube"))
slab.set_actor_scale3d(u.Vector(8, 8, 0.1))  # (a checkout without the imported world has no ground here)
result = {"role": ROLE, "map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}, "done": False}
failures = []
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()


def check(name, ok, detail=""):
    result["checks"][name] = {"ok": bool(ok), "detail": detail}
    u.log(f"LUNDEN_SOCIAL_LIVE {ROLE} {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def mark(step):
    (SHARED_DIR / f"{ROLE}-{step}").write_text("1", encoding="utf-8")


def other(step, timeout=120.0):
    yield from wait_for(lambda: (SHARED_DIR / f"{OTHER}-{step}").exists() or (SHARED_DIR / f"{OTHER}-failed").exists(),
                        f"the other client never reached {step}", timeout)
    if (SHARED_DIR / f"{OTHER}-failed").exists():
        raise RuntimeError(f"the other client failed before {step}")


def look_of(avatar):
    return [c for c in avatar.get_components_by_class(u.ActorComponent) if c.get_name() == "Look"][0]


original = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def run():
    me, them = NAMES.get(ROLE), NAMES.get(OTHER)
    try:
        if not me:
            raise RuntimeError("LUNDEN_SOCIAL_ROLE must be a or b")
        store = u.get_default_object(u.load_class(None, SAVE))
        for method, value in (("SetPlayerName", me), ("SetLookCode", LOOKS[ROLE])):
            if not store.call_method(method, (value, world)):
                raise RuntimeError("Could not prepare the test profile: " + method)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 120.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn", 120.0)
        control = pawn.get_controller()
        camera = u.GameplayStatics.get_player_camera_manager(game, 0)
        network, shared = (pawn.get_component_by_class(u.load_class(None, p)) for p in (NETWORK, SHARED))
        clock = lambda: u.GameplayStatics.get_time_seconds(game)  # noqa: E731
        mark("playing")  # (the test starts the second editor now)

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

        def lines():
            return [str(x) for x in shared.get_editor_property("ChatLines")]

        def run_row(row):
            yield from wait_for(lambda: row in rows(), f"no row {row} in {rows()}", 10)
            shared.call_method("RunChoice", (rows().index(row),))
            yield from seconds(0.3)

        def to_page(row):
            """Back to the main page, then down to the page that offers `row`."""
            for _ in range(3):
                if row in rows() or "back" not in rows():
                    break
                yield from run_row("back")
            if row not in rows() and row != "hug":
                yield from run_row("talk")
            if row in C["kinds"] and row not in rows():
                yield from run_row("conversation")

        def shot(name):
            if not RHI:
                return
            path = SHARED_DIR / f"{ROLE}-{name}.png"
            path.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{path.as_posix()}" -nosuffix', control)
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, "no picture " + name)
            result["shots"][name] = path.name

        def mouth_of(look, span=0.8):
            most, end = 0.0, clock() + span
            while clock() < end:
                most = max(most, float(look.get_editor_property("MouthValue")))
                yield
            return most

        # 1. both in the same room: A at START, B GAP ahead of her, facing her
        sx, sy, sz = START["unreal"]
        yaw = START["unrealYaw"]
        ahead = u.Rotator(yaw=yaw).get_forward_vector()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        spot = u.Vector(sx, sy, sz + half + 3) + (ahead * GAP if ROLE == "b" else u.Vector(0, 0, 0))
        pawn.set_actor_location(spot, False, True)
        control.set_control_rotation(u.Rotator(yaw=yaw + (180.0 if ROLE == "b" else 0.0), pitch=0))
        network.call_method("SetPresenceAway", (False,))
        peer_class = u.load_class(None, PEER)

        def the_other():
            found = [a for a in u.GameplayStatics.get_all_actors_of_class(game, peer_class)
                     if str(a.get_editor_property("DisplayName")) == them and a.get_editor_property("PeerId")]
            if len(found) != 1:
                return None
            child = found[0].get_component_by_class(u.ChildActorComponent).get_editor_property("child_actor")
            return (found[0], child) if child else None
        figure, avatar = yield from wait_for(the_other, f"{me} never saw {them}", 480.0)
        their_id = str(figure.get_editor_property("PeerId"))
        yield from wait_for(lambda: shared.get_editor_property("Joined"), "the room never joined", 60.0)
        yield from wait_for(lambda: avatar.get_editor_property("LookCode") == LOOKS[OTHER], "the other's look never arrived", 30.0)
        yield from seconds(1.0)  # (the figure settles at the other's sampled spot)
        distance = (figure.get_actor_location() - pawn.get_nav_agent_location())
        distance.z = 0
        result["seen"] = {"id": their_id, "distanceCm": round(distance.length(), 1)}
        check("sees_the_other", abs(distance.length() - GAP) < 15.0, json.dumps(result["seen"]))
        look = look_of(avatar)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(
            camera.get_camera_location(), figure.get_actor_location() + u.Vector(0, 0, 122.0)))
        yield from wait_for(lambda: shared.get_editor_property("MenuTarget") == their_id, f"no menu on {them}", 15.0)
        mark("seen")
        yield from other("seen", 480.0)
        greeting_to_me = {f"{them}: " + h.replace("{n}", me) for h in G["hello"]}
        greeting_from_me = {f"{me}: " + h.replace("{n}", them) for h in G["hello"]}
        joke = f"Anna: {C['lines']['joke']}"
        reply = f"Bertil: {C['lines']['reply-joke']}"
        hug_line = "Anna: " + H["line"].replace("{n}", "Bertil")
        rest = avatar.get_actor_location()

        if ROLE == "a":
            # 2. E on Bertil, hälsa på
            yield from other("watch-greet")
            yield from press("E")
            check("menu_talk", rows() == ["greet", "conversation", "back"], f"rows={rows()}")
            yield from run_row("greet")
            said = yield from wait_for(lambda: [x for x in lines() if x in greeting_from_me], "our greeting is not in the chat", 10.0)
            check("greeting_said", len(said) == 1, f"lines={lines()}")
            yield from shot("greet")
            mark("greeted")
            yield from other("greet-seen")
            # 3. konversera, skämta: the room's receipt puts the line in the chat
            yield from to_page("joke")
            yield from run_row("joke")
            yield from wait_for(lambda: joke in lines(), "the joke's receipt never came", 15.0)
            check("joke_in_chat", lines().count(joke) == 1, f"lines={lines()[-3:]}")
            mark("joked")
            yield from wait_for(lambda: reply in lines(), "Bertil's reply never came", 60.0)
            mouth = yield from mouth_of(look)
            check("reply_heard", lines().count(reply) == 1 and mouth > 0.05, f"mouth={mouth:.2f} lines={lines()[-3:]}")
            yield from shot("reply")
            mark("heard-reply")
            # 4. krama
            yield from other("watch-hug")
            yield from to_page("hug")
            yield from run_row("hug")
        else:
            # 2. Anna's greeting: her figure waves and talks, her line in our chat
            before = len(lines())
            mark("watch-greet")
            yield from wait_for(lambda: float(look.get_editor_property("WaveT")) > 0, "Anna's figure never waved", 60.0)
            mouth = yield from mouth_of(look, 0.6)
            yield from shot("greeted")
            heard = [x for x in lines()[before:] if x in greeting_to_me]
            check("greeted_wave", len(heard) == 1 and mouth > 0.05, f"mouth={mouth:.2f} lines={lines()[before:]}")
            trace, wall, game0 = [], time.monotonic(), clock()
            end = clock() + float(SOCIAL["wave"]["seconds"]) + 1.0
            while clock() < end and float(look.get_editor_property("WaveT")) > 0:
                trace.append(round(float(look.get_editor_property("WaveT")), 2))
                yield
            result["waveEnd"] = {"waveT": float(look.get_editor_property("WaveT")), "gameS": round(clock() - game0, 2),
                                 "wallS": round(time.monotonic() - wall, 2), "trace": trace[::5]}
            check("wave_ends", float(look.get_editor_property("WaveT")) == 0, json.dumps(result["waveEnd"]))
            mark("greet-seen")
            # 3. Anna's joke, then svara
            yield from wait_for(lambda: joke in lines(), "Anna's joke never came", 60.0)
            mouth = yield from mouth_of(look)
            yield from shot("joke")
            check("joke_heard", lines().count(joke) == 1 and mouth > 0.05, f"mouth={mouth:.2f} lines={lines()[-3:]}")
            yield from to_page("reply")
            check("reply_offered", rows() == ["greet", "conversation", "reply", "back"], f"rows={rows()}")
            yield from run_row("reply")
            yield from wait_for(lambda: reply in lines(), "our reply's receipt never came", 15.0)
            check("reply_in_chat", lines().count(reply) == 1, f"lines={lines()[-3:]}")
            yield from other("heard-reply")
            mark("watch-hug")

        # 4. both: the other's figure embraces us, the line once
        before = rest
        yield from wait_for(lambda: float(look.get_editor_property("HugAmount")) > 0.05, "the hug never started", 30.0)
        yield from seconds(0.9)  # (about 1.1 s in: fully embraced, HUG.contact 0.7 to release 1.9)
        amount = float(look.get_editor_property("HugAmount"))
        moved = (avatar.get_actor_location() - pawn.get_nav_agent_location())
        moved.z = 0
        yield from shot("hug")
        result["hug"] = {"amount": amount, "gapCm": round(moved.length(), 1)}
        check("hug_embrace", amount > 0.99 and lines().count(hug_line) == 1, f"{json.dumps(result['hug'])} lines={lines()[-3:]}")
        yield from seconds(H["duration"])
        back = (avatar.get_actor_location() - before).length()
        check("hug_lets_go", float(look.get_editor_property("HugT")) < 0 and back < 5.0 and lines().count(hug_line) == 1,
              f"offset={back:.1f}")
        mark("done")
        yield from other("done")
        result["done"] = True
    except Exception as e:
        failures.append(f"exception: {e!r}")
        mark("failed")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (SHARED_DIR / f"{ROLE}-result.json").write_text(json.dumps(result, indent=1, default=str, ensure_ascii=False), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_SOCIAL_LIVE_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_SOCIAL_LIVE_OK")
