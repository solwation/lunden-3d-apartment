"""#2286: the menu, the settings and the compass (/Game/Lunden/UI) in Play In Editor.

On a temporary level with the world's GameMode (as test_save.py), from an empty save slot:
1. BP_LundenPlayerController carries BPC_LundenUI (player-extensions.json row UI); it made the HUD and the menu, and
   under automation it opened no start menu (StartMenuWanted is false), so other areas' PIE tests run unpaused.
2. Compass: for nine view yaws the HUD's bearing equals the web's, compassBearing(yaw) = DAY.planNorth - yaw with the
   web yaw = -90 - Unreal yaw (src/compass.js, tools/unreal-engine/coordinates.mjs); the rose turns by -bearing and the
   N letter sits where the web draws it. compass-rule.test.mjs checks the same rows against the web's own JavaScript.
3. Menu: Open(start) pauses the game, frees the mouse and shows the start texts; the buttons' OnClicked (broadcast as a
   click does) reach the settings page, back, and play; the typed name is saved on play; IA_LundenMenu (Esc, injected)
   opens the pause menu while playing and steps back while it is open.
4. Settings: graphics level, resolution, frame rate, mouse speed, inverted mouse and two volumes, each through the menu,
   change their effect at once and are in the save slot. #2525: a new save starts in Auto; Grafiknivå cycles Auto,
   Lägsta ... Ultra, Auto; Bildmål toggles 60/30 FPS. Auto's regulator (WBP_LundenHud.UpdateAutoQuality, fed synthetic
   frame times here) steps down after two slow windows, holds 25 ms frames at the 30 FPS target but steps down from them
   at 60, keeps a step up whose trial windows have headroom and reverts a failed trial with a backoff; a manual level
   does not move.
5. The centered aim dot is visible only during play. The interaction prompt follows the ordinary E route and hides
   for out-of-reach, occluded and paused targets.
6. The minimap follows the player's position, heading and current floor. The physical K key toggles the current
   view without saving, and the Settings button still changes the saved visibility.
7. Q and the mouse pick two model surfaces at the exported plan width. A miss, a third click and pausing update the
   measuring state without activating the existing use target.
8. Visitors: the same HUD reads real bridge snapshots after Play and clears when paused or offline.
9. Restart (a second PIE session; the graphics level and resolution are first set to something else in the editor): the
   saved settings (the manual level Låg, the 30 FPS target and Fönster among them) are applied again at start; #3317:
   VSync, turned off in the editor first, is on again.
#3136 (in 4): Skärm switches Fönster -> Helskärm -> Fönster through its buttons (GetFullscreenMode, graphics.window and
graphics.resolution, the marked button); ResolutionAfter picks from the full-screen modes in Helskärm and from the
window sizes in Fönster, and Upplösning in Fönster steps through the window sizes; a window changed outside the menu
(as F11 / Alt+Enter, set on GameUserSettings here) is saved by SyncWindowChoice and shown by RefreshLabels.
Run like the other PIE tests: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_ui
Writes Saved/ui-result.json and logs LUNDEN_UI_TEST lines, then LUNDEN_UI_TEST_OK. Both sessions run on one isolated
save slot (save_isolation, #2311): the player's own LundenSave.sav is moved aside first and put back afterwards.
For UI screenshots, set LUNDEN_CAPTURE_MEASURE=1 or LUNDEN_CAPTURE_VISITORS=1 and use the same automation with the Windows editor's
-RenderOffScreen -unattended -nosplash flags and its renderer enabled. The PNG is saved under Saved/Screenshots.
"""
import csv
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
import unreal as u

sys.path.insert(0, str(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).parents[1]
                       / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402  #2311: start without the player's save file
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
WORLD = json.loads((REPO / "tools/unreal-engine/world-levels.json").read_text(encoding="utf-8"))
MEASUREMENTS = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
EXTENSIONS = json.loads((REPO / "tools/unreal-engine/ui-extensions.json").read_text(encoding="utf-8"))
SAVED = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))
CAPTURE_MEASURE = bool(os.environ.get("LUNDEN_CAPTURE_MEASURE"))
CAPTURE_VISITORS = bool(os.environ.get("LUNDEN_CAPTURE_VISITORS"))
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
COMPONENT = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
IA_MENU = "/Game/Lunden/UI/Input/IA_LundenMenu.IA_LundenMenu"
IMC_INVERT = "/Game/Lunden/UI/Input/IMC_LundenInvertY.IMC_LundenInvertY"
IMC_MEASURE = "/Game/Lunden/UI/Input/IMC_LundenMeasure.IMC_LundenMeasure"
PLAN_NORTH = float(MEASUREMENTS["site"]["planNorthDeg"])
BASE_LOOK = math.degrees(MEASUREMENTS["spawn"]["player"]["mouseSens"])
YAWS = [-90.0, 0.0, 90.0, 180.0, -148.0, -32.0, 37.3, 123.4, -170.5]  # Unreal control yaws
NAMES = ["norr", "nordost", "öster", "sydost", "söder", "sydväst", "väster", "nordväst"]  # src/compass.js
NAME = "Testspelare 2286"
SENSITIVITY, MASTER, MUSIC = 2.0, 0.4, 0.65

save_lib = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
result = {"engine": u.SystemLibrary.get_engine_version(), "planNorth": PLAN_NORTH, "baseLookDegrees": BASE_LOOK}


def setting(key, default="missing"):
    world = editor.get_game_world() or editor.get_editor_world()
    return save_lib.call_method("GetSetting", (key, default, world))[0]


def web_bearing(unreal_yaw):
    """src/compass.js compassBearing of the web yaw that coordinates.mjs unrealYawToWebYaw gives."""
    web_yaw = -90.0 - unreal_yaw
    return ((PLAN_NORTH - web_yaw) % 360 + 360) % 360


def angle(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def label(widget_box):
    return str(widget_box.get_content().get_text())


# Temporary level with the world's GameMode, from an empty slot (kept over both sessions, restored at the end)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
u.EditorLoadingAndSavingUtils.new_blank_map(False)
editor.get_editor_world().get_world_settings().set_editor_property("default_game_mode", u.load_class(None, WORLD["gameMode"]))
ground = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -10))
cube = u.EditorAssetLibrary.load_asset("/Engine/BasicShapes/Cube")
ground.static_mesh_component.set_static_mesh(cube)
ground.static_mesh_component.set_collision_profile_name("BlockAll")
ground.set_actor_scale3d(u.Vector(40, 40, 0.2))
actors.spawn_actor_from_class(u.PlayerStart, u.Vector(0, 0, 100))
prompt_camera = actors.spawn_actor_from_class(u.CameraActor, u.Vector(0, 800, 150))
prompt_camera.root_component.set_mobility(u.ComponentMobility.MOVABLE)
prompt_camera.tags = ["ui-prompt-camera"]
player_view.keep_horizontal(prompt_camera.camera_component)  # its 90 degrees stay horizontal
hinge_class = u.load_class(None, "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor.BP_LundenSwingDoor_C")
hinge = actors.spawn_actor_from_class(hinge_class, u.Vector(150, 800, 150))
hinge.tags = ["ui-prompt-target"]
hinge.set_editor_property("Kind", 1)  # a switch changes state without moving the traced surface
# #3189: an open door elsewhere that refuses the target's shutting while it is open (Blockers, #2849): a refusal is the
# prompt that still shows (#3154 leaves a simple action's crosshair clear)
blocker = actors.spawn_actor_from_class(hinge_class, u.Vector(150, 1400, 150))
blocker.tags = ["ui-prompt-blocker"]
blocker.set_editor_property("Kind", 1)
plug = actors.spawn_actor_from_class(u.StaticMeshActor, hinge.get_actor_location())
plug.static_mesh_component.set_static_mesh(cube)
plug.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
plug.static_mesh_component.set_collision_profile_name("BlockAll")
plug.set_actor_scale3d(u.Vector(0.15, 0.15, 0.15))
keep = u.AttachmentRule.KEEP_WORLD
plug.attach_to_actor(hinge, "", keep, keep, keep, False)
screen = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(70, 850, 150))
screen.static_mesh_component.set_static_mesh(cube)
screen.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
screen.static_mesh_component.set_collision_profile_name("BlockAll")
screen.set_actor_scale3d(u.Vector(0.15, 0.3, 0.3))
screen.tags = ["ui-prompt-occluder"]
width_metres = float(MEASUREMENTS["plan"]["size"]["x"])
width_cm = width_metres * 100
measure_y = -3500
wall = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(150, measure_y + width_cm / 2, 150))
wall.static_mesh_component.set_static_mesh(cube)
wall.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
wall.static_mesh_component.set_collision_profile_name("BlockAll")
wall.set_actor_scale3d(u.Vector(0.20, (width_cm + 100) / 100, 2))
# The hidden proxy is closer to the first camera than the wall and blocks the same trace channel.
proxy = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(75, measure_y, 150))
proxy.static_mesh_component.set_static_mesh(cube)
proxy.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
proxy.static_mesh_component.set_collision_profile_name("BlockAll")
proxy.set_actor_scale3d(u.Vector(0.20, 1, 2))
proxy.set_actor_hidden_in_game(True)
if CAPTURE_MEASURE or CAPTURE_VISITORS:
    sun = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(pitch=-40, yaw=30))
    sun.light_component.set_editor_property("atmosphere_sun_light", True)
    actors.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0))
    sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300))
    sky.light_component.set_editor_property("real_time_capture", True)
