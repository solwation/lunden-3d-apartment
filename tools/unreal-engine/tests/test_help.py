"""#2716: the web's introduction and control help in the Windows game, on the ordinary L_Lunden (-WithRhi).

Against tools/unreal-engine/help-contract.json (the web's start / pause texts and highlights, its #instructions rows and the
Windows rows adapted from them):
1. A new profile: the start menu (BPC_LundenUI's OpenStart, which the packaged game calls at BeginPlay; automation keeps
   the start menu away, so the test calls it) shows the Kontroller page on top: every row of the contract in order, the
   list scrolls with Page Down. Tillbaka: the intro (kicker, title, description, highlights as the web's start screen).
   Spela gives the game back: unpaused, no cursor, W walks.
2. The same profile again: OpenStart shows the intro, not Kontroller; Kontroller is one press away and Esc returns.
   The pause menu (Esc while playing) has the web's pause texts and Kontroller too; Fortsätt gives control back.
3. Every keyboard and mouse row is played in the game: W A S D walk, the look action turns the view (the mouse's mapping is
   read from IMC_LundenPlayer), Shift runs, Ctrl crouches, Space jumps, E and the left button use (BPC_LundenHand's use
   count), Q toggles measuring, K the map, Enter opens the chat (in the shared room), Esc the pause menu. The hand's rows (E with something in
   the hand, R, F1-F4/F6) and the pad's rows are played by test_place, test_inventory, test_gamepad and test_gamepad_play,
   the jetpack's (Mellanslag, A) by test_jetpack.
Writes Saved/Help2716/result.json and pictures; logs LUNDEN_HELP_OK.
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

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Help2716"
HELP = json.loads((REPO / "tools/unreal-engine/help-contract.json").read_text(encoding="utf-8"))
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
IA_MENU = "/Game/Lunden/UI/Input/IA_LundenMenu.IA_LundenMenu"
IMC_PLAYER = "/Game/Lunden/Player/Input/IMC_LundenPlayer.IMC_LundenPlayer"
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


def cap(words):
    return words[0].upper() + words[1:]


@u.AutomationScheduler.add_latent_command
def run():
    assert "-nullrhi" not in u.SystemLibrary.get_command_line().lower(), "Run with -WithRhi"
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "keys": {}}
    state = {}
    deadline = time.monotonic() + 560
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    original = save_isolation.isolate()

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("Help test timed out")
        yield

    def frames(n):
        for _ in range(n):
            yield from wait()

    def seconds(duration):
        end = u.GameplayStatics.get_time_seconds(state["game"]) + duration
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        u.log(f"LUNDEN_HELP_CHECK {label}: {bool(ok)} {json.dumps(details, ensure_ascii=False, default=str)[:600]}")
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def component(actor, name):
        return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)

    def menu():
        return state["ui"].get_editor_property("Menu")

    def text(box):
        return str(menu().get_editor_property(box).get_content().get_text())

    def menu_state():
        m = menu()
        return {"open": m.get_editor_property("IsOpen"), "page": m.get_editor_property("Pages").get_active_widget_index(),
                "paused": u.GameplayStatics.is_game_paused(state["game"]), "cursor": state["pc"].get_editor_property("show_mouse_cursor"),
                "kicker": text("Kicker"), "title": text("Title"), "desc": text("Desc")}

    def click(name):
        menu().get_editor_property(name).get_editor_property("on_clicked").broadcast()

    def picture(name):
        for _ in range(20):
            yield from wait()
        shots = PROJECT / "Saved/Screenshots/WindowsEditor"
        before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
        u.SystemLibrary.execute_console_command(state["game"], "shot showui")
        for _ in range(60):
            yield from wait()
        new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
        if new:
            (OUT / (name + ".png")).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

    def rows_in(widget):
        found = []
        children = widget.get_all_children() if hasattr(widget, "get_all_children") else (
            [widget.get_content()] if hasattr(widget, "get_content") and widget.get_content() else [])
        for child in children:
            if isinstance(child, u.HorizontalBox):
                found.append(child)
            else:
                found.extend(rows_in(child))
        return found

    def shown_rows():
        page = menu().get_editor_property("Pages").get_active_widget()
        return [[" ".join(words_in(r.get_child_at(0))), str(r.get_child_at(1).get_text())] for r in rows_in(page)]

    def words_in(widget):  # (#3122: each key is a sign of its own)
        if isinstance(widget, u.TextBlock):
            return [str(widget.get_text())]
        inner = widget.get_all_children() if hasattr(widget, "get_all_children") else [widget.get_content()]
        return [w for child in inner for w in words_in(child)]

    def key(name, down):
        u.SystemLibrary.execute_console_command(state["game"], f"Input.+key {name} 1" if down else f"Input.-key {name}", state["pc"])

    def tap(name):  # one frame: the console's Input.+key reports "just pressed" on every frame it is held (test_use_once)
        key(name, True)
        yield from frames(1)
        key(name, False)
        yield from frames(3)

    def hold(name, duration):
        key(name, True)
        try:
            yield from seconds(duration)
        finally:
            key(name, False)

    def play():
        LEVELS.editor_request_begin_play()
        while True:
            game = WORLDS.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            pc = pawn.get_controller() if pawn else None
            ui = pc.get_component_by_class(u.load_class(None, UI)) if pc else None
            if ui and ui.get_editor_property("Menu") and ui.get_editor_property("Hud"):
                break
            yield from wait()
        state.update(game=game, pawn=pawn, pc=pc, ui=ui)
        sky = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        if sky:
            sky[0].set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 13.0, "Rain": 0.0, "Snow": 0.0})
            sky[0].call_method("UpdateSky")
        yield from seconds(1.0)

    expected = [[r["keys"], cap(r["action"])] for r in HELP["rows"]]
    intro, pause = HELP["intro"]["start"], HELP["intro"]["pause"]
    try:
        yield from play()
        # 1. a new profile: Kontroller on top of the start menu
        menu().call_method("OpenStart")
        yield from frames(3)
        s = menu_state()
        check("a new profile: the start menu opens with Kontroller", s["open"] and s["paused"] and s["cursor"] and s["page"] == 3, state=s)
        rows = shown_rows()
        result["rows"] = rows
        check("the controls are the contract's Windows rows, in order", rows == expected, shown=rows)
        page_texts = [text("ControlsTitle"), text("ControlsIntro")]
        check("its title and intro", page_texts == [HELP["page"]["title"], HELP["page"]["intro"]], texts=page_texts)
        yield from picture("unreal-help-new-profile")
        scroll = menu().get_editor_property("ControlsScrollHolder").get_content()
        before = scroll.get_scroll_offset()
        menu().call_method("ScrollControls", (240.0,))
        yield from frames(3)
        after = scroll.get_scroll_offset()
        check("the list scrolls (Page Down)", after > before, before=before, after=after)
        yield from picture("unreal-help-new-profile-scrolled")
        click("BtnControlsBack")
        yield from frames(3)
        s = menu_state()
        highlights = [text(f"Highlight{i}") for i in range(len(HELP["intro"]["highlights"]))]
        check("Tillbaka: the web's introduction", s["page"] == 0 and s["kicker"] == intro["kicker"] and s["title"] == intro["title"]
              and s["desc"] == intro["desc"] and highlights == HELP["intro"]["highlights"], state=s, highlights=highlights)
        yield from picture("unreal-intro-start")
        click("BtnPlay")
        yield from frames(3)
        s = menu_state()
        start = state["pawn"].get_actor_location()
        yield from hold("W", .6)
        moved = (state["pawn"].get_actor_location() - start).length()
        check("Spela gives the game back: unpaused, no cursor, W walks", not s["open"] and not s["paused"] and not s["cursor"] and moved > 30,
              state=s, moved=moved)
        # 2. the same profile again: the intro, Kontroller one press away
        menu().call_method("OpenStart")
        yield from frames(3)
        s = menu_state()
        check("the same profile again: the intro, not Kontroller", s["open"] and s["page"] == 0 and s["title"] == intro["title"], state=s)
        click("BtnControls")
        yield from frames(3)
        check("Kontroller reached again from the start menu", menu_state()["page"] == 3 and shown_rows() == expected)
        state["ui"].get_editor_property("InputSubsystem").inject_input_vector_for_action(u.load_object(None, IA_MENU), u.Vector(1, 0, 0), [], [])
        yield from frames(4)
        check("Esc returns to the intro", menu_state()["page"] == 0 and menu_state()["open"])
        click("BtnPlay")
        yield from frames(3)
        # the pause menu: Esc while playing
        yield from tap("Escape")
        yield from frames(3)
        s = menu_state()
        result["keys"]["Esc"] = s
        check("Esc while playing: the pause menu with the web's pause texts", s["open"] and s["paused"] and s["kicker"] == pause["kicker"]
              and s["title"] == pause["title"] and s["desc"] == pause["desc"], state=s)
        yield from picture("unreal-pause-menu")
        click("BtnControls")
        yield from frames(3)
        check("Kontroller from the pause menu", menu_state()["page"] == 3 and shown_rows() == expected)
        yield from picture("unreal-help-from-pause")
        click("BtnControlsBack")
        yield from frames(2)
        click("BtnPlay")
        yield from frames(3)
        s = menu_state()
        check("Fortsätt gives control back", not s["open"] and not s["paused"] and not s["cursor"], state=s)
        # 3. the keyboard and mouse rows, played
        pawn, pc = state["pawn"], state["pc"]
        moves = pawn.character_movement
        for name, sign in (("W", 1), ("S", -1), ("D", 1), ("A", -1)):
            start = pawn.get_actor_location()
            ahead = pawn.get_actor_forward_vector() if name in "WS" else pawn.get_actor_right_vector()
            yield from hold(name, .5)
            yield from seconds(.3)
            along = (pawn.get_actor_location() - start).dot(ahead) * sign
            result["keys"][name] = along
            check(f"{name} walks", along > 20, along=along)
        mapping = u.load_object(None, IMC_PLAYER)
        bound = {(str(m.get_editor_property("action").get_name()), m.get_editor_property("key").export_text())
                 for m in mapping.get_editor_property("default_key_mappings").get_editor_property("mappings")}
        check("the mouse looks: MouseX / MouseY are IA_LundenLookX / LookY", ("IA_LundenLookX", "MouseX") in bound and ("IA_LundenLookY", "MouseY") in bound,
              bound=sorted(bound))
        yaw = pc.get_control_rotation().yaw
        look = u.load_object(None, "/Game/Lunden/Player/Input/IA_LundenLookX.IA_LundenLookX")
        for _ in range(10):
            state["ui"].get_editor_property("InputSubsystem").inject_input_vector_for_action(look, u.Vector(5, 0, 0), [], [])
            yield from frames(1)
        turned = abs((pc.get_control_rotation().yaw - yaw + 180) % 360 - 180)
        result["keys"]["Mus"] = turned
        check("the look action turns the view", turned > 1, turned=turned)
        walk = moves.get_editor_property("max_walk_speed")
        key("LeftShift", True)
        key("W", True)
        run = walk  # (the fastest walk speed seen while both are held: a loaded editor runs few, long frames)
        end = u.GameplayStatics.get_time_seconds(state["game"]) + .8
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            run = max(run, moves.get_editor_property("max_walk_speed"))
            yield from wait()
        key("W", False)
        key("LeftShift", False)
        yield from seconds(.3)
        result["keys"]["Vänster Shift"] = [walk, run]
        check("Vänster Shift runs", run > walk * 1.2, walk=walk, run=run)
        key("LeftControl", True)
        yield from seconds(.5)
        crouched = moves.is_crouching()
        key("LeftControl", False)
        yield from seconds(.5)
        check("Vänster Ctrl (held) crouches, let go stands", crouched and not moves.is_crouching())
        z = pawn.get_actor_location().z
        key("SpaceBar", True)  # (held like test_player: a two-frame tap in a busy frame can fall between input ticks)
        top = z
        end = u.GameplayStatics.get_time_seconds(state["game"]) + 1.0
        while u.GameplayStatics.get_time_seconds(state["game"]) < end:
            top = max(top, pawn.get_actor_location().z)
            yield from wait()
        key("SpaceBar", False)
        yield from seconds(.3)
        check("Mellanslag jumps", top > z + 10, rise=top - z)
        uses = pc.get_editor_property("HandUses")
        yield from tap("E")
        yield from seconds(.3)
        after_e = pc.get_editor_property("HandUses")
        yield from tap("LeftMouseButton")
        yield from seconds(.3)
        after_click = pc.get_editor_property("HandUses")
        result["keys"]["E eller vänsterklick"] = [uses, after_e, after_click]
        check("E and the left button use (one use each)", after_e == uses + 1 and after_click == after_e + 1, uses=[uses, after_e, after_click])
        hud = state["ui"].get_editor_property("Hud")
        yield from tap("Q")
        on = hud.get_editor_property("MeasureActive")
        yield from tap("Q")
        check("Q toggles measuring", on and not hud.get_editor_property("MeasureActive"))
        shown = hud.get_editor_property("ShowMap")
        yield from tap("K")
        toggled = hud.get_editor_property("ShowMap")
        yield from tap("K")
        check("K toggles the map", toggled != shown and hud.get_editor_property("ShowMap") == shown)
        shared = [c for c in pawn.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenSharedRoom_C"]
        chat = shared[0].get_editor_property("ChatWidget") if shared else None
        check("the chat panel is there", chat is not None)
        # (the chat opens only in the shared room, BPC_LundenSharedRoom.Joined; offline PIE has no room and RefreshShared
        # leaves it every 0.2 s, so the test reads a room header, as the server's packet would, on each frame of the press)
        room = shared[0]

        def join():
            room.call_method("ReadRoomHeader", (["1", "help2716", "3", "", "", ""],))
        join()
        check("joined the shared room for the press", room.get_editor_property("Joined"))
        # (in a slow PIE frame the 0.2 s timer leaves the room again before the widget's Tick reads the key; the console's
        # held key counts as just pressed on every frame, so it stays down until the chat opens, at most 30 frames)
        key("Enter", True)
        for _ in range(30):
            join()
            yield from frames(1)
            if chat.get_editor_property("Editing"):
                break
        key("Enter", False)
        editing = chat.get_editor_property("Editing")
        if not editing:  # (diagnosis: is it the key or the opening?)
            join()
            chat.call_method("OpenChat")
            result["chatDirect"] = {"editing": chat.get_editor_property("Editing"), "joined": room.get_editor_property("Joined"),
                                    "visible": str(chat.get_visibility()), "paused": u.GameplayStatics.is_game_paused(state["game"])}
        chat.call_method("CloseChat")
        yield from seconds(.5)
        check("Enter opens the chat (in the shared room)", editing, direct=result.get("chatDirect"))
        s = menu_state()
        check("the chat gives control back: no menu, no cursor", not s["open"] and not s["cursor"], state=s)
        u.SystemLibrary.execute_console_command(state["game"], "Input.-key Escape", pc)
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        u.log("LUNDEN_HELP_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(original, WORLDS)
