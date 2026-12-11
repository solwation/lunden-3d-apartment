"""Play the clubhouse billiards with ordinary controls (#2679).

PIE on L_Lunden: the controller's fixed-step physics against the web fixtures in billiard-contract.json; then real E
through the playhouse, E on the cue rack, a charged free-play break (E, wait, E), E on the board for 8-boll, the
contract's scripted round (the table laid for each stroke, each stroke a real charged E-E along the view) with the web's
messages, turns, groups, scores and winner after every stroke, E on the finished table (refused), and E on "Ny omgång"
for a fresh rack. Pictures under Saved/Billiards2679 when rendering.
"""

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

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Billiards2679"
CONTRACT = json.loads((REPO / "tools/unreal-engine/billiard-contract.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(420)
GROUP = {None: 0, "solid": 1, "stripe": 2}


def xyz(vector):
    return [round(vector.x, 3), round(vector.y, 3), round(vector.z, 3)]


@u.AutomationScheduler.add_latent_command
def billiards():
    measured = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
    spec = measured["clubhouse"]
    if not u.EditorLoadingAndSavingUtils.load_map(WORLD):
        raise RuntimeError("The composed map is required")
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 400
    result = {"engine": u.SystemLibrary.get_engine_version(), "walk": [], "shots": {}, "fixtures": [], "strokes": []}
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

    def press(key):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", player)

    def release(key):
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", player)

    def face(target):
        camera = player.player_camera_manager
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target))
        yield from frames(.14)

    def use(expected=None):
        if expected is not None:
            camera = player.player_camera_manager
            eye = camera.get_camera_location()
            target = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 220
            hit = u.SystemLibrary.line_trace_single(game, eye, target, u.TraceTypeQuery.ECC_VISIBILITY, False,
                                                   [pawn], u.DrawDebugTrace.NONE, True)
            if isinstance(hit, tuple):
                hit = hit[-1] if hit[0] else None
            actor = hit.to_tuple()[9] if hit and hit.to_tuple()[0] else None
            if actor != expected:
                actual = actor.get_actor_label() if actor else None
                raise RuntimeError(f"Ordinary E targets {actual} instead of {expected.get_actor_label()} at {xyz(eye)}")
        press("E")
        yield
        release("E")
        yield from frames(.26)

    def verify_anchors():
        for key, proxy in (("entrance", entrance), ("exit", exit_box)):
            centre = u.Vector(*spec[key]["center"])
            if (proxy.get_actor_location() - centre).length() > 0.1:
                raise RuntimeError(f"Ordinary E moved the {key} trigger from {xyz(centre)} to {xyz(proxy.get_actor_location())}")

    def reach(target, label):
        start = feet()
        first = elapsed()
        flat = u.Vector(target.x, target.y, 0)
        try:
            press("W")
            while True:
                here = feet()
                delta = flat - u.Vector(here.x, here.y, 0)
                if delta.length() <= 22:
                    break
                player.set_control_rotation(u.MathLibrary.find_look_at_rotation(u.Vector(), delta))
                if elapsed() - first > 10:
                    raise RuntimeError(f"Ordinary W could not reach {label}: {xyz(here)} → {xyz(target)}")
                yield from wait(label)
        finally:
            release("W")
        yield from frames(.22)
        end = feet()
        if u.Vector(end.x - flat.x, end.y - flat.y, 0).length() > 45:
            raise RuntimeError(f"The pawn did not stay within the walking waypoint {label}: {xyz(end)}")
        result["walk"].append({"waypoint": label, "fromCm": xyz(start), "toCm": xyz(end)})
        return end

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(target, requested)

    def check_landing(target, label):
        actual = feet()
        error = u.Vector(actual.x - target[0], actual.y - target[1], 0).length()
        if error > 12 or abs(actual.z - target[2]) > 50:
            raise RuntimeError(f"{label} landed at {xyz(actual)} for {target}, horizontal error {error:.1f} cm")
        result[label] = {"feetCm": xyz(actual), "horizontalErrorCm": round(error, 3)}

    def prop(name):
        return ctrl.get_editor_property(name)

    def vec2(v):
        return [v.x, v.y]

    def table_world(tx, tz, height=0):
        c, ax, az = (u.Vector(*CONTRACT["table"][k]) for k in ("centre", "axisX", "axisZ"))
        return c + ax * tx + az * tz + u.Vector(0, 0, height)

    def fixtures():
        tolerance = 1e-5
        for fx in CONTRACT["physics"]:
            active, pos, vel = [False] * 16, [u.Vector()] * 16, [u.Vector()] * 16
            for b in fx["start"]:
                active[b["id"]], pos[b["id"]], vel[b["id"]] = True, u.Vector(*b["p"], 0), u.Vector(*b["v"], 0)
            ctrl.set_editor_property("Active", active)
            ctrl.set_editor_property("Positions", pos)
            ctrl.set_editor_property("Velocities", vel)
            ctrl.set_editor_property("FirstHit", -1)
            ctrl.set_editor_property("InShot", False)
            for _ in range(fx["steps"]):
                ctrl.call_method("PhysicsStep")
            worst = 0
            for b in fx["end"]:
                p, v = prop("Positions")[b["id"]], prop("Velocities")[b["id"]]
                if prop("Active")[b["id"]] != b["active"]:
                    raise RuntimeError(f"Fixture {fx['name']}: ball {b['id']} active {prop('Active')[b['id']]}, web {b['active']}")
                worst = max(worst, abs(p.x - b["p"][0]), abs(p.y - b["p"][1]), abs(v.x - b["v"][0]), abs(v.y - b["v"][1]))
            hit = prop("FirstHit")
            if worst > tolerance or hit != (fx["firstHit"] if fx["firstHit"] is not None else -1):
                raise RuntimeError(f"Fixture {fx['name']} differs from the web: {worst} m(/s), first hit {hit} vs {fx['firstHit']}")
            result["fixtures"].append({"name": fx["name"], "steps": fx["steps"], "maxDifference": worst})

    def lay(spots):
        """billiard-contract.mjs place(): listed balls at their spots, every other active object ball parked."""
        active, pos = list(prop("Active")), list(prop("Positions"))
        k = 0
        for i in range(16):
            if str(i) in spots:
                active[i], pos[i] = True, u.Vector(*spots[str(i)], 0)
            elif active[i]:
                pos[i] = u.Vector(-1.05 + 0.15 * k, 0.45, 0)
                k += 1
        ctrl.set_editor_property("Active", active)
        ctrl.set_editor_property("Positions", pos)
        ctrl.set_editor_property("Velocities", [u.Vector()] * 16)
        ctrl.call_method("DrawBalls")

    def stand_and_aim(direction, label):
        """Stand on the table's far side from the stroke and look along it at the cue ball (the aim is the view)."""
        cue = prop("Positions")[0]
        ball = table_world(cue.x, cue.y, CONTRACT["table"]["heightCm"] + 3)
        tx, tz = direction
        ax, az = (u.Vector(*CONTRACT["table"][k]) / 100 for k in ("axisX", "axisZ"))
        world_dir = ax * tx + az * tz
        feet_at = ball - world_dir * 120
        feet_at.z = 0
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        if not pawn.set_actor_location(feet_at + u.Vector(0, 0, half + 3), False, True):
            raise RuntimeError("Could not stand at the table for " + label)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.35)
        yield from face(ball)

    def charged_stroke(direction, hold, label):
        yield from stand_and_aim(direction, label)
        before = prop("Strokes")
        yield from use(table)
        if not prop("Charging"):
            raise RuntimeError(f"The first E on the table must start charging ({label}): {prop('BlockReason')}")
        yield from frames(hold)
        yield from use(table)
        if prop("Strokes") != before + 1:
            raise RuntimeError(f"The second E must strike ({label}): {prop('BlockReason')}")
        power = prop("LastPower")
        while prop("InShot"):
            yield from wait(f"the stroke {label} to settle")
        yield from frames(.2)
        return power

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            ctrls = tagged("billiards:controller") if game else []
            if pawn and ctrls and len(tagged("clubhouse:portal")) == 2:
                break
            yield from wait("starting normal PIE")
        ctrl, = ctrls
        player = pawn.get_controller()
        picks = {}
        for key in ("table", "mode", "rack", "cues"):
            picks[key], = tagged("billiards:pick:" + key)
        table = picks["table"]
        if any(not a.get_editor_property("hidden") for a in tagged("clubhouse:billiardBall")):
            raise RuntimeError("The exported static balls must be hidden while the controller plays")

        # 1. Physics parity with the web fixtures (direct steps, before any frame touches the table)
        fixtures()
        ctrl.call_method("NewRack", (0,))
        rack = [vec2(p) for p in prop("Positions")]
        if any(abs(a - b) > 1e-9 for p, q in zip(rack, CONTRACT["rack"]) for a, b in zip(p, q)):
            raise RuntimeError("NewRack must lay the web's rack")

        # 2. Ordinary entry and the cue from the rack
        entrance, = tagged("clubhouse:pick:entrance")
        outside = u.Vector(*spec["outside"])
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(outside + u.Vector(0, 0, half + 20), False, True)
        yield from frames(.45)
        yield from face(entrance.get_actor_location())
        yield from use(entrance)
        floor = next(row for row in spec["boxes"] if row["role"] == "floor")
        centre = (u.Vector(*floor["min"]) + u.Vector(*floor["max"])) / 2
        centre.z = 0
        pt = lambda dx, dy, dz=0: centre + u.Vector(dx, dy, dz)
        for label, point in (("hall centre", pt(0, 330)), ("BILJARD passage", pt(0, 80)), ("BILJARD east", pt(230, 80)),
                             ("cue rack", pt(230, -275))):
            yield from reach(point, label)
        yield from face(picks["cues"].get_actor_location())
        yield from use(picks["cues"])
        if not prop("HasCue"):
            raise RuntimeError("E on the cue rack must give a cue")

        # 3. A charged free-play break with real E presses
        if prop("Mode") != 0 or prop("Message") != "Skjut fritt":
            raise RuntimeError(f"The table starts in free play: {prop('Mode')} {prop('Message')}")
        power = yield from charged_stroke((1, 0), .55, "break")
        sunk = sum(1 for i, on in enumerate(prop("Active")) if i and not on)
        ctrl.call_method("Score")
        if prop("Message") != "Skjut fritt" or prop("Total") != sunk:
            raise RuntimeError(f"Free play after the break: {prop('Message')}, total {prop('Total')} for {sunk} sunk")
        result["break"] = {"power": power, "sunk": sunk, "firstHit": prop("FirstHit")}
        yield from photo("break")

        # 4. E on the board's left half: 8-boll
        for label, point in (("west of the table", pt(-150, -60)), ("board", pt(-200, -183))):
            yield from reach(point, label)
        yield from face(picks["mode"].get_actor_location())
        yield from use(picks["mode"])
        if prop("Mode") != 1 or prop("Message") != "Spelare 1 inleder" or not all(prop("Active")):
            raise RuntimeError(f"E on Läge must rack an 8-ball game: {prop('Mode')} {prop('Message')}")

        # 5. The contract's scripted round, each stroke charged with real E presses
        for i, (row, web) in enumerate(zip(CONTRACT["round"]["placements"], CONTRACT["round"]["strokes"])):
            lay(row["spots"])
            power = yield from charged_stroke(row["dir"], .45 + .1 * i, f"stroke {i + 1}")
            ctrl.call_method("Score")
            got = {"message": prop("Message"), "turn": prop("Turn"), "groups": list(prop("Groups")), "over": prop("Over"),
                   "winner": prop("Winner"), "players": list(prop("PlayerScores")), "total": prop("Total"), "firstHit": prop("FirstHit")}
            want = {"message": web["message"], "turn": web["turn"], "groups": [GROUP[x] for x in web["groups"]], "over": web["over"],
                    "winner": -1 if web["winner"] is None else web["winner"], "players": [x if x is not None else 0 for x in web["players"]],
                    "total": web["total"], "firstHit": -1 if web["firstHit"] is None else web["firstHit"]}
            if got != want:
                debug = {"aim": vec2(prop("AimDir")), "strokeDir": vec2(prop("StrokeDir")), "origin": vec2(prop("StrokeOrigin")),
                         "p0": vec2(prop("Positions")[0]), "p1": vec2(prop("Positions")[1]), "power": power,
                         "view": str(player.get_control_rotation()), "feet": xyz(feet()), "active": list(prop("Active"))}
                raise RuntimeError(f"Stroke {i + 1} ({row['about']}) differs from the web: {got} vs {want}; {debug}")
            result["strokes"].append({"about": row["about"], "power": power, **got})
            if i == 0:
                yield from photo("groups-chosen")
        for label, point in (("south of the table", pt(150, 0)), ("south-west", pt(-150, 0)), ("board again", pt(-200, -183))):
            yield from reach(point, label)
        yield from face(pt(-288, -183, 125))
        yield from frames(.2)
        yield from photo("round-over")

        # 6. The finished table refuses a stroke; "Ny omgång" racks a new round
        yield from stand_and_aim((1, 0), "after the round")
        yield from use(table)
        if prop("Charging") or prop("BlockReason") != CONTRACT["texts"]["over"]:
            raise RuntimeError(f"The finished round must refuse: {prop('BlockReason')}")
        for label, point in (("south for a new round", pt(-150, 0)), ("board for a new round", pt(-200, -183))):
            yield from reach(point, label)
        yield from face(picks["rack"].get_actor_location())
        yield from use(picks["rack"])
        ctrl.call_method("Score")
        fresh = [vec2(p) for p in prop("Positions")]
        if (prop("Message") != "Spelare 1 inleder" or prop("Over") or prop("Winner") != -1 or list(prop("Groups")) != [0, 0]
                or not all(prop("Active")) or prop("Total") != 0 or any(abs(a - b) > 1e-9 for p, q in zip(fresh, CONTRACT["rack"]) for a, b in zip(p, q))):
            raise RuntimeError(f"Ny omgång must rack a fresh 8-ball game: {prop('Message')} {list(prop('Groups'))}")
        yield from face(pt(-288, -183, 125))
        yield from frames(.2)
        yield from photo("new-round")
        result["newRound"] = {"message": prop("Message"), "mode": prop("Mode")}
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_BILLIARDS_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