settings_gus = u.GameUserSettings.get_game_user_settings()
original_level = settings_gus.get_overall_scalability_level()
original_vsync = settings_gus.is_v_sync_enabled()  # #3317: ApplyGraphics turns VSync on
original_window_mode = settings_gus.get_fullscreen_mode()
saved_slot = save_isolation.isolate()


@u.AutomationScheduler.add_latent_command
def ui_test():
    try:
        state = {}

        def frames(n):
            for _ in range(n):
                yield

        def settle(seconds):
            until = time.monotonic() + seconds
            while time.monotonic() < until:
                yield

        def session():
            levels.editor_request_begin_play()
            deadline = time.monotonic() + 60
            while True:
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                pawn = pc.get_controlled_pawn() if pc else None
                if pawn:
                    break
                if time.monotonic() > deadline:
                    raise RuntimeError("PIE did not possess a pawn")
                yield
            comps = pc.get_components_by_class(u.load_class(None, COMPONENT))
            if len(comps) != 1:
                raise RuntimeError(f"{pc.get_class().get_name()} carries {len(comps)} BPC_LundenUI (want 1): "
                                   "add the player-extensions.json row and run build_player.py")
            yield from settle(0.6)  # BeginPlay, the widgets' Construct and the first CheckMouse timer
            ui = comps[0]
            subsystem = ui.get_editor_property("InputSubsystem")  # BeginPlay keeps the player's EnhancedInputLocalPlayerSubsystem
            if not subsystem:
                raise RuntimeError("BPC_LundenUI found no Enhanced Input subsystem")
            state.update(game=game, pc=pc, pawn=pawn, ui=ui, hud=ui.get_editor_property("Hud"),
                         menu=ui.get_editor_property("Menu"), input=subsystem)

        def stop():
            levels.editor_request_end_play()
            while editor.get_game_world():
                yield

        def paused():
            return u.GameplayStatics.is_game_paused(state["game"])

        def menu_state():
            m = state["menu"]
            return {"open": m.get_editor_property("IsOpen"), "paused": paused(),
                    "cursor": state["pc"].get_editor_property("show_mouse_cursor"),
                    "page": m.get_editor_property("Pages").get_active_widget_index(),
                    "visible": str(m.get_visibility()), "title": label(m.get_editor_property("Title"))}

        def click(name):
            state["menu"].get_editor_property(name).get_editor_property("on_clicked").broadcast()

        def press_escape():
            """IA_LundenMenu as the Esc key gives it (injected for one frame), then a few frames to run it."""
            action = u.load_object(None, IA_MENU)
            state["input"].inject_input_vector_for_action(action, u.Vector(1, 0, 0), [], [])
            yield from frames(4)

        def controls(from_pause):
            click("BtnControls")
            yield from frames(2)
            current = menu_state()
            if current["page"] != 3 or not current["paused"] or not current["cursor"]:
                raise RuntimeError(f"Controls must keep the menu open and the game paused: {current}")
            page = menu.get_editor_property("Pages").get_active_widget()

            def rows_in(widget):  # (#2716: the rows sit in a scroll box under the page)
                found = []
                for child in (widget.get_all_children() if hasattr(widget, "get_all_children") else
                              [widget.get_content()] if hasattr(widget, "get_content") and widget.get_content() else []):
                    if isinstance(child, u.HorizontalBox):
                        found.append(child)
                    else:
                        found.extend(rows_in(child))
                return found
            def words_in(widget):  # (#3122: each key is a sign of its own)
                if isinstance(widget, u.TextBlock):
                    return [str(widget.get_text())]
                inner = widget.get_all_children() if hasattr(widget, "get_all_children") else [widget.get_content()]
                return [w for child in inner for w in words_in(child)]
            actual = [[" ".join(words_in(row.get_child_at(0))), str(row.get_child_at(1).get_text())] for row in rows_in(page)]
            help_rows = json.loads((REPO / "tools/unreal-engine/help-contract.json").read_text(encoding="utf-8"))["rows"]
            expected = [[r["keys"], r["action"][0].upper() + r["action"][1:]] for r in help_rows]
            if actual != expected:
                raise RuntimeError(f"Unexpected Windows controls: {actual}")
            if from_pause:
                yield from press_escape()
            else:
                click("BtnControlsBack")
                yield from frames(2)
            back = menu_state()
            if back["page"] != 0 or not back["paused"] or not back["open"]:
                raise RuntimeError(f"Leaving the controls must return to the paused menu: {back}")
            return {"shown": current, "rows": actual, "back": back}

        def labels():
            m = state["menu"]
            names = ["QualityNote", "BtnResolutionLabel", "BtnFpsLabel", "BtnMapLabel", "SensLabel", "BtnInvertLabel"] + \
                [f"VolumeLabel{i}" for i in range(len(EXTENSIONS["volumes"]))]
            return {n: label(m.get_editor_property(n)) for n in names}

        def chosen():
            """#3122: the marked buttons of the two .seg rows (their style is the menu's SegmentOn)."""
            m = state["menu"]
            fill = lambda style: style.get_editor_property("normal").get_editor_property("tint_color").export_text()  # noqa: E731
            on = fill(m.get_editor_property("SegmentOn"))
            return [n for n in [*(f"BtnQuality{i}" for i in range(6)), "BtnTarget30", "BtnTarget60"]
                    if fill(m.get_editor_property(n).get_editor_property("widget_style")) == on]

        def listed(found):
            """A Kismet resolution list as Python gives it ((ok, list), list or None) as [[w, h], ...]."""
            if isinstance(found, tuple):
                found = found[-1]
            return [[r.x, r.y] for r in (found or [])]

        def only(found):
            return found[0] if isinstance(found, tuple) else found

        def window_choice(gus):
            """#3136 Skärm: Fönster -> Helskärm -> Fönster through the buttons, the resolution list that follows the mode,
            and the window changed outside the menu (as F11 / Alt+Enter do) saved by SyncWindowChoice and shown."""
            m = state["menu"]
            lib = u.get_default_object(u.load_class(None, "/Game/Lunden/UI/BFL_LundenSettings.BFL_LundenSettings_C"))
            fill = lambda style: style.get_editor_property("normal").get_editor_property("tint_color").export_text()  # noqa: E731
            on = fill(m.get_editor_property("SegmentOn"))

            def marks():
                return [n for n in ("BtnWindow0", "BtnWindow1") if fill(m.get_editor_property(n).get_editor_property("widget_style")) == on]

            # #3260: PIE can report the resized viewport as the new desktop. Sample the same
            # inputs as ChooseWindow just before each click, then again for ResolutionAfter.
            rows = []
            for name in ("BtnWindow1", "BtnWindow0", "BtnWindow1"):
                desktop = gus.get_desktop_resolution()
                windows = listed(u.SystemLibrary.get_convenient_windowed_resolutions())
                click(name)
                yield from frames(2)
                size = gus.get_screen_resolution()
                rows.append({"button": name, "desktop": [desktop.x, desktop.y], "windowSizes": windows,
                             "mode": str(gus.get_fullscreen_mode()), "resolution": [size.x, size.y],
                             "saved": [setting("graphics.window"), setting("graphics.resolution")], "marks": marks(),
                             "label": label(m.get_editor_property("BtnResolutionLabel"))})
            desktop = gus.get_desktop_resolution()
            windows = listed(u.SystemLibrary.get_convenient_windowed_resolutions())
            fulls = listed(u.SystemLibrary.get_supported_fullscreen_resolutions())
            after_full = only(lib.call_method("ResolutionAfter", (desktop, False, state["game"])))
            after_window = only(lib.call_method("ResolutionAfter", (desktop, True, state["game"])))
            gus.set_fullscreen_mode(u.WindowMode.WINDOWED_FULLSCREEN)  # as F11 leaves it
            synced = [only(lib.call_method("SyncWindowChoice", (False, state["game"]))), setting("graphics.window")]
            m.call_method("RefreshLabels")
            synced += [marks(), only(lib.call_method("SyncWindowChoice", (False, state["game"])))]
            gus.set_fullscreen_mode(u.WindowMode.WINDOWED)  # F11 again
            synced += [only(lib.call_method("SyncWindowChoice", (False, state["game"]))), setting("graphics.window")]
            m.call_method("RefreshLabels")
            synced.append(marks())
            out = {"desktop": [desktop.x, desktop.y], "windowSizes": windows, "fullscreenModes": fulls, "rows": rows,
                   "nextFull": [after_full.x, after_full.y], "nextWindow": [after_window.x, after_window.y], "sync": synced}
            u.log("LUNDEN_UI_TEST window " + json.dumps(out, ensure_ascii=False))
            problems = []
            want = [("WINDOWED", "windowed", ["BtnWindow1"]), ("WINDOWED_FULLSCREEN", "fullscreen", ["BtnWindow0"]),
                    ("WINDOWED", "windowed", ["BtnWindow1"])]
            for row, (mode, saved, marked) in zip(rows, want):
                text = f"{row['resolution'][0]}x{row['resolution'][1]}"
                if mode not in row["mode"].upper() or row["saved"] != [saved, text] or row["marks"] != marked \
                        or not row["label"].endswith(text):
                    problems.append(f"{row['button']}: {row}, want {mode}/{saved}/{marked}")
                if saved == "windowed" and row["windowSizes"] and row["resolution"] not in row["windowSizes"]:
                    problems.append(f"Fönster: {row['resolution']} not in {row['windowSizes']}")
                if saved == "fullscreen" and row["resolution"] != row["desktop"]:
                    problems.append(f"Helskärm: {row['resolution']} does not match desktop {row['desktop']}")
            if fulls and [after_full.x, after_full.y] not in fulls:
                problems.append(f"Helskärm's next resolution {after_full} is not a full-screen mode")
            if windows and [after_window.x, after_window.y] not in windows:
                problems.append(f"Fönster's next resolution {after_window} is not a window size")
            if synced != [True, "fullscreen", ["BtnWindow0"], False, True, "windowed", ["BtnWindow1"]]:
                problems.append(f"the window changed outside the menu was not saved and shown: {synced}")
            if problems:
                raise RuntimeError("Skärm: " + "; ".join(problems))
            return out

        def auto_regulator():
            """#2525: Auto's regulator with synthetic frame times, in one Python step (no real frame in between)."""
            hud, menu = state["hud"], state["menu"]
            gus = u.GameUserSettings.get_game_user_settings()
            yield from frames(1)

            def live():  # under automation Auto does not run by itself (BFL_LundenSettings.Automated)
                hud.call_method("SetAutoLive", (True,))

            def feed(seconds, dt):
                for _ in range(round(seconds / dt)):
                    hud.call_method("UpdateAutoQuality", (dt,))
                return {"level": gus.get_overall_scalability_level(), "autoLevel": hud.get_editor_property("AutoLevel"),
                        "saved": setting("graphics.auto"), "lastMs": round(hud.get_editor_property("AutoLastMs"), 2),
                        "trial": hud.get_editor_property("AutoTrial"), "backoff": round(hud.get_editor_property("AutoBackoff"), 2),
                        "steps": hud.get_editor_property("AutoSteps"), "target": setting("graphics.fps")}

            while setting("graphics.mode") != "auto":
                click("BtnQuality0")
            menu.call_method("Close")
            yield from frames(2)
            rows = {}
            live()
            hud.call_method("AutoStep", (2,))
            rows["start60"] = feed(0.1, 0.0167)
            rows["slow30msAt60"] = feed(3.0, 0.030)  # 33 fps at the 60 FPS target: two over windows -> one step down
            menu.call_method("ChooseTarget", (30,))
            live()
            rows["mid25msAt30"] = feed(10.0, 0.025)  # 40 fps is headroom at 30: five windows -> trial up, kept
            menu.call_method("ChooseTarget", (60,))
            live()
            rows["mid25msAt60"] = feed(3.0, 0.025)  # the same 40 fps is over at 60: one step down
            rows["fast10msAt60"] = feed(22.0, 0.010)  # after the 20 s block, headroom starts a trial up
            rows["trialFails"] = feed(2.5, 0.030)  # slow trial windows: back down, and a 60 s backoff
            stall_steps = hud.get_editor_property("AutoSteps")
            rows["stalls"] = feed(3.0, 0.5)  # single long frames are stalls, never a step
            menu.call_method("ChooseQuality", (1,))  # Auto -> Lägsta (manual)
            hud.call_method("SetAutoLive", (True,))
            rows["manualSlow"] = feed(3.0, 0.050)
            rows["manualOn"] = hud.get_editor_property("AutoOn")
            menu.call_method("ChooseQuality", (2,))  # Lägsta -> Låg
            menu.call_method("ChooseTarget", (30,))  # 60 -> 30, kept for the restart
            result["autoRegulator"] = rows
            u.log("LUNDEN_UI_TEST autoRegulator " + json.dumps(rows))
            want = [("start60", 2, None), ("slow30msAt60", 1, "1"), ("mid25msAt30", 2, "2"), ("mid25msAt60", 1, "1"),
                    ("fast10msAt60", 2, "2"), ("trialFails", 1, "1"), ("stalls", 1, "1"), ("manualSlow", 0, "1")]
            problems = [f"{name}: level {rows[name]['level']} (want {level}), saved {rows[name]['saved']} (want {saved})"
                        for name, level, saved in want if rows[name]["level"] != level
                        or (saved is not None and rows[name]["saved"] != saved)]
            if rows["mid25msAt30"]["trial"] != 0 or rows["mid25msAt30"]["target"] != "30" or rows["mid25msAt60"]["target"] != "60":
                problems.append("the trial at 30 FPS was not kept, or the target was not saved")
            if not 50 < rows["trialFails"]["backoff"] <= 60:
                problems.append(f"a failed trial set no backoff: {rows['trialFails']}")
            if rows["stalls"]["steps"] != stall_steps or rows["manualSlow"]["steps"] != stall_steps or rows["manualOn"]:
                problems.append("a stall or a manual level moved the level")
            if problems:
                raise RuntimeError("Auto regulator: " + "; ".join(problems))

        # 1. Session 1 ---------------------------------------------------------------------------------------------
        yield from session()
        ui, hud, menu = state["ui"], state["hud"], state["menu"]
        if not hud or not menu:
            raise RuntimeError("BPC_LundenUI made no HUD or menu")
        wanted = ui.call_method("StartMenuWanted")
        start = menu_state()
        result["start"] = {"startMenuWanted": wanted, **start}
        u.log(f"LUNDEN_UI_TEST start {json.dumps(result['start'])}")
        if wanted or start["open"] or start["paused"]:
            raise RuntimeError(f"Under automation the start menu must stay closed: {result['start']}")

        aim_dot = hud.get_editor_property("AimDot")
        slot = aim_dot.get_editor_property("slot")
        anchors = slot.get_anchors()
        center = u.Vector2D(0.5, 0.5)
        if (anchors.minimum != center or anchors.maximum != center or slot.get_alignment() != center
                or slot.get_position() != u.Vector2D(0, 0)):
            raise RuntimeError("The aim dot is not centered on the viewport")

        aim_dot_states = {}

        def check_aim_dot(stage, shown):
            actual = aim_dot.get_visibility()
            expected = u.SlateVisibility.HIT_TEST_INVISIBLE if shown else u.SlateVisibility.COLLAPSED
            if actual != expected:
                raise RuntimeError(f"Aim dot {stage}: {actual}, expected {expected}")
            aim_dot_states[stage] = str(actual)

        check_aim_dot("initialPlay", True)
        menu.call_method("Open", (True,))
        check_aim_dot("startMenu", False)
        click("BtnSettings")
        check_aim_dot("settings", False)
        menu.call_method("ShowMain")
        click("BtnPlay")
        check_aim_dot("afterPlay", True)
        menu.call_method("Open", (False,))
        check_aim_dot("pause", False)
        click("BtnPlay")
        check_aim_dot("afterResume", True)
        result["aimDot"] = aim_dot_states

        net = state["pawn"].get_component_by_class(u.load_class(None, NETWORK))
        visitors = hud.get_editor_property("Visitors")
        visitor_states = {}

        def check_visitors(stage, count):
            hud.call_method("UpdateVisitors", (0.25,))
            shown = visitors.get_visibility() != u.SlateVisibility.COLLAPSED
            words = label(visitors) if shown else ""
            expected = f"Spelare online: {count}" if count else ""
            if words != expected or shown != bool(count):
                raise RuntimeError(f"Visitors {stage}: {shown}, {words!r}, expected {expected!r}")
            visitor_states[stage] = count

        check_visitors("offline", 0)
        with tempfile.TemporaryDirectory(prefix="ui-visitors-", dir=SAVED) as folder:
            village = Path(folder)
            incoming = village / "peers.csv"
            # The bridge state is local to this PIE test and never contacts a real room.
            arg = folder.replace("%", "%25").replace(" ", "%20").replace(",", "%2C").replace(")", "%29")
            net.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + arg,))

            def snapshot(count):
                rows = [("Key", "SourceString"), ("Packet", r"1\tself"), ("Events", "")]
                if count is not None:
                    rows.append(("Visitors", str(count)))
                with incoming.open("w", encoding="utf-8-sig", newline="") as stream:
                    csv.writer(stream).writerows(rows)

            menu.call_method("Open", (True,))
            snapshot(3)
            yield from frames(4)
            check_visitors("beforePlay", 0)
            assert not list(village.glob("game-*.csv")), "The paused start menu offered a player frame"
            click("BtnPlay")
            yield from frames(2)
            net.call_method("SyncPresence")
            check_visitors("connected", 3)
            if CAPTURE_VISITORS:
                u.SystemLibrary.execute_console_command(state["game"], "r.SetRes 1280x720w")
                yield from frames(30)
                shots = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
                before = set(shots.rglob("*.png"))
                u.SystemLibrary.execute_console_command(state["game"], "shot showui")
                deadline = time.monotonic() + 30
                while not set(shots.rglob("*.png")) - before:
                    if time.monotonic() > deadline:
                        raise RuntimeError("No visitors screenshot was written")
                    yield
                yield from frames(10)
            snapshot(1)
            net.call_method("SyncPresence")
            check_visitors("othersLeft", 1)
            menu.call_method("Open", (False,))
            check_visitors("paused", 0)
            click("BtnPlay")
            snapshot(0)
            net.call_method("SyncPresence")
            check_visitors("disconnected", 0)
            snapshot(2)
            net.call_method("SyncPresence")
            check_visitors("reconnected", 2)
            snapshot(None)
            net.call_method("SyncPresence")
            check_visitors("olderLauncher", 0)
            snapshot(2)
            net.call_method("SyncPresence")
            incoming.unlink()
            net.call_method("SyncPresence")
            check_visitors("bridgeFileRemoved", 0)
            net.call_method("ConfigureBridge", ("",))
        result["visitors"] = visitor_states
        u.log("LUNDEN_UI_TEST visitors " + json.dumps(visitor_states))
        if CAPTURE_VISITORS:
            u.log("LUNDEN_UI_VISITORS_CAPTURE_OK")
            return

        # The test under NullRHI drives the same HUD update that Tick runs with rendering enabled.
        game, pc = state["game"], state["pc"]
        camera, = u.GameplayStatics.get_all_actors_with_tag(game, "ui-prompt-camera")
        target, = u.GameplayStatics.get_all_actors_with_tag(game, "ui-prompt-target")
        occluder, = u.GameplayStatics.get_all_actors_with_tag(game, "ui-prompt-occluder")
        blocker, = u.GameplayStatics.get_all_actors_with_tag(game, "ui-prompt-blocker")
        pc.set_view_target_with_blend(camera)
        prompt = hud.get_editor_property("UsePrompt")
        prompt_results = {}

        def check_prompt(name, shown):
            hud.call_method("UpdateUsePrompt", (0.1,))
            actual = prompt.get_visibility()
            expected = u.SlateVisibility.SELF_HIT_TEST_INVISIBLE if shown else u.SlateVisibility.COLLAPSED
            prompt_results[name] = str(actual)
            if actual != expected:
                raise RuntimeError(f"Use prompt {name}: {actual}, expected {expected}")

        def tap_key(key):
            if CAPTURE_MEASURE:
                # Drive the same handlers without a focused Slate viewport. The functional run exercises the raw keys.
                if key == "Q":
                    ui.call_method("SetMeasuring", (True,))
                else:
                    hud.call_method("PickMeasurePoint")
                yield from frames(8)
                return
            u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
            yield
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
            yield from frames(3)

        map_shortcut = {}

        def check_map(stage, shown, saved):
            current_hud = state["hud"]
            widget = current_hud.get_editor_property("Minimap")
            expected = u.SlateVisibility.SELF_HIT_TEST_INVISIBLE if shown else u.SlateVisibility.COLLAPSED
            actual = {"shown": current_hud.get_editor_property("ShowMap"),
                      "visibility": str(widget.get_visibility()), "saved": setting("hud.map")}
            want = {"shown": shown, "visibility": str(expected), "saved": saved}
            if actual != want:
                raise RuntimeError(f"Minimap {stage}: {actual}, expected {want}")
            map_shortcut[stage] = actual

        if CAPTURE_MEASURE:
            u.SystemLibrary.execute_console_command(game, "r.SetRes 1280x720w")
            yield from settle(1.0)
        else:
            yield from frames(4)
            check_map("default", False, "missing")
            yield from tap_key("K")
            check_map("keyShows", True, "missing")
            if paused() or hud.get_editor_property("MeasureActive"):
                raise RuntimeError("K opened another view or paused the game")
            yield from tap_key("K")
            check_map("keyHides", False, "missing")
            menu.call_method("Open", (False,))
            yield from tap_key("K")
            check_map("keyWhilePaused", False, "missing")
            click("BtnPlay")
            yield from frames(3)
            check_map("afterPause", False, "missing")
            yield from tap_key("K")
            check_map("keyShowsAgain", True, "missing")
            # #3154: the simple door leaves the crosshair clear; its refusal (open, a blocker open) is what the prompt shows,
            # so reach, occlusion and the pause are checked on the refusal
            check_prompt("simpleInReach", False)
            target.set_editor_property("TargetOpen", True)
            blocker.set_editor_property("TargetOpen", True)
            target.set_editor_property("Blockers", [blocker])
            target.set_editor_property("BlockedText", "Stäng den andra först")
            check_prompt("inReach", True)
            words = label(hud.get_editor_property("UsePromptLabel"))
            if words != "Stäng den andra först":
                raise RuntimeError(f"The refusal prompt says {words!r}")
            count = target.get_editor_property("ChangeCount")
            camera.set_actor_location(u.Vector(-120, 800, 150), False, True)
            yield from frames(3)
            check_prompt("outOfReach", False)
            yield from tap_key("E")
            if target.get_editor_property("ChangeCount") != count:
                raise RuntimeError("E activated the hidden out-of-reach target")
            camera.set_actor_location(u.Vector(0, 800, 150), False, True)
            occluder.set_actor_location(u.Vector(70, 800, 150), False, True)
            yield from frames(3)
            check_prompt("occluded", False)
            yield from tap_key("E")
            if target.get_editor_property("ChangeCount") != count:
                raise RuntimeError("E activated the hidden occluded target")
            occluder.set_actor_location(u.Vector(70, 850, 150), False, True)
            yield from frames(3)
            check_prompt("clearAgain", True)
            menu.call_method("Open", (False,))
            if not paused() or prompt.get_visibility() != u.SlateVisibility.COLLAPSED:
                raise RuntimeError("Opening the menu did not immediately hide the use prompt")
            check_prompt("paused", False)
            click("BtnPlay")
            yield from frames(3)
            check_prompt("resumed", True)
            yield from tap_key("E")
            if target.get_editor_property("ChangeCount") != count or not target.get_editor_property("TargetOpen"):
                raise RuntimeError("E shut the door its blocker holds open")
            target.set_editor_property("Blockers", [])  # (a simple door again: hidden, and E shuts it)
            check_prompt("simpleAgain", False)
            yield from tap_key("E")
            if target.get_editor_property("ChangeCount") != count + 1:
                raise RuntimeError("E did not activate the target suggested by the prompt")
            result["usePrompt"] = prompt_results
            u.log("LUNDEN_UI_TEST usePrompt " + json.dumps(prompt_results))

        measure = hud.get_editor_property("MeasureLabel")
        context = u.load_object(None, IMC_MEASURE)
        yield from tap_key("Q")
        if not hud.get_editor_property("MeasureActive") or (
            not CAPTURE_MEASURE and not state["input"].has_mapping_context(context)
        ):
            raise RuntimeError("Q did not enter measuring mode")
        if not CAPTURE_MEASURE:
            check_prompt("measuring", False)
            yield from tap_key("E")
            if target.get_editor_property("ChangeCount") != count + 1 or hud.get_editor_property("MeasurePoints"):
                raise RuntimeError("E was handled while measuring")
            yield from tap_key("LeftMouseButton")
            if target.get_editor_property("ChangeCount") != count + 1 or hud.get_editor_property("MeasurePoints") != 1:
                raise RuntimeError("A measuring click must pick a point without using the object")
            yield from tap_key("Q")
            yield from tap_key("Q")
        camera.set_actor_location(u.Vector(0, measure_y, 150), False, True)
        yield from frames(3)
        yield from tap_key("LeftMouseButton")
        first = hud.get_editor_property("MeasureFirst")
        if hud.get_editor_property("MeasurePoints") != 1 or abs(first.y - measure_y) > 0.05 or abs(first.x - 140) > 0.05:
            raise RuntimeError(f"First click did not pick the near wall: {first}")
        camera.set_actor_rotation(u.Rotator(roll=0, pitch=89, yaw=0), False)
        yield from frames(3)
        yield from tap_key("LeftMouseButton")
        if hud.get_editor_property("MeasurePoints") != 1:
            raise RuntimeError("A miss consumed a measuring point")
        camera.set_actor_location(u.Vector(0, measure_y + width_cm, 150), False, True)
        camera.set_actor_rotation(u.Rotator(roll=0, pitch=0, yaw=0), False)
        yield from frames(3)
        yield from tap_key("LeftMouseButton")
        actual = hud.get_editor_property("MeasureMetres")
        readout = label(measure)
        if (hud.get_editor_property("MeasurePoints") != 2 or abs(actual - width_metres) > 0.001
                or abs(float(readout.split()[0].replace(",", ".")) - width_metres) > 0.005):
            raise RuntimeError(f"Wrong measurement: {actual}, {readout}, expected {width_metres} m")
        if CAPTURE_MEASURE:
            camera.set_actor_location(u.Vector(-780, measure_y + width_cm / 2, 150), False, True)
            yield from frames(30)
            if hud.get_editor_property("MeasureLine").get_visibility() == u.SlateVisibility.COLLAPSED:
                raise RuntimeError("The ruler was hidden with both endpoints in view")
            shots = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
            before = set(shots.rglob("*.png"))
            u.SystemLibrary.execute_console_command(game, "shot showui")
            deadline = time.monotonic() + 30
            while not set(shots.rglob("*.png")) - before:
                if time.monotonic() > deadline:
                    raise RuntimeError("No measuring screenshot was written")
                yield
            yield from frames(10)
            u.log(f"LUNDEN_UI_MEASURE_CAPTURE_OK {actual} m, {readout}")
            return
        yield from tap_key("LeftMouseButton")
        if hud.get_editor_property("MeasurePoints") != 1:
            raise RuntimeError("A third click did not start a new pair")
        yield from tap_key("Q")
        if hud.get_editor_property("MeasureActive") or state["input"].has_mapping_context(context):
            raise RuntimeError("Q did not exit measuring mode")
        yield from tap_key("Q")
        yield from press_escape()
        if (not paused() or hud.get_editor_property("MeasureActive") or hud.get_editor_property("MeasurePoints")
                or state["input"].has_mapping_context(context) or measure.get_visibility() != u.SlateVisibility.COLLAPSED):
            raise RuntimeError("The pause menu did not clear measuring mode and release its input context")
        click("BtnPlay")
        yield from frames(3)
        camera.set_actor_location(u.Vector(0, 800, 150), False, True)
        yield from frames(3)
        yield from tap_key("E")
        if target.get_editor_property("ChangeCount") != count + 2:
            raise RuntimeError("Ordinary use did not return after measuring mode")
        pc.set_view_target_with_blend(state["pawn"])
        result["measure"] = {"planWidthMetres": width_metres, "measuredMetres": actual, "readout": readout,
                             "missKeptFirstPoint": True, "thirdClickRestarted": True, "pausedClearedMode": True}
        u.log("LUNDEN_UI_TEST measure " + json.dumps(result["measure"], ensure_ascii=False))

        # 2. Compass ------------------------------------------------------------------------------------------------
        rows = []
        for yaw in YAWS:
            state["pc"].set_control_rotation(u.Rotator(roll=0, pitch=-10, yaw=yaw))
            yield from frames(3)
            # The HUD's Event Tick runs UpdateCompass every painted frame; PIE under -nullrhi paints no widgets, so the
            # test runs the same function itself
            hud.call_method("UpdateCompass")
            bearing = hud.get_editor_property("Bearing")
            want = web_bearing(yaw)
            rose = hud.get_editor_property("Rose").get_editor_property("render_transform").get_editor_property("angle")
            north = hud.get_editor_property("LetterN").get_editor_property("render_transform").get_editor_property("translation")
            radius = hud.get_editor_property("LetterRadius")
            north_want = (radius * math.sin(math.radians(-want)), -radius * math.cos(math.radians(-want)))
            rows.append({"unrealYaw": yaw, "webYaw": round(((-90 - yaw + 180) % 360) - 180, 3), "bearing": round(bearing, 3),
                         "webBearing": round(want, 3), "name": NAMES[round(bearing / 45) % 8], "webName": NAMES[round(want / 45) % 8],
                         "roseAngle": round(rose, 3), "letterN": [round(north.x, 2), round(north.y, 2)],
                         "letterNWeb": [round(north_want[0], 2), round(north_want[1], 2)]})
        result["compass"] = rows
        result["hudTicked"] = {"framesCounted": hud.get_editor_property("Frames"), "fpsWindows": hud.get_editor_property("FpsValue")}
        u.log(f"LUNDEN_UI_TEST compass {json.dumps(rows)}")
        bad = [r for r in rows if angle(r["bearing"], r["webBearing"]) > 0.01 or angle(-r["roseAngle"], r["webBearing"]) > 0.01
               or r["name"] != r["webName"] or abs(r["letterN"][0] - r["letterNWeb"][0]) > 0.05
               or abs(r["letterN"][1] - r["letterNWeb"][1]) > 0.05]
        if bad:
            raise RuntimeError(f"Compass differs from the web: {bad}")

        # 3. Menu ---------------------------------------------------------------------------------------------------
        menu.call_method("Open", (True,))
        yield from frames(2)
        opened = menu_state()
        click("ExtPrivacy")
        yield from frames(2)
        privacy_state = menu_state()
        if privacy_state["page"] != 2 or not privacy_state["paused"] or not privacy_state["open"]:
            raise RuntimeError("The privacy action must open before Play and keep the game paused")
        scroll = menu.get_editor_property("PrivacyScrollHolder").get_content()
        words = [str(w.get_text()) for w in scroll.get_all_children()]
        sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
        from privacy_content import windows_privacy
        blocks = windows_privacy((REPO / "index.html").read_text(encoding="utf-8"))
        if words != [("• " if tag == "li" else "") + text for tag, text in blocks]:
            raise RuntimeError("Windows privacy text differs from the shared source")
        click("BtnPrivacyBack")
        yield from frames(2)
        if menu_state()["page"] != 0 or not paused():
            raise RuntimeError("Closing privacy must return to the paused start menu")
        click("BtnSettings")  # #3122: from the settings dialog both notices go back to it
        for opened_by, page, closed_by in (("ExtPrivacy", 2, "BtnPrivacyBack"), ("BtnControls", 3, "BtnControlsBack")):
            click(opened_by)
            yield from frames(2)
            there = menu_state()["page"]
            click(closed_by)
            yield from frames(2)
            if there != page or menu_state()["page"] != 1:
                raise RuntimeError(f"{opened_by} must open over the settings and return to them: {there}, {menu_state()}")
        click("BtnBack")
        more = [str(menu.get_editor_property("MoreList").get_visibility())]
        click("BtnMore")
        more.append(str(menu.get_editor_property("MoreList").get_visibility()))
        click("BtnMore")
        more.append(str(menu.get_editor_property("MoreList").get_visibility()))
        if ["COLLAPSED" in v.upper() for v in more] != [True, False, True]:
            raise RuntimeError(f"Fler val must be closed on the start screen, open and close: {more}")
        menu.call_method("ShowBoards", ("", "1. Åva  ·  26\n2. Bosse  ·  21", ""))
        board = [[label(menu.get_editor_property(f"Board{part}{i}")) for part in ("Name", "Value")] for i in range(2)]
        hidden = "COLLAPSED" in str(menu.get_editor_property("BoardRow2").get_visibility()).upper()
        if board != [["1. Åva", "26"], ["2. Bosse", "21"]] or not hidden:
            raise RuntimeError(f"The start page's top list: {board}, third row hidden {hidden}")
        # #3186: all ten rows the launcher sends, in a list that scrolls past 310 px, 12 px between the values and its bar
        menu.call_method("ShowBoards", ("", "\n".join(f"{i + 1}. Spelare {i + 1}  ·  {90 - i}" for i in range(10)), ""))
        yield from frames(3)
        holder = menu.get_editor_property("BoardScrollHolder")
        scroll, size = holder.get_content(), holder.get_parent()
        rows = scroll.get_child_at(0) if isinstance(scroll, u.ScrollBox) else None
        inset = rows.get_editor_property("slot").get_editor_property("padding").right if rows else None
        last = label(menu.get_editor_property("BoardValue9"))
        rows and rows.force_layout_prepass()  # (no laid-out geometry under NullRHI: compare the desired height with the cap)
        tall = rows.get_desired_size().y if rows else 0
        cap = size.get_editor_property("max_desired_height") if size.get_editor_property("override_max_desired_height") else None
        result["board"] = {"scroll": type(scroll).__name__, "inset": inset, "cap": cap, "rowsHeight": tall, "last": last}
        if not rows or inset != 12 or cap != 310 or last != "81" or not 400 < tall < 440:
            raise RuntimeError(f"The top list must scroll its ten rows with 12 px beside the bar: {result['board']}")
        before_play_controls = yield from controls(False)
        click("BtnSettings")
        yield from frames(2)
        on_settings = menu_state()
        click("BtnBack")
        yield from frames(2)
        back_main = menu_state()
        menu.get_editor_property("NameBox").set_text(u.Text("  " + NAME + "  "))
        click("BtnPlay")
        yield from frames(2)
        played = menu_state()
        saved_name = save_lib.call_method("GetPlayerName", (state["game"],))
        yield from press_escape()
        esc_open = menu_state()
        paused_controls = yield from controls(True)
        result["controls"] = {"start": before_play_controls, "pause": paused_controls}
        click("BtnSettings")
        yield from frames(2)
        yield from press_escape()
        esc_back = menu_state()
        yield from press_escape()
        esc_closed = menu_state()
        bound = {n: menu.get_editor_property(n).get_editor_property("on_clicked").is_bound()
                 for n in ("BtnPlay", "BtnSettings", "BtnQuit", "BtnMore", "BtnMusic", "BtnWeather", *(f"BtnQuality{i}" for i in range(6)), "BtnTarget30", "BtnTarget60", "BtnControls", "BtnResolution", "BtnFps", "BtnMap", "BtnInvert", "BtnBack")}
        result["menu"] = {"open": opened, "privacy": privacy_state, "privacyTextBlocks": len(words), "settings": on_settings, "back": back_main, "play": played, "savedName": saved_name,
                          "escOpens": esc_open, "escFromSettings": esc_back, "escCloses": esc_closed, "clickBound": bound}
        u.log(f"LUNDEN_UI_TEST menu {json.dumps(result['menu'], ensure_ascii=False)}")
        problems = []
        if not (opened["open"] and opened["paused"] and opened["cursor"] and opened["title"] == "Välkommen till Lunden."):
            problems.append("Open(start) did not open, pause and free the mouse with the start title")
        if on_settings["page"] != 1 or back_main["page"] != 0:
            problems.append("Inställningar / Tillbaka did not switch the page")
        if played["open"] or played["paused"] or played["cursor"]:
            problems.append("Spela did not give control back")
        if saved_name != NAME:
            problems.append(f"the typed name was saved as {saved_name!r}")
        if not (esc_open["open"] and esc_open["paused"] and esc_open["title"] == "Pausmeny"):
            problems.append("Esc (IA_LundenMenu) did not open the pause menu")
        if not (esc_back["open"] and esc_back["page"] == 0) or esc_closed["open"] or esc_closed["paused"]:
            problems.append("Esc did not step back from the settings page and then close the menu")
        if not all(bound.values()):
            problems.append(f"unbound buttons: {bound}")
        if problems:
            raise RuntimeError("Menu: " + "; ".join(problems))

        # 4. Settings through the menu ------------------------------------------------------------------------------
        menu.call_method("Open", (False,))
        click("BtnSettings")
        yield from frames(2)
        gus = u.GameUserSettings.get_game_user_settings()
        before = gus.get_overall_scalability_level()
        first_labels, first_marks = labels(), chosen()
        first_mode = (setting("graphics.mode"), setting("graphics.quality"), setting("graphics.fps"))
        click("BtnQuality1")
        yield from frames(2)
        after_click = gus.get_overall_scalability_level()
        after_mode = (setting("graphics.mode"), setting("graphics.quality"))
        choices = []
        for i in (2, 3, 4, 5, 0, 1, 2):  # Låg, Medel, Hög, Ultra, Auto, Lägsta, Låg
            click(f"BtnQuality{i}")
            choices.append([setting("graphics.mode"), setting("graphics.quality"), gus.get_overall_scalability_level(), labels()["QualityNote"], chosen()])
        result["graphicsChoice"] = {"start": first_mode, "startNote": first_labels["QualityNote"], "startMarks": first_marks,
                                    "firstClick": [*after_mode, after_click], "choices": choices}
        u.log("LUNDEN_UI_TEST graphicsChoice " + json.dumps(result["graphicsChoice"], ensure_ascii=False))
        problems = []
        if first_mode != ("missing", "missing", "missing") or not first_labels["QualityNote"].startswith("Auto: just nu ") \
                or first_marks != ["BtnQuality0", "BtnTarget60"]:
            problems.append(f"a new save must start in Auto at 60 FPS: {first_mode}, {first_labels}, {first_marks}")
        if after_mode != ("manual", "0") or after_click != 0:
            problems.append(f"Auto -> Lägsta: {after_mode}, level {after_click}")
        if [c[:2] for c in choices] != [["manual", "1"], ["manual", "2"], ["manual", "3"], ["manual", "4"], ["auto", "4"], ["manual", "0"], ["manual", "1"]] \
                or [c[2] for c in choices[:4] + choices[5:]] != [1, 2, 3, 4, 0, 1] or not choices[4][3].startswith("Auto: just nu ") \
                or choices[3][3] != "Fast nivå: Ultra. Auto ändrar den inte." \
                or [c[4] for c in choices] != [[f"BtnQuality{i}", "BtnTarget60"] for i in (2, 3, 4, 5, 0, 1, 2)]:
            problems.append(f"the graphics choice does not follow the buttons: {choices}")
        if problems:
            raise RuntimeError("Graphics choice: " + "; ".join(problems))
        yield from auto_regulator()
        menu.call_method("Open", (False,))
        click("BtnSettings")
        yield from frames(2)
        quality = gus.get_overall_scalability_level()
        if u.GameplayStatics.get_platform_name() == "Windows":
            desktop = gus.get_desktop_resolution()
            if desktop.x > 1 and desktop.y > 1:
                modes = u.WindowMode
                settings = u.get_default_object(u.load_class(
                    None, "/Game/Lunden/UI/BFL_LundenSettings.BFL_LundenSettings_C"))
                for start_mode, size, wanted in (
                    (modes.WINDOWED_FULLSCREEN, (desktop.x - 1, desktop.y), modes.WINDOWED),
                    (modes.WINDOWED, (desktop.x, desktop.y), modes.WINDOWED_FULLSCREEN),
                    (modes.FULLSCREEN, (desktop.x - 1, desktop.y), modes.FULLSCREEN),
                ):
                    gus.set_fullscreen_mode(start_mode)
                    settings.call_method("ApplyWindowsResolutionMode", (*size, state["game"]))
                    actual_mode = gus.get_fullscreen_mode()
                    if actual_mode != wanted:
                        raise RuntimeError(f"Resolution {size} from {start_mode}: {actual_mode}, want {wanted}")
                gus.set_fullscreen_mode(original_window_mode)
                u.log("LUNDEN_UI_TEST windows resolution modes passed")
        result["window"] = yield from window_choice(gus)
        window_sizes = listed(u.SystemLibrary.get_convenient_windowed_resolutions())
        click("BtnResolution")
        resolution = gus.get_screen_resolution()
        window_mode = gus.get_fullscreen_mode()
        if window_mode != u.WindowMode.WINDOWED or (window_sizes and [resolution.x, resolution.y] not in window_sizes):
            raise RuntimeError(f"Upplösning in Fönster: {resolution}, {window_mode} (want one of {window_sizes})")
        desktop_after_click = gus.get_desktop_resolution()
        click("BtnFps")
        yield from frames(2)
        fps_visible = str(hud.get_editor_property("Fps").get_visibility())
        minimap = hud.get_editor_property("Minimap")
        check_map("afterFpsChange", True, "missing")
        click("BtnMap")
        check_map("settingsSavesWhileAlreadyShown", True, "true")
        click("BtnMap")
        check_map("settingsHides", False, "false")
        click("BtnMap")
        check_map("settingsShows", True, "true")
        pawn, pc = state["pawn"], state["pc"]
        previous_pose = pawn.get_actor_location()
        plan = MEASUREMENTS["plan"]
        half = pawn.get_editor_property("capsule_component").get_scaled_capsule_half_height()
        marker = hud.get_editor_property("MapMarker")
        floor_widget = hud.get_editor_property("MapFloor")
        map_rows = []
        world_x, world_y = (plan["size"][axis] * 100.0 for axis in ("x", "z"))
        area = minimap.get_editor_property("slot").get_size()
        ratio = (area.y - 40.0) / world_y
        for name, x, y, feet, yaw, expected_floor, shown in (
            ("ground", world_x * 0.30, world_y * 0.22, 0.0, -90.0, 0, True),
            ("upper", world_x * 0.65, world_y * 0.78, plan["levels"][1]["unreal"]["floorZ"], 90.0, 1, True),
            ("outside", -20.0, world_y * 0.22, 0.0, 0.0, 0, False),
        ):
            pawn.set_actor_location(u.Vector(x, y, feet + half), False, True)
            pc.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=yaw))
            hud.call_method("UpdateMinimap", (0.1,))
            actual_floor = floor_widget.get_active_widget_index()
            actual_shown = marker.get_visibility() != u.SlateVisibility.COLLAPSED
            transform = marker.get_editor_property("render_transform")
            translation = transform.get_editor_property("translation")
            turn = transform.get_editor_property("angle")
            if actual_floor != expected_floor or actual_shown != shown:
                raise RuntimeError(f"Minimap {name}: expected floor/marker {expected_floor}/{shown}, got {actual_floor}/{actual_shown}")
            if shown and (math.hypot(translation.x - x * ratio, translation.y - y * ratio) > 0.05 or angle(turn, yaw + 90) > 0.05):
                raise RuntimeError(f"Minimap {name}: marker transform {translation}, {turn} does not match the player")
            map_rows.append({"case": name, "floor": actual_floor, "marker": actual_shown,
                             "markerPixels": [translation.x, translation.y], "angle": turn})
        pawn.set_actor_location(previous_pose, False, True)
        result["minimap"] = map_rows
        u.log("LUNDEN_UI_TEST minimap " + json.dumps(map_rows))

        menu.get_editor_property("SensSlider").get_editor_property("on_value_changed").broadcast(SENSITIVITY)
        click("BtnInvert")
        for i, row in enumerate(EXTENSIONS["volumes"]):
            if row["key"] in ("audio.master", "audio.music"):
                menu.get_editor_property(f"VolumeSlider{i}").get_editor_property("on_value_changed").broadcast(
                    MASTER if row["key"] == "audio.master" else MUSIC)
        yield from frames(2)
        look = state["pawn"].get_editor_property("LookDegrees")
        invert = state["input"].has_mapping_context(u.load_object(None, IMC_INVERT))
        stored = {k: setting(k) for k in ("graphics.mode", "graphics.quality", "graphics.fps", "graphics.resolution", "graphics.window", "hud.fps", "hud.map", "mouse.sensitivity",
                                          "mouse.invertY", "audio.master", "audio.music", "audio.effects")}
        result["settings"] = {"qualityBefore": before, "qualityAfterOneClick": after_click, "quality": quality,
                              "resolution": [resolution.x, resolution.y], "windowMode": str(window_mode),
                              "desktopResolution": [desktop_after_click.x, desktop_after_click.y],
                              "fpsVisibility": fps_visible,
                              "showFps": hud.get_editor_property("ShowFps"), "lookDegrees": look, "invertContext": invert,
                              "saved": stored, "labels": labels()}
        u.log(f"LUNDEN_UI_TEST settings {json.dumps(result['settings'], ensure_ascii=False)}")
        problems = []
        if quality != 1 or stored["graphics.quality"] != "1" or stored["graphics.mode"] != "manual" or stored["graphics.fps"] != "30":
            problems.append("the manual level Låg and the 30 FPS target were not kept")
        if stored["graphics.resolution"] != f"{resolution.x}x{resolution.y}":
            problems.append("the resolution was not saved as applied")
        if stored["hud.fps"] != "false" or "COLLAPSED" not in fps_visible.upper() or hud.get_editor_property("ShowFps"):
            problems.append("the frame rate did not hide")
        if stored["hud.map"] != "true" or not hud.get_editor_property("ShowMap"):
            problems.append("the minimap visibility was not saved")
        if abs(look - BASE_LOOK * SENSITIVITY) > 1e-6 or abs(float(stored["mouse.sensitivity"]) - SENSITIVITY) > 1e-6:
            problems.append(f"mouse speed {look} (want {BASE_LOOK * SENSITIVITY})")
        if stored["mouse.invertY"] != "true" or not invert:
            problems.append("the inverted mouse is not on")
        if abs(float(stored["audio.master"]) - MASTER) > 1e-6 or abs(float(stored["audio.music"]) - MUSIC) > 1e-6 \
                or stored["audio.effects"] != "missing":
            problems.append("the volumes were not saved")
        if problems:
            raise RuntimeError("Settings: " + "; ".join(problems))
        menu.call_method("Close")
        yield from frames(3)
        yield from tap_key("K")
        check_map("keyHidesSavedMap", False, "true")
        yield from stop()

        # Restart: the editor's own values are moved away first, so only the save can bring them back
        gus.set_overall_scalability_level(4)
        other_size = (800, 600) if (resolution.x, resolution.y) == (1024, 768) else (1024, 768)
        gus.set_screen_resolution(u.IntPoint(*other_size))
        gus.set_fullscreen_mode(u.WindowMode.WINDOWED_FULLSCREEN)  # #3136: only the save brings Fönster back
        gus.set_v_sync_enabled(False)  # #3317: only ApplyGraphics brings the frame cap back
        gus.apply_settings(False)
        yield from session()
        pawn, hud = state["pawn"], state["hud"]
        check_map("restartRestoresSavedMap", True, "true")
        result["mapShortcut"] = map_shortcut
        u.log("LUNDEN_UI_TEST mapShortcut " + json.dumps(map_shortcut))
        desktop_after_restart = gus.get_desktop_resolution()
        back = {"quality": gus.get_overall_scalability_level(), "autoOn": hud.get_editor_property("AutoOn"),
                "autoBudget": hud.get_editor_property("AutoBudget"), "resolution": [gus.get_screen_resolution().x,
                gus.get_screen_resolution().y], "lookDegrees": pawn.get_editor_property("LookDegrees"),
                "windowMode": str(gus.get_fullscreen_mode()), "vsync": gus.is_v_sync_enabled(),
                "desktopResolution": [desktop_after_restart.x, desktop_after_restart.y],
                "invertContext": state["input"].has_mapping_context(u.load_object(None, IMC_INVERT)),
                "showMap": hud.get_editor_property("ShowMap"),
                "showFps": hud.get_editor_property("ShowFps"), "fpsVisibility": str(hud.get_editor_property("Fps").get_visibility()),
                "name": save_lib.call_method("GetPlayerName", (state["game"],))}
        state["menu"].call_method("Open", (False,))
        state["menu"].call_method("ShowSettings")
        back["labels"] = labels()
        state["menu"].call_method("Close")
        result["restart"] = back
        u.log(f"LUNDEN_UI_TEST restart {json.dumps(back, ensure_ascii=False)}")
        want = dict(result["settings"])
        # #3281: PIE reports its viewport as the desktop, and the second session's viewport need not be the first one's
        # (a run saw 355x221 then 853x640, another 492x370 then 853x640); there the window cannot take the saved size.
        # On another desktop: the save still holds the saved size and Fönster, and the button names the size in use.
        if back["desktopResolution"] != want["desktopResolution"] and "WINDOWED:" in want["windowMode"].upper():
            kept = setting("graphics.resolution"), setting("graphics.window")
            saved = want["saved"]["graphics.resolution"], want["saved"]["graphics.window"]
            result["restartOtherDesktop"] = {"saved": saved, "kept": kept, "desktop": back["desktopResolution"], "applied": back["resolution"]}
            if kept != saved:
                raise RuntimeError(f"The restart changed the saved window {saved} to {kept}")
            want["resolution"] = back["resolution"]
            want["labels"] = dict(want["labels"], BtnResolutionLabel=f"Upplösning: {back['resolution'][0]}x{back['resolution'][1]}")
        if back["quality"] != want["quality"] or back["resolution"] != want["resolution"] \
                or abs(back["lookDegrees"] - want["lookDegrees"]) > 1e-6 or not back["invertContext"] or back["showFps"] \
                or not back["showMap"] or back["name"] != NAME or back["labels"] != want["labels"] or back["autoOn"] \
                or abs(back["autoBudget"] - 1 / 30) > 1e-9 or back["windowMode"] != want["windowMode"] or not back["vsync"]:
            raise RuntimeError(f"Settings after the restart: {back}, want {want}")
        yield from stop()
        (SAVED / "ui-result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_UI_TEST_OK")
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
        settings_gus.set_overall_scalability_level(original_level)
        settings_gus.set_v_sync_enabled(original_vsync)
        settings_gus.set_fullscreen_mode(original_window_mode)
