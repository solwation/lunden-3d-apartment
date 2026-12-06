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


def capture(world, look, eye, path, keep=False):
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
    if not keep:
        actor.destroy_actor()
    if not path.is_file():
        raise RuntimeError(f"No native capture at {path}")


# #2637: the player's own use -------------------------------------------------------------------------------------
STAND = u.Vector(150, 200, 325 + 100)  # Sovrum 3 on level 1 (src/config.js LEVELS[1].floor 3.25 m), south of the desk
DESK = u.Vector(193.0, 85.5, 401.2)  # build_drawings.py / drawing_hand.DESK


def controller_viewer(world, viewer_class):
    return u.GameplayStatics.get_player_controller(world, 0).get_component_by_class(viewer_class)


def frames(n=6):
    for _ in range(n):
        yield


def aim(world, yaw, pitch):
    pawn = u.GameplayStatics.get_player_character(world, 0)
    pawn.set_actor_location(STAND, False, True)
    u.GameplayStatics.get_player_controller(world, 0).set_control_rotation(u.Rotator(roll=0, pitch=pitch, yaw=yaw))


def aim_at(world, point):
    eye = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location()
    look = u.MathLibrary.find_look_at_rotation(eye, point)
    aim(world, look.yaw, look.pitch)


def listed():
    with urlopen(URL + "drawings", timeout=4) as response:
        return {row["id"]: row for row in json.load(response)}


def image_bytes(drawing_id):
    try:
        with urlopen(URL + "drawings/" + drawing_id, timeout=4) as response:
            return response.headers.get("Content-Type"), response.read()
    except Exception:
        return None, None


def use(viewer):
    result = viewer.call_method("TryUse")
    return bool(result[0] if isinstance(result, tuple) else result)


