"""#3356: Klossar through the launcher bridge. Check legacy input, player handover, scores and reconnect."""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/LimeScreens2695"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
KLOSSAR = json.loads((REPO / "tools/unreal-engine/wire/computers-shared.json").read_text(encoding="utf-8"))["rows"]
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


def table(rows):
    return "Key,SourceString\n" + "".join(f'"{key}","{esc(value)}"\n' for key, value in rows)


@u.AutomationScheduler.add_latent_command
def run():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouseBlocks"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "shots": {}}
    deadline = time.monotonic() + 380
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The Lime screens PIE test timed out")
            yield

    def seconds(s):
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(1)

    def press(key, hold=4):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(hold)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.25)

    def capture(name):
        if not RHI:
            return
        u.SystemLibrary.execute_console_command(game, "fov 34", pc)
        yield from seconds(1.2)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc, (1280, 720))
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        result["shots"][name] = viewport_capture.verify(target, expected)
        u.RenderingLibrary.export_render_target(game, prop("RenderTarget"), str(OUT), name + "-screen")
        u.SystemLibrary.execute_console_command(game, "fov 0", pc)

    def list_ink():
        """Count lit pixels in the second score row of DrawRounds, below the empty list text."""
        w, h = spec["canvas"]
        pixels = u.RenderingLibrary.read_render_target(game, prop("RenderTarget"))
        line = h * .84 / 11.6
        y0 = int(h * .08 + 2.55 * line) + 2
        return sum(max(c.r, c.g, c.b) > 110 for y in range(y0, y0 + int(.6 * line))
                   for x in range(int(.60 * w), int(.90 * w)) for c in (pixels[y * w + x],))

    def room(rows, own="self"):
        shared = "\n".join([f"1\t{own}\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text(table([("Packet", "1\t" + own), ("Shared", shared)]), encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")

    def prop(name):
        return lime.get_editor_property(name)

    def state():
        return {n: prop(n) for n in ("Shared", "RoomOwner", "RoomApp", "Session", "Watching", "FeedN", "Score", "Running", "RoundsPosted", "TopsAsked")}

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: {state()} packets={packets('pc')[-4:]}")
            yield from frames(1)

    def packets(kind):
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            head = "shared\t" + kind + "\t"
            if head in text:
                out.append(text[text.index(head):].split('"')[0])
        return out

    pc_row = lambda q, owner, app, name: f"pc\tpc-lime\t{q}\t{owner}\t1\t{app}\t{name}"  # noqa: E731
    old_frame = "pcmet\tpc-lime\t3001\t70\t1\t3\tr\t1\t0\t0\t1\t12.4\t7.8\t0.68\t23.46,15.2\t29.86,13.4,0.39,0"
    top = "gtop\tklossar\t1\t2\tWebb\t720\t0\tKlara\t500\t1"

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:receiver")) == 1:
                break
            yield from frames(1)
        pc = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        lime, = u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:receiver")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        centre = u.Vector(*spec["screen"]["centre"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*spec["screen"]["approach"]) + u.Vector(45, 0, half + 20), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.8)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), centre))
        yield from frames(8)
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))

        klossar = next(r for r in KLOSSAR[5] if r.startswith("pcscr\t"))
        for q, app in enumerate(("meteors", "snake", "nes"), 1):
            room([pc_row(q, 2, app, "Webb"), old_frame, klossar, top.replace("klossar", "meteoriter")])
            yield from until(lambda: prop("RoomQ") == q, "no room update")
            check("old app falls back to start page", prop("RoomApp") == "menu" and not prop("Watching")
                  and not list(prop("TopBoards")), app=app, state=state())
        yield from capture("unreal-legacy")
        room([pc_row(4, 2, "blocks", "Webb"), klossar])
        yield from until(lambda: prop("Watching"), "the web player's Klossar was not taken")
        check("their Klossar is drawn", list(prop("Cells")) == [int(c) for c in klossar.split("\t")[3]])
        yield from capture("unreal-watch-klossar")

        room([pc_row(5, 0, "blocks", "")])
        yield from until(lambda: prop("RoomOwner") == 0 and not prop("Watching"), "their leaving did not show")
        yield from press("E")
        yield from until(lambda: packets("pc")[-1:] == ["shared\tpc\tpc-lime\tclaim\t5"], "E must claim the free computer")
        room([pc_row(6, 1, "blocks", "Klara")])
        yield from until(lambda: prop("Session"), "in control the game did not start")
        yield from until(lambda: sorted(p.split("\t")[3] for p in packets("game")) == ["klossar"], "expected only Klossar")
        asks = packets("game")
        check("the lists are asked for with our profile", all(p.split("\t")[2] == "get" and len(p.split("\t")) == 5 for p in asks), asks=asks)
        yield from press("Three")
        lime.call_method("ChooseApp", ("meteors",))
        check("no stale app request", packets("pc")[-1].endswith("claim\t5"))
        yield from press("One")
        yield from until(lambda: packets("pc")[-1].endswith("app\t6\tmenu"), "1 must open start page")
        room([pc_row(7, 1, "menu", "Klara")])
        yield from until(lambda: prop("RoomApp") == "menu", "missing start page")
        yield from capture("unreal-start")
        yield from press("Two")
        yield from until(lambda: packets("pc")[-1].endswith("app\t7\tblocks"), "2 must choose Klossar")
        room([pc_row(8, 1, "blocks", "Klara"), top])
        yield from until(lambda: list(prop("TopBoards")) == ["klossar", "klossar"], "shared list missing")
        check("the shared list: names, scores, our row", list(prop("TopNames")) == ["Webb", "Klara"]
              and list(prop("TopScores")) == [720, 500] and list(prop("TopMe")) == [False, True])
        yield from capture("unreal-klossar-shared-top")
        if RHI:
            together = list_ink()
            room([pc_row(8, 1, "blocks", "Klara")])
            yield from until(lambda: not prop("TopBoards"), "expired list still present")
            yield from frames(3)
            empty = list_ink()
            room([pc_row(8, 1, "blocks", "Klara"), top])
            yield from until(lambda: len(prop("TopBoards")) == 2, "late scores missing")
            yield from frames(3)
            late = list_ink()
            check("second row redrawn without any new app command", together > 10 and empty == 0 and late > 10,
                  lit=[together, empty, late])
        yield from press("SpaceBar")
        yield from until(lambda: prop("Running"), "Space did not start shared Klossar")
        yield from press("SpaceBar")
        yield from until(lambda: prop("Score") > 0 and packets("scr") and packets("scr")[-1].endswith("\tr"), "missing live frame")
        check("all pictures are Klossar", all(p.startswith("shared\tscr\tpc-lime\tblocks\t") for p in packets("scr")))
        score = prop("Score")
        yield from press("E")
        yield from until(lambda: not prop("Session") and packets("pc")[-1].endswith("release\t8"), "E must release Lime")
        yield from until(lambda: len(packets("game")) > 1, "missing post")
        yield from seconds(1)
        posted = packets("game")[1:]
        check("one post for the round", len(posted) == 1 and posted[0].split("\t")[2:4] == ["put", "klossar"]
              and int(posted[0].split("\t")[5]) == score and prop("RoundsPosted") == 1, posted=posted)
        room([pc_row(9, 0, "blocks", "")])
        yield from until(lambda: prop("RoomOwner") == 0, "nobody controls after leaving")
        count = len(packets("pc")) + len(packets("game"))
        room([], own="self2")
        yield from until(lambda: not prop("Shared"), "rows without Lime must leave it local")
        room([pc_row(10, 2, "blocks", "Webb"), klossar, top], own="self2")
        yield from until(lambda: prop("Shared") and prop("Watching"), "the next connection's picture was not taken")
        yield from frames(5)
        check("no duplicate command across the reconnect", len(packets("pc")) + len(packets("game")) == count)
        yield from capture("unreal-reconnect-watch")
        result["state"] = state()
        u.log("LUNDEN_LIME_SCREENS_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
