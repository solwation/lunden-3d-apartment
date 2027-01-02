"""#2836: the players' portraits in Topplistor, in paused L_Lunden PIE, with this test as the launcher's boards bridge.

Run with -WithRhi -ExtraArgs "-LundenBoardsBridge=<empty dir>" and LUNDEN_TEST_PORTRAITS_EVIDENCE=<dir>. The test answers
the panel's boards-<id>.csv as BoardsBridge.cs does for the same two synthetic profiles as BoardsBridgeTests (Åva with
the look 120310101175u1, Bosse without a look), then checks each row's face: Åva's the code's render target from
BP_LundenPortraits (backdrop in the corner, a figure in the middle), Bosse's the silhouette, in both lists' own order.
Writes the rendered portraits and a screenshot of the panel to the evidence directory.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import struct
import time
import zlib

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation  # noqa: E402

MENU = "/Game/Lunden/UI/BPC_LundenUI.BPC_LundenUI_C"
BOARDS = "/Game/Lunden/UI/Boards/WBP_LundenBoards.WBP_LundenBoards_C"
RIG = "/Game/Lunden/UI/Boards/BP_LundenPortraits.BP_LundenPortraits_C"
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
EVIDENCE = os.environ.get("LUNDEN_TEST_PORTRAITS_EVIDENCE", "")
AVA = "120310101175u1"
PACKET = "ok\t1. Åva  ·  26\n2. Bosse  ·  21\t1. Bosse  ·  3\n2. Åva  ·  1"
TABLE = {"TaskLooks": f"{AVA}\n-", "MedalLooks": f"-\n{AVA}", "Boards": "flest-tasks\tFlest klara vardagsuppdrag\t\nmedaljer-total\tFlest utmärkelser\t",
         "Board.flest-tasks": f"1. Åva\t\t26 uppdrag\t{AVA}\t1\n2. Bosse\t\t21 uppdrag\t-\t",  # BoardLists.cs Table
         "Board.medaljer-total": f"1. Bosse\t\t3 utmärkelser\t-\t\n2. Åva\t\t1 utmärkelser\t{AVA}\t1"}
ESCAPES = (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ("\"", "\\\""))
BACK = (0x22, 0x31, 0x3f)  # build_board_portraits.py PORTRAIT_BACK


def row(key, value):  # PresencePacket.Row (unreal/Launcher/PlayerBridge.cs)
    for plain, escaped in ESCAPES:
        value = value.replace(plain, escaped)
    return '"' + key + '","' + value.replace('"', '""') + '"\n'


def bridge_dir():
    line = u.SystemLibrary.get_command_line()
    found = next((part.split("=", 1)[1] for part in line.split() if part.startswith("-LundenBoardsBridge=")), "")
    if not found:
        raise RuntimeError("Start the editor with -LundenBoardsBridge=<empty dir>")
    return Path(found)


def answer(folder):
    """Answer every waiting boards-<id>.csv (the launcher's BoardsBridge)."""
    for request in folder.glob("boards-*.csv"):
        key = request.stem[len("boards-"):]
        text = "Key,SourceString\n" + row("Packet", PACKET) + "".join(row(k, v) for k, v in TABLE.items())
        part = folder / f"result-{key}.tmp"
        part.write_text(text, encoding="utf-8")
        part.replace(folder / f"result-{key}.csv")
        request.unlink()


def wait_for(predicate, seconds, description, folder=None):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if folder:
            answer(folder)
        result = predicate()
        if result:
            return result
        yield
    raise RuntimeError("Timed out waiting for " + description)


def write_png(path, size, pixels, scale=1):
    """An RGB PNG of a size x size list of Colors (row by row), each pixel scale x scale (no PIL in the editor)."""
    rows = b""
    for y in range(size):
        line = b"".join(bytes((c.r, c.g, c.b)) * scale for c in pixels[y * size:(y + 1) * size])
        rows += (b"\0" + line) * scale
    side = size * scale

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def click(panel, field):
    clicked = panel.get_editor_property(field).get_editor_property("on_clicked")
    if not clicked.is_bound():
        raise RuntimeError(field + " has no click handler")
    clicked.broadcast()


def visible(widget):
    return widget.get_visibility() not in (u.SlateVisibility.COLLAPSED, u.SlateVisibility.HIDDEN)


def face(panel, i):
    mid = panel.get_editor_property(f"Face{i}").get_dynamic_material()
    def call(name, key):
        for method in (name, "k2_" + name):
            if hasattr(mid, method):
                return getattr(mid, method)(key)
        raise RuntimeError(f"No {name} on {mid}: {[m for m in dir(mid) if 'parameter' in m]}")
    return call("get_scalar_parameter_value", "Silhouette"), call("get_texture_parameter_value", "Portrait")


u.AutomationScheduler.set_latent_command_timeout(150)


@u.AutomationScheduler.add_latent_command
def run():
    if not EVIDENCE:
        raise RuntimeError("Set LUNDEN_TEST_PORTRAITS_EVIDENCE")
    output = Path(EVIDENCE)
    output.mkdir(parents=True, exist_ok=True)
    folder = bridge_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if not u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden"):
        raise RuntimeError("The composed world is required.")
    editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    panel_class = u.load_class(None, BOARDS)
    rig_class = u.load_class(None, RIG)
    isolated = save_isolation.isolate()
    try:
        levels.editor_request_begin_play()
        world = yield from wait_for(editor.get_game_world, 35, "the native PIE world")
        controller = yield from wait_for(lambda: u.GameplayStatics.get_player_controller(world, 0), 15, "the player")
        component = controller.get_component_by_class(u.load_class(None, MENU))
        menu = yield from wait_for(lambda: component.get_editor_property("Menu"), 10, "the stock menu")
        menu.call_method("Open", (False,))
        yield from wait_for(lambda: True, 1, "")
        click(menu, "ExtBoards")
        panel = yield from wait_for(lambda: next((w for w in u.ObjectIterator(panel_class)
                                                  if w.get_world() == world and w.is_in_viewport()), None), 6, "Topplistor", folder)

        def listed():
            return [tuple(str(panel.get_editor_property(f"{part}{i}").get_content().get_text()) for part in ("Name", "Value"))
                    for i in range(10) if visible(panel.get_editor_property(f"Row{i}"))]
        want = [("1. Åva", "26 uppdrag"), ("2. Bosse", "21 uppdrag")]
        try:
            yield from wait_for(lambda: listed() == want, 12, "the rows", folder)
        except RuntimeError as err:
            raise RuntimeError(f"{err}: {listed()!r}") from err
        if not u.GameplayStatics.is_game_paused(world):
            raise RuntimeError("The panel must keep the menu's pause")
        rigs = [a for a in u.GameplayStatics.get_all_actors_of_class(world, rig_class)]
        if len(rigs) != 1:
            raise RuntimeError(f"Want one portrait rig, found {len(rigs)}")
        rig = rigs[0]
        def settled():
            return (not rig.get_editor_property("Queue") and not rig.get_editor_property("Retakes")
                    and not rig.get_editor_property("Avatar"))
        yield from wait_for(settled, 30, "the portraits taken (and retaken) while paused", folder)
        # The editor compiles the look material's shaders on first use and draws a grey stand-in meanwhile (a cooked game
        # has them): until the portrait has colour, empty the cache and refresh, as a new code would be taken.
        until = time.monotonic() + 240
        while True:
            _, picture = face(panel, 0)
            c = u.RenderingLibrary.read_render_target_pixel(world, picture, picture.get_editor_property("size_x") // 2,
                                                             picture.get_editor_property("size_x") // 2)
            if max(c.r, c.g, c.b) - min(c.r, c.g, c.b) > 25 or time.monotonic() > until:
                break
            u.log(f"LUNDEN_BOARD_PORTRAITS waiting for shaders, middle {(c.r, c.g, c.b)}")
            rig.set_editor_property("Cache", {})
            panel.call_method("RequestBoards")
            yield from wait_for(lambda: rig.get_editor_property("Queue") or rig.get_editor_property("Avatar"), 15, "a new take", folder)
            yield from wait_for(settled, 30, "the new take", folder)
        avatars = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, AVATAR))
        if any(a.get_actor_location().z < -50000 for a in avatars):
            raise RuntimeError("The portrait figure must be gone once the queue is empty")
        tasks = [face(panel, i) for i in range(2)]
        picker = panel.get_editor_property("Picker")
        picker.set_selected_option("Flest utmärkelser")
        other = [("1. Bosse", "3 utmärkelser"), ("2. Åva", "1 utmärkelser")]
        yield from wait_for(lambda: listed() == other, 5, "the other list", folder)
        medals = [face(panel, i) for i in range(2)]
        picker.set_selected_option("Flest klara vardagsuppdrag")
        yield from wait_for(lambda: listed() == want, 5, "the first list again", folder)
        ava, bosse = [tasks[0], medals[1]], [tasks[1], medals[0]]
        if any(s != 0 or not isinstance(t, u.TextureRenderTarget2D) for s, t in ava):
            raise RuntimeError(f"Åva's rows need her portrait: {ava}")
        if ava[0][1] != ava[1][1]:
            raise RuntimeError("One code must share one cached portrait")
        if any(s != 1 for s, _ in bosse):
            raise RuntimeError(f"Bosse's rows need the silhouette: {bosse}")
        target = ava[0][1]
        size = target.get_editor_property("size_x")
        corner = u.RenderingLibrary.read_render_target_pixel(world, target, 1, 1)
        middle = u.RenderingLibrary.read_render_target_pixel(world, target, size // 2, size // 2)
        rgb = lambda c: (c.r, c.g, c.b)  # noqa: E731
        if max(abs(a - b) for a, b in zip(rgb(corner), BACK)) > 6:
            raise RuntimeError(f"The portrait's corner is not the backdrop: {rgb(corner)} (want {BACK})")
        if max(rgb(middle)) - min(rgb(middle)) <= 25:
            raise RuntimeError(f"The portrait's middle shows no coloured figure: {rgb(middle)}")
        pixels = u.RenderingLibrary.read_render_target(world, target)
        write_png(output / "portrait-ava.png", size, pixels)
        write_png(output / "portrait-ava-x3.png", size, pixels, 3)
        files = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(files.rglob("*.png"))
        u.SystemLibrary.execute_console_command(world, "shot showui")
        capture = yield from wait_for(
            lambda: next((p for p in set(files.rglob("*.png")) - before if p.stat().st_size), None), 10, "the screenshot")
        yield
        shutil.copyfile(capture, output / "topplistor-portraits.png")
        (output / "board-portraits.json").write_text(json.dumps({
            "tasks": want, "medals": other, "ava": AVA, "corner": rgb(corner), "middle": rgb(middle),
            "portraitPx": size, "paused": True}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_BOARD_PORTRAITS_PIE_OK")
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolated, editor)
