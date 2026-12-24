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


def capture(world, look, eye, path, keep=False, size=(800, 600)):
    actor = next(actor for actor in u.GameplayStatics.get_all_actors_of_class(world, u.SceneCapture2D)
                 if actor.actor_has_tag("test:2340-camera"))
    actor.set_actor_location_and_rotation(eye, look, False, True)
    comp = actor.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(world, size[0], size[1], u.TextureRenderTargetFormat.RTF_RGBA8)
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
    if viewer.get_editor_property("Viewing"):  # #3068: E on a taped drawing opens its reading panel; "Ta ner" (T)
        viewer.get_editor_property("PosterPanel").set_editor_property("Action", 2)
        viewer.call_method("PosterTick")
    return bool(result[0] if isinstance(result, tuple) else result)


# #2854: a crayon picture (desk canvas pixels): a house, its roof, a door and a sun with rays
HOUSE = [((180, 520), (180, 300)), ((180, 300), (460, 300)), ((460, 300), (460, 520)), ((140, 520), (720, 520)),
         ((150, 310), (320, 170)), ((320, 170), (490, 310)), ((290, 520), (290, 420)), ((290, 420), (350, 420)),
         ((350, 420), (350, 520)), ((640, 110), (700, 110)), ((670, 80), (670, 140)), ((628, 70), (712, 150)),
         ((628, 150), (712, 70))]


def scribble(viewer, strokes=HOUSE):
    for a, b in strokes:
        viewer.call_method("Stroke", (u.Vector2D(*a), u.Vector2D(*b)))


def take_sheet(viewer, label):
    """E at the desk starts the drawing mode (#2854); a picture is drawn and T takes it into the view."""
    if not use(viewer) or not viewer.get_editor_property("Drawing"):
        raise RuntimeError(label + ": E at the desk did not start the drawing mode")
    yield from frames(3)
    viewer.call_method("ClearDesk", (False,))  # "Sudda allt": the earlier tests' paper is not part of this picture
    scribble(viewer)
    viewer.call_method("TakeDrawing")
    if viewer.get_editor_property("Drawing") or not viewer.get_editor_property("Holding"):
        raise RuntimeError(label + ": T did not take the drawing into the view")
    if not viewer.get_editor_property("DeskBlank"):
        raise RuntimeError(label + ": no fresh sheet was left on the desk")
    yield from frames(4)  # the view is back at the player's eyes from the next frame


