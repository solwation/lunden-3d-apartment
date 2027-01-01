"""#2677: choose a BIO film through the ordinary game: posters, the screen's dialog, search, an unavailable film, the way out.

Needs the launcher's CinemaBridge on the live Worker for the run: `dotnet test unreal/Launcher.Tests --filter
ServesAPieRun` with LUNDEN_TEST_CINEMA_SERVE=<file> writes the bridge directory into <file> and keeps it open until
<file>.done exists. This test reads the directory from LUNDEN_TEST_CINEMA_BRIDGE_FILE (default
%TEMP%/cinema2677-bridge.txt) and hands it to BP_LundenCinema as the launcher's -LundenCinemaBridge= would.
Pictures and result.json under Saved/Cinema2677 (-WithRhi for the pictures).
"""

import json
import os
from pathlib import Path
import shutil
import sys
import time
import urllib.request

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Cinema2677"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
BRIDGE_FILE = Path(os.environ.get("LUNDEN_TEST_CINEMA_BRIDGE_FILE", Path(os.environ.get("TEMP", "/tmp")) / "cinema2677-bridge.txt"))
MISSING = "Filmen saknas eller är privat. Välj en annan film."
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(300)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def query_contrast(query):
    """#3005: measure the actual widget's linear colours, also while typing."""
    def luminance(slate):
        c = slate.get_editor_property("specified_color")
        if c.a < .99:
            raise RuntimeError("The cinema input must use opaque colours")
        return .2126 * c.r + .7152 * c.g + .0722 * c.b

    style = query.get_editor_property("widget_style")
    background = luminance(style.get_editor_property("background_color"))
    ratios = {}
    for key in ("foreground_color", "focused_foreground_color", "read_only_foreground_color"):
        ink = luminance(style.get_editor_property(key))
        ratio = (background + .05) / (ink + .05)
        if ratio < 4.5:
            raise RuntimeError(f"Cinema input {key} has insufficient contrast ({ratio:.2f})")
        ratios[key] = round(ratio, 2)
    return ratios


