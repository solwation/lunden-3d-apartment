"""#3068: a taped drawing's reading panel and the paper ball it becomes when thrown away (main.js showPoster /
throwPoster, src/paperball.js), in PIE on L_Lunden.

1. In Sovrum 3 E at the desk starts the drawing mode; a picture is drawn, T takes it and E tapes it on a wall.
2. E on the taped drawing opens its reading panel: the picture, "Ritad <day> <month> <hh:mm>", UI-only input.
3. "Släng" (S) closes the panel, removes the drawing (and sends the web's DELETE) and spawns a paper ball: it crumples
   in front of the eye for 0.6 s, then flies along the view, bounces on the floor (at most three times) and lies there.
   Its last second of DRAWING.ballSeconds shrinks it away.
4. A second drawing: "Ta ner" (T) brings it into the view; taped up again, × (E) only closes the panel.
The drawing bridge is a private temporary folder (no launcher, no Worker): the DELETE is the request file the launcher
would send. Copy to Content/Python and run with filter Editor.Python.Lunden.test_paper_balls (-WithRhi for pictures).
"""

import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
import time

import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  (#2620: the player camera's FOV is vertical)
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

VIEWER = "/Game/Lunden/Drawings/BPC_LundenDrawings.BPC_LundenDrawings_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
STATS_WIDGET = "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C"
UI = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
FIGURE = "/Game/Lunden/Drawings/BP_LundenDrawing.BP_LundenDrawing_C"
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
capture_enabled = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
u.AutomationScheduler.set_latent_command_timeout(400)
STAND = u.Vector(150, 200, 325 + 100)  # Sovrum 3 on level 1, south of the desk (test_drawings.py)
DESK = u.Vector(193.0, 85.5, 401.2)  # drawing_hand.DESK
FLOOR = 325.0  # LEVELS[1].floor
HOUSE = [((180, 520), (180, 300)), ((180, 300), (460, 300)), ((460, 300), (460, 520)), ((140, 520), (720, 520)),
         ((150, 310), (320, 170)), ((320, 170), (490, 310)), ((290, 520), (290, 420)), ((290, 420), (350, 420)),
         ((350, 420), (350, 520)), ((640, 110), (700, 110)), ((670, 80), (670, 140)), ((628, 70), (712, 150)),
         ((628, 150), (712, 70))]  # test_drawings.py: a house, its roof, a door and a sun


@u.AutomationScheduler.add_latent_command
def run():
    result = {"checks": []}
    out = project / "Saved" / "PaperBalls3068"
    out.mkdir(parents=True, exist_ok=True)
    bridge = Path(tempfile.mkdtemp(prefix="lunden-paper-"))
    original = save_isolation.isolate()
    deadline = time.monotonic() + 360
    state = {}

    def wait():
        if time.monotonic() > deadline:
            raise RuntimeError("The paper ball test timed out")
        yield

    def seconds(duration):
        game = state["game"]
        end = u.GameplayStatics.get_time_seconds(game) + duration
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait()

    def check(label, ok, **details):
        result["checks"].append({"check": label, "ok": bool(ok), **details})
        if not ok:
            raise RuntimeError(f"{label}: {details}")

    def stats(label, drawn, posted, thrown):
        component = state["pc"].get_component_by_class(u.load_class(None, STATS))
        saved = component.call_method("LoadStats")
        counters = {str(key): int(value) for key, value in saved.get_editor_property("Counters").items()}
        actual = {key: counters.get(key, 0) for key in ("drawn", "posted", "thrown")}
        check(label, actual == dict(drawn=drawn, posted=posted, thrown=thrown), counters=actual)

    def press(key="E"):
        pc, game = state["pc"], state["game"]
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(0.3)

    def aim(yaw, pitch):
        pawn = state["pawn"]
        pawn.set_actor_location(STAND, False, True)
        pawn.character_movement.stop_movement_immediately()
        state["pc"].set_control_rotation(u.Rotator(roll=0, pitch=pitch, yaw=yaw))

    def aim_at(point):
        eye = state["pc"].player_camera_manager.get_camera_location()
        look = u.MathLibrary.find_look_at_rotation(eye, point)
        aim(look.yaw, look.pitch)

    def picture(file):
        if not capture_enabled:
            return
        target = out / (file + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(state["game"], target, state["pc"])
        while not target.is_file():
            yield from wait()
        result.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    def picture_ui(file):
        """The editor's shot with the UI (the reading panel is a widget; the native capture has none)."""
        if not capture_enabled:
            return
        shots = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Screenshots/WindowsEditor"
        before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
        u.SystemLibrary.execute_console_command(state["game"], "shot showui", state["pc"])
        new = []
        for _ in range(120):
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                break
            yield from wait()
        yield from wait()
        if new:
            (out / (file + ".png")).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

    def low_capture(eye, look_at, file):
        """test_drawings.capture: a scene capture from any eye (here 12 cm over the floor), the player hidden."""
        if not capture_enabled:
            return
        game = state["game"]
        actor = next(a for a in u.GameplayStatics.get_all_actors_of_class(game, u.SceneCapture2D) if a.actor_has_tag("test:3068-camera"))
        actor.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, look_at), False, True)
        comp = actor.capture_component2d
        target = u.RenderingLibrary.create_render_target2d(game, 1014, 630, u.TextureRenderTargetFormat.RTF_RGBA8)
        target.set_editor_property("target_gamma", 2.2)
        camera = state["pc"].player_camera_manager
        for field, value in {"texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                             "fov_angle": player_view.capture_fov(camera, target), "always_persist_rendering_state": True,
                             "hidden_actors": [actor, state["pawn"], *state["pawn"].get_attached_actors(True, True)]}.items():
            comp.set_editor_property(field, value)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(24):
            comp.capture_scene()
        u.RenderingLibrary.export_render_target(game, target, str(out), file + ".png")
        result.setdefault("lowViews", {})[file] = {"eye": [eye.x, eye.y, eye.z], "at": [look_at.x, look_at.y, look_at.z]}
        yield from seconds(0.1)

    def figures():
        return [a for a in u.GameplayStatics.get_all_actors_of_class(state["game"], u.load_class(None, FIGURE))
                if a.get_editor_property("SourceImage") and not a.get_editor_property("hidden")]

    def tape_new(label, prior_drawn, prior_posted, prior_thrown):
        """E at the desk, a picture, T, and E on the first valid wall spot round Sovrum 3."""
        viewer = state["viewer"]
        aim(-90, 0)
        yield from seconds(0.3)
        aim_at(DESK)
        yield from seconds(0.3)
        yield from press()
        check(label + ": E at the desk starts the drawing mode", viewer.get_editor_property("Drawing"))
        yield from seconds(0.3)
        viewer.call_method("ClearDesk", (False,))
        for a, b in HOUSE:
            viewer.call_method("Stroke", (u.Vector2D(*a), u.Vector2D(*b)))
        stats(label + ": strokes are pending while the panel is open", prior_drawn, prior_posted, prior_thrown)
        yield from act(viewer.get_editor_property("DrawPanel"), 11)
        check(label + ": T takes the sheet", viewer.get_editor_property("Holding"))
        stats(label + ": taking the changed paper commits one draw", prior_drawn + 1, prior_posted, prior_thrown)
        yield from seconds(0.3)
        drawing = viewer.get_editor_property("HeldId")
        aim(90, -85)
        yield from seconds(0.3)
        yield from press()
        check(label + ": an invalid surface leaves the sheet in hand", viewer.get_editor_property("Holding"))
        stats(label + ": the failed placement does not count", prior_drawn + 1, prior_posted, prior_thrown)
        for yaw in state.get("yaws", [90, 75, 105, 60, 120] + list(range(0, 360, 15))):  # (the south wall first: the
            # ball comes back off it onto the open floor, not under the bunk bed)
            aim(yaw, 0)
            yield from seconds(0.15)
            answer = viewer.call_method("FindSpot")
            if (answer[0] if isinstance(answer, tuple) else answer) is True:
                state["yaws"] = [yaw]
                break
        else:
            raise RuntimeError("No wall spot round Sovrum 3")
        yield from press()
        check(label + ": E on the wall tapes it up", not viewer.get_editor_property("Holding")
              and drawing in viewer.get_editor_property("Drawings"), yaw=state["yaws"][0])
        stats(label + ": successful tape saves the replacement paper and counts the poster",
              prior_drawn + 2, prior_posted + 1, prior_thrown)
        figure = viewer.get_editor_property("Drawings")[drawing]
        at, up = figure.get_actor_location(), figure.get_actor_up_vector()
        result.setdefault("taped", []).append({"at": [at.x, at.y, at.z], "normal": [up.x, up.y, up.z]})
        return drawing

    def open_panel(label, drawing):
        viewer = state["viewer"]
        figure = viewer.get_editor_property("Drawings")[drawing]
        aim_at(figure.get_actor_location())
        yield from seconds(0.3)
        yield from press()
        yield from seconds(0.2)
        panel = viewer.get_editor_property("PosterPanel")
        when = str(panel.get_editor_property("WhenBox").get_content().get_text()) if panel else ""
        check(label + ": E on the taped drawing opens its reading panel",
              viewer.get_editor_property("Viewing") == drawing and panel and panel.is_in_viewport()
              and state["pc"].get_editor_property("bShowMouseCursor"), when=when)
        return panel, when

    def act(panel, action):
        panel.set_editor_property("Action", action)
        yield from seconds(0.15)

    def deletes():
        found = []
        for f in sorted(bridge.glob("drawing-request-*.csv")):
            text = f.read_text(encoding="utf-8", errors="replace")
            if "delete" in text:
                found.append(text.strip()[:200])
        return found

    if capture_enabled:  # the pictures in daylight (the web's ?time=13), as test_drawings.py
        sky, = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")
        for field, value in {"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0}.items():
            sky.set_editor_property(field, value)
        preview = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        preview.tags = [u.Name("test:3068-camera")]  # (a low eye beside the ball: a player's eye cannot get that low)
        preview.capture_component2d.set_editor_property("capture_every_frame", False)
        preview.capture_component2d.set_editor_property("capture_on_movement", False)
    try:
        levels.editor_request_begin_play()
        viewer_class = u.load_class(None, VIEWER)
        while True:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pc and pawn and pc.get_component_by_class(viewer_class):
                break
            yield from wait()
        viewer = pc.get_component_by_class(viewer_class)
        viewer.call_method("Configure", ("-LundenDrawingsBridge=" + bridge.as_posix(),))  # (no timer: requests stay files)
        state.update(game=game, pawn=pawn, pc=pc, viewer=viewer)
        if capture_enabled:
            u.SystemLibrary.execute_console_command(game, "viewmode lit", pc)
        yield from seconds(1.0)

        aim(-90, 0)
        yield from seconds(0.3)
        aim_at(DESK)
        yield from seconds(0.3)
        yield from press()
        check("E opens the clean desk", viewer.get_editor_property("Drawing"))
        yield from act(viewer.get_editor_property("DrawPanel"), 12)
        stats("opening and closing an unchanged sheet does not count", 0, 0, 0)

        # 1-3: tape up, read, throw away
        first = yield from tape_new("first", 0, 0, 0)
        remote = bridge / "drawing-paper-remote.png"
        source = viewer.get_editor_property("Drawings")[first].get_editor_property("SourceImage")
        shutil.copyfile(source, remote)
        gets = viewer.get_editor_property("PaperGets")
        viewer.call_method("ApplyPaper", (["paper", remote.name, str(int(time.time() * 1000) + 60_000)],))
        check("a newer shared paper is applied", viewer.get_editor_property("PaperGets") == gets + 1)
        stats("receiving shared paper does not count", 2, 1, 0)
        panel, when = yield from open_panel("first", first)
        local = time.localtime(int(viewer.get_editor_property("Drawings")[first].get_editor_property("TapeSeed")) / 1000)
        months = "jan feb mar apr maj jun jul aug sep okt nov dec".split()
        expected = f"Ritad {local.tm_mday} {months[local.tm_mon - 1]} {local.tm_hour:02d}:{local.tm_min:02d}"
        check("the panel says when it was drawn, as main.js drawnAt", when == expected, when=when, expected=expected)
        stats("opening the poster does not count", 2, 1, 0)
        yield from picture_ui("poster-panel")
        eye = pc.player_camera_manager.get_camera_location()
        result["eye"] = [eye.x, eye.y, eye.z]
        before = viewer.get_editor_property("DeleteCount")
        yield from act(panel, 1)  # "Släng" (S)
        stats("Släng counts one throw", 2, 1, 1)
        ball = viewer.get_editor_property("LastBall")
        check("Släng closes the panel and gives the input back", viewer.get_editor_property("Viewing") == ""
              and not panel.is_in_viewport() and not pc.get_editor_property("bShowMouseCursor"))
        check("Släng takes the drawing off the wall for everyone (DELETE)", first not in viewer.get_editor_property("Drawings")
              and viewer.get_editor_property("DeleteCount") == before + 1 and any(first in d for d in deletes()),
              deletes=deletes())
        check("Släng crumples a paper ball in front of the eye", ball is not None and ball.get_editor_property("Phase") == 0
              and ball.get_attach_parent_actor() == pc.player_camera_manager, phase=ball.get_editor_property("Phase") if ball else None)
        yield from seconds(0.1)  # t = 0.25 s, as the web picture
        yield from picture("crumple")
        crumpling = ball.get_editor_property("Phase") == 0
        yield from seconds(0.5)
        start = ball.get_actor_location()
        check("after 0.6 s the ball flies (off the hand)", crumpling and ball.get_editor_property("Phase") >= 1
              and ball.get_attach_parent_actor() is None, at=[start.x, start.y, start.z])
        track = []
        for _ in range(80):
            yield from seconds(0.05)
            p = ball.get_actor_location()
            track.append([round(p.x, 1), round(p.y, 1), round(p.z, 1), ball.get_editor_property("Bounces")])
            if ball.get_editor_property("Phase") == 2:
                break
        rest = ball.get_actor_location()
        result["track"] = track
        check("it bounces on the floor (at most three times) and lies there", ball.get_editor_property("Phase") == 2
              and 1 <= ball.get_editor_property("Bounces") <= 3 and abs(rest.z - (FLOOR + 3.6)) < 6,
              bounces=ball.get_editor_property("Bounces"), rest=[rest.x, rest.y, rest.z])
        thrown = math.hypot(rest.x - start.x, rest.y - start.y)
        ahead = u.MathLibrary.get_forward_vector(pc.player_camera_manager.get_camera_rotation())
        back = (rest.x - start.x) * ahead.x + (rest.y - start.y) * ahead.y < 0
        check("thrown at the wall it was read on, it comes back off it into the room (0.35 of the speed)",
              thrown > 30 and back, cm=round(thrown, 1))
        result["rest"] = [rest.x, rest.y, rest.z]
        part = ball.get_editor_property("Ball")
        origin, extent = ball.get_actor_bounds(False)
        result["restBall"] = {"bounds": [origin.x, origin.y, origin.z, extent.x, extent.y, extent.z],
                              "scale": part.get_editor_property("relative_scale3d").x, "unit": ball.get_editor_property("UnitScale"),
                              "visible": part.is_visible(), "hidden": ball.is_hidden_ed() if hasattr(ball, "is_hidden_ed") else None,
                              "mesh": str(part.get_editor_property("static_mesh").get_name()) if part.get_editor_property("static_mesh") else None}
        result["floorViews"] = {}
        for name, dx, dy in (("ball-on-floor", 110, 0), ("ball-on-floor-south", 0, 120), ("ball-on-floor-se", 80, 90)):
            pawn.set_actor_location(u.Vector(rest.x + dx, rest.y + dy, STAND.z), False, True)  # (beside it: not our body)
            yield from seconds(0.3)
            eye2 = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye2, rest))
            yield from seconds(0.3)
            hit = u.SystemLibrary.line_trace_single_by_profile(state["game"], eye2, rest, "Pawn", False,
                                                    [pawn, ball], u.DrawDebugTrace.NONE, True)
            result["floorViews"][name] = {"eye": [eye2.x, eye2.y, eye2.z], "clear": hit is None,
                                          "blocker": str(hit.to_tuple()[9].get_name()) if hit else None}
            yield from picture(name)
        yield from low_capture(u.Vector(rest.x + 70, rest.y + 25, FLOOR + 12), rest, "ball-on-floor-low")
        ball.set_editor_property("Age", 179.4)
        yield from seconds(0.3)
        scale = ball.get_editor_property("Ball").get_editor_property("relative_scale3d").x / max(ball.get_editor_property("UnitScale"), 1e-6)
        check("its last second shrinks it away", 0.2 < scale < 0.9, scale=round(scale, 3))
        yield from seconds(0.6)
        gone = viewer.get_editor_property("LastBall")
        check("after DRAWING.ballSeconds it is gone", gone is None or not u.SystemLibrary.is_valid(gone))

        # 4: take down and close
        second = yield from tape_new("second", 2, 1, 1)
        panel, _ = yield from open_panel("second", second)
        yield from act(panel, 2)  # "Ta ner" (T)
        check("Ta ner brings the drawing into the view", viewer.get_editor_property("Holding")
              and viewer.get_editor_property("HeldId") == second and viewer.get_editor_property("Viewing") == "")
        stats("taking a poster down does not count", 4, 2, 1)
        aim(state["yaws"][0], 0)
        yield from seconds(0.2)
        yield from press()
        check("taped up again", second in viewer.get_editor_property("Drawings"))
        stats("taping the same poster again counts a fresh placement", 4, 3, 1)
        panel, _ = yield from open_panel("third", second)
        deleted = len(deletes())
        yield from act(panel, 3)  # × (E)
        check("× only closes the panel", viewer.get_editor_property("Viewing") == "" and not panel.is_in_viewport()
              and second in viewer.get_editor_property("Drawings") and len(deletes()) == deleted)
        stats("closing the poster does not count", 4, 3, 1)

        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait()
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            if pc and pc.get_component_by_class(viewer_class):
                break
            yield from wait()
        state.update(game=game, pc=pc)
        yield from seconds(1)
        stats("the three counters are restored after restarting PIE", 4, 3, 1)

        menu = pc.get_component_by_class(u.load_class(None, UI)).get_editor_property("Menu")
        menu.call_method("Open", (False,))
        for _ in range(4):
            yield from wait()
        menu.get_editor_property("ExtStats").get_editor_property("on_clicked").broadcast()
        widget_class = u.load_class(None, STATS_WIDGET)
        widget = None
        while not widget:
            yield from wait()
            widget = next((w for w in u.ObjectIterator(widget_class)
                           if w.get_world() == game and w.is_in_viewport()), None)
        rows = str(widget.get_editor_property("Rows").get_content().get_text()).splitlines()
        expected = ["Teckningar uppsatta   3", "Teckningar slängda   1", "Teckningar ritade   4"]
        check("the statistics menu displays the saved counters", all(row in rows for row in expected),
              rows=[row for row in rows if row.startswith("Teckningar")])
        widget.get_editor_property("Rows").get_parent().scroll_to_end()
        for _ in range(30):
            yield from wait()
        yield from picture_ui("drawing-stats")
        u.log("LUNDEN_PAPER_BALLS_OK " + json.dumps(result["checks"], ensure_ascii=False))
    finally:
        try:
            if editor.get_game_world():
                levels.editor_request_end_play()
                while editor.get_game_world():
                    yield from wait()
        finally:
            original.restore()
            for a in u.GameplayStatics.get_all_actors_with_tag(world, "test:3068-camera"):
                a.destroy_actor()
            shutil.rmtree(bridge, ignore_errors=True)
            (out / "result.json").write_text(json.dumps(result, indent=2, default=str, ensure_ascii=False) + "\n", encoding="utf-8")