def jpeg_size(data):
    """(width, height) from a JPEG's SOF segment."""
    at = 2
    while at + 9 < len(data) and data[at] == 0xFF:
        marker, size = data[at + 1], struct.unpack(">H", data[at + 2:at + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[at + 5:at + 9])
            return width, height
        at += 2 + size
    return None


def preview_phase(world, viewer, capture_file):
    """#2340: with a sheet in the hand, a see-through copy lies where E would tape it up (posters.js showGhost)."""
    out = {}
    ghost_material = "M_LundenDrawingGhost"
    controller = u.GameplayStatics.get_player_controller(world, 0)
    tasks = controller.get_component_by_class(u.load_class(None, "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"))
    full_text = "Det får inte plats fler teckningar – släng en först"

    def ghost():
        actor = viewer.get_editor_property("Ghost")
        shown = bool(actor) and not actor.get_editor_property("hidden")
        if shown != viewer.get_editor_property("PreviewShown"):
            raise RuntimeError("PreviewShown and the ghost's visibility disagree")
        return actor if shown else None

    def said():
        return sum(1 for line in tasks.get_editor_property("Said") if str(line) == full_text)

    def paper(actor):
        return actor.get_components_by_class(u.StaticMeshComponent)[0].get_material(0)

    def picture(actor):
        return paper(actor).get_texture_parameter_value("DrawingImage")

    def check(label):
        actor = ghost()
        if not actor:
            raise RuntimeError("No preview at a valid wall: " + label)
        spot, normal = viewer.get_editor_property("Spot"), viewer.get_editor_property("Normal")
        off = actor.get_actor_location() - spot
        lift = off.x * normal.x + off.y * normal.y + off.z * normal.z
        parent = paper(actor).get_editor_property("parent")
        held = picture(viewer.get_editor_property("HeldFigure"))
        if abs(lift - 0.9) > 0.05 or abs(off.length() - lift) > 0.05 or parent.get_name() != ghost_material \
                or picture(actor) != held or actor.get_actor_up_vector().dot(normal) < 0.999:
            raise RuntimeError(f"The {label} preview is wrong: lift {lift:.3f}, off {off.length():.3f}, {parent.get_name()}, "
                               f"picture {picture(actor)} held {held}")
        return {"lift": round(lift, 3), "location": web_vector(actor.get_actor_location(), .01)}

    aim_at(world, DESK)
    yield from frames()
    if ghost():
        raise RuntimeError("A preview with nothing in the hand")
    yield from take_sheet(viewer, "preview sheet")
    yield from frames()
    if ghost():
        raise RuntimeError("A preview at the desk")
    wall = None
    for yaw in range(0, 360, 15):
        aim(world, yaw, -8)
        yield from frames(3)
        if ghost() and viewer.get_editor_property("Surface") == "wall":
            wall = yaw
            break
    if wall is None:
        raise RuntimeError("No wall round Sovrum 3 shows a preview")
    out["wall"] = dict(check("new sheet"), yaw=wall)
    if said():
        raise RuntimeError("The full-wall text with room left")
    if capture_file:
        camera = u.GameplayStatics.get_player_camera_manager(world, 0)
        capture(world, camera.get_camera_rotation(), camera.get_camera_location(),
                Path(capture_file).with_name("native-preview.png"), keep=True)
    # a full wall: no preview, the web's text on the badge line, and again while still aimed at
    limit = viewer.get_editor_property("MaxPosted")
    viewer.set_editor_property("MaxPosted", len(viewer.get_editor_property("Drawings")),
                               u.PropertyAccessChangeNotifyMode.NEVER)
    yield from frames(3)
    if ghost() or said() != 1:
        raise RuntimeError(f"A full wall shows a preview or says its text {said()} times")
    yield from seconds(3)
    out["fullSaid"] = said()
    viewer.set_editor_property("MaxPosted", limit, u.PropertyAccessChangeNotifyMode.NEVER)
    if out["fullSaid"] < 2:
        raise RuntimeError("The full-wall text was not kept up while aimed")
    yield from frames(3)
    check("sheet with room again")
    # E tapes it where the preview lay; taken down, the preview shows that picture; back at the desk it is gone
    if not use(viewer) or viewer.get_editor_property("Holding"):
        raise RuntimeError("E did not tape the previewed sheet up")
    yield from frames(3)
    if ghost():
        raise RuntimeError("The preview stayed after taping")
    if not use(viewer) or not viewer.get_editor_property("Holding"):
        raise RuntimeError("E did not take the previewed drawing down")
    yield from frames(3)
    out["takenDown"] = check("taken-down drawing")
    aim_at(world, DESK)
    yield from frames(3)
    use(viewer)
    yield from frames(3)
    if viewer.get_editor_property("Holding") or ghost():
        raise RuntimeError("The sheet or its preview did not leave the hand at the desk")
    return out


def player_phase(world, viewer, capture_file):
    """Take the desk sheet, tape it up, take it down and move it, then throw a second one away (#2637)."""
    out = {}
    aim(world, -90, 0)
    yield from frames()
    aim_at(world, DESK)
    yield from frames()
    yield from take_sheet(viewer, "first sheet")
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
    if kind != "image/jpeg" or not data or data[:3] != b"\xff\xd8\xff":  # #2854: as the web's toDataURL('image/jpeg')
        raise RuntimeError(f"The taped sheet's image is not a JPEG ({kind})")
    width, height = jpeg_size(data)
    out["created"] = {"id": first, "revision": row["revision"], "pos": row["pos"], "normal": row["normal"],
                      "imageBytes": len(data), "imageSize": [width, height], "level": row.get("level")}
    if row.get("level") != 1:  # #2855: Sovrum 3 is on the upper floor (src/posters.js rec.level)
        raise RuntimeError(f"The taped sheet's level is {row.get('level')}, not 1")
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
    yield from take_sheet(viewer, "second sheet")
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
    if viewer.get_editor_property("DeskBlank"):  # #2854: it lies on the (blank) desk again (HeldDrawing.putBack)
        raise RuntimeError("The second sheet did not lie down on the desk")
    yield from wait_for(lambda: second not in listed() and image_bytes(second)[1] is None, 20, "the removal on the Worker")
    out["removed"] = {"id": second, "puts": viewer.get_editor_property("PutCount"), "deletes": viewer.get_editor_property("DeleteCount")}
    keep = os.environ.get("LUNDEN_DRAWINGS_TEST_KEEP")
    if keep:
        Path(keep).write_text(json.dumps({"id": first, **moved}), encoding="utf-8")
    return out


# #2638: the fridge's and the freezer's doors -----------------------------------------------------------------------
# Web door frames (src/fridge.js): the pivot on the hinge edge, the front at local z = -0.055 facing -z, the fridge
# running +x from its hinge and the freezer -x. A drawing sits DRAWING.lift (3 mm) off the front.
DOORS = {"fridge": [0.297, 1.35, -0.058], "freezer": [-0.297, 0.62, -0.058]}
# The browser's pose for the same pictures (tools/drawingdoors2638browser.cjs): eye x 4.05, z 3.45, 1.62 m up (PLAYER.eye), south.
DOOR_EYE = u.Vector(405, 345, 162)
DOOR_LOOK = u.Rotator(roll=0, pitch=-6, yaw=90)
SHOT = (960, 600)
KITCHEN = u.Vector(390, 405, 100)  # the player stands here to tape a sheet on the fridge door


def unreal_local(local):
    return u.Vector(local[0] * 100, local[2] * 100, local[1] * 100)


def door_figure(world, door):
    return [a for a in visible(world, u.load_class(None, FIGURE)) if a.get_attach_parent_actor() == door]


def seconds(n):
    end = time.monotonic() + n
    while time.monotonic() < end:
        yield


def door_of(viewer, surface):
    door = viewer.call_method("DoorActor", (surface,))
    door = door[0] if isinstance(door, tuple) else door
    if not door:
        raise RuntimeError("No door pivot for " + surface)
    return door


def door_poses(world, viewer):
    """Each door drawing's world place and how far it is from the door's frame applied to its web `pos` (cm)."""
    poses = {}
    for surface, local in DOORS.items():
        door = door_of(viewer, surface)
        expected = door.get_actor_transform().transform_location(unreal_local(local))
        shown = sorted(door_figure(world, door), key=lambda a: (a.get_actor_location() - expected).length())
        if not shown:
            raise RuntimeError(f"{surface}: no drawing on the door")
        at = shown[0].get_actor_location()
        facing = shown[0].get_actor_rotation().get_up_vector()
        poses[surface] = {"worldCm": [round(v, 2) for v in (at.x, at.y, at.z)], "offFrameCm": round(math.dist(
            (at.x, at.y, at.z), (expected.x, expected.y, expected.z)), 3),
            "facing": [round(v, 4) for v in (facing.x, facing.y, facing.z)], "doorYaw": round(door.get_actor_rotation().yaw, 2)}
        if poses[surface]["offFrameCm"] > 0.5:
            raise RuntimeError(f"{surface}: the drawing is not on its door frame: {poses[surface]}")
    return poses


def rules_phase(world, viewer):
    """#2855: the top bunk's underside takes a drawing (top towards the viewer), a wall needs a wall outline and the
    thirtieth drawing is the last one."""
    out = {}

    def quiet(obj, name, value):  # no edit notification: it would re-register the component in PIE
        obj.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    controller = u.GameplayStatics.get_player_controller(world, 0)
    camera = u.GameplayStatics.get_player_camera_manager(world, 0)
    aim_at(world, DESK)
    yield from frames()
    yield from take_sheet(viewer, "rules sheet")

    def spot():
        answer = viewer.call_method("FindSpot")
        return bool(answer[0] if isinstance(answer, tuple) else answer)

    # under Sovrum 3's top bunk (src/config.js FURNITURE bunk x 0.7, z 1.52, MYDAL.base[1] 1.1): eye 0.75 m over the
    # floor on the room side, looking up at the base's underside (1.08 m) 15 cm in from the middle
    offset = camera.get_camera_location() - pawn.get_actor_location()
    pawn.set_actor_enable_collision(False)
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_NONE)
    eye, target = u.Vector(145, 152, 325 + 75), u.Vector(55, 152, 325 + 108)
    pawn.set_actor_location(eye - offset, False, True)
    controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, target))
    yield from frames(4)
    ok = spot()
    out["ceiling"] = {"valid": ok, "ceiling": viewer.get_editor_property("Ceiling"), "normal": str(viewer.get_editor_property("Normal")),
                      "top": str(viewer.get_editor_property("Top")), "hit": viewer.get_editor_property("HitComponent").get_path_name()
                      if viewer.get_editor_property("HitComponent") else None}
    top = viewer.get_editor_property("Top")
    if not ok or not viewer.get_editor_property("Ceiling") or viewer.get_editor_property("Normal").z > -0.99 or top.x < 0.9:
        raise RuntimeError("The top bunk's underside does not take a drawing: " + json.dumps(out["ceiling"]))
    pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
    pawn.set_actor_enable_collision(True)
    # a wall with its outline taken away is no wall (Posters.onWall): the same view with no wall outlines
    aim_at(world, DESK)
    yield from frames()
    walls = [u.Vector(v.x, v.y, v.z) for v in viewer.get_editor_property("WallA")]  # (copies: the array is emptied below)
    for yaw in range(0, 360, 15):
        aim(world, yaw, 0)
        yield from frames(2)
        if spot() and viewer.get_editor_property("Surface") == "wall":
            quiet(viewer, "WallA", [])
            out["withoutOutline"] = spot()
            quiet(viewer, "WallA", walls)
            out["withOutline"] = spot()
            out["wallYaw"] = yaw
            break
    if out.get("withoutOutline") is not False or out.get("withOutline") is not True:
        raise RuntimeError("The wall outline test did not decide the spot: " + json.dumps(out))
    # full: with the limit at the number up, a valid wall is refused with the web's text
    up = len(viewer.get_editor_property("Drawings"))
    limit = viewer.get_editor_property("MaxPosted")
    quiet(viewer, "MaxPosted", up)
    out["full"] = {"valid": spot(), "refusal": viewer.get_editor_property("Refusal"), "limit": limit}
    quiet(viewer, "MaxPosted", limit)
    if out["full"]["valid"] or "släng en först" not in out["full"]["refusal"] or limit != 30:
        raise RuntimeError("A full wall was not refused: " + json.dumps(out["full"], ensure_ascii=False))
    aim_at(world, DESK)
    yield from frames()
    use(viewer)  # the sheet back on the desk
    return out