@u.AutomationScheduler.add_latent_command
def cinema():
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    spec, club = measurements["cinema"], measurements["clubhouse"]
    bridge = BRIDGE_FILE.read_text(encoding="utf-8").strip()
    if not Path(bridge).is_dir():
        raise RuntimeError(f"No running CinemaBridge at {bridge}")
    # what the web would show today: the Worker's own list, validated as the launcher and cinemaposters.js do
    request = urllib.request.Request("https://lunden-l1007.olw.workers.dev/cinema/posters", headers={"User-Agent": "Lunden-Unreal-test"})
    with urllib.request.urlopen(request, timeout=15) as response:
        live = [i for i in json.load(response)["items"] if isinstance(i.get("id"), str) and len(i["id"]) == 11 and i.get("title")]
    seen, worker_ids = set(), []
    for item in live:
        if item["id"] not in seen:
            seen.add(item["id"])
            worker_ids.append(item["id"])
    worker_ids = worker_ids[:len(spec["posters"])]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 270
    result = {"engine": u.SystemLibrary.get_engine_version(), "bridge": bridge, "workerPosters": worker_ids, "shots": {}, "walk": []}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {result}")
        yield

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def feet():
        return pawn.get_actor_location() - u.Vector(0, 0, pawn.capsule_component.get_scaled_capsule_half_height())

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def until(check, reason, seconds=20):
        end = time.monotonic() + seconds
        while not check():
            if time.monotonic() > end:
                raise RuntimeError(f"Timed out while {reason}: {result}")
            yield from wait(reason)

    def press(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)

    def release(key):
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.14)

    def aimed():
        camera = player.player_camera_manager
        eye = camera.get_camera_location()
        hit = u.SystemLibrary.line_trace_single(game, eye, eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 250,
                                               u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        return hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None

    def use(expected=None):
        if expected is not None and aimed() != expected:
            actual = aimed()
            raise RuntimeError(f"Ordinary E targets {actual.get_actor_label() if actual else None} instead of {expected.get_actor_label()}")
        press("E")
        yield
        release("E")
        yield from frames(.3)

    def reach(target, label):
        first, flat = elapsed(), u.Vector(target.x, target.y, 0)
        try:
            press("W")
            while True:
                here = feet()
                delta = flat - u.Vector(here.x, here.y, 0)
                if delta.length() <= 22:
                    break
                player.set_control_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(), delta))
                if elapsed() - first > 10:
                    raise RuntimeError(f"Ordinary W could not reach {label}: {xyz(here)} -> {xyz(target)}")
                yield from wait(label)
        finally:
            release("W")
        yield from frames(.2)
        result["walk"].append({"waypoint": label, "toCm": xyz(feet())})

    def photo(name, ui=False):
        if not RHI:
            return
        files = Path(u.Paths.convert_relative_path_to_full(u.Paths.screen_shot_dir()))
        before = set(files.rglob("*.png")) if files.exists() else set()
        u.SystemLibrary.execute_console_command(game, "shot showui" if ui else "shot", player)
        found = None
        end = time.monotonic() + 15
        while found is None:
            fresh = [p for p in (set(files.rglob("*.png")) if files.exists() else set()) - before if p.stat().st_size > 1000]
            found = fresh[0] if fresh else None
            if found is None:
                if time.monotonic() > end:
                    raise RuntimeError("No screenshot for " + name)
                yield from wait("capturing " + name)
        yield from frames(.3)
        shutil.copyfile(found, RESULTS / (name + ".png"))
        result["shots"][name] = str(RESULTS / (name + ".png"))

    def screen_param(name):
        return cinema.get_editor_property("Materials")[0].get_scalar_parameter_value(name)

    def text(actor):
        return str(actor.get_component_by_class(u.TextRenderComponent).get_editor_property("text"))

    def dialog():
        d = cinema.get_editor_property("Dialog")
        return d if d and d.is_in_viewport() else None

    def results():
        d = cinema.get_editor_property("Dialog")
        return [i for i in d.get_editor_property("ResultIds") if i] if d else []

    def click(name):
        dialog().get_editor_property(name).on_clicked.broadcast()

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(tagged("cinema:2677:listener")) == 1 and len(tagged("clubhouse:portal")) == 2:
                break
            yield from wait("starting normal PIE")
        player = pawn.get_controller()
        cinema, = tagged("cinema:2677:listener")
        cinema.set_editor_property("BridgeOverride", bridge)  # the launcher's -LundenCinemaBridge= for the editor's game
        cinema.call_method("Setup")
        entrance, = tagged("clubhouse:pick:entrance")
        exit_box, = tagged("clubhouse:pick:exit")
        if cinema.get_editor_property("Pending") or cinema.get_editor_property("Live"):
            raise RuntimeError("The posters must not be asked for at start-up")

        # 1. Into the clubhouse with E, then walk into the BIO: the day's posters come on entering
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(*club["outside"]) + u.Vector(0, 0, half + 20), False, True)
        yield from frames(.45)
        player.set_control_rotation(u.Rotator(yaw=-90))
        yield from frames(.3)
        arrived = u.Vector(*club["arrived"])
        inside = lambda: u.Vector(feet().x - arrived.x, feet().y - arrived.y, 0).length() < 60
        for attempt in range(3):
            yield from face(entrance.get_actor_location())
            yield from use(entrance)
            yield from frames(.5)
            if inside():
                break
        if not inside():
            raise RuntimeError(f"E at the playhouse did not lead in: {xyz(feet())}, entrance {xyz(entrance.get_actor_location())}")
        floor = next(row for row in club["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        centre.z = 0
        pt = lambda dx, dy, dz=0: centre + u.Vector(dx, dy, dz)
        yield from frames(1.0)
        if cinema.get_editor_property("Pending"):
            raise RuntimeError("The hall is not the BIO: no poster request yet")
        for label, point in (("hall west", pt(-560, 350)), ("BIO passage", pt(-600, 95)), ("BIO south-east aisle", pt(-370, 95))):
            yield from reach(point, label)
        def state():
            names = ("Bridge", "BridgeOverride", "Pending", "PendingKind", "Visited", "Live", "RoomCentre", "RoomExtent")
            out = {}
            for n in names:
                try:
                    v = cinema.get_editor_property(n)
                    out[n] = xyz(v) if isinstance(v, u.Vector) else str(v)
                except Exception as e:
                    out[n] = "?" + str(e)[:60]
            out["pawn"] = xyz(pawn.get_actor_location())
            out["files"] = sorted(p.name for p in Path(bridge).iterdir())
            out["tick"] = cinema.is_actor_tick_enabled()
            return out
        result["visit"] = state()
        try:
            yield from until(lambda: cinema.get_editor_property("Live"), "the day's posters", 25)
        except RuntimeError:
            before = state()
            cinema.call_method("Visit")
            raise RuntimeError("No posters: " + json.dumps(before) + " after a direct Visit: " + json.dumps(state()))
        ids = list(cinema.get_editor_property("PosterIds"))
        if ids[:len(worker_ids)] != worker_ids:
            raise RuntimeError(f"The posters {ids} are not the Worker's {worker_ids}")
        titles = [text(a) for a in cinema.get_editor_property("Titles")]
        modes = [cinema.get_editor_property("Materials")[i + 1].get_scalar_parameter_value("Mode") for i in range(len(spec["posters"]))]
        thumbs = []
        for i in range(len(worker_ids)):
            tex = cinema.get_editor_property("Materials")[i + 1].get_texture_parameter_value("Thumb")
            thumbs.append([tex.blueprint_get_size_x(), tex.blueprint_get_size_y()] if tex else None)
        expected_titles = [next(i["title"] for i in live if i["id"] == v) for v in worker_ids]
        for i, title in enumerate(expected_titles):
            if modes[i] != 2 or thumbs[i] != [480, 360]:
                raise RuntimeError(f"Poster {i} lacks its film's picture: mode {modes[i]}, picture {thumbs[i]}")
            if title.split()[0].strip(":") not in titles[i]:
                raise RuntimeError(f"Poster {i} reads {titles[i]!r}, not {title!r}")
        result["posters"] = {"ids": ids, "titles": titles, "modes": modes, "thumbnails": thumbs}
        yield from reach(pt(-370, -160), "BIO rear aisle")
        poster = spec["posters"][3]
        yield from face(u.Vector(*poster["centre"]))
        yield from photo("unreal-bio-posters")

        # 2. The screen at rest, then E on it opens the dialog with the web's suggestions
        yield from reach(pt(-600, -160), "BIO central aisle")
        screen = u.Vector(*spec["screen"]["centre"])
        yield from face(screen)
        if screen_param("Show") != 0:
            raise RuntimeError("The screen must start at rest (BION / Vad vill du se?)")
        yield from photo("unreal-bio-screen-idle")
        screen_use = next(a for a in tagged("cinema:2677:pick") if a.get_attach_parent_actor().get_editor_property("Id") == "cinema-screen")
        yield from reach(pt(-760, -160), "BIO screen front")
        yield from face(screen)
        if aimed() != screen_use:
            box = screen_use.get_component_by_class(u.BoxComponent)
            camera = player.player_camera_manager
            raise RuntimeError("Screen pick: " + json.dumps({"pick": xyz(screen_use.get_actor_location()), "extent": xyz(box.get_scaled_box_extent()),
                "rot": str(screen_use.get_actor_rotation()), "parent": xyz(screen_use.get_attach_parent_actor().get_actor_location()),
                "eye": xyz(camera.get_camera_location()), "screen": xyz(screen), "hit": aimed().get_actor_label() if aimed() else None,
                "response": str(box.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY)), "enabled": str(box.get_collision_enabled())}))
        yield from use(screen_use)
        yield from until(lambda: dialog() is not None, "the film dialog")
        if not player.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("The dialog must hand the mouse to the player")
        yield from until(lambda: len(results()) > 0, "the suggestions", 25)
        result["suggestions"] = results()
        yield from frames(1.0)
        yield from photo("unreal-bio-dialog-suggestions", ui=True)

        # 3. A typed search, then a picked result: the dialog closes and the screen shows that film
        d = dialog()
        query = d.get_editor_property("QueryBox")
        result["queryContrast"] = query_contrast(query)
        query.set_text(u.Text("rymden dokumentär"))
        before = results()
        click("SearchButton")
        yield from until(lambda: results() and results() != before, "the search results", 25)
        found = results()
        result["search"] = found
        yield from frames(1.0)
        yield from photo("unreal-bio-dialog-search", ui=True)
        click("Result0")
        yield from until(lambda: dialog() is None, "the dialog closing on a choice")
        if player.get_editor_property("show_mouse_cursor"):
            raise RuntimeError("A choice must give the controls back")
        yield from until(lambda: cinema.get_editor_property("Chosen") == found[0], "the chosen film", 25)
        yield from until(lambda: screen_param("HasThumb") == 1, "the film's picture on the screen", 10)
        result["chosen"] = {"id": found[0], "title": text(cinema.get_editor_property("FilmTitle"))}
        yield from reach(pt(-450, -160), "BIO seats")
        yield from face(screen)
        yield from photo("unreal-bio-screen-film")

        # 4. E on a film poster chooses that film
        target = spec["posters"][4]
        pick = next(a for a in tagged("cinema:2677:pick") if a.get_attach_parent_actor().get_editor_property("Id") == "cinema-poster-4")
        yield from reach(pt(-370, u.Vector(*target["centre"]).y - centre.y), "east wall poster")
        yield from face(u.Vector(*target["centre"]))
        yield from use(pick)
        want = cinema.get_editor_property("PosterIds")[4]
        yield from until(lambda: cinema.get_editor_property("Chosen") == want, "the poster's film", 25)
        result["posterChoice"] = {"id": want, "title": text(cinema.get_editor_property("FilmTitle"))}

        # 5. An unavailable film: its error on the dark screen and in the dialog; the dialog still closes
        yield from reach(pt(-370, -160), "BIO rear aisle again")
        yield from reach(pt(-600, -160), "BIO central aisle again")
        yield from reach(pt(-760, -160), "BIO screen front again")
        yield from face(screen)
        if aimed() != screen_use:
            raise RuntimeError(f"Screen pick again: eye {xyz(player.player_camera_manager.get_camera_location())}, hit {aimed().get_actor_label() if aimed() else None}")
        yield from use(screen_use)
        yield from until(lambda: dialog() is not None, "the film dialog again")
        dialog().get_editor_property("QueryBox").set_text(u.Text("https://youtu.be/AAAAAAAAAAA"))
        click("SearchButton")
        yield from until(lambda: cinema.get_editor_property("Notice") == MISSING, "the unavailable film's message", 25)
        if screen_param("Show") != 1 or screen_param("HasThumb") != 0 or text(cinema.get_editor_property("Caption")) != MISSING:
            raise RuntimeError("An unavailable film must leave a dark screen with its message")
        yield from frames(.5)
        yield from photo("unreal-bio-unavailable-dialog", ui=True)
        click("CloseButton")
        yield from until(lambda: dialog() is None and not player.get_editor_property("show_mouse_cursor"), "closing the dialog")
        yield from reach(pt(-450, -160), "BIO seats again")
        yield from face(screen)
        yield from photo("unreal-bio-unavailable")
        result["unavailable"] = {"caption": text(cinema.get_editor_property("Caption"))}

        # 6. The way out stays free: through the BIO passage and the hall to the door, E, outside
        for label, point in (("BIO south aisle", pt(-600, 95)), ("hall after BIO", pt(-600, 330)), ("hall centre", pt(0, 330))):
            yield from reach(point, label)
        yield from reach(u.Vector(*club["arrived"]), "clubhouse exit")
        yield from face(exit_box.get_actor_location())
        yield from use(exit_box)
        out = feet()
        target = club["outside"]
        if u.Vector(out.x - target[0], out.y - target[1], 0).length() > 15:
            raise RuntimeError(f"The exit did not lead outside: {xyz(out)} vs {target}")
        result["exited"] = xyz(out)
        centres = {"cinema-screen": spec["screen"]["centre"], **{f"cinema-poster-{i}": p["centre"] for i, p in enumerate(spec["posters"])}}
        for a in tagged("cinema:2677:pick"):
            ident = a.get_attach_parent_actor().get_editor_property("Id")
            if (a.get_actor_location() - u.Vector(*centres[ident])).length() > 1:
                raise RuntimeError(f"Ordinary E moved the {ident} target to {xyz(a.get_actor_location())}")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_CINEMA_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
