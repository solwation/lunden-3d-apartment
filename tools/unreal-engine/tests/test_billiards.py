"""Play the clubhouse billiards with ordinary controls (#2679).

PIE on L_Lunden: the controller's fixed-step physics against the web fixtures in billiard-contract.json; then real E
through the playhouse, E on the cue rack, a charged free-play break (E, wait, E), E on the board for 8-boll, the
contract's scripted round (the table laid for each stroke, each stroke a real charged E-E along the view) with the web's
messages, turns, groups, scores and winner after every stroke, E on the finished table (refused), and E on "Ny omgång"
for a fresh rack. Pictures under Saved/Billiards2679 when rendering.
#3000: the physics' sound calls against the web's onSound for three fixtures; the balls' numeral material and their roll
(the top turns towards the motion); the table blocked with its prompt before a cue is taken; the held cue in the view
(hidden while the table's cue shows); the power meter while charging (and a pause cancelling the charge); the impact
sounds of the break; the badge for the finished table's refusal; the tapered cue mesh, the arm holding the taken cue at the
contract's pose and no inventory place selected while it is held.
"""

import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import pie_walk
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
BALLS_VIEW = {"feet": (0.2, -0.85), "look": (0.45, 0.0)}  # #3000: the rack seen from the table's side (as the web picture)
HELD_VIEW = {"feet": (-0.6, -1.0), "look": (0.6, 0.3), "lookCm": 120}  # #3000: the held cue, looking over the table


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

    def reach(target, label):  # #3206, #3213: the shared low-fps-safe walk
        return (yield from pie_walk.reach(target, label, pawn=pawn, player=player, feet=feet, press=press, release=release,
                                          wait=wait, frames=frames, elapsed=elapsed, xyz=xyz, log=result["walk"]))

    def photo(name, ui=False):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        if ui:  # #3000: the HUD (meter, badge) is in the picture: the shot command's showui
            u.SystemLibrary.execute_console_command(game, f'shot showui filename="{target.as_posix()}" -nosuffix', player)
            requested = None
        else:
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

    def check_board(eight):
        ui, width = CONTRACT["board"]["ui"], CONTRACT["board"]["size"][0]
        rows = list(prop("BoardRows"))
        title, mode, left_name, right_name, left_score, right_score, total, message, seat = rows
        column_width = width * (.5 - 2 * ui["pad"])
        title_width = width * (1 - 2 * ui["pad"])
        for row in rows:
            if row.get_material(0).get_name() != "M_BilliardText":
                raise RuntimeError("The scoreboard must stay legible in the dark clubhouse")
            limit = column_width if row in (left_name, right_name, left_score, right_score) else title_width
            if row.get_text_local_size().y > limit + .02:
                raise RuntimeError(f"Billiard board row wider than its space: {row.get_editor_property('text')}")
        for left, right in ((left_name, right_name), (left_score, right_score)):
            a, b = left.get_world_location(), right.get_world_location()
            if abs(a.y - b.y - width / 2) > .05 or abs(a.z - b.z) > .05:
                raise RuntimeError(f"Player columns misplaced: {a}, {b}")
        labels = [str(row.get_editor_property("text")) for row in rows]
        if eight:
            if not all(labels[2:6]) or labels[6] or title.get_editor_property("world_size") <= mode.get_editor_property("world_size"):
                raise RuntimeError(f"Expected two named player scores and a prominent title: {labels}")
        elif any(labels[2:6]) or not labels[6].startswith("Sänkta bollar:"):
            raise RuntimeError(f"Expected the free-play total: {labels}")
        return labels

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
            ctrl.set_editor_property("LogSounds", True)
            ctrl.set_editor_property("SoundKinds", [])
            ctrl.set_editor_property("SoundSpeeds", [])
            for _ in range(fx["steps"]):
                ctrl.call_method("PhysicsStep")
            heard = list(zip(prop("SoundKinds"), prop("SoundSpeeds")))
            web_sounds = CONTRACT["sound"]["fixtures"].get(fx["name"])
            if web_sounds is not None:
                kinds = ["cue", "ball", "rail", "pocket"]
                if [kinds[k] for k, _ in heard] != [k for k, _, _ in web_sounds] or any(
                        abs(v - w) > 1e-4 for (_, v), (_, _, w) in zip(heard, web_sounds)):
                    raise RuntimeError(f"Fixture {fx['name']}: sounds {heard} differ from the web's {web_sounds}")
                result.setdefault("soundFixtures", {})[fx["name"]] = [[kinds[k], round(v, 6)] for k, v in heard]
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
        if not held_cue.get_editor_property("hidden") or prop("Cue").get_editor_property("hidden"):
            raise RuntimeError(f"Aiming at the table shows the table's cue instead of the held one ({label})")
        meter = prop("Meter")
        shown = prop("MeterShown")
        want = round(ctrl.call_method("ChargePower") * 100)
        if meter.get_visibility() != u.SlateVisibility.HIT_TEST_INVISIBLE or abs(shown - want) > 3 or shown < 15:
            raise RuntimeError(f"The power meter must show the charge ({label}): {meter.get_visibility()} {shown} vs {want}")
        if label == "break":
            result["meter"] = {"percent": shown}
            yield from photo("charging", ui=True)
        yield from use(table)
        if prop("Strokes") != before + 1:
            raise RuntimeError(f"The second E must strike ({label}): {prop('BlockReason')}")
        power = prop("LastPower")
        if prop("Meter").get_visibility() != u.SlateVisibility.COLLAPSED:
            raise RuntimeError(f"The power meter must go when the stroke is struck ({label})")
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
        # #3000: every ball wears the numeral material; a ball moved along the table's x rolls its top that way
        balls = list(prop("BallActors"))
        names = {b.static_mesh_component.get_material(0).get_path_name().rsplit(".", 1)[-1] for b in balls}
        if names != {"M_LundenBilliardBall"}:
            raise RuntimeError(f"The balls must use the numeral material, not {names}")
        ctrl.call_method("DrawBalls")
        ball = balls[0]
        ball.set_actor_rotation(u.Rotator(), False)
        positions = list(prop("Positions"))
        start_cue = positions[0]
        positions[0] = start_cue + u.Vector(CONTRACT["constants"]["ballR"] * 0.5, 0, 0)  # (a quarter turn is pi/2 x r)
        ctrl.set_editor_property("Positions", positions)
        ctrl.call_method("DrawBalls")
        along = u.Vector(*CONTRACT["table"]["axisX"]).normal()
        top = ball.get_actor_up_vector()
        tilt = u.Vector.dot(top, along)
        result["roll"] = {"topTowardsMotion": round(tilt, 4), "expected": round(__import__("math").sin(0.5), 4)}
        if abs(tilt - __import__("math").sin(0.5)) > 1e-3:
            raise RuntimeError(f"A ball rolled half its radius must turn its top 0.5 rad towards the motion: {result['roll']}")
        positions[0] = start_cue
        ctrl.set_editor_property("Positions", positions)
        ctrl.call_method("NewRack", (0,))
        ctrl.call_method("DrawBalls")
        held_cue, = tagged("billiards:heldCue")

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
        # #3000: without a cue the table is blocked: the prompt says why and E does nothing
        door = prop("TableDoor")
        if not door.call_method("Blocked") or door.get_editor_property("BlockedText") != CONTRACT["texts"]["noCue"]:
            raise RuntimeError("Without a cue the table must be blocked with the web's prompt")
        if not held_cue.get_editor_property("hidden"):
            raise RuntimeError("No cue is held yet")
        result["blockedPrompt"] = door.get_editor_property("BlockedText")
        yield from face(picks["cues"].get_actor_location())
        yield from use(picks["cues"])
        if not prop("HasCue"):
            raise RuntimeError("E on the cue rack must give a cue")
        if door.call_method("Blocked"):
            raise RuntimeError("With a cue the table must not be blocked")
        held_feet = table_world(*HELD_VIEW["feet"])
        held_feet.z = 0
        pawn.set_actor_location(held_feet + u.Vector(0, 0, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.35)
        yield from face(table_world(*HELD_VIEW["look"], HELD_VIEW["lookCm"]))  # (over the table: not aimed at it)
        yield from frames(.3)
        camera = player.player_camera_manager
        if held_cue.get_editor_property("hidden") or held_cue.get_attach_parent_actor() != camera:
            raise RuntimeError(f"The taken cue must ride on the view: hidden {held_cue.get_editor_property('hidden')}, "
                               f"parent {held_cue.get_attach_parent_actor()}")
        local = camera.get_actor_transform().inverse_transform_location(held_cue.get_actor_location())
        result["heldCue"] = {"centreInViewCm": xyz(local)}
        # #3000: the web's tapered cue, and the hand holds it: the arm at the contract's pose (export-hand.js handPose),
        # nothing else taken or selected while it is held
        mesh = held_cue.static_mesh_component.static_mesh
        if not mesh or mesh.get_name() != "SM_LundenBilliardCue" or (held_cue.get_actor_scale3d() - u.Vector(1, 1, 1)).length() > 1e-4:
            raise RuntimeError(f"The held cue must be the tapered cue mesh at scale 1: {mesh} {held_cue.get_actor_scale3d()}")
        hand = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"))
        index = hand.get_editor_property("CueHandIndex")
        parts = list(hand.get_editor_property("HandParts"))
        meshes = hand.get_editor_property("HandPartMeshes")
        want = CONTRACT["held"]["hand"]["parts"]
        off = [round((p.get_editor_property("relative_location") - u.Vector(*want[k]["location"])).length(), 3) for p, k in zip(parts, ("hand", "cuff", "arm"))]
        result["heldCue"]["hand"] = {"cueHeld": hand.get_editor_property("CueHeld"), "index": index,
                                     "visible": [p.is_visible() for p in parts], "offCm": off,
                                     "meshes": [p.static_mesh.get_name() if p.static_mesh else None for p in parts]}
        if (not hand.get_editor_property("CueHeld") or index < 0 or len(parts) != 3 or not all(p.is_visible() for p in parts[:1] + parts[2:])
                or parts[0].static_mesh != meshes[3 * index] or max(off) > 0.5):
            raise RuntimeError(f"The arm must hold the taken cue at the web's pose: {result['heldCue']['hand']}")
        if hand.call_method("SelectSlot", (1,)) or hand.get_editor_property("ActiveSlot") == 1:
            raise RuntimeError("With the cue in the hand no inventory place may be selected (TryTake shares this can_stow)")
        yield from photo("held-cue")

        # #3000: the rack's numerals and stripes, close (the same view as the web picture: BALLS_VIEW, table-local metres)
        eye_feet = table_world(*BALLS_VIEW["feet"])
        eye_feet.z = 0
        pawn.set_actor_location(eye_feet + u.Vector(0, 0, half + 3), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(.35)
        yield from face(table_world(*BALLS_VIEW["look"], CONTRACT["table"]["heightCm"] + 3))
        yield from frames(.3)
        yield from photo("balls")

        # 3. A charged free-play break with real E presses
        if prop("Mode") != 0 or prop("Message") != "Skjut fritt":
            raise RuntimeError(f"The table starts in free play: {prop('Mode')} {prop('Message')}")
        ctrl.set_editor_property("SoundKinds", [])
        ctrl.set_editor_property("SoundSpeeds", [])
        played = prop("SoundsPlayed")
        power = yield from charged_stroke((1, 0), .55, "break")
        kinds = set(prop("SoundKinds"))
        result["breakSounds"] = {"calls": len(prop("SoundKinds")), "played": prop("SoundsPlayed") - played, "kinds": sorted(kinds)}
        if not {0, 1} <= kinds or prop("SoundsPlayed") - played < 3:
            raise RuntimeError(f"The break must sound the cue and the balls: {result['breakSounds']}")
        turned = [round(b.get_actor_rotation().pitch, 1) for b in balls]
        if not any(abs(b.get_actor_rotation().pitch) + abs(b.get_actor_rotation().roll) > 1 for b in balls):
            raise RuntimeError(f"The break must roll the balls: {turned}")
        # a pause (the web's Esc) cancels a charge
        yield from stand_and_aim((1, 0), "pause")
        yield from use(table)
        if not prop("Charging"):
            raise RuntimeError("E must start charging before the pause")
        u.GameplayStatics.set_game_paused(game, True)
        for _ in range(6):
            yield
        cancelled = not prop("Charging") and prop("Meter").get_visibility() == u.SlateVisibility.COLLAPSED
        u.GameplayStatics.set_game_paused(game, False)
        yield from frames(.2)
        if not cancelled:
            raise RuntimeError("A pause must cancel the charge and hide the meter")
        sunk = sum(1 for i, on in enumerate(prop("Active")) if i and not on)
        ctrl.call_method("Score")
        if str(prop("BadgeText")) != prop("Message"):  # #2350: main.js billiards.onEvent after a stroke
            raise RuntimeError(f"No verdict badge after the break: {prop('BadgeText')} / {prop('Message')}")
        if prop("Message") != "Skjut fritt" or prop("Total") != sunk:
            raise RuntimeError(f"Free play after the break: {prop('Message')}, total {prop('Total')} for {sunk} sunk")
        result["break"] = {"power": power, "sunk": sunk, "firstHit": prop("FirstHit")}
        yield from photo("break")

        # 4. E on the board's left half: 8-boll
        for label, point in (("west of the table", pt(-150, -60)), ("board", pt(-200, -183))):
            yield from reach(point, label)
        result["boardFree"] = check_board(False)
        yield from face(u.Vector(*CONTRACT["board"]["face"]))
        yield from photo("board-free")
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
        result["boardEight"] = check_board(True)
        yield from photo("round-over")
        if RHI:
            # From the other end of the table, as in the original readability report.
            board_face = u.Vector(*CONTRACT["board"]["face"])
            near_table = table_world(0, 1.65, half + 3)
            pawn.set_actor_location(near_table, False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from frames(.35)
            yield from face(board_face)
            yield from photo("board-from-table")

        # 6. The finished table refuses a stroke; "Ny omgång" racks a new round
        yield from stand_and_aim((1, 0), "after the round")
        yield from use(table)
        if prop("Charging") or prop("BlockReason") != CONTRACT["texts"]["over"]:
            raise RuntimeError(f"The finished round must refuse: {prop('BlockReason')}")
        if prop("BadgeT") <= 0 or prop("BadgeText") != CONTRACT["texts"]["over"] or prop("Badge").get_visibility() != u.SlateVisibility.HIT_TEST_INVISIBLE:
            raise RuntimeError(f"The refusal must show as the web's badge: {prop('BadgeText')} {prop('BadgeT')}")
        if RHI:
            badge_panel = prop("Badge").get_editor_property("Line").get_parent()
            top = badge_panel.get_editor_property("slot").get_position().y
            pixel_top = top * u.WidgetLayoutLibrary.get_viewport_scale(game)
            result["badgeTopPx"] = round(pixel_top, 2)
            if abs(pixel_top - 16) > 1:
                raise RuntimeError(f"The visible verdict badge must start 16 px below the viewport top: {pixel_top}")
        yield from photo("refused-badge", ui=True)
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
