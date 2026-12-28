"""Discover Kanel in actual D3D12 PIE and reopen Djurbok in a new editor process (#2347; the photo in the album, #2668).

Run in a dedicated Windows project with an empty Saved/SaveGames. Place "discover" in
Saved/Bestiary2347/phase.txt before the first run, then change it to "restart" for a fresh editor.
Copy this test to Content/Python and run Editor.Python.Lunden.test_bestiary using the hidden wrapper.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import uuid

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import viewport_capture

OUT = PROJECT / "Saved/Bestiary2347"
SAVES = PROJECT / "Saved/SaveGames"
WORLD = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
WIDGET = "/Game/Lunden/Bestiary/WBP_LundenBestiary.WBP_LundenBestiary_C"
SAVE = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
VISIBLE = u.SlateVisibility.VISIBLE
COLLAPSED = u.SlateVisibility.COLLAPSED


def wait_for(predicate, seconds, what):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out waiting for {what}")


def frame_stats(ticks):
    """#2972: the frame intervals between successive ticks (ms): count, median and longest."""
    gaps = sorted((b - a) * 1000 for a, b in zip(ticks, ticks[1:]))
    return {"frames": len(gaps), "medianMs": round(gaps[len(gaps) // 2], 1), "maxMs": round(gaps[-1], 1)} if gaps else None


def advance(world, seconds):
    until = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from wait_for(lambda: u.GameplayStatics.get_time_seconds(world) >= until, seconds + 15, "PIE observation ticks")


def settle(world, predicate, seconds):
    """Up to `seconds` of game time until predicate() holds; its last value."""
    until = u.GameplayStatics.get_time_seconds(world) + seconds
    deadline = time.monotonic() + seconds + 15
    while not predicate() and u.GameplayStatics.get_time_seconds(world) < until and time.monotonic() < deadline:
        yield
    return predicate()


def button(widget, key):
    clicked = widget.get_editor_property(key).get_editor_property("on_clicked")
    if not clicked.is_bound():
        raise RuntimeError(f"No native handler on {key}")
    clicked.broadcast()


def capture(world, pc, name):
    path = OUT / (name + ".png")
    path.unlink(missing_ok=True)
    for _ in range(8):
        yield
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{path.as_posix()}" -nosuffix', pc)
    yield from wait_for(lambda: path.is_file() and path.stat().st_size > 32, 12, name)
    return viewport_capture.verify(path, None)


def book_slot(profile):
    return "LundenBestiary-" + uuid.UUID(profile).hex.upper()


def kanel_seen(profile, entry="cat:maine coon:rödrandig:adult"):
    """#2666: the book is a collection; other animals in view may save it before Kanel is seen."""
    stored = u.GameplayStatics.load_game_from_slot(book_slot(profile), 0)
    return bool(stored) and entry in [str(i) for i in stored.get_editor_property("SeenIds")]


def photo_bytes(profile, entry="cat:maine coon:rödrandig:adult"):
    """#2668: Kanel's first album photo, in its own slot listed by the book."""
    stored = u.GameplayStatics.load_game_from_slot(book_slot(profile), 0)
    if not stored:
        return b""
    slots = [s for i, s in zip(stored.get_editor_property("PhotoIds"), stored.get_editor_property("PhotoSlots"))
             if str(i) == entry]
    shot = u.GameplayStatics.load_game_from_slot(str(slots[0]), 0) if slots else None
    return bytes(shot.get_editor_property("PhotoBytes")) if shot else b""


def inspect_photo(data):
    assert data.startswith(b"BM") and len(data) >= 54
    width, signed_height = struct.unpack_from("<ii", data, 18)
    assert signed_height < 0 and len(data) == 54 + width * -signed_height * 4
    colours = len({data[i:i + 3] for i in range(54, len(data), 4 * 13)})
    assert colours > 64, "The camera did not produce visible world detail"
    return {"size": (width, -signed_height), "bytes": len(data), "sampledColours": colours,
            "sha256": hashlib.sha256(data).hexdigest()}


def active_call(name, *args):
    context = EDITOR.get_game_world() or EDITOR.get_editor_world()
    return u.get_default_object(u.load_class(None, SAVE)).call_method(name, (*args, context))


def gameplay():
    LEVELS.editor_request_begin_play()
    world = yield from wait_for(EDITOR.get_game_world, 35, "the composed Lunden game")
    pawn = yield from wait_for(lambda: u.GameplayStatics.get_player_character(world, 0), 15, "the ordinary player")
    pc = pawn.get_controller()
    ui = pc.get_component_by_class(u.load_class(None, MENU))
    menu = yield from wait_for(lambda: ui.get_editor_property("Menu"), 8, "the start menu")
    return world, pawn, pc, menu


def book(world, menu):
    menu.call_method("Open", (False,))
    button(menu, "ExtBestiary")
    cls = u.load_class(None, WIDGET)
    panels = yield from wait_for(
        lambda: [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()], 6, "Djurbok")
    assert len(panels) == 1, len(panels)
    return panels[0]


def kanel_card(panel, entry="cat:maine coon:rödrandig:adult"):
    return [str(i) for i in panel.get_editor_property("CardIds")].index(entry)


def is_seen(panel):
    return panel.get_editor_property(f"CardNameBox{kanel_card(panel)}").get_visibility() == VISIBLE


def has_photo(panel):
    """#2668: Kanel's card page shows its album."""
    button(panel, f"CardButton{kanel_card(panel)}")
    # (an undiscovered card collapses DetailKnown, the album's parent; Thumb0 itself keeps its own visibility)
    shown = all(panel.get_editor_property(name).get_visibility() == VISIBLE for name in ("DetailKnown", "Thumb0"))
    button(panel, "DetailBack")
    return shown


def aim(pawn, pc, cat, away=False):
    feet = cat.get_actor_location() + u.Vector(-30, 190, 0)
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    pawn.set_actor_location(u.Vector(feet.x, feet.y, feet.z + half + 4), False, True)
    pawn.character_movement.stop_movement_immediately()
    if away:
        pc.set_control_rotation(u.Rotator(yaw=90))
    else:
        point = cat.get_actor_location() + u.Vector(0, 0, 25)
        eye = pc.player_camera_manager.get_camera_location()
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, point))


@u.AutomationScheduler.add_latent_command
def run():
    assert "-d3d12" in u.SystemLibrary.get_command_line().lower(), "The real photo needs D3D12"
    mode = (OUT / "phase.txt").read_text(encoding="utf-8").strip()
    assert mode in ("discover", "restart"), mode
    if mode == "discover":
        assert not any(SAVES.glob("Lunden*")), "Use a private stage containing no existing saves"
    receipt = OUT / "discover.json"
    if mode == "restart":
        before = json.loads(receipt.read_text(encoding="utf-8"))
        assert (SAVES / (book_slot(before["profileA"]) + ".sav")).is_file(), "Unexpected test stage"

    authored = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    sky_cls = u.load_class(None, SKY)
    sky, = u.GameplayStatics.get_all_actors_of_class(authored, sky_cls)
    sky.set_editor_properties({"UseClock": False, "Hour": 14.0, "Month": 6, "Day": 15, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    result = {"engine": u.SystemLibrary.get_engine_version(), "phase": mode}
    try:
        world, pawn, pc, menu = yield from gameplay()
        profile = active_call("GetPlayerId")
        save = SAVES / (book_slot(profile) + ".sav")
        panel = yield from book(world, menu)
        if mode == "discover":
            assert not is_seen(panel) and not kanel_seen(profile)
            button(panel, "CloseButton")
            sky, = u.GameplayStatics.get_all_actors_of_class(world, sky_cls)
            cats = yield from wait_for(lambda: u.GameplayStatics.get_all_actors_with_tag(world, "courtyard-cat:Kanel"),
                                       10, "the streamed real Kanel")
            cat, = cats
            # #2344: Kanel is an outdoor cat now. Within its `take` it would become the ordinary cat (which stays out in the
            # rain, as on the web), so hold the visitor layer off: this test is about the book
            day, = u.GameplayStatics.get_all_actors_with_tag(world, "outdoor-cat-day:Kanel")
            day.set_editor_property("React", False)
            aim(pawn, pc, cat, away=True)
            sky.set_editor_property("Rain", 0.8)
            menu.call_method("Close")
            hidden = yield from settle(world, lambda: cat.get_editor_property("hidden"), 3.5)  # (UpdateWeather runs once a second)
            assert hidden, f"Kanel not hidden in rain: sky Rain {sky.get_editor_property('Rain')}, cat {cat.get_name()}"
            aim(pawn, pc, cat)
            # #2972: the frame time with the book watching but no photo, to tell a photo hitch from a slow editor
            ticks, until = [], u.GameplayStatics.get_time_seconds(world) + 1.7
            while u.GameplayStatics.get_time_seconds(world) < until:
                ticks.append(time.monotonic())
                yield
            result["frameMsWithoutPhoto"] = frame_stats(ticks)
            assert not kanel_seen(profile), "Kanel should not be discovered while hidden in rain"

            aim(pawn, pc, cat, away=True)
            sky.set_editor_property("Rain", 0.0)
            shown = yield from settle(world, lambda: not cat.get_editor_property("hidden"), 3.5)
            assert shown, "Kanel did not come out again in dry weather"
            assert not kanel_seen(profile), "Looking away should not discover Kanel"
            aim(pawn, pc, cat)
            yield from advance(world, .1)
            aim(pawn, pc, cat)
            aimed_at = time.monotonic()
            samples = []

            def photo_saved():
                samples.append(time.monotonic())
                aim(pawn, pc, cat)  # (Kanel may walk on its day: keep looking at it, as a player would)
                return kanel_seen(profile) and len(photo_bytes(profile)) >= 54 + 320 * 240 * 4

            try:
                # (the photo is encoded 2048 pixels a frame: 38 frames, which a slow or background editor stretches)
                yield from wait_for(photo_saved, 45, "discovery and real world photo")
            except RuntimeError:
                stored = u.GameplayStatics.load_game_from_slot(book_slot(profile), 0)
                book_state = {k: [str(v) for v in stored.get_editor_property(k)] for k in ("SeenIds", "PhotoIds", "PhotoSlots")} if stored else None
                comps = [c for a in (pawn, pc) for c in a.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenBestiary_C"]
                work = {k: str(comps[0].get_editor_property(k)) for k in ("Profile", "Queue", "NextPhoto", "PhotoPending", "PhotoOffset", "LastIds")} if comps else None
                raise RuntimeError(f"No Kanel discovery and photo within 45 s: component {work}, now {u.GameplayStatics.get_time_seconds(world)}, "
                                   f"active {active_call('GetPlayerId')}, book {book_state}, cat hidden "
                                   f"{cat.get_editor_property('hidden')}, at {cat.get_actor_location()}, eye {pc.player_camera_manager.get_camera_location()}")
            result["lookToSavedPhotoMs"] = (time.monotonic() - aimed_at) * 1000
            photo = photo_bytes(profile)
            (OUT / "profile-a-photo.bmp").write_bytes(photo)  # (#3303: kept also when the photo fails the check below)
            proof = inspect_photo(photo)
            assert proof["size"] == (320, 240) and proof["bytes"] > 1600, proof
            panel = yield from book(world, menu)
            assert is_seen(panel) and has_photo(panel)
            result.update(profileA=profile, profileB=active_call("CreatePlayer", "Djurbok test B"), photo=proof)
            result["maxObservedFrameMs"] = max((b - a) * 1000 for a, b in zip(samples, samples[1:])) if len(samples) > 1 else None
            result["frameMsDuringPhoto"] = frame_stats(samples)
            result["viewport"] = yield from capture(world, pc, "profile-a-discover")
        else:
            assert profile == before["profileA"] and is_seen(panel), "A's discovery did not survive process restart"
            assert has_photo(panel)
            assert inspect_photo(photo_bytes(profile))["sha256"] == before["photo"]["sha256"]
            button(panel, f"CardButton{kanel_card(panel)}")  # (the picture shows Kanel's page with its photo)
            result["viewportA"] = yield from capture(world, pc, "profile-a-reopen")
            button(panel, "DetailBack")
            button(panel, "CloseButton")
            button(menu, "ExtPlayers")
            selector_class = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
            selectors = yield from wait_for(lambda: [w for w in u.ObjectIterator(selector_class)
                                                      if w.get_world() == world and w.is_in_viewport()], 6, "the player selector")
            button(selectors[0], "BtnPick1")
            replaced = yield from wait_for(lambda: EDITOR.get_game_world() if EDITOR.get_game_world() != world else None,
                                           35, "the real profile change")
            new_pc = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(replaced, 0), 15, "player B")
            new_ui = new_pc.get_component_by_class(u.load_class(None, MENU))
            new_menu = yield from wait_for(lambda: new_ui.get_editor_property("Menu"), 8, "B's menu")
            assert active_call("GetPlayerId") == before["profileB"]
            panel = yield from book(replaced, new_menu)
            result["viewportB"] = yield from capture(replaced, new_pc, "profile-b-empty")
            b_state = {"cardSeen": is_seen(panel), "cardPhoto": has_photo(panel), "bookSeen": kanel_seen(before["profileB"]),
                       "bookB": u.GameplayStatics.does_save_game_exist(book_slot(before["profileB"]), 0)}
            result["profileBState"] = b_state
            assert not any((b_state["cardSeen"], b_state["cardPhoto"], b_state["bookSeen"])), f"B's book is not its own: {b_state}"
            assert not active_call("RemovePlayer", before["profileB"])
            assert active_call("RemovePlayer", before["profileA"])
            assert not u.GameplayStatics.does_save_game_exist(book_slot(before["profileA"]), 0)
            assert active_call("GetPlayerId") == before["profileB"]
            result.update(persistedA=True, independentB=True, removedA=True)
        (OUT / (mode + ".json")).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_BESTIARY_TEST_OK " + json.dumps(result))
    finally:
        LEVELS.editor_request_end_play()
        yield from wait_for(lambda: EDITOR.get_game_world() is None, 15, "PIE completion")