def door_phase(world, viewer, capture_file):
    """Web drawings on both doors ride with them through opening and closing; the player tapes one on the fridge."""
    out = {}
    now = int(time.time() * 1000)
    for k, (surface, local) in enumerate(DOORS.items()):
        door = door_of(viewer, surface)
        if door.get_editor_property("TargetOpen"):
            door.call_method("CloseDoor")
        row = {"surface": surface, "level": 0, "pos": local, "normal": [0, 0, -1], "rot": (.06, -.05)[k],
               "time": now + k, "updated": now + k, "image": png()}
        request = Request(URL + "drawings/pie-door-" + surface, data=json.dumps(row).encode(), method="PUT",
                          headers={"Content-Type": "application/json"})
        urlopen(request, timeout=4).close()
    yield from seconds(1.5)
    yield from wait_for(lambda: all(door_figure(world, door_of(viewer, s)) for s in DOORS), 30, "the door drawings")
    yield from frames(30)
    out["closed"] = door_poses(world, viewer)
    if capture_file:
        capture(world, DOOR_LOOK, DOOR_EYE, Path(capture_file).with_name("native-doors-closed.png"), keep=True, size=SHOT)
    for surface in DOORS:
        door_of(viewer, surface).call_method("OpenDoor")
    yield from seconds(2.0)
    out["open"] = door_poses(world, viewer)
    for surface in DOORS:
        moved = math.dist(out["open"][surface]["worldCm"], out["closed"][surface]["worldCm"])
        if moved < 20:
            raise RuntimeError(f"{surface}: the drawing did not swing with the door ({moved:.1f} cm)")
    if capture_file:
        capture(world, DOOR_LOOK, DOOR_EYE, Path(capture_file).with_name("native-doors-open.png"), keep=True, size=SHOT)
    for surface in DOORS:
        door_of(viewer, surface).call_method("CloseDoor")
    yield from seconds(2.0)
    again = door_poses(world, viewer)
    for surface in DOORS:
        if math.dist(again[surface]["worldCm"], out["closed"][surface]["worldCm"]) > 0.5:
            raise RuntimeError(f"{surface}: not back at its closed place")
    # the player: a sheet from the desk onto the fridge door, sent in the door's frame
    aim_at(world, DESK)
    yield from frames(3)
    yield from take_sheet(viewer, "fridge sheet")
    sheet = viewer.get_editor_property("HeldId")
    fridge = door_of(viewer, "fridge")
    spot = fridge.get_actor_transform().transform_location(unreal_local([0.297, 0.85, -0.055]))
    pawn = u.GameplayStatics.get_player_character(world, 0)
    pawn.set_actor_location(KITCHEN, False, True)
    yield from frames(3)
    eye = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location()
    look = u.MathLibrary.find_look_at_rotation(eye, spot)
    u.GameplayStatics.get_player_controller(world, 0).set_control_rotation(u.Rotator(roll=0, pitch=look.pitch, yaw=look.yaw))
    yield from frames(3)
    if not use(viewer) or viewer.get_editor_property("Holding"):
        raise RuntimeError("E on the fridge door did not tape the sheet up: surface "
                           + str(viewer.get_editor_property("Surface")) + ", hit " + str(viewer.get_editor_property("HitActor")))
    row = yield from wait_for(lambda: listed().get(sheet), 20, "the fridge sheet on the Worker")
    if row["surface"] != "fridge" or abs(row["pos"][1] - 0.85) > 0.03 or abs(row["pos"][0] - 0.297) > 0.03 or \
            abs(row["pos"][2] + 0.058) > 0.004 or row["normal"][2] > -0.99:
        raise RuntimeError("The fridge sheet's record is not in the door's frame: " + json.dumps(row))
    out["playerFridge"] = {"id": sheet, "pos": row["pos"], "normal": row["normal"], "revision": row["revision"]}
    fridge.call_method("OpenDoor")
    yield from seconds(2.0)
    taped = [a for a in door_figure(world, fridge) if math.dist(
        (lambda v: (v.x, v.y, v.z))(a.get_actor_location()),
        (lambda v: (v.x, v.y, v.z))(fridge.get_actor_transform().transform_location(unreal_local(row["pos"])))) < 0.5]
    if len(taped) != 1:
        raise RuntimeError("The player's fridge sheet does not ride on the open door")
    fridge.call_method("CloseDoor")
    yield from seconds(2.0)
    return out