def player_phase(world, viewer, capture_file):
    """Take the desk sheet, tape it up, take it down and move it, then throw a second one away (#2637)."""
    out = {}
    aim(world, -90, 0)
    yield from frames()
    aim_at(world, DESK)
    yield from frames()
    if not use(viewer) or not viewer.get_editor_property("Holding"):
        raise RuntimeError("E at the desk did not take the sheet")
    first = viewer.get_editor_property("HeldId")
    spots, looks = [], []
    for complex_trace, pitch in ((True, 0), (True, -8), (True, 8)):
        for yaw in range(0, 360, 15):
            aim(world, yaw, pitch)
            yield from frames(3)
            answer = viewer.call_method("FindSpot")
            if isinstance(answer, tuple):
                answer = answer[0]
            comp = viewer.get_editor_property("HitComponent")
            looks.append((complex_trace, yaw, pitch, repr(answer), round(viewer.get_editor_property("HitDistance"), 1),
                          str(viewer.get_editor_property("Normal")), comp.get_path_name() if comp else None,
                          str(viewer.get_editor_property("Ahead"))))
            if answer is True and complex_trace:
                spots.append((yaw, pitch, viewer.get_editor_property("Spot")))
    u.log("LUNDEN_DRAWINGS_LOOKS " + json.dumps(looks[:6]))
    if len(spots) < 2:
        raise RuntimeError(f"Only {len(spots)} valid wall spots round Sovrum 3")
    a = spots[0]
    b = next(s for s in spots if abs(((s[0] - a[0] + 180) % 360) - 180) >= 45 or s[1] != a[1])
    out["validSpots"] = len(spots)
    out["rejectedProbe"] = (360 // 15) * 3 - len(spots)
    aim(world, a[0], a[1])
    yield from frames(3)
    if not use(viewer) or viewer.get_editor_property("Holding"):
        raise RuntimeError("E on the wall did not tape the sheet up")
    try:
        row = yield from wait_for(lambda: listed().get(first), 20, "the taped sheet on the Worker")
    except RuntimeError:
        bridge = Path(viewer.get_editor_property("BridgePath"))
        files = {f.name: f.stat().st_size for f in bridge.iterdir()} if bridge.is_dir() else {}
        replies = {f.name: f.read_text(encoding="utf-8", errors="replace")[:600] for f in bridge.glob("drawing-response-*.csv")}
        u.log("LUNDEN_DRAWINGS_BRIDGE " + json.dumps({"path": str(bridge), "files": files, "replies": replies,
                                                       "puts": viewer.get_editor_property("PutCount")}))
        raise
    kind, data = image_bytes(first)
    if kind != "image/png" or not data or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError(f"The taped sheet's image is not a PNG ({kind})")
    width, height = struct.unpack(">II", data[16:24])
    out["created"] = {"id": first, "revision": row["revision"], "pos": row["pos"], "normal": row["normal"],
                      "imageBytes": len(data), "imageSize": [width, height]}
    if (width, height) != (840, 594) or len(data) > 300 * 1024:
        raise RuntimeError(f"The sheet is {width}x{height}, {len(data)} bytes")
    if capture_file:
        eye = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location()
        look = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_rotation()
        capture(world, look, eye, Path(capture_file).with_name("native-taped-drawing.png"), keep=True)
    # move: take it down (it keeps its id) and tape it up at the second spot
    aim(world, a[0], a[1])
    yield from frames(3)
    if not use(viewer) or viewer.get_editor_property("HeldId") != first or not viewer.get_editor_property("Holding"):
        raise RuntimeError("E on the taped drawing did not take it down")
    aim(world, b[0], b[1])
    yield from frames(3)
    if not use(viewer):
        raise RuntimeError("E on the second wall did not tape the drawing up")
    moved = yield from wait_for(lambda: (listed().get(first) or {}).get("revision", 0) >= 2 and listed()[first], 20, "the move")
    if math.dist(moved["pos"], row["pos"]) < 0.2 or image_bytes(first)[1] != data:
        raise RuntimeError("The move did not change the place or changed the image")
    out["moved"] = {"revision": moved["revision"], "pos": moved["pos"], "normal": moved["normal"]}
    yield from frames(60)
    every = [x for x in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, FIGURE))]
    shown = [x for x in visible(world, u.load_class(None, FIGURE)) if math.dist(web_vector(x.get_actor_location(), .01), moved["pos"]) < .02]
    if len(shown) != 1:
        raise RuntimeError("The moved drawing is not shown once at its new place: " + json.dumps([
            [web_vector(x.get_actor_location(), .01), x.get_editor_property("SourceImage")[-60:], bool(x.get_editor_property("hidden")),
             x.get_actor_scale3d().x] for x in every]))
    if capture_file:
        eye = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location()
        look = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_rotation()
        capture(world, look, eye, Path(capture_file).with_name("native-moved-drawing.png"), keep=True)
    # remove: a second sheet, taped up, taken down and put back at the desk is thrown away for everyone
    aim_at(world, DESK)
    yield from frames(3)
    if not use(viewer):
        raise RuntimeError("E at the desk did not take a second sheet")
    second = viewer.get_editor_property("HeldId")
    aim(world, a[0], a[1])
    yield from frames(3)
    if not use(viewer):
        raise RuntimeError("The second sheet was not taped up")
    yield from wait_for(lambda: second in listed(), 20, "the second sheet on the Worker")
    yield from frames(3)
    if not use(viewer) or viewer.get_editor_property("HeldId") != second:
        raise RuntimeError("The second sheet did not come down")
    aim_at(world, DESK)
    yield from frames(3)
    if not use(viewer) or viewer.get_editor_property("Holding"):
        raise RuntimeError("E at the desk did not throw the second sheet away")
    yield from wait_for(lambda: second not in listed() and image_bytes(second)[1] is None, 20, "the removal on the Worker")
    out["removed"] = {"id": second, "puts": viewer.get_editor_property("PutCount"), "deletes": viewer.get_editor_property("DeleteCount")}
    keep = os.environ.get("LUNDEN_DRAWINGS_TEST_KEEP")
    if keep:
        Path(keep).write_text(json.dumps({"id": first, **moved}), encoding="utf-8")
    return out


u.AutomationScheduler.set_latent_command_timeout(420)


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
        evidence["player"] = yield from player_phase(world, controller_viewer(world, viewer_class), capture_file)
        u.log("LUNDEN_DRAWINGS_PIE_OK " + json.dumps(evidence))
    finally:
        try:
            worker("DELETE")
            if not os.environ.get("LUNDEN_DRAWINGS_TEST_KEEP"):
                for drawing_id in list(listed()):
                    if drawing_id.startswith("ue-"):
                        urlopen(Request(URL + "drawings/" + drawing_id, method="DELETE"), timeout=4).close()
        finally:
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(isolated, editor)
