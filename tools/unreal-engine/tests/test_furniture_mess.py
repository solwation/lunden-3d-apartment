"""#3414. Editor.Python.Lunden.test_furniture_mess, -WithRhi (-LundenMessBefore for the old build).
Use isolated saves, the real menu and the same scene camera as test_mess.py. No room is joined.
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
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "FurnitureMess3414"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"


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
    view = one(world, "test:3414-camera")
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


u.AutomationScheduler.set_latent_command_timeout(500)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    assert source_world
    hand_cls = u.load_class(None, HAND)
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:3414-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    old = "-lundenmessbefore" in u.SystemLibrary.get_command_line().lower()
    result = {"engine": u.SystemLibrary.get_engine_version(), "before": old}

    def play():
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No pawn")
        hand = pawn.get_component_by_class(hand_cls)
        yield from seconds(world, 1)
        mess = one(world, "lunden:mess")
        pc = pawn.get_controller()
        ui = next(c for c in pc.get_components_by_class(u.ActorComponent) if c.get_class().get_name() == "BPC_LundenUI_C")
        menu = ui.get_editor_property("Menu")
        if menu.get_editor_property("IsOpen"):
            menu.call_method("Close")
        yield from until(lambda: menu.get_editor_property("FurnitureReady") and hand.get_editor_property("HomeReady")
                         and mess.get_editor_property("Loaded"), deadline, "Furniture, mess or hand not ready")
        mess.set_editor_property("DustEvery", 100000.0, u.PropertyAccessChangeNotifyMode.NEVER)
        one(world, "lunden:sky").call_method("UpdateSky")
        yield from seconds(world, .5)
        return world, menu, mess, mess.get_editor_property

    def toggle(off):
        menu.call_method("Open", (False,))
        menu.call_method("ShowSettings")
        menu.call_method("ToggleFurniture")
        menu.call_method("Close")
        yield from seconds(world, .45)
        assert menu.get_editor_property("FurnitureOff") == off

    def spots(prefix=""):
        return [[k, s, round(a, 3), round(v.x, 1), round(v.y, 1), round(v.z, 1)]
                for k, s, a, v in zip(*(get(prefix + name) for name in ("Kinds", "Surfs", "Amts", "Locs")))]

    def check(label, photos=False):
        off = menu.get_editor_property("FurnitureOff")
        mess.call_method("Burst", (floor,))
        mess.call_method("BitTick", (.01,))
        show = old or not off
        data = spots("Shared" if get("SharedMessActive") else "")
        row = result[label] = {"off": off, "spots": data, "led": not get("Led").get_editor_property("hidden"),
                               **{name: sum(not obj.get_editor_property("hidden") for obj in get(name))
                                  for name in ("Pool", "Bits")}}
        u.log("LUNDEN_MESS " + label + " " + json.dumps(row))
        assert row["led"] == show and row["Bits"] == (8 if show else 0), row
        assert row["Pool"] == (len(data) if show else 0), row
        if photos and RHI:
            c = u.Vector(364, 1056, 48.4)
            led = get("Led").get_actor_location()
            photo(world, c + u.Vector(-55, 55, 60), c, label + "-table")
            photo(world, led + u.Vector(-35, -55, 10), led + u.Vector(0, 0, -15), label + "-dock")
            photo(world, floor + u.Vector(-8, 0, 95), floor, label + "-floor")

    floor = u.Vector(364, 962, 0)
    feet = u.Vector(430, 1056, 0)
    try:
        assert "-lundenplayersbridge=" not in u.SystemLibrary.get_command_line().lower()
        world, menu, mess, get = yield from play()
        assert not spots() and not menu.get_editor_property("FurnitureOff")
        mess.call_method("BiteCrumb", (u.Vector(364, 1068, 100), feet))
        mess.call_method("AddMess", (0, floor, .7, -1, 0))
        mess.call_method("AddMess", (1, floor + u.Vector(20, -17, 0), .8, -1, 0))
        check("on", True)
        initial = spots()
        assert len(initial) == 3 and initial[0][1] == 2 and initial[0][-1] == 48.4
        yield from toggle(True)
        check("off", True)
        assert spots() == initial
        table = mess.call_method("BiteCrumb", (u.Vector(398, 1056, 100), feet))
        counter = mess.call_method("BiteCrumb", (u.Vector(525, 190, 130), feet))
        yield from seconds(world, .4)
        check("new")
        kept = spots()
        result["indices"] = [table, counter]
        assert len(kept) == 5
        assert kept[3][1] == (2 if old else 0) and kept[3][3:] == ([398, 1056, 48.4] if old else [430, 1056, 0])
        assert kept[4][1] == 3 and kept[4][3:] == [525, 190, 93]
        if not old:
            assert [table, counter] == [3, 4]
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        world, menu, mess, get = yield from play()
        check("loaded")
        assert menu.get_editor_property("FurnitureOff") and spots() == kept
        yield from toggle(False)
        check("restored", True)
        assert spots() == kept

        u.SystemLibrary.clear_timer(mess, "SyncSharedMess")
        packet = "mess-ready\t1\tfixture\nmess\t0\t364\t1056\t48.4\t0\t0.6\t2\nmess\t1\t364\t962\t0\t0\t0.8\t0"
        mess.call_method("ApplySharedMess", (packet,))
        check("room")
        assert len(spots("Shared")) == 2
        yield from toggle(True)
        check("room-off")
        mess.call_method("ApplySharedMess", (packet.replace("364", "374"),))
        yield from seconds(world, .5)
        check("room-changed")
        updated = spots("Shared")
        assert len(updated) == 2 and all(r[3] == 374 for r in updated)
        yield from toggle(False)
        check("room-restored")
        assert spots("Shared") == updated
        mess.call_method("ApplySharedMess", ("",))
        check("solo")
        assert spots() == kept
        # The visible pool counts kinds independently. Its last slot must not be
        # returned for a merged crumb when a dust spot follows it in the save.
        merged = mess.call_method("AddMess", (0, floor, .1, -1, 0))
        result["merged"] = merged
        assert spots()[1][2] == .8 and len(spots()) == len(kept)
        if not old:
            assert merged == 1
        (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_MESS_FURNITURE_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