def restored_doors(world, viewer):
    """After a PIE restart the door drawings are back on their doors."""
    yield from wait_for(lambda: all(door_figure(world, door_of(viewer, s)) for s in DOORS), 40, "the door drawings after restart")
    yield from frames(10)
    return door_poses(world, viewer)


# #2854: the desk's drawing mode and the shared desk paper -------------------------------------------------------
GREEN = (0x43, 0xA0, 0x47)  # DRAWING.colors[3]
SMILE = [((300, 200), (300, 260)), ((540, 200), (540, 260)), ((240, 380), (330, 450)), ((330, 450), (510, 450)),
         ((510, 450), (600, 380))]


def paper_png(width=840, height=594):
    """A web desk sheet: the paper colour with a green band across its upper third (a PNG data URL)."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    paper, band = bytes((0xFB, 0xFA, 0xF5)) * width, bytes(GREEN) * width
    rows = b"".join(b"\x00" + (band if 150 <= y < 250 else paper) for y in range(height))
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def paper():
    try:
        with urlopen(URL + "paper", timeout=4) as response:
            return json.load(response)
    except Exception:
        return None


def desk_pixel(world, viewer, x, y):
    c = u.RenderingLibrary.read_render_target_pixel(world, viewer.get_editor_property("Desk"), x, y)
    return (c.r, c.g, c.b)


def near(colour, want, slack=40):
    return sum(abs(a - b) for a, b in zip(colour, want)) <= slack


def desk_phase(world, viewer, capture_file):
    """A web sheet arrives on the desk; the drawing mode draws, clears with the panel, sends the paper on leaving, and
    a sheet taken and put back becomes the paper again."""
    out = {}
    controller = u.GameplayStatics.get_player_controller(world, 0)
    yield from wait_for(lambda: viewer.get_editor_property("PaperGets") >= 1, 30, "the shared paper on a fresh start")
    # the web's newer sheet replaces the desk's (pullPaper) while the mode is off and the hand empty
    gets = viewer.get_editor_property("PaperGets")
    updated = int(time.time() * 1000)
    request = Request(URL + "paper", data=json.dumps({"image": paper_png(), "updated": updated}).encode(), method="PUT",
                      headers={"Content-Type": "application/json"})
    urlopen(request, timeout=4).close()
    yield from wait_for(lambda: viewer.get_editor_property("PaperGets") > gets, 30, "the web's desk sheet")
    yield from frames(3)
    band, plain = desk_pixel(world, viewer, 420, 200), desk_pixel(world, viewer, 420, 400)
    out["webPaper"] = {"updated": updated, "band": band, "plain": plain, "blank": viewer.get_editor_property("DeskBlank")}
    if not near(band, GREEN) or not near(plain, (0xFB, 0xFA, 0xF5)) or viewer.get_editor_property("DeskBlank"):
        raise RuntimeError("The web's desk sheet is not on the desk: " + json.dumps(out["webPaper"]))
    # the drawing mode: the view over the sheet, the panel, the mouse free
    aim(world, -90, 0)
    yield from frames()
    aim_at(world, DESK)
    yield from frames()
    # does the seat logic also take E at the desk (a second use of the same press, #2637's path)? recorded
    pawn = u.GameplayStatics.get_player_character(world, 0)
    rest = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"))
    if rest:
        spot = rest.call_method("PickSpot")
        out["restSpotAtDesk"] = spot[0] if isinstance(spot, tuple) else spot
        # #3135: the same press reaches BPC_LundenRest.Use (the controller's UseDoor): at the desk sheet it must not sit down
        rest.call_method("Use")
        yield from frames()
        out["restSpotAfterUse"] = rest.get_editor_property("Spot")
        if out["restSpotAfterUse"] >= 0:
            raise RuntimeError(f"E at the desk sheet also sat down on seat {out['restSpotAfterUse']} (#3135)")
        # the HUD's RestPrompt names the drawing's action there, not the chair's (hidden as a simple action, #3154)
        ui = next((x for x in controller.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C"), None)
        words = ui.get_editor_property("Hud").call_method("RestPrompt", (None, 220.0)) if ui else None
        out["deskWords"] = str(words[0] if isinstance(words, tuple) else words)
        if out["deskWords"] != "Tryck E för att rita på pappret":
            raise RuntimeError("RestPrompt at the desk sheet: " + out["deskWords"])
    if not use(viewer) or not viewer.get_editor_property("Drawing"):
        raise RuntimeError("E at the desk did not start the drawing mode")
    yield from seconds(1.0)
    cam = viewer.get_editor_property("DrawCamera")
    view = u.GameplayStatics.get_player_camera_manager(world, 0).get_camera_location()
    panel = viewer.get_editor_property("DrawPanel")
    out["mode"] = {"viewTarget": controller.get_view_target() == cam, "eyeCm": [round(view.x, 1), round(view.y, 1), round(view.z, 1)],
                   "panel": bool(panel and panel.is_in_viewport()), "cursor": controller.get_editor_property("show_mouse_cursor")}
    if not all((out["mode"]["viewTarget"], out["mode"]["panel"], out["mode"]["cursor"])) or abs(view.z - (DESK.z + 30)) > 1:
        raise RuntimeError("The drawing mode's view or panel is wrong: " + json.dumps(out["mode"]))
    # the pointer: a drag with the left button (the panel's MouseDown) from canvas pixel A to B draws a green line
    # there (Drawing.pixelAt through the drawing view); off-screen the editor may not move the pointer, so recorded
    viewer.call_method("ClearDesk", (False,))
    viewer.call_method("PickColour", (3,))
    strokes = viewer.get_editor_property("Strokes")
    pointer = {}
    for name, (cx, cy) in (("a", (760, 250)), ("b", (790, 480))):
        where = u.Vector(DESK.x - 21 + cx / 20, DESK.y - 14.85 + cy / 20, DESK.z)
        screen = controller.project_world_location_to_screen(where, False)
        screen = screen[1] if isinstance(screen, tuple) else screen
        if not screen:
            break
        controller.set_mouse_location(int(round(screen.x)), int(round(screen.y)))
        yield from frames(2)
        hit = viewer.call_method("PixelAt")
        pointer[name] = {"screen": [round(screen.x, 1), round(screen.y, 1)], "pixelAt": str(hit)}
        panel.set_editor_property("MouseDown", True)
        yield from frames(2)
    panel.set_editor_property("MouseDown", False)
    yield from frames(2)
    pointer["strokes"] = viewer.get_editor_property("Strokes") - strokes
    pointer["inkA"], pointer["inkB"] = desk_pixel(world, viewer, 760, 250), desk_pixel(world, viewer, 790, 480)
    pointer["drew"] = not near(pointer["inkA"], (0xFB, 0xFA, 0xF5)) and not near(pointer["inkB"], (0xFB, 0xFA, 0xF5))
    out["pointer"] = pointer
    # the panel's crayon 1 (red), a smile, then "Sudda allt" from the panel: a blank sheet
    panel.set_editor_property("Action", 1)
    yield from frames(2)
    if viewer.get_editor_property("ColourIndex") != 0:
        raise RuntimeError("The panel's first crayon was not chosen")
    scribble(viewer, SMILE)
    if not near(desk_pixel(world, viewer, 300, 230), (0xD8, 0x31, 0x2E), 260):
        raise RuntimeError("The crayon left no red at its stroke: " + str(desk_pixel(world, viewer, 300, 230)))
    panel.set_editor_property("Action", 10)
    yield from frames(2)
    if not viewer.get_editor_property("DeskBlank") or not near(desk_pixel(world, viewer, 300, 230), (0xFB, 0xFA, 0xF5)):
        raise RuntimeError("Sudda allt did not clear the sheet")
    # the picture: the house in blue (key 5's crayon), the smile in red; leaving with "Klar" sends the paper
    viewer.call_method("PickColour", (4,))
    scribble(viewer)
    viewer.call_method("PickColour", (0,))
    scribble(viewer, SMILE)
    if capture_file:
        capture(world, cam.get_actor_rotation(), cam.get_actor_location(), Path(capture_file).with_name("native-drawing-mode.png"),
                keep=True, size=(1280, 720))
        # the whole game view with the panel (a scene capture has no UI); best effort in an off-screen editor
        shots = PROJECT / "Saved" / "Screenshots"
        before = set(shots.rglob("*.png")) if shots.is_dir() else set()
        u.SystemLibrary.execute_console_command(world, "shot showui")
        try:
            found = yield from wait_for(lambda: shots.is_dir() and sorted(set(shots.rglob("*.png")) - before), 10, "the UI screenshot")
            Path(capture_file).with_name("native-drawing-panel.png").write_bytes(found[-1].read_bytes())
            out["panelShot"] = True
        except RuntimeError:
            out["panelShot"] = False
    puts = viewer.get_editor_property("PaperPuts")
    panel.set_editor_property("Action", 12)
    yield from frames(2)
    if viewer.get_editor_property("Drawing") or controller.get_view_target() == cam or controller.get_editor_property("show_mouse_cursor"):
        raise RuntimeError("Klar did not end the drawing mode")
    if viewer.get_editor_property("PaperPuts") != puts + 1:
        raise RuntimeError("Leaving the drawing mode did not send the paper")
    sent = viewer.get_editor_property("PaperT")
    row = yield from wait_for(lambda: (paper() or {}).get("updated") == int(sent) and paper(), 20, "the native paper on the Worker")
    head, body = row["image"].split(",", 1)
    data = base64.b64decode(body)
    out["sent"] = {"updated": row["updated"], "type": head, "bytes": len(data), "size": jpeg_size(data)}
    if head != "data:image/jpeg;base64" or jpeg_size(data) != (840, 594) or len(data) > 300 * 1024:
        raise RuntimeError("The native paper is not the web's JPEG sheet: " + json.dumps(out["sent"]))
    if capture_file:
        Path(capture_file).with_name("native-paper.jpg").write_bytes(data)
    # the sheet into the hand again (T)
    yield from frames(3)
    if not use(viewer) or not viewer.get_editor_property("Drawing"):
        raise RuntimeError("E at the desk did not start the drawing mode again")
    viewer.call_method("TakeDrawing")
    if not viewer.get_editor_property("Holding") or not viewer.get_editor_property("DeskBlank"):
        raise RuntimeError("T did not take the drawing off the desk")
    # put back at the desk: it lies there again and is the shared paper (HeldDrawing.putBack, Drawing.restore)
    puts = viewer.get_editor_property("PaperPuts")
    if not use(viewer) or viewer.get_editor_property("Holding") or viewer.get_editor_property("DeskBlank"):
        raise RuntimeError("E at the desk did not put the sheet back")
    final = viewer.get_editor_property("PaperT")
    row = yield from wait_for(lambda: (paper() or {}).get("updated") == int(final) and paper(), 20, "the put-back paper")
    out["putBack"] = {"updated": row["updated"], "puts": viewer.get_editor_property("PaperPuts") - puts,
                      "red": desk_pixel(world, viewer, 300, 230)}
    out["strokes"] = viewer.get_editor_property("Strokes")
    keep = os.environ.get("LUNDEN_DRAWINGS_TEST_KEEP")
    if keep:
        kept = json.loads(Path(keep).read_text(encoding="utf-8"))
        kept["paper"] = {"updated": row["updated"], "red": [300, 230], "blue": [180, 400]}
        Path(keep).write_text(json.dumps(kept), encoding="utf-8")
    return out


def scheduled(command):
    """test_drawing_preview.py imports the phases above without starting this run."""
    if os.environ.get("LUNDEN_DRAWINGS_PHASES_ONLY"):
        return command
    u.AutomationScheduler.set_latent_command_timeout(720)
    return u.AutomationScheduler.add_latent_command(command)


@scheduled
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
        evidence["rules"] = yield from rules_phase(world, controller_viewer(world, viewer_class))
        evidence["preview"] = yield from preview_phase(world, controller_viewer(world, viewer_class), capture_file)
        evidence["doors"] = yield from door_phase(world, controller_viewer(world, viewer_class), capture_file)
        levels.editor_request_end_play()
        yield from wait_for(lambda: not editor.get_game_world(), 30, "the PIE exit after the doors")
        world = yield from begin()
        evidence["doors"]["restarted"] = yield from restored_doors(world, controller_viewer(world, viewer_class))
        evidence["desk"] = yield from desk_phase(world, controller_viewer(world, viewer_class), capture_file)
        keep = os.environ.get("LUNDEN_DRAWINGS_TEST_KEEP")
        if keep:
            kept = json.loads(Path(keep).read_text(encoding="utf-8"))
            kept["doors"] = {s: "pie-door-" + s for s in DOORS} | {"player": evidence["doors"]["playerFridge"]["id"]}
            kept["unreal"] = evidence["doors"]
            Path(keep).write_text(json.dumps(kept), encoding="utf-8")
        u.log("LUNDEN_DRAWINGS_PIE_OK " + json.dumps(evidence))
    finally:
        try:
            worker("DELETE")
            if not os.environ.get("LUNDEN_DRAWINGS_TEST_KEEP"):
                for drawing_id in list(listed()):
                    if drawing_id.startswith(("ue-", "pie-door-")):
                        urlopen(Request(URL + "drawings/" + drawing_id, method="DELETE"), timeout=4).close()
        finally:
            levels.editor_request_end_play()
            yield from save_isolation.restore_after_play(isolated, editor)
