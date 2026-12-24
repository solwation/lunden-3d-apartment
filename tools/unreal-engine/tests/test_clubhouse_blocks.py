"""Use the physical Lime monitor through the stock Windows controls (#2353)."""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/ClubhouseBlocks2353"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)  # #3070: map load plus a slow PIE on a busy machine


@u.AutomationScheduler.add_latent_command
def lime_klossar():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["clubhouseBlocks"]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saves = save_isolation.isolate()
    deadline = time.monotonic() + 380
    results = {"engine": u.SystemLibrary.get_engine_version(), "screen": spec["station"], "shots": {}, "use": []}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {results}")
        yield

    def all_tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def await_value(message, test):
        end = u.GameplayStatics.get_time_seconds(game) + 2.5
        while not test():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(message)
            yield from wait(message)

    def frames(seconds, minimum=0, observe=None):
        end = u.GameplayStatics.get_time_seconds(game) + seconds
        remaining = minimum
        while remaining > 0 or u.GameplayStatics.get_time_seconds(game) < end:
            if observe is not None:
                observe()
            remaining -= 1
            yield from wait("waiting for game frames")

    def get(name):
        return receiver.get_editor_property(name)

    def drop_state():
        return {name: get(name) for name in ("Score", "Pieces", "Piece", "PieceY", "Running")}

    def list_ink():
        """#2353: bright pixels per row of the monitor's "Topplista" box (drawTopList's place and row height)."""
        target = get("RenderTarget")
        w, h = spec["canvas"]
        line = h * .84 / 11.6
        ink = []
        for row in range(1, 4):
            top = h * .08 + line * (.55 + row) + 2
            count = 0
            for y in range(int(top), int(top + line * .6), 2):
                for x in range(int(w * .60), int(w * .80), 2):
                    pixel = u.RenderingLibrary.read_render_target_pixel(game, target, x, y)
                    count += max(pixel.r, pixel.g, pixel.b) > 110
            ink.append(count)
        return ink

    def screen_export(name):
        if RHI:
            u.RenderingLibrary.export_render_target(game, get("RenderTarget"), str(RESULTS), name + "-screen")

    def aim(at):
        origin = player.player_camera_manager.get_camera_location()
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(origin, at))
        yield from frames(.13)

    def key(key_name, seconds=.075, observe=None):
        # A capture frame can consume a duration-based Space pulse before the
        # game samples it. Keep the existing stock E pulse for world interaction.
        # #3070: every key at least two game frames: in a slow PIE (a few frames per second) a 0.075 s press lasted
        # one frame, which the station's Tick could read before the controller had applied the injected key.
        minimum = 4 if key_name == "SpaceBar" else 2
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key_name} 1", player)
        try:
            yield from frames(seconds, minimum, observe)
        finally:
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key_name}", player)
        yield from frames(.11, minimum)

    def toggle_screen(active, message):
        started = u.GameplayStatics.get_time_seconds(game)
        samples = []
        yield from key("E", observe=lambda: samples.append(get("Session")))
        samples.append(get("Session"))
        probe = {"expected": active, "startedAt": round(started, 3), "frames": samples}
        u.log("LUNDEN_CLUBHOUSE_BLOCKS_USE " + json.dumps(probe))
        yield from await_value(message, lambda: get("Session") == active)
        if sum(a != b for a, b in zip(samples, samples[1:])) != 1:
            raise RuntimeError("One ordinary E pulse must toggle the monitor exactly once: " + json.dumps(probe))
        results["use"].append(probe)

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        results["shots"][name] = viewport_capture.verify(target, requested)

    def walking(walk_key="W"):
        yield from aim(centre)
        yield from frames(0, 3)  # #3070: let the restored movement settle for a few frames in a slow PIE
        before = pawn.get_actor_location()
        yield from key(walk_key, .15)
        moved = pawn.get_actor_location() - before
        if u.Vector(moved.x, moved.y, 0).length() < 15:
            raise RuntimeError(f"Ordinary {walk_key} should move the player while Lime is idle, moved {moved}")
        return round(u.Vector(moved.x, moved.y, 0).length(), 3)

    def check_screen_hit():
        camera = player.player_camera_manager
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 220
        hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                               [pawn], u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        fields = hit.to_tuple() if hit else None
        tagged = fields[9] if fields and fields[0] else None
        if tagged != pick:
            other = tagged.get_actor_label() if tagged else None
            raise RuntimeError(f"The ordinary use ray hits {other} ahead of the physical Lime monitor")

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(all_tagged("clubhouse-blocks:receiver")) == 1:
                break
            yield from wait("starting normal PIE")
        player = pawn.get_controller()
        receiver, = all_tagged("clubhouse-blocks:receiver")
        pick, = all_tagged("clubhouse-blocks:pick")
        surface, = all_tagged("clubhouse-blocks:surface")
        for tag in ("clubhouse:listener", "world-time:shared", "courtyard-cat:Kanel"):
            if len(all_tagged(tag)) != 1:
                raise RuntimeError("The normal map should continue to load " + tag)
        centre = u.Vector(*spec["screen"]["centre"])
        expected = u.Vector(*spec["screen"]["approach"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(expected + u.Vector(45, 0, half + 20), False, True):
            raise RuntimeError("Could not place the fixture in front of Lime")
        yield from frames(.7)
        jump = pawn.character_movement.get_editor_property("jump_z_velocity")
        results["walkingBeforeCm"] = yield from walking()
        yield from aim(centre)
        check_screen_hit()
        yield from photo("lime-ready")
        yield from frames(.15, 4)
        yield from toggle_screen(True, "E did not open the physical Lime monitor")
        if surface != get("Surface") or not get("RenderTarget") or not player.is_move_input_ignored():
            raise RuntimeError("The physical monitor must own the visible canvas and the active movement lock")

        before = pawn.get_actor_location()
        yield from key("SpaceBar")
        yield from await_value("Mellanslag did not start a Klossar round", lambda: get("Running"))
        spawn = get("SpawnX")[get("Piece")]
        start_x = get("PieceX")
        aim_x = start_x - 1
        moved = receiver.call_method("MovePiece", (-1, 0))
        after = get("PieceX")
        restored = receiver.call_method("MovePiece", (1, 0))
        returned = get("PieceX")
        probe = {"spawnX": spawn, "startX": start_x, "dx": -1, "targetX": aim_x, "directX": after,
                 "restoredX": returned, "session": get("Session")}
        u.log("LUNDEN_CLUBHOUSE_BLOCKS_DIRECT " + json.dumps(probe))
        if not moved or not restored or start_x != spawn or after != aim_x or returned != spawn:
            raise RuntimeError(f"The move graph with explicit Dx=-1 must move and restore the spawn column: {probe}")
        sampled = []
        yield from key("Left", observe=lambda: sampled.append(get("PieceX")))
        x = get("PieceX")
        probe["physicalLeft"] = [*sampled, x]
        results["movement"] = probe
        u.log("LUNDEN_CLUBHOUSE_BLOCKS_PHYSICAL " + json.dumps(probe))
        if x != spawn - 1:
            raise RuntimeError(f"Ordinary left must move the piece by one column, got {x} from {spawn}")
        yield from key("D")
        if get("PieceX") != spawn:
            raise RuntimeError("Ordinary D must move the piece back to its starting column")
        yield from key("W", .2)
        s = spec["rules"]["pieces"][get("Piece")]["id"]
        if get("Turn") != (0 if s == "O" else 1):
            raise RuntimeError("Ordinary W should rotate the current piece unless it is the square")
        yield from key("Down")
        position = pawn.get_actor_location()
        if (position - before).length() > 5 or pawn.character_movement.get_editor_property("jump_z_velocity") != 0:
            raise RuntimeError("Computer keys moved or jumped the ordinary player instead of the selected game")
        yield from aim(centre)
        yield from photo("lime-playing")

        drop = {"before": drop_state(), "targetY": receiver.call_method("FindDrop"), "frames": []}
        yield from key("SpaceBar", observe=lambda: drop["frames"].append(
            [get("HeldControls")[0], get("Score"), get("Pieces"), get("PieceY")]))
        first = get("Score")
        drop["after"] = drop_state()
        if first < spec["rules"]["hardDrop"] or get("Pieces") != 1:
            drop["directBefore"] = drop_state()
            receiver.call_method("HardDrop")
            drop["directAfter"] = drop_state()
            raise RuntimeError("Ordinary Space did not drop, score and lock the first piece: " + json.dumps(drop))
        u.log("LUNDEN_CLUBHOUSE_BLOCKS_DROP " + json.dumps(drop))
        results["firstDrop"] = drop
        results["firstDropScore"] = first
        for _ in range(spec["rules"]["rows"]):
            if get("GameOver"):
                break
            yield from key("SpaceBar")
        if get("Running") or not get("GameOver") or get("BestScore") != get("Score") or get("Score") < first:
            raise RuntimeError("Stacking through normal Space presses must end the round and record its actual score")
        results["round"] = {name: get(name) for name in ("Score", "Lines", "Level", "Pieces", "BestScore")}
        if len(list((PROJECT / "Saved/SaveGames").glob("LundenKlossar-*.sav"))) != 1:
            raise RuntimeError("The record should persist in the active player's normal local save")
        if RHI:
            results["listInkAfterRound"] = list_ink()
            if not (results["listInkAfterRound"][0] and not results["listInkAfterRound"][1]):
                raise RuntimeError(f"The game-over card should list exactly the one kept round: {results['listInkAfterRound']}")
        screen_export("lime-record")
        yield from photo("lime-record")
        yield from aim(centre)
        check_screen_hit()
        yield from toggle_screen(False, "E did not leave the physical monitor")
        if player.is_move_input_ignored() or pawn.character_movement.get_editor_property("jump_z_velocity") != jump:
            raise RuntimeError("The game left a movement or jump change behind")
        # #3070: back away from the desk: in a slow PIE the first W's long frames can already reach the desk
        results["walkingAfterCm"] = yield from walking("S")
        yield from aim(centre)
        check_screen_hit()
        yield from toggle_screen(True, "E did not reopen Lime")
        if get("BestScore") != results["round"]["BestScore"]:
            raise RuntimeError("The real record was not reloaded after leaving and reopening Lime")
        results["savedRecord"] = get("BestScore")

        # A separate, near-complete row exercises native compaction with an ordinary drop.
        # Its synthetic setup happens after checking the real round's persisted score.
        yield from key("SpaceBar")
        yield from await_value("Mellanslag did not start a second round", lambda: get("Running"))
        rules = spec["rules"]
        cols, rows = rules["cols"], rules["rows"]
        shape = rules["pieces"][get("Piece")]["turns"][get("Turn")]
        lowest = max(y for _, y in shape)
        holes = {get("PieceX") + x for x, y in shape if y == lowest}
        receiver.set_editor_property("Cells", [0] * (cols * (rows - 1)) + [0 if x in holes else 1 for x in range(cols)])
        yield from key("SpaceBar")
        line = {"score": get("Score"), "lines": get("Lines"), "pieces": get("Pieces"), "seededBottomHoles": sorted(holes)}
        if line["lines"] != 1 or line["pieces"] != 1 or line["score"] <= rules["lineScores"][1]:
            raise RuntimeError("Space must clear and score the prepared line: " + json.dumps(line))
        results["preparedLineClear"] = line

        yield from toggle_screen(False, "E did not leave Lime again")
        if player.is_move_input_ignored() or u.GameplayStatics.get_player_character(game, 0) != pawn:
            raise RuntimeError("Klossar must restore standard control of the same pawn")
        # Send two independent E presses close together, with no rendering or
        # movement between them, to check that the filter still allows a quick exit.
        t0 = u.GameplayStatics.get_time_seconds(game)
        yield from frames(0, 4)
        frame = (u.GameplayStatics.get_time_seconds(game) - t0) / 4  # #3070: this machine's current game frame
        yield from toggle_screen(True, "E did not reopen Lime for the quick exit")
        yield from frames(.035)
        yield from toggle_screen(False, "The second deliberate E did not close Lime")
        gap = round(results["use"][-1]["startedAt"] - results["use"][-2]["startedAt"], 3)
        # (#2693: the upper bound is the test's own pacing in frames; the furnished clubhouse renders slower, 0.359 s seen)
        # (#3070: two key pulses of at least two frames each plus their release frames: in a slow PIE that is longer)
        results["quickPair"] = {"gap": gap, "frame": round(frame, 3)}
        if not .18 <= gap <= max(.45, 10 * frame) or player.is_move_input_ignored():
            raise RuntimeError(f"The deliberate E pair must release standard control within its quick interval, got {gap}s")
        results["quickUseSeconds"] = gap

        # #2353: a new play session: the same profile's rounds are read back and listed on Klossar's start card
        first_score, second_score = results["round"]["Score"], line["score"]
        levels.editor_request_end_play()
        while editor.get_game_world():
            yield from wait("ending the first play session")
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(all_tagged("clubhouse-blocks:receiver")) == 1:
                break
            yield from wait("starting the second PIE")
        player = pawn.get_controller()
        receiver, = all_tagged("clubhouse-blocks:receiver")
        pick, = all_tagged("clubhouse-blocks:pick")
        if not pawn.set_actor_location(expected + u.Vector(45, 0, pawn.capsule_component.get_scaled_capsule_half_height() + 20),
                                       False, True):
            raise RuntimeError("Could not place the fixture in front of Lime again")
        yield from frames(.7)
        yield from aim(centre)
        check_screen_hit()
        yield from toggle_screen(True, "E did not open Lime after the restart")
        rounds = [score for board, score in zip(get("RoundBoards"), get("RoundScores")) if board == "klossar"]
        results["roundsAfterRestart"] = rounds
        if rounds != sorted([first_score, second_score], reverse=True):
            raise RuntimeError(f"The kept Klossar rounds should be read back after a restart: {rounds}")
        yield from frames(.3, 4)
        if RHI:
            results["listInkAfterRestart"] = list_ink()
            ink = results["listInkAfterRestart"]
            if not (ink[0] and ink[1] and not ink[2]):
                raise RuntimeError(f"Klossar's start card should list both kept rounds: {ink}")
        screen_export("lime-restarted")
        u.SystemLibrary.execute_console_command(game, "fov 34", player)
        yield from frames(1.5, 8)
        yield from photo("lime-restarted")
        u.SystemLibrary.execute_console_command(game, "fov 0", player)
        yield from toggle_screen(False, "E did not leave Lime after the restart")
        (RESULTS / "result.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_CLUBHOUSE_BLOCKS_PIE_OK " + json.dumps(results))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saves, editor)
