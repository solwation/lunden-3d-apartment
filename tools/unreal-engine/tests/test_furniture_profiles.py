"""#3416. Editor.Python.Lunden.test_furniture_profiles, -WithRhi (-LundenProfilesBefore for the old build).
Use isolated saves, the real menu and a fixed view of the sofa. No room is joined.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
from png_export import export_png
import save_isolation
import viewport_capture
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "FurnitureProfiles3416"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))


def call(name, *args):
    return LIBRARY.call_method(name, (*args, UWS.get_game_world() or UWS.get_editor_world()))


def settings(save):
    return dict(save.get_editor_property("Settings"))


def preference():
    return tuple(call("GetSetting", "furniture", "default"))


def legacy():
    """Switch immediately after upgrade. The outgoing player is not the first profile."""
    save_isolation.slot_file().write_bytes((TOOLS / "tests/save-v0.sav").read_bytes())
    # No player list yet. A legacy local flag must remain local when the list is created.
    initial = call("LoadSave")
    initial.set_editor_property("Settings", {"furniture": "false", "audio.master": "0.35"})
    assert call("WriteSave", initial)
    first = call("ListPlayers")[2]
    assert preference() == ("false", True) and settings(call("LoadPlayers")) == {"audio.master": "0.35"}
    assert call("ResetHome") and preference() == ("default", False)
    assert settings(call("LoadSave")) == {"audio.master": "0.35"}
    second = call("CreatePlayer", "Spelare B")
    assert call("SelectPlayer", second) and preference() == ("default", False)
    save = call("LoadSave")
    save.set_editor_property("HomeTransforms", {"L_Lunden:o0": u.Transform(location=[320, 1, 2])})
    save.set_editor_property("InventorySlots", {2: "q1"})
    save.set_editor_property("KitchenValues", {"l1007.coffee.Water": .25})
    assert call("WriteSave", save)

    def inject(value):
        registry = call("LoadPlayers")
        registry.set_editor_property("Settings", {"furniture": value, "audio.master": "0.35"})
        assert call("WritePlayers", registry)

    inject("false")
    first_file = save_isolation.slot_file()
    before = first_file.read_bytes()
    assert call("SelectPlayer", first)
    assert preference() == ("default", False)
    assert settings(call("LoadPlayers")) == {"audio.master": "0.35"}
    assert call("GetPlayerName") == "Gammal sparfil" and call("GetLookCode") == "v0-look-2288"
    assert call("SelectPlayer", second)
    assert preference() == ("false", True)
    inject("true")  # leftover registry entry after an interrupted migration
    assert preference() == ("false", True)
    assert call("SetSetting", "furniture", "true")
    assert call("SetLookCode", "test-look")
    assert preference() == ("true", True)
    save = call("LoadSave")
    position = save.get_editor_property("HomeTransforms")["L_Lunden:o0"].translation.x
    item = str(save.get_editor_property("InventorySlots")[2])
    water = save.get_editor_property("KitchenValues")["l1007.coffee.Water"]
    assert (position, item, water) == (320, "q1", .25)
    assert first_file.read_bytes() == before
    assert call("SelectPlayer", first)
    inject("false")
    assert call("ResetHome")
    assert preference() == ("default", False)
    assert call("SelectPlayer", second) and preference() == ("true", True)
    assert tuple(call("GetSetting", "audio.master", "")) == ("0.35", True)
    return {"fixture": "save-v0.sav", "singleKeptLocal": True, "migratedTo": "B", "AUnchanged": True, "retryKeptB": True,
            "B": {"placementX": position, "inventory2": item, "coffee": water}, "resetA": "default", "audio.master": "0.35"}


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 60, "PIE clock stalled")


def photo(world, where, target, name):
    view = one(world, "test:3416-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn], "fov_angle": 60.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(700)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    assert source_world
    hand_cls = u.load_class(None, HAND)
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        u.SystemLibrary.execute_console_command(source_world, "LevelEditor.ToggleImmersive")
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:3416-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    old = "-lundenprofilesbefore" in u.SystemLibrary.get_command_line().lower()
    result = {"engine": u.SystemLibrary.get_engine_version(), "before": old}

    def play(previous=None):
        if previous is None:
            LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 100
        world = yield from until(lambda: UWS.get_game_world() if UWS.get_game_world() != previous else None,
                                 deadline, "No new PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No pawn")
        hand = pawn.get_component_by_class(hand_cls)
        yield from seconds(world, 1)
        pc = pawn.get_controller()
        ui = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        if menu.get_editor_property("IsOpen"):
            menu.call_method("Close")
        yield from until(lambda: menu.get_editor_property("FurnitureReady") and hand.get_editor_property("HomeReady"),
                         deadline, "Furniture or hand not ready")
        assert hand.get_editor_property("HomeProfile") == call("GetPlayerId")
        one(world, "lunden:sky").call_method("UpdateSky")
        yield from seconds(world, .5)
        return world, menu

    def toggle(off, mute=False):
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        if mute:
            menu.get_editor_property("BtnMute").get_editor_property("on_clicked").broadcast()
        menu.get_editor_property("ExtFurniture").get_editor_property("on_clicked").broadcast()
        menu.call_method("Close")
        yield from seconds(world, .45)
        assert menu.get_editor_property("FurnitureOff") == off

    def pick_second():
        menu.call_method("Open", (False,))
        yield
        menu.get_editor_property("ExtPlayers").get_editor_property("on_clicked").broadcast()
        for _ in range(10):
            yield
        cls = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
        widget, = [w for w in u.ObjectIterator(cls) if w.get_world() == world and w.is_in_viewport()]
        if RHI:
            target = OUT / "players.png"
            target.unlink(missing_ok=True)
            u.SystemLibrary.execute_console_command(world, f'shot showui filename="{target.as_posix()}" -nosuffix')
            yield from until(target.exists, time.monotonic() + 30, "No player window screenshot")
            result["window"] = viewport_capture.verify(target, None)
        widget.call_method("Pick", (1,))

    def stop():
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 40, "PIE did not exit")

    def check(label, name, key, audio, picture=True):
        sofa = one(world, "furn_sofa_l0_x410_z1126")
        row = result[label] = {"player": call("GetPlayerName"), "off": menu.get_editor_property("FurnitureOff"),
                               "sofaHidden": sofa.get_editor_property("hidden"),
                               "sofaCollision": sofa.get_actor_enable_collision(),
                               "personal": settings(call("LoadSave")).get("furniture"),
                               "shared": settings(call("LoadPlayers")).get("furniture"),
                               "audio.muted": call("GetSetting", "audio.muted", "")[0],
                               "audio.master": call("GetSetting", "audio.master", "")[0]}
        u.log("LUNDEN_PROFILES " + label + " " + json.dumps(row))
        assert row["player"] == name and row["audio.master"] == audio
        assert row["audio.muted"] == ("true" if label in ("a-off", "b-on") else "false")
        assert row["sofaHidden"] == row["off"] == (key == "false")
        assert row["sofaCollision"] != row["off"]
        assert row["personal"] == (None if old else key)
        assert row["shared"] == (key if old else None)
        assert preference() == (key or "default", key is not None)
        if picture and RHI:
            photo(world, u.Vector(410, 850, 162), u.Vector(410, 1130, 65), label)

    try:
        assert "-lundenplayersbridge=" not in u.SystemLibrary.get_command_line().lower()
        if not old:
            result["legacy"] = legacy()
            isolation.restore()
            isolation = save_isolation.isolate()
        a, b = "Spelare A", "Spelare B"
        assert call("SetPlayerName", a) and call("SetSetting", "audio.master", "0.35")
        first = call("GetPlayerId")
        world, menu = yield from play()
        yield from toggle(True, mute=True)
        check("a-off", a, "false", "0.35")
        yield from stop()
        first_bytes = save_isolation.slot_file().read_bytes()
        second = call("CreatePlayer", b)
        assert call("SelectPlayer", second)
        world, menu = yield from play()
        check("b-on", b, "false" if old else None, "0.35")
        if not old:
            yield from toggle(True)
        yield from toggle(False, mute=True)
        assert call("SetSetting", "audio.master", "0.65")
        check("b-saved", b, "true", "0.65", False)
        yield from stop()
        assert save_isolation.slot_file().read_bytes() == first_bytes
        second_file = save_isolation.slot_file("LundenSave-" + second)
        # Give B a distinct position so a late EndPlay save from A cannot pass unnoticed.
        saved = call("LoadSave")
        saved.set_editor_property("PlaceMap", "L_Lunden")
        saved.set_editor_property("PlaceLocation", u.Vector(410, 850, 100))
        assert call("WriteSave", saved)
        second_bytes = second_file.read_bytes()
        assert call("SelectPlayer", first)
        world, menu = yield from play()
        check("a-return", a, "true" if old else "false", "0.65")
        if not old:
            menu.get_editor_property("FurnitureHub").call_method("AcceptEdit", ("unlocked",))
            yield from seconds(world, .7)
            check("a-edit", a, "true", "0.65")
            yield from stop()
            assert call("SetSetting", "furniture", "false") and call("ResetHome")
            world, menu = yield from play()
            check("a-reset", a, None, "0.65")
        assert second_file.read_bytes() == second_bytes
        result["inactiveFilesUnchanged"] = True
        yield from toggle(True)
        yield from pick_second()
        world, menu = yield from play(world)
        check("b-picked", b, "false" if old else "true", "0.65", False)
        loc = u.GameplayStatics.get_player_character(world, 0).get_actor_location()
        result["pickedXY"] = [round(loc.x, 1), round(loc.y, 1)]
        if not old:
            assert abs(loc.x - 410) < 1 and abs(loc.y - 850) < 1, result["pickedXY"]
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_PROFILES_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
