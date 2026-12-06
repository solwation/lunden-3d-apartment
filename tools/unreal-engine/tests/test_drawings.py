"""Loopback-only stock PIE drawing lifecycle for #2340.

The launcher fixture starts the real DrawingBridge and local cloudflare/dev.mjs, then runs
this test with the bridge argument and LUNDEN_DRAWINGS_TEST_URL set. The test only publishes
a short-lived synthetic image to that private Worker.
"""
import base64
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import zlib

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import player_view  # noqa: E402  #2620: the player camera's FOV is vertical
import save_isolation

VIEWER = "/Game/Lunden/Drawings/BPC_LundenDrawings.BPC_LundenDrawings_C"
FIGURE = "/Game/Lunden/Drawings/BP_LundenDrawing.BP_LundenDrawing_C"
MAP = "/Game/Lunden/Maps/L_Lunden"
ID = "pie-only-synthetic-drawing"
endpoint = urlsplit(os.environ.get("LUNDEN_DRAWINGS_TEST_URL", ""))
if endpoint.scheme != "http" or endpoint.hostname != "127.0.0.1" or not endpoint.port or (
        endpoint.path != "/" or endpoint.username or endpoint.query or endpoint.fragment):
    raise RuntimeError("The drawing automation fixture needs a private loopback Worker.")
URL = endpoint.geturl()


def png():
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    def pixel(x, y):
        if (x + y) % 18 <= 6 or abs(x - y) < 3:
            return bytes((35, 83, 171))
        return bytes((245, 237, 199))

    width, height = 80, 56
    rows = (b"\x00" + b"".join(pixel(x, y) for x in range(width)) for y in range(height))
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def worker(method, row=None):
    data = None if row is None else json.dumps(row).encode()
    request = Request(URL + "drawings/" + ID, data=data, method=method, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=4) as response:
        return json.load(response)


def web_vector(vector, scale=1):
    return [vector.x * scale, vector.z * scale, vector.y * scale]


def visible(world, drawing_class):
    return [actor for actor in u.GameplayStatics.get_all_actors_of_class(world, drawing_class)
            if actor.get_editor_property("SourceImage")]


def wait_for(predicate, seconds, label):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        yield
    raise RuntimeError("Timed out waiting for " + label)


def distance(a, b):
    return math.dist(web_vector(a), web_vector(b))


def capture(world, look, eye, path):
    actor = next(actor for actor in u.GameplayStatics.get_all_actors_of_class(world, u.SceneCapture2D)
                 if actor.actor_has_tag("test:2340-camera"))
    actor.set_actor_location_and_rotation(eye, look, False, True)
    comp = actor.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(world, 800, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    camera = u.GameplayStatics.get_player_camera_manager(world, 0)
    for field, value in {
        "texture_target": target, "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
        "fov_angle": player_view.capture_fov(camera, target), "always_persist_rendering_state": True,
        "override_custom_near_clipping_plane": True, "custom_near_clipping_plane": 28.0,
        "hidden_actors": [actor, pawn, *pawn.get_attached_actors(True, True)],
    }.items():
        comp.set_editor_property(field, value)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    u.RenderingLibrary.export_render_target(world, target, str(path.parent), path.name)
    actor.destroy_actor()
    if not path.is_file():
        raise RuntimeError(f"No native capture at {path}")


u.AutomationScheduler.set_latent_command_timeout(180)


@u.AutomationScheduler.add_latent_command
def run():
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not source_world:
        raise RuntimeError("Compose L_Lunden first")
    drawing_class = u.load_class(None, FIGURE)
    viewer_class = u.load_class(None, VIEWER)
    if not drawing_class or not viewer_class:
        raise RuntimeError("Build the drawing packages first")
    capture_file = os.environ.get("LUNDEN_DRAWINGS_TEST_CAPTURE")
    if capture_file:
        sky, = u.GameplayStatics.get_all_actors_with_tag(source_world, "lunden:sky")
        for field, value in {"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0}.items():
            sky.set_editor_property(field, value)
        preview = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        preview.tags = [u.Name("test:2340-camera")]
        preview.capture_component2d.set_editor_property("capture_every_frame", False)
        preview.capture_component2d.set_editor_property("capture_on_movement", False)
    isolated = save_isolation.isolate()
    evidence = {}

    def begin():
        levels.editor_request_begin_play()
        world = yield from wait_for(editor.get_game_world, 35, "the native PIE world")
        controller = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 35, "the player")
        if not controller.get_component_by_class(viewer_class):
            raise RuntimeError("The production player controller does not have the drawing viewer")
        return world

    try:
        world = yield from begin()
        camera = u.GameplayStatics.get_player_camera_manager(world, 0)
        eye = camera.get_camera_location()
        look = camera.get_camera_rotation()
        forward = u.MathLibrary.get_forward_vector(look)
        right = u.MathLibrary.get_right_vector(look)
        location = eye + forward * 78
        normal = u.Vector(-forward.x, -forward.y, -forward.z)
        now = int(time.time() * 1000)
        item = {"surface": "wall", "level": 0, "pos": web_vector(location, .01),
                "normal": web_vector(normal), "rot": .1, "time": now, "updated": now, "image": png()}
        accepted = worker("PUT", item)
        shown = yield from wait_for(lambda: visible(world, drawing_class), 30, "the imported drawing")
        if len(shown) != 1 or distance(shown[0].get_actor_location(), location) > .1:
            raise RuntimeError("Placement differs from the shared position")
        evidence["initialPositionCm"] = web_vector(shown[0].get_actor_location())
        if capture_file:
            capture(world, look, eye, Path(capture_file))
        changed = location + right * 18
        worker("PUT", {**item, "pos": web_vector(changed, .01), "updated": now + 1})
        moved = yield from wait_for(lambda: [actor for actor in visible(world, drawing_class)
                                             if distance(actor.get_actor_location(), changed) <= .1], 30, "the web move")
        if moved[0] != shown[0]:
            raise RuntimeError("Moving the drawing recreated its actor")
        evidence["movedPositionCm"] = web_vector(moved[0].get_actor_location())
        levels.editor_request_end_play()
        yield from wait_for(lambda: not editor.get_game_world(), 30, "the first PIE exit")

        world = yield from begin()
        restored = yield from wait_for(lambda: visible(world, drawing_class), 30, "the same drawing after PIE restart")
        if len(restored) != 1 or distance(restored[0].get_actor_location(), changed) > .1:
            raise RuntimeError("The latest placement was not restored")
        worker("DELETE")
        yield from wait_for(lambda: not visible(world, drawing_class), 30, "removal in the native client")
        evidence.update({"registeredByProductionPlayer": True, "workerRevision": accepted["revision"], "removed": True})
        u.log("LUNDEN_DRAWINGS_PIE_OK " + json.dumps(evidence))
    finally:
        try:
            worker("DELETE")
        finally:
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(isolated, editor)
