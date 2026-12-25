"""#2348: the "Skriver…" bubble over our own mirror image while we type in the chat (src/ghosts.js mirrorTyping, #743;
python/mirror_typing.py), on the ordinary L_Lunden (-WithRhi).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_mirror_typing.

1. In front of the hall mirror, the chat closed: BP_LundenMirror's bubble exists, seen only by scene captures, on the mirror
   figure's root at GHOSTS.tagY + (tall - 1) x 1.8 m, hidden.
2. A key in the open chat (the room taken as joined, its mounted WBP_LundenSharedChat opened and its draft changed):
   IsTyping, and the bubble shows.
3. No key for 4.5 s: it goes, the chat still open; a new key brings it back; the chat closed (CloseChat): it goes.
4. Another look's height: the anchor follows tall.
Pictures under Saved/MirrorTyping2348. Logs LUNDEN_MIRROR_TYPING_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MAP = "/Game/Lunden/Maps/L_Lunden"
MIRROR = "/Game/Lunden/Avatar/Looks/BP_LundenMirror.BP_LundenMirror_C"
SHARED = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C"
CHAT = "/Game/Lunden/Network/Shared/WBP_LundenSharedChat.WBP_LundenSharedChat_C"
HALL = json.loads((REPO / "tools/unreal-engine/avatar-looks.json").read_text(encoding="utf-8"))["mirror"]
SPEC = json.loads((REPO / "tools/unreal-engine/mirror-typing/mirror-typing.json").read_text(encoding="utf-8"))
LOOK = "012340100177"
OUT = PROJECT / "Saved/MirrorTyping2348"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)

u.AutomationScheduler.set_latent_command_timeout(600)
result = {"map": MAP, "engine": u.SystemLibrary.get_engine_version(), "checks": {}, "shots": {}}
failures = []


def check(name, ok, **detail):
    result["checks"][name] = {"ok": bool(ok), **detail}
    u.log(f"LUNDEN_MIRROR_TYPING {name}: {'ok' if ok else 'FAILED'} {detail}")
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


def hit_of(response):
    if isinstance(response, tuple):
        response = response[-1] if response[0] else None
    data = response.to_tuple() if response else None
    return data if data and data[0] else None


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    editor_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_with_tag(editor_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 13.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    original = save_isolation.isolate()
    try:
        OUT.mkdir(parents=True, exist_ok=True)
        LEVELS.editor_request_begin_play()
        game = yield from wait_for(EDITOR.get_game_world, "No PIE world", 60.0)
        pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(game, 0), "No production pawn")
        pc = pawn.get_controller()
        mirror = yield from wait_for(lambda: next(iter(u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, MIRROR))), None),
                                     "The hall mirror did not stream", 120)
        half = pawn.capsule_component.get_scaled_capsule_half_height()

        def now():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = now() + seconds
            while now() < end:
                yield

        def ground(where, top=150):
            data = hit_of(u.SystemLibrary.line_trace_single(game, where + u.Vector(0, 0, top), where - u.Vector(0, 0, 400),
                                                            u.TraceTypeQuery.ECC_VISIBILITY, True, [pawn], u.DrawDebugTrace.NONE, True))
            return data[5] if data else where

        view = u.Vector(*HALL["view"]["unreal"])
        feet = ground(u.Vector(view.x, view.y, 100))
        pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.5)
        glass = u.Vector(*HALL["centre"])

        def face_mirror():
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(),
                                                                        glass + u.Vector(0, 0, 25)))

        face_mirror()
        own = yield from wait_for(lambda: mirror.get_editor_property("Avatar"), "No mirror figure")
        look = own.get_editor_property("Look")
        look.call_method("ApplyLook", (LOOK,))
        look.set_editor_property("IdleAfter", 1000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        yield from frames(1.0)
        bubble = yield from wait_for(lambda: mirror.get_editor_property("TypingBubble"), "No typing bubble")

        def anchor_cm():
            return (SPEC["y"] + (own.get_editor_property("HeightScale") - 1) * SPEC["tallLift"]) * 100

        def state():
            rel = bubble.get_editor_property("relative_location")
            return {"shown": bool(mirror.get_editor_property("TypingShown")), "visible": bool(bubble.is_visible()),
                    "captureOnly": bool(bubble.get_editor_property("visible_in_scene_capture_only")),
                    "parent": bubble.get_attach_parent().get_owner().get_name() if bubble.get_attach_parent() else None,
                    "z": round(rel.z, 1), "want": round(anchor_cm(), 1), "tall": round(own.get_editor_property("HeightScale"), 3)}

        def shot(name):
            u.GameplayStatics.set_global_time_dilation(game, 0.001)
            face_mirror()
            path = OUT / (name + ".png")
            path.unlink(missing_ok=True)
            requested = viewport_capture.request(game, path, pc, (1280, 720))
            yield from wait_for(lambda: path.is_file() and path.stat().st_size > 24, name, 20)
            result["shots"][name] = viewport_capture.verify(path, requested)
            u.GameplayStatics.set_global_time_dilation(game, 1.0)

        # 1. the chat closed
        s = state()
        check("closed_chat_no_bubble", not s["shown"] and not s["visible"] and s["captureOnly"] and s["parent"] == own.get_name()
              and abs(s["z"] - s["want"]) < 0.5, **s)
        yield from shot("unreal-mirror-not-typing")

        # 2. a key in the open chat: the room's own chat widget (MountChat mounts it on a timer). Offline PIE has no room and
        # RefreshShared leaves it every 0.2 s, so the test reads a room header, as the server's packet would, every frame
        # (test_help.py), and holds game time nearly still while it looks (the room's timers wait; the mirror ticks).
        room = pawn.get_component_by_class(u.load_class(None, SHARED))
        check("the_player_has_the_shared_room", room is not None)
        widget = yield from wait_for(lambda: room.get_editor_property("ChatWidget"), "No chat widget mounted", 10)

        def join():
            room.call_method("ReadRoomHeader", (["1", "typing2348", "3", "", "", ""],))

        def ticks(n):
            for _ in range(n):
                join()
                yield

        def key(text):
            join()
            if not widget.get_editor_property("Editing"):
                widget.call_method("OpenChat")
            draft = widget.get_editor_property("Draft")
            draft.set_text(text)  # (OnTextChanged -> DraftChanged, as a key does)
            if not widget.get_editor_property("IsTyping"):
                result["keyByCall"] = result.get("keyByCall", 0) + 1
                widget.call_method("DraftChanged")

        u.GameplayStatics.set_global_time_dilation(game, 0.001)
        key("Hej")
        yield from ticks(4)
        s = state()
        check("a_key_in_the_open_chat_shows_the_bubble", bool(widget.get_editor_property("Editing")) and bool(widget.get_editor_property("IsTyping"))
              and s["shown"] and s["visible"] and s["captureOnly"], keyByCall=result.get("keyByCall", 0), **s)
        yield from shot("unreal-mirror-typing")

        # 3. no key for CHAT.typingMs (4.5 s): gone, the chat still open; a new key: back; closed: gone
        u.GameplayStatics.set_global_time_dilation(game, 1.0)
        key("Hej!")
        t0, k0 = u.GameplayStatics.get_real_time_seconds(game), widget.get_editor_property("LastKey")
        n = 0  # (game frames: -FixedFps runs slower than the wall clock here)
        while u.GameplayStatics.get_real_time_seconds(game) - widget.get_editor_property("LastKey") < 5.0:
            join()
            n += 1
            yield
        result["deadline"] = {"frames": n, "real0": t0, "real1": u.GameplayStatics.get_real_time_seconds(game), "lastKey0": k0,
                              "lastKey1": widget.get_editor_property("LastKey"), "game": now()}
        u.log(f"LUNDEN_MIRROR_TYPING deadline {result['deadline']}")
        s = state()
        # (the mirror's own deadline, as src/chat.js ghosts.mirrorTyping; the widget's flag is its UpdateChat timer's)
        check("no_key_for_a_while_hides_it", not s["shown"] and not s["visible"], editing=bool(widget.get_editor_property("Editing")),
              widgetTyping=bool(widget.get_editor_property("IsTyping")), **s)
        u.GameplayStatics.set_global_time_dilation(game, 0.001)
        key("Hej då")
        yield from ticks(4)
        again = state()
        widget.call_method("CloseChat")
        yield from ticks(4)
        s = state()
        check("a_new_key_shows_it_and_closing_hides_it", again["visible"] and not widget.get_editor_property("IsTyping")
              and not s["shown"] and not s["visible"], again=again, **s)
        u.GameplayStatics.set_global_time_dilation(game, 1.0)

        # 4. a taller look: the anchor follows the figure's height
        before = state()
        look.call_method("ApplyLook", ("012340100195",))
        yield from frames(.5)
        after = state()
        check("the_anchor_follows_the_height", abs(after["z"] - after["want"]) < 0.5, before=before, after=after)
        look.call_method("ApplyLook", (LOOK,))
    except Exception as e:
        failures.append(f"raised {e!r}")
        raise
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, EDITOR)
        (OUT / "result.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        if failures:
            u.log_error("LUNDEN_MIRROR_TYPING_FAILED: " + "; ".join(failures))
        else:
            u.log("LUNDEN_MIRROR_TYPING_OK")
